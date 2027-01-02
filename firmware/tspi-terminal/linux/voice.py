#!/usr/bin/python3
"""Panel-only capture. Local inference is isolated. Only an explicit cloud request reaches the proxy."""
import ctypes as ct
import struct,os,queue,re,select,socket,subprocess,threading,time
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

_worker=None
def close_model():
    global _worker
    if _worker is not None:
        _worker.kill()
        _worker.wait()
        _worker.stdin.close()
        _worker.stdout.close()
        _worker=None

def warm():
    global _worker
    if _worker is None or _worker.poll() is not None:
        close_model()
        _worker=subprocess.Popen([str(BASE/'infer')],cwd=BASE,stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    return _worker

def decode(pcm,lang):
    if lang not in ('zh','en'):raise ValueError()
    if len(pcm)<RATE//2 or len(pcm)>SECONDS*RATE*2 or max(memoryview(pcm).cast('h'),default=0)<65:return ''
    worker=warm()
    try:
        worker.stdin.write(struct.pack('<II',len(pcm)//2,int(lang=='en'))+pcm)
        worker.stdin.flush()
        if not select.select([worker.stdout],[],[],45)[0]:raise TimeoutError()
        data=worker.stdout.readline(8192)
        if not data.endswith(b'\n'):raise ValueError()
        return ' '.join(data.decode().split())
    except Exception:
        close_model()
        raise

def proxy(msg,pcm=b''):
    # The proxy checks that the endpoint hasn't changed since the screen was opened.
    try:
        with socket.socket(socket.AF_UNIX) as sock:
            sock.settimeout(14 if pcm else .9)
            sock.connect('/run/tspi-asr.sock')
            sock.sendall((msg+'\n').encode()+pcm)
            sock.shutdown(socket.SHUT_WR)
            with sock.makefile('rb') as stream:answer=stream.read(8192)
            if len(answer)<8192:return ' '.join(answer.decode().split())
    except (UnicodeError,OSError):pass
    return ''

class Voice:
    def __init__(self):
        self.lock=threading.Lock()
        self.state='idle'
        self.text=''
        self.worker=None
        self.seen=0
        self.finish=threading.Event()
        self.discard=threading.Event()
    def record(self,pcm):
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
                            pcm.extend(block)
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

    def capture(self,lang,ref):
        pcm=bytearray()
        self.record_state='device'
        text=''
        state='failed'
        try:
            self.record(pcm)
            if self.discard.is_set():return
            if self.record_state!='ok':
                state=self.record_state
                return
            if ref:
                with self.lock:self.state='uploading'
                text=proxy('send %s %d'%(ref,len(pcm)),pcm)
            if text:state='cloud'
            elif not self.discard.is_set():
                with self.lock:self.state='fallback' if ref else 'decoding'
                text=decode(bytes(pcm),lang)
                state=('recovered' if ref else 'ready') if text else 'silent'
            if len(text.encode())>1024:state='long';text=''
        except Exception:state,text='failed',''
        finally:
            pcm.clear()
            with self.lock:
                self.state,self.text=('idle','') if self.discard.is_set() else (state,text)
                self.worker=None

    def request(self,op):
        if op=='info':
            ref=proxy('info')
            with self.lock:
                if not self.worker:
                    try:warm()
                    except OSError:pass
            return 'info\n'+ref
        lang,_,ref=op.partition(' ')
        if ref and not re.fullmatch('[a-f0-9]{16}',ref):return 'failed'
        with self.lock:
            self.seen=time.monotonic()
            if lang in ('zh','en'):
                if self.worker:return 'busy'
                self.finish.clear()
                self.discard.clear()
                self.state,self.text='recording',''
                self.worker=threading.Thread(target=self.capture,args=(lang,ref),daemon=True)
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
            if not voice.worker:close_model();return
            continue
        with client:
            client.settimeout(.6)
            try:
                op=client.makefile('rb').readline(48).decode('ascii').strip()
                client.sendall(voice.request(op).encode())
            except (OSError,UnicodeError):pass

if __name__=='__main__':serve()
