#!/usr/bin/python3
"""Private Unix-socket service for the local panel. Runs under the normal nas account."""
import os,sys,re,socket,struct,threading,time,fcntl,termios,pty,select,signal,pwd
import pyte
from workfiles import Browser,clean,code
from viewer import Viewer

def resize_grid(screen,w,h):
    # pyte clips from the top on shrink. Consume blank rows below the prompt first.
    if h<screen.lines:
        start=max(0,screen.cursor.y+1-h)
        old=screen.cursor.y
        visible=[screen.buffer[i] for i in range(start,start+h)]
        screen.resize(lines=h)
        screen.buffer.clear()
        screen.buffer.update(enumerate(visible))
        screen.cursor.y=old-start
    screen.resize(lines=h,columns=w)
    screen.cursor.x=min(screen.cursor.x,w-1)

class Console:
    def __init__(self):
        self.fd=-1
        self.pid=0
        self.lock=threading.Lock()
        self.screen=None
        self.sequence=0
    def start(self,w,h):
        self.screen=pyte.Screen(w,h)
        self.stream=pyte.ByteStream(self.screen)
        pid,fd=pty.fork()
        if pid==0:
            try:
                fcntl.ioctl(0,termios.TIOCSWINSZ,struct.pack('HHHH',h,w,0,0))
                home=pwd.getpwuid(os.getuid()).pw_dir
                os.chdir(home)
                os.execve('/bin/bash',['bash','-il'],dict(HOME=home,SHELL='/bin/bash',USER='nas',
                          LOGNAME='nas',PATH='/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin',
                          TERM='xterm-256color',LANG='C.UTF-8',COLORTERM='truecolor'))
            finally:os._exit(1)
        self.pid,self.fd=pid,fd
        self.screen.write_process_input=lambda data:os.write(fd,data.encode())
        threading.Thread(target=self.read,args=(pid,fd),daemon=True).start()
    def read(self,pid,fd):
        try:
            while True:
                data=os.read(fd,4096)
                if not data:break
                with self.lock:
                    self.stream.feed(data)
                    self.sequence+=1
        except OSError:pass
        finally:
            with self.lock:
                os.close(fd);self.fd=-1;self.pid=0
                self.screen.reset()
                self.stream=None
                self.sequence+=1
            try:os.waitpid(pid,0)
            except ChildProcessError:pass
    def handle(self,w,h,data='-'):
        if not 20<=w<=110 or not 5<=h<=48:raise ValueError()
        with self.lock:
            if self.screen is None or (data=='new' and self.fd<0):self.start(w,h)
            s=self.screen
            if data=='end' and self.pid:
                try:
                    fg=os.tcgetpgrp(self.fd)
                    if fg>1 and fg!=self.pid:os.killpg(fg,signal.SIGHUP)
                except OSError:pass
                try:os.kill(self.pid,signal.SIGHUP)
                except ProcessLookupError:pass
                self.screen.reset()
                return 'ok\n0\n0\n0\n-1'
            if self.fd<0:return 'ok\n0\n0\n0\n-1'
            if self.fd>=0:
                if (s.columns,s.lines)!=(w,h):
                    resize_grid(s,w,h)
                    fcntl.ioctl(self.fd,termios.TIOCSWINSZ,struct.pack('HHHH',h,w,0,0))
                    self.sequence+=1
                if data not in ('-','new','end'):
                    raw=bytes.fromhex(data)
                    if not 0<len(raw)<=256:raise ValueError()
                    if select.select([],[self.fd],[],0)[1]:os.write(self.fd,raw)
            return '\n'.join(['ok',str(self.fd>=0 and 1 or 0),str(self.sequence),str(s.cursor.x),str(-1 if s.cursor.hidden else s.cursor.y)]+[line.rstrip() for line in s.display])

class Containers:
    def __init__(self):
        self.lock=threading.Lock()
        self.status='busy'
        self.refreshing=False
        self.busy=False
        self.last=-100
        self.ids=set()
    def load(self,cmd):
        try:
            with socket.socket(socket.AF_UNIX) as sock:
                sock.settimeout(35)
                sock.connect('/run/tspi-control.sock')
                sock.sendall(('docker '+cmd+'\n').encode())
                raw=sock.makefile('rb').read(131072).decode('utf8','replace')
            if not raw.startswith(('ok\n','logs\n')):raise OSError()
            result=raw.rstrip('\n')
        except Exception:result='err\ndocker'
        with self.lock:
            self.status=result
            if result.startswith('ok\n'):
                self.ids=set(re.findall(r'^([0-9a-f]{64})\t',result,re.M))
            self.last=time.monotonic()
            self.busy=False
    def handle(self,cmd='list',cid=''):
        with self.lock:
            if self.busy:return self.status if self.refreshing else 'busy'
            self.refreshing=cmd=='poll' and self.status.startswith('ok\n')
            if cmd=='poll':
                if self.status.startswith('logs\n') or time.monotonic()-self.last<6:return self.status
                cmd='list'
            if cmd!='list':
                if cmd not in ('start','stop','restart','logs') or cid not in self.ids:raise ValueError()
                cmd+=' '+cid
            self.busy=True
            threading.Thread(target=self.load,args=(cmd,),daemon=True).start()
            return self.status if self.refreshing else 'busy'

def main():
    uid=pwd.getpwnam('tspi').pw_uid
    listener=socket.socket(fileno=3)
    fs,tty,docker=Browser(),Console(),Containers()
    viewer=Viewer()
    while True:
        client,_=listener.accept()
        with client:
            pid,user,group=struct.unpack('3i',client.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
            if user!=uid:continue
            client.settimeout(1)
            try:
                request=client.makefile('rb').readline(650)
                if not request.endswith(b'\n'):raise ValueError()
                op,*args=request.decode('ascii').split()
                if op=='address':
                    import subprocess
                    rows=json.loads(subprocess.check_output(['ip','-j','-4','addr','show','scope','global']))
                    result=next((entry['local'] for r in rows if r.get('ifname','').startswith(('eth','en','wl'))
                                 for entry in r.get('addr_info',[]) if entry.get('local')),'')
                elif op=='ai' and not args:
                    import agent
                    result=agent.panel()
                elif op=='view':
                    viewer.serve(fs,client,*args)
                    continue
                elif op=='file':result=fs.handle(int(args[0]),*args[1:])
                elif op=='term':result=tty.handle(int(args[0]),int(args[1]),*args[2:])
                elif op=='docker':result=docker.handle(*args)
                else:raise ValueError()
            except Exception as e:result='err\n'+code(e)
            try:client.sendall(result.encode('utf-8','replace'))
            except OSError:pass
if __name__=='__main__':main()
