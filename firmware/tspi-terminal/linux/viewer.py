"""Read-only local viewer. Decode in a disposable process using the selected file descriptor."""
import os, sys, socket, time, stat, re, io, subprocess, signal, json, math, textwrap, unicodedata
from pathlib import Path
from zipfile import ZipFile
from workfiles import identity,code

IMAGE={'jpg','jpeg','png','bmp','gif','webp','tif','tiff','ico','ppm','pgm'}
VIDEO={'mp4','m4v','mov','mkv','avi','webm','flv','mpg','mpeg','ts','3gp','wmv'}
TEXT={'txt','md','log','json','csv','tsv','ini','conf','yaml','yml','c','cpp','h','py','sh','js','toml','xml','html','htm','srt','css','rs','go','sql','jsonl','cfg','dts','hex','ino'}
OFFICE={'docx','xlsx','pptx','odt','ods','odp','doc','xls','ppt','rtf'}
FONT='/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc'
class Unsupported(Exception):pass
class TooLarge(Exception):pass

def get_file(fs,key):
    with fs.lock:
        item=fs.items.get(key)
        if not item or fs.busy or fs.here!=item[0]:raise FileNotFoundError()
        loc,name,expected=item
        if not stat.S_ISREG(expected[4]):raise ValueError()
        ext=Path(name).suffix.lower()[1:]
        if ext not in IMAGE|VIDEO|TEXT|OFFICE|{'pdf'}:raise Unsupported()
        with fs.directory(loc) as base:
            fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=base)
            st=os.fstat(fd)
            if identity(st)!=expected or st.st_dev!=os.fstat(base).st_dev:
                os.close(fd)
                raise FileNotFoundError()
            return fd,ext

