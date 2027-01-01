"""File browser owned by nas. No client paths, symlink traversal or overwrite."""
import os,errno,stat,shutil,hashlib,threading,ctypes
from contextlib import contextmanager
from pathlib import Path
import socket,usbdrive

DIR=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW
def clean(s):
    return ''.join(c if c.isprintable() else '?' for c in s)
def code(exc):
    if isinstance(exc,PermissionError) or getattr(exc,'errno',0) in (errno.EROFS,errno.EACCES,errno.EPERM):return 'denied'
    if isinstance(exc,FileExistsError):return 'exists'
    if getattr(exc,'errno',0) in (errno.ENOSPC,errno.EFBIG,errno.EDQUOT):return 'space'
    if isinstance(exc,ValueError):return 'unsafe'
    return 'changed'

def identity(st):
    return st.st_dev,st.st_ino,st.st_mtime_ns,st.st_ctime_ns,st.st_mode,st.st_size
def info(fd,name):
    return os.stat(name,dir_fd=fd,follow_symlinks=False)
def valid(st,device):
    if st.st_dev!=device or not (stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode)):raise ValueError()

def deletion_plan(fd,name,device,depth=0):
    # Coarse filesystem timestamps alone may not change when another client adds a child.
    if depth>=100:raise ValueError()
    st=info(fd,name)
    valid(st,device)
    if not os.access('.',os.W_OK|os.X_OK,dir_fd=fd):raise PermissionError()
    digest=hashlib.sha256(repr((name,identity(st))).encode())
    if stat.S_ISDIR(st.st_mode):
        child=os.open(name,DIR,dir_fd=fd)
        try:
            if identity(os.fstat(child))!=identity(st):raise FileNotFoundError()
            for entry in sorted(os.listdir(child)):
                digest.update(deletion_plan(child,entry,device,depth+1))
        finally:os.close(child)
    return digest.digest()

def transfer(fd,name,device,output=None,depth=0):
    if depth>=100:raise ValueError()
    st=info(fd,name)
    valid(st,device)
    if stat.S_ISDIR(st.st_mode):
        child=os.open(name,DIR,dir_fd=fd)
        out=None
        try:
            if identity(os.fstat(child))!=identity(st):raise FileNotFoundError()
            if output is not None:
                os.mkdir(name,0o750,dir_fd=output)
                out=os.open(name,DIR,dir_fd=output)
            for item in os.listdir(child):
                transfer(child,item,device,out,depth+1)
            if out is None:os.rmdir(name,dir_fd=fd)
        finally:
            os.close(child)
            if out is not None:os.close(out)
    elif output is None:os.unlink(name,dir_fd=fd)
    else:
        with os.fdopen(os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd),'rb') as src:
            if identity(os.fstat(src.fileno()))!=identity(st):raise FileNotFoundError()
            with os.fdopen(os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o640,dir_fd=output),'wb') as dst:
                shutil.copyfileobj(src,dst,1<<20)
                dst.flush();os.fsync(dst.fileno())
            if identity(os.fstat(src.fileno()))!=identity(st):raise FileNotFoundError()

