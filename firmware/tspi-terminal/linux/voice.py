#!/usr/bin/python3
"""Panel-only capture. Audio stays in RAM and is decoded without network access."""
import ctypes as ct
import json,os,queue,re,select,socket,subprocess,threading,time
from pathlib import Path
from contextlib import contextmanager

BASE=Path('/usr/local/share/tspi/speech')
RATE=16000
SECONDS=20

def device(root=Path('/dev/snd'),cards=Path('/proc/asound')):
    sources=[]
    for node in root.glob('pcmC*D*c'):
        m=re.fullmatch(r'pcmC(\d+)D(\d+)c',node.name)
        if not m:continue
        card,pcm=map(int,m.groups())
        usb=(cards/('card%d'%card)/'usbid').exists()
        sources.append((not usb,card,pcm))
    if not sources:raise OSError('no capture device')
    _,card,pcm=min(sources)
    return 'plughw:%d,%d'%(card,pcm)

@contextmanager
def capture_path(source):
    # The RK809's default Capture MIC Path is MIC OFF. Leave any user-selected
    # path intact and restore only the change we made for this recording.
    card=source.split(':')[1].split(',')[0]
    info=Path('/proc/asound')/('card'+card)/'id'
    if not info.exists() or 'rk809' not in info.read_text().lower():
        yield
        return
    lib=ct.CDLL('libasound.so.2')
    ptr,num,name=ct.c_void_p,ct.c_int,ct.c_char_p
    def bind(symbol,result,*args):
        fn=getattr(lib,'snd_mixer_'+symbol)
        fn.argtypes=args
        fn.restype=result
        return fn
    def check(rc):
        if rc<0:raise OSError('ALSA mixer')
    handle=ptr()
    check(bind('open',num,ptr,num)(ct.byref(handle),0))
    try:
        check(bind('attach',num,ptr,name)(handle,('hw:'+card).encode()))
        check(bind('selem_register',num,ptr,ptr,ptr)(handle,None,None))
        check(bind('load',num,ptr)(handle))
        element=bind('first_elem',ptr,ptr)(handle)
        while element and bind('selem_get_name',name,ptr)(element)!=b'Capture MIC Path':
            element=bind('elem_next',ptr,ptr)(element)
        if not element:
            yield
            return
        get=bind('selem_get_enum_item',num,ptr,num,ptr)
        put=bind('selem_set_enum_item',num,ptr,num,num)
        labels=[]
        for i in range(bind('selem_get_enum_items',num,ptr)(element)):
            buf=ct.create_string_buffer(80)
            check(bind('selem_get_enum_item_name',num,ptr,num,num,ptr)(element,i,len(buf),buf))
            labels.append(buf.value)
        prev=num()
        check(get(element,0,ct.byref(prev)))
        if labels[prev.value]!=b'MIC OFF' or b'Main Mic' not in labels:
            yield
            return
        index=labels.index(b'Main Mic')
        check(put(element,0,index))
        try:yield
        finally:
            current=num()
            if get(element,0,ct.byref(current))==0 and current.value==index:put(element,0,prev.value)
    finally:bind('close',num,ptr)(handle)

def decode(pcm,lang,base=BASE):
    if lang not in ('zh','en'):raise ValueError()
    if isinstance(pcm,(bytes,bytearray)):
        if len(pcm)<RATE//2 or max(memoryview(pcm).cast('h'),default=0)<65:return ''
        blocks=(pcm[i:i+8000] for i in range(0,len(pcm),8000))
    else:blocks=pcm
    lib=ct.CDLL(str(base/'vosk/libvosk.so'))
    ptr,chars=ct.c_void_p,ct.c_char_p
    def bind(name,ret,*types):
        f=getattr(lib,'vosk_'+name)
        f.restype=ret
        f.argtypes=types
        return f
    bind('set_log_level',None,ct.c_int)(-1)
    model=bind('model_new',ptr,chars)(os.fsencode(base/lang))
    if not model:raise RuntimeError('model')
    try:
        recognizer=bind('recognizer_new',ptr,ptr,ct.c_float)(model,float(RATE))
        if not recognizer:raise RuntimeError('decoder')
        try:
            accept=bind('recognizer_accept_waveform',ct.c_int,ptr,chars,ct.c_int)
            result=bind('recognizer_result',chars,ptr)
            final=bind('recognizer_final_result',chars,ptr)
            parts=[]
            for block in blocks:
                status=accept(recognizer,block,len(block))
                if status<0:raise ValueError()
                if status:parts.append(json.loads(result(recognizer))['text'])
            parts.append(json.loads(final(recognizer))['text'])
            text=' '.join(' '.join(parts).split())
            return re.sub(r'(?<=[\u3400-\u9fff]) +(?=[\u3400-\u9fff])','',text) if lang=='zh' else text
        finally:bind('recognizer_free',None,ptr)(recognizer)
    finally:bind('model_free',None,ptr)(model)