class Viewer:
    def __init__(self):
        self.proc=self.channel=None
    def close(self):
        if self.channel:
            self.channel.close()
            self.channel=None
        if self.proc and self.proc.poll() is None:
            try:os.killpg(self.proc.pid,signal.SIGTERM)
            except ProcessLookupError:pass
            try:self.proc.wait(.2)
            except subprocess.TimeoutExpired:os.killpg(self.proc.pid,signal.SIGKILL)
        self.proc=None
    def serve(self,fs,client,op,*args):
        try:
            if op=='close':
                self.close()
                return
            if op=='open':
                self.close()
                key,w,h=args
                if (w,h) not in (('480','644'),('800','342')):raise ValueError()
                fd,ext=get_file(fs,key)
                try:
                    self.channel,peer=socket.socketpair(socket.AF_UNIX,socket.SOCK_DGRAM)
                    with peer:
                        self.proc=subprocess.Popen([sys.executable,'-B',__file__,str(peer.fileno()),str(fd),ext,w,h],
                            pass_fds=(peer.fileno(),fd),start_new_session=True,stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                    self.channel.setblocking(False)
                finally:os.close(fd)
                op='frame'
            if op not in ('frame','prev','next','toggle','up','down','left','right'):raise ValueError()
            if not self.proc or self.proc.poll() is not None:raise FileNotFoundError()
            socket.send_fds(self.channel,[op.encode()],[client.fileno()])
        except BlockingIOError:client.sendall(b'loading\n')
        except Exception as exc:
            status='unsupported' if isinstance(exc,Unsupported) else code(exc)
            client.sendall((status+'\n').encode())

def office(f,ext):
    """Read text only: never run macros, resolve hyperlinks or extract ZIP paths."""
    from defusedxml import ElementTree as ET
    def tag(n):return n.tag.split('}')[-1]
    with ZipFile(f) as z:
        if len(z.filelist)>6000 or sum(i.file_size for i in z.filelist)>100*1024**2:raise TooLarge()
        def xml(name):
            if z.getinfo(name).file_size>12*1024**2:raise TooLarge()
            return ET.fromstring(z.read(name))
        def text(n):return ''.join(t.text or '' for t in n.iter() if tag(t)=='t')
        def numbered(pattern):
            return sorted((n for n in z.namelist() if re.fullmatch(pattern,n)),key=lambda n:int(re.search(r'\d+',n)[0]))
        parts=[]
        if ext=='xlsx':
            strings=[text(n) for n in xml('xl/sharedStrings.xml')] if 'xl/sharedStrings.xml' in z.namelist() else []
            total=0
            for name in numbered(r'xl/worksheets/sheet\d+\.xml'):
                parts.append('['+Path(name).stem+']')
                for row in xml(name).iter():
                    if tag(row)!='row':continue
                    fields=[]
                    for c in row:
                        value=next((v.text or '' for v in c if tag(v)=='v'),text(c))
                        if c.get('t')=='s' and value:value=strings[int(value)]
                        field=(c.get('r') or '')+' '+value
                        total+=len(field)
                        if total>1000000:raise TooLarge()
                        fields.append(field)
                    parts.append('  |  '.join(fields))
        elif ext in ('docx','pptx'):
            names=['word/document.xml'] if ext=='docx' else numbered(r'ppt/slides/slide\d+\.xml')
            for i,name in enumerate(names):
                if ext=='pptx':parts.append('[Slide %d]'%(i+1))
                parts.extend(text(n) for n in xml(name).iter() if tag(n)=='p')
        else:
            parts.extend(''.join(n.itertext()) for n in xml('content.xml').iter() if tag(n) in ('p','h'))
        return '\n'.join(parts)

def wrap(text,cols):
    lines=[]
    for s in text.expandtabs(4).splitlines():
        start=used=0
        for i,c in enumerate(s):
            w=2 if unicodedata.east_asian_width(c) in 'FWA' else 1
            if used+w>cols:
                lines.append(s[start:i])
                start=i
                used=0
            used+=w
        lines.append(s[start:])
    return lines or ['—']

class Document:
    def __init__(self,fd,ext,w,h):
        from PIL import Image,ImageOps
        self.fd,self.path,self.w,self.h=fd,'/proc/self/fd/'+str(fd),w,h
        self.ext=ext
        self.page=self.zoom=0
        self.pan=[0,0]
        self.dirty=True
        self.pages=1
        size=os.fstat(fd).st_size
        if ext in VIDEO:
            self.kind='video'
            self.player=None
            self.paused=False
            self.offset=self.index=0
            self.allowed='mov,matroska,webm,avi,flv,mpeg,mpegts,asf'
            probe=json.loads(self.command(['ffprobe','-v','error','-format_whitelist',self.allowed,
                  '-protocol_whitelist','file','-select_streams','v:0','-show_entries','stream=width,height:format=duration',
                  '-of','json',self.path]))
            st=probe['streams'][0]
            if st['width']*st['height']>3840*2160:raise TooLarge()
            self.duration=float(probe['format'].get('duration',0))
            self.start(0)
            return
        if ext in IMAGE:
            self.kind='image'
            Image.MAX_IMAGE_PIXELS=24000000
            self.source=Image.open(os.fdopen(os.dup(fd),'rb'))
            if self.source.width*self.source.height>32000000:raise TooLarge()
            self.pages=min(2000,getattr(self.source,'n_frames',1))
        elif ext=='pdf':
            self.kind='pdf'
            raw=self.command(['pdfinfo',self.path])
            self.pages=int(re.search(rb'Pages:\s+(\d+)',raw)[1])
        else:
            self.kind='text'
            if size>(2 if ext in TEXT else 32)*1024**2:raise TooLarge()
            if ext in ('doc','rtf','xls','ppt'):
                cmd={'doc':'catdoc','rtf':'catdoc','xls':'xls2csv','ppt':'catppt'}[ext]
                self.text=self.command([cmd,'-d','utf-8',self.path]).decode('utf8','replace')
            else:
                with os.fdopen(os.dup(fd),'rb') as f:
                    if ext in OFFICE:self.text=office(f,ext)
                    else:
                        data=f.read()
                        if data[:2] in (b'\xff\xfe',b'\xfe\xff'):self.text=data.decode('utf-16')
                        else:
                            try:self.text=data.decode('utf-8-sig')
                            except UnicodeError:
                                try:self.text=data.decode('gb2312')
                                except UnicodeError:self.text=data.decode('gb18030','replace')
            if not self.text.strip():raise Unsupported()
            if len(self.text)>2100000:raise TooLarge()
            self.layout()
    def command(self,argv):
        return subprocess.check_output(argv,pass_fds=(self.fd,),timeout=12,stderr=subprocess.DEVNULL,env={'LC_ALL':'C','PATH':'/usr/bin:/bin'})
    def layout(self):
        from PIL import ImageFont
        size=[22,28,34][self.zoom]
        self.font=ImageFont.truetype(FONT,size,index=2)
        self.rows=(self.h-22)//(size+9)
        self.step=size+9
        self.lines=wrap(self.text,(self.w-32)*2//(size+1))
        self.pages=max(1,math.ceil(len(self.lines)/self.rows))
    def stop(self):
        if self.player:
            if self.player.poll() is None:
                self.player.kill()
            self.player.wait()
            self.player.stdout.close()
            self.player=None
    def start(self,seconds):
        self.stop()
        self.offset=max(0,min(seconds,max(0,self.duration-.2))) if self.duration else max(0,seconds)
        self.index=0
        self.paused=False
        size=f'{self.w}:{self.h}'
        self.player=subprocess.Popen(['ffmpeg','-nostdin','-v','error','-threads','2','-filter_threads','1',
             '-protocol_whitelist','file','-format_whitelist',self.allowed,'-ss',str(self.offset),'-i',self.path,
             '-map','0:v:0','-an','-sn','-dn','-vf',f'fps=10,scale={size}:force_original_aspect_ratio=decrease,pad={size}:(ow-iw)/2:(oh-ih)/2',
             '-pix_fmt','bgra','-f','rawvideo','pipe:1'],pass_fds=(self.fd,),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        self.origin=time.monotonic()
    def video(self,op):
        position=self.offset+self.index/10
        if op=='toggle':
            if not self.player:self.start(0)
            elif self.paused:
                self.origin=time.monotonic()-self.index/10
                self.paused=False
            else:self.paused=True
        if op in ('prev','next'):self.start(position+(-10 if op=='prev' else 10))
        if self.player and not self.paused:
            for _ in range(3):
                if self.index and self.index/10>time.monotonic()-self.origin:break
                raw=self.player.stdout.read(self.w*self.h*4)
                if len(raw)!=self.w*self.h*4:
                    self.stop()
                    if not self.index:raise Unsupported()
                    self.paused=True
                    break
                if not self.index:self.origin=time.monotonic()
                self.index+=1
                self.pixels=raw
        return 'video %d %d %d %d'%(10*self.offset+self.index,10*self.duration,int(self.paused),int(not self.player))
    def render(self,op):
        if self.kind=='video':return self.video(op)
        from PIL import Image,ImageDraw,ImageOps
        if op in ('prev','next'):
            self.page=max(0,min(self.pages-1,self.page+(1 if op=='next' else -1)))
            self.pan=[0,0]
            self.dirty=True
        if op=='toggle':
            first=self.page*self.rows if self.kind=='text' else 0
            self.zoom=(self.zoom+1)%3
            if self.kind=='text':
                self.layout()
                self.page=min(self.pages-1,first//self.rows)
            self.pan=[0,0]
            self.dirty=True
        if op in ('left','right','up','down'):
            axis=int(op in ('up','down'))
            self.pan[axis]+=((self.h if axis else self.w)//3)*(1 if op in ('right','down') else -1)
            self.dirty=True
        if self.dirty:
            img=Image.new('RGB',(self.w,self.h),'white' if self.kind!='image' else '#101922')
            if self.kind=='text':
                pen=ImageDraw.Draw(img)
                start=self.page*self.rows
                for i,line in enumerate(self.lines[start:start+self.rows]):
                    pen.text((14,8+i*self.step),line,font=self.font,fill='#121820')
            else:
                if self.kind=='image':
                    self.source.seek(self.page)
                    src=ImageOps.exif_transpose(self.source)
                else:
                    n=str(self.page+1)
                    raw=self.command(['pdftoppm','-singlefile','-f',n,'-l',n,'-scale-to','2000',self.path])
                    src=Image.open(io.BytesIO(raw))
                factor=min(self.w/src.width,self.h/src.height)*(1<<self.zoom)
                sw,sh=max(1,round(src.width*factor)),max(1,round(src.height*factor))
                for i,limit in enumerate((sw-self.w,sh-self.h)):
                    lim=max(0,(limit+1)//2)
                    self.pan[i]=min(lim,max(-lim,self.pan[i]))
                piece=src.resize((sw,sh),Image.Resampling.BILINEAR if hasattr(Image,'Resampling') else Image.BILINEAR)
                xy=((self.w-sw)//2-self.pan[0],(self.h-sh)//2-self.pan[1])
                if 'A' in piece.getbands():img.paste(piece,xy,piece.getchannel('A'))
                else:img.paste(piece,xy)
            self.pixels=img.tobytes('raw','BGRX')
            self.dirty=False
        return f'{self.kind} {self.page+1} {self.pages} {self.zoom} 0'

def worker(chan,fd,ext,w,h):
    import resource
    resource.setrlimit(resource.RLIMIT_AS,(900*1024**2,900*1024**2))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.environ['OPENBLAS_NUM_THREADS']='1'
    channel=socket.socket(fileno=chan)
    channel.settimeout(25)
    doc=error=None
    try:
        while True:
            try:data,fds,_,_=socket.recv_fds(channel,32,1)
            except (TimeoutError,OSError):return
            if not fds:return
            with socket.socket(fileno=fds[0]) as reply:
                reply.settimeout(.6)
                try:
                    signal.alarm(20)
                    if not error:
                        if doc is None:doc=Document(fd,ext,w,h)
                        header=doc.render(data.decode('ascii'))
                except TooLarge:error='large'
                except Unsupported:error='unsupported'
                except Exception:error='failed'
                finally:signal.alarm(0)
                try:
                    reply.sendall(((error or header)+'\n').encode())
                    if not error:reply.sendall(doc.pixels)
                except OSError:pass
    finally:
        if doc and doc.kind=='video':doc.stop()

if __name__=='__main__':
    c,f,s,w,h=sys.argv[1:]
    worker(int(c),int(f),s,int(w),int(h))