class Browser:
    def __init__(self,root='/',tf='/data'):
        self.root=Path(root)
        self.tf=Path(tf)
        self.here=('emmc',())
        self.offset=0
        self.items={}
        self.pending=self.clip=None
        self.busy=False
        self.result=''
        self.lock=threading.Lock()
    @contextmanager
    def directory(self,loc):
        drive,parts=loc
        if drive=='tf' and not os.path.ismount(self.tf):raise FileNotFoundError()
        if drive in ('tf','emmc'):
            path=self.tf if drive=='tf' else self.root
            vol=None
        else:
            vol=usbdrive.volumes().get(drive)
            if not vol or 'path' not in vol:raise FileNotFoundError()
            path=vol['path']
        fd=os.open(path,DIR)
        try:
            if vol:
                # A replacement drive can reuse both the device node and major:minor.
                fields=Path(f'/proc/self/fdinfo/{fd}').read_text().splitlines()
                if not any(s.split()==['mnt_id:',vol['mid']] for s in fields):raise FileNotFoundError()
            device=os.fstat(fd).st_dev
            for i,name in enumerate(parts):
                if name in ('.','..','') or '/' in name:raise ValueError()
                nxt=os.open(name,DIR,dir_fd=fd)
                os.close(fd);fd=nxt
                if drive=='emmc' and i==0 and name=='userdata':device=os.fstat(fd).st_dev
                if os.fstat(fd).st_dev!=device:raise ValueError()
            yield fd
        finally:os.close(fd)
    def listing(self,where,offset,limit):
        drive,parts=where
        volumes=usbdrive.volumes()
        if self.clip and self.clip[0][0] not in ('tf','emmc') and self.clip[0][0] not in volumes:
            self.clip=None
        if drive not in ('emmc','tf') and drive not in volumes:
            drive,parts,offset='emmc',(),0
            where=drive,parts
            if self.result!='ejected':self.result='gone'
        clip=clean(self.clip[1]) if self.clip else '-'
        result=self.result or '-'
        for key,v in sorted(volumes.items(),key=lambda row:row[1]['name']):
            result+='\t'+'\t'.join([v['kind'],key,str(v['size']),v['name'],v['fs'],v['label']])
        with self.directory(where) as fd:
            names=sorted(os.listdir(fd),key=str.casefold)
            items={}
            rows=[]
            offset=max(0,min(offset,max(0,(len(names)-1)//limit)*limit))
            offset-=offset%limit
            for name in names[offset:offset+limit]:
                try:st=info(fd,name)
                except FileNotFoundError:continue
                kind='d' if stat.S_ISDIR(st.st_mode) else 'f' if stat.S_ISREG(st.st_mode) else 'x'
                item=(where,name,identity(st))
                token=hashlib.sha256(repr(item).encode()).hexdigest()[:20]
                items[token]=item
                rows.append('\t'.join([kind,token,str(st.st_size),clean(name)]))
        self.items,self.here,self.offset=items,where,offset
        label=volumes[drive]['name'] if drive in volumes else drive
        return '\n'.join(['ok',label,'/'+clean('/'.join(parts)),str(offset//limit+1),str(max(1,(len(names)+limit-1)//limit)),clip,result]+rows)
    def disconnect(self,key):
        msg='ejected'
        try:
            with socket.socket(socket.AF_UNIX) as sock:
                sock.settimeout(38)
                sock.connect('/run/tspi-control.sock')
                sock.sendall(('usb-eject '+key+'\n').encode())
                if sock.makefile('rb').readline(128)!=b'OK\n':msg='inuse'
        except OSError:msg='inuse'
        with self.lock:
            self.busy=False;self.result=msg
    def worker(self,item,dest):
        loc,name,signature=item
        msg='deleted' if dest is None else 'pasted'
        try:
            with self.directory(loc) as fd:
                if identity(info(fd,name))!=signature:raise FileNotFoundError()
                if dest is None:transfer(fd,name,signature[0])
                else:
                    drive,path=loc
                    if drive==dest[0] and dest[1][:len(path)+1]==path+(name,):raise ValueError()
                    with self.directory(dest) as out:
                        try:info(out,name)
                        except FileNotFoundError:pass
                        else:raise FileExistsError()
                        # A private temporary directory prevents incomplete files appearing under their final name.
                        scratch='.tspi-'+os.urandom(12).hex()
                        os.mkdir(scratch,0o700,dir_fd=out)
                        tmp=os.open(scratch,DIR,dir_fd=out)
                        try:
                            transfer(fd,name,signature[0],tmp)
                            libc=ctypes.CDLL(None,use_errno=True)
                            if libc.renameat2(tmp,os.fsencode(name),out,os.fsencode(name),1):
                                n=ctypes.get_errno();raise OSError(n,os.strerror(n))
                        finally:
                            try:
                                if name in os.listdir(tmp):transfer(tmp,name,os.fstat(tmp).st_dev)
                            finally:
                                os.close(tmp)
                                os.rmdir(scratch,dir_fd=out)
        except Exception as e:msg=code(e)
        with self.lock:
            self.busy=False;self.result=msg
    def handle(self,limit,cmd='list',key=''):
        with self.lock:
            if limit not in (3,5):raise ValueError()
            if self.busy:return 'busy'
            if self.result and self.result not in ('pasted','deleted','copied','gone','ejected') and cmd=='list':
                err,self.result=self.result,''
                return 'err\n'+err
            if cmd!='list':self.result=''
            if cmd!='remove':self.pending=None
            loc=self.here
            offset=self.offset
            if cmd in ('emmc','tf'):loc,offset=(cmd,()),0
            elif cmd in ('volume','eject'):
                if usbdrive.volumes().get(key,{}).get('kind') not in ('u','r'):raise FileNotFoundError()
                if cmd=='eject':
                    if loc!=(key,()):raise ValueError()
                    self.busy=True
                    threading.Thread(target=self.disconnect,args=(key,),daemon=True).start()
                    return 'busy'
                loc,offset=(key,()),0
            elif cmd=='home':loc,offset=('emmc',('home','nas')),0
            elif cmd=='up':loc,offset=(loc[0],loc[1][:-1]),0
            elif cmd=='prev':offset-=limit
            elif cmd=='next':offset+=limit
            elif cmd in ('open','copy','ask','remove'):
                if key not in self.items:raise FileNotFoundError()
                item=self.items[key]
                where,name,signature=item
                with self.directory(where) as fd:
                    st=info(fd,name)
                    if identity(st)!=signature:raise FileNotFoundError()
                    if cmd=='open':
                        if not stat.S_ISDIR(st.st_mode):raise ValueError()
                        loc,offset=(where[0],where[1]+(name,)),0
                    else:
                        valid(st,os.fstat(fd).st_dev)
                        if cmd=='copy':
                            self.clip=item;self.result='copied'
                        elif cmd=='ask':
                            self.pending=(item,deletion_plan(fd,name,st.st_dev))
                            return 'confirm'
                        elif not self.pending or self.pending[0]!=item:raise PermissionError()
                        elif deletion_plan(fd,name,st.st_dev)!=self.pending[1]:raise FileNotFoundError()
                        else:
                            self.pending=None
                            return self.start(item,None)
            elif cmd=='paste':
                if not self.clip:raise ValueError()
                return self.start(self.clip,self.here)
            elif cmd!='list':raise ValueError()
            try:return self.listing(loc,offset,limit)
            except OSError:
                if cmd=='list':self.here=('emmc',());self.offset=0
                raise
    def start(self,item,dest):
        self.busy=True
        threading.Thread(target=self.worker,args=(item,dest),daemon=True).start()
        return 'busy'