class Voice:
    def __init__(self):
        self.lock=threading.Lock()
        self.state='idle'
        self.text=''
        self.worker=None
        self.seen=0
        self.finish=threading.Event()
        self.discard=threading.Event()
    def record(self,packets):
        duration=peak=0
        try:
            source=device()
            cmd=['/usr/bin/ffmpeg','-nostdin','-loglevel','error','-f','alsa','-i',source,
                 '-ac','1','-ar',str(RATE),'-t',str(SECONDS),'-f','s16le','pipe:1']
            with capture_path(source),subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as p:
                try:
                    start=time.monotonic()
                    while not self.finish.is_set() and duration<SECONDS*RATE*2:
                        now=time.monotonic()
                        if now-self.seen>5:self.discard.set();break
                        if now-start>SECONDS+1:break
                        if select.select([p.stdout],[],[],.1)[0]:
                            block=os.read(p.stdout.fileno(),8192)
                            if not block:break
                            duration+=len(block)
                            peak=max(peak,max(memoryview(block).cast('h'),default=0))
                            packets.put(block)
                finally:
                    if p.poll() is None:
                        p.terminate()
                        try:p.wait(timeout=.5)
                        except subprocess.TimeoutExpired:p.kill()
            self.record_state='ok' if duration>=RATE//2 and peak>=65 else 'silent' if duration or self.finish.is_set() else 'device'
        except OSError:self.record_state='device'
        finally:
            with self.lock:
                if not self.discard.is_set():self.state='decoding'
            packets.put(None)

    def capture(self,lang):
        # Decode concurrently without blocking the ALSA reader. A single recording
        # is limited to 20 s of 16 kHz mono PCM, even when inference falls behind.
        packets=queue.SimpleQueue()
        self.record_state='device'
        reader=threading.Thread(target=self.record,args=(packets,),daemon=True)
        reader.start()
        def audio():
            for packet in iter(packets.get,None):
                if self.discard.is_set():return
                yield packet
        state='failed'
        text=''
        try:
            first=packets.get()
            if first is not None:
                import itertools
                text=decode(itertools.chain([first],audio()),lang)
            state='ready' if text else 'silent'
            if len(text.encode())>1024:state='long';text=''
        except Exception:self.finish.set()
        finally:
            reader.join()
            with self.lock:
                if self.record_state!='ok':state,text=self.record_state,''
                self.state,self.text=('idle','') if self.discard.is_set() else (state,text)
                self.worker=None

    def request(self,op):
        with self.lock:
            self.seen=time.monotonic()
            if op in ('zh','en'):
                if self.worker:return 'busy'
                self.finish.clear()
                self.discard.clear()
                self.state,self.text='recording',''
                self.worker=threading.Thread(target=self.capture,args=(op,),daemon=True)
                self.worker.start()
            elif op=='stop':self.finish.set()
            elif op=='cancel':
                self.discard.set()
                self.finish.set()
                self.state,self.text='idle',''
            elif op!='poll':return 'failed'
            return self.state+'\n'+self.text

def serve():
    voice=Voice()
    listener=socket.socket(fileno=3)
    listener.settimeout(45)
    while True:
        try:client,_=listener.accept()
        except socket.timeout:
            if not voice.worker:return
            continue
        with client:
            client.settimeout(.6)
            try:
                op=client.makefile('rb').readline(16).decode('ascii').strip()
                client.sendall(voice.request(op).encode())
            except (OSError,UnicodeError):pass

if __name__=='__main__':serve()
