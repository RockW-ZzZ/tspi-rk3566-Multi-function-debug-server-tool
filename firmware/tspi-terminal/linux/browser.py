#!/usr/bin/python3
"""Local LVGL browser backend. WebKit runs only while browsing or downloading."""
from pathlib import Path
from urllib.parse import urlsplit, unquote
import ctypes, json, os, re, shutil, socket, time, tempfile

HOME='https://zcj.world/'
HISTORY=Path('history.json')
DOWNLOADS=Path('Downloads')

def address(raw):
    value=raw.strip()
    if not value or len(value)>4096 or re.search(r'[\x00-\x20\x7f\\]',value):
        raise ValueError('invalid address')
    if re.match(r'^(javascript|data|about|file|blob):',value,re.I):raise ValueError('not a website')
    if '://' not in value:value='https://'+value
    parsed=urlsplit(value)
    if (parsed.scheme not in ('https','http') or not parsed.hostname or parsed.username is not None
            or parsed.password is not None or parsed.port==0):
        raise ValueError('invalid scheme or credentials')
    return value

def text(value,n=512):
    return ''.join(c if c.isprintable() else ' ' for c in (value or ''))[:n]

class History:
    def __init__(self,path):
        self.path=path
        self.items=[]
        try:
            rows=json.loads(path.read_text(encoding='utf8'))
            if not isinstance(rows,list):return
            for url,title in rows[:100]:
                self.items.append([address(url),text(title,100)])
        except (ValueError,OSError,TypeError,AttributeError):
            self.items=[]
    def save(self):
        tmp=self.path.with_suffix('.new')
        tmp.write_text(json.dumps(self.items,ensure_ascii=False),encoding='utf8')
        tmp.replace(self.path)
    def visit(self,url,title):
        url=address(url)
        self.items=[[url,text(title,100)]]+[row for row in self.items if row[0]!=url][:99]
        self.save()
    def clear(self):
        self.items=[]
        self.save()

def filename(s):
    clean=re.sub(r'[\\/:*?"<>|\x00-\x1f\x7f]','_',unquote(s or '')).strip(' .') or 'download'
    return clean.encode('utf8')[:168].decode('utf8','ignore')

def publish(tmp,directory,name):
    # Hard-link only completed data. Existing files and symlinks win races.
    p=Path(filename(name))
    for i in range(1000):
        out=directory/(p.name if not i else f'{p.stem} ({i}){p.suffix}')
        try:os.link(tmp,out)
        except FileExistsError:continue
        return out.name
    raise FileExistsError()

def start():
    server=socket.socket(fileno=3)
    server.setblocking(False)
    import gi
    gi.require_version('Gtk','3.0')
    gi.require_version('WebKit2','4.0')
    from gi.repository import Gtk,Gdk,WebKit2 as WK,GLib
    import cairo
    Gtk.init([])
    context=WK.WebContext.new_ephemeral()
    context.set_sandbox_enabled(True)
    view=WK.WebView.new_with_context(context)
    prefs=view.get_settings()
    prefs.set_hardware_acceleration_policy(WK.HardwareAccelerationPolicy.NEVER)
    prefs.set_allow_file_access_from_file_urls(False)
    prefs.set_allow_universal_access_from_file_urls(False)
    prefs.set_enable_write_console_messages_to_stdout(False)
    prefs.set_enable_webaudio(False)
    prefs.set_enable_media_stream(False)
    window=Gtk.Window()
    window.set_decorated(False)
    window.add(view)
    window.move(0,0)
    window.set_default_size(480,638)
    window.show_all()
    display=ctypes.CDLL('libX11.so.6')
    test=ctypes.CDLL('libXtst.so.6')
    display.XOpenDisplay.restype=ctypes.c_void_p
    conn=ctypes.c_void_p(display.XOpenDisplay(None))
    if not conn.value:raise RuntimeError('No local X display')
    hist=History(HISTORY)
    active={}
    state={'width':480,'height':638,'message':'','until':0,'last':time.monotonic(),'error':False,'closed':False,'ready':False}
    def message(code):
        state.update(message=code,until=time.monotonic()+5)
    def policy(widget,decision,kind):
        if kind==WK.PolicyDecisionType.RESPONSE:
            if not decision.is_mime_type_supported() and decision.is_main_frame_main_resource():
                decision.download()
                return True
            return False
        uri=decision.get_navigation_action().get_request().get_uri()
        if uri=='about:blank':return False
        try:address(uri)
        except ValueError:
            decision.ignore()
            return True
        if kind==WK.PolicyDecisionType.NEW_WINDOW_ACTION:
            decision.ignore()
            widget.load_uri(uri)
            return True
        return False
    def changed(widget,event):
        if event==WK.LoadEvent.STARTED:
            state.update(error=False,ready=False)
        if event==WK.LoadEvent.COMMITTED:
            state['ready']=True
        if event==WK.LoadEvent.FINISHED and state['ready'] and not state['error']:
            try:hist.visit(widget.get_uri(),widget.get_title())
            except (ValueError,OSError):pass
    def failed(widget,event,uri,error):
        if error.code not in (102,302):state['error']=True
        return False
    def begin(ctx,job):
        try:address(job.get_request().get_uri())
        except ValueError:
            job.cancel()
            return
        if len(active)>=3:
            job.cancel()
            message('limit')
            return
        info={'name':'','dir':None,'file':None,'failed':False}
        active[job]=info
        def destination(download,suggested):
            try:
                info['name']=filename(suggested)
                info['dir']=Path(tempfile.mkdtemp(dir=DOWNLOADS,prefix='.partial-'))
                info['file']=info['dir']/'payload'
                download.set_destination(info['file'].absolute().as_uri())
                return True
            except OSError:
                download.cancel()
                return True
        def received(download,_):
            if shutil.disk_usage(DOWNLOADS).free<128*1024**2:download.cancel()
        def finish(download):
            active.pop(download,None)
            try:
                if info['failed'] or not info['file']:raise OSError()
                info['file'].chmod(0o640)
                publish(info['file'],DOWNLOADS,info['name'])
                message('saved')
            except OSError:message('failed')
            finally:
                if info['dir']:shutil.rmtree(info['dir'],ignore_errors=True)
        job.connect('decide-destination',destination)
        job.connect('received-data',received)
        job.connect('failed',lambda *_:info.update(failed=True))
        job.connect('finished',finish)
    context.connect('download-started',begin)
    view.connect('decide-policy',policy)
    view.connect('load-changed',changed)
    view.connect('load-failed',failed)
    view.connect('web-process-terminated',lambda *_:state.update(error=True))
    def click(x,y,button=1,count=1):
        if not 0<=x<state['width'] or not 0<=y<state['height']:return
        test.XTestFakeMotionEvent(conn,-1,x,y,0)
        for _ in range(min(count,14)):
            test.XTestFakeButtonEvent(conn,button,1,0)
            test.XTestFakeButtonEvent(conn,button,0,0)
        display.XFlush(conn)
    def action(line):
        verb,_,arg=line.partition(' ')
        if verb=='frame':
            w,h=map(int,arg.split())
            if (w,h) not in ((480,638),(800,318)):raise ValueError()
            if (w,h)!=(state['width'],state['height']):
                window.resize(w,h)
                state.update(width=w,height=h)
            if state['closed'] or not view.get_uri():
                view.load_uri(HOME)
            state['closed']=False
            return
        if verb=='visit':view.load_uri(address(arg))
        elif verb=='download':
            if not state['closed']:context.download_uri(address(arg))
        elif verb=='back' and view.can_go_back():view.go_back()
        elif verb=='forward' and view.can_go_forward():view.go_forward()
        elif verb=='reload':view.reload()
        elif verb=='home':view.load_uri(HOME)
        elif verb=='history':return
        elif verb=='clear':hist.clear()
        elif verb=='open':
            idx=int(arg)
            if 0<=idx<len(hist.items):view.load_uri(hist.items[idx][0])
        elif verb=='click':click(*map(int,arg.split()))
        elif verb=='scroll':
            x,y,delta=map(int,arg.split())
            click(x,y,5 if delta>0 else 4,abs(delta))
        elif verb=='close':
            state['closed']=True
            view.stop_loading()
        elif verb=='paste':
            if len(arg)>253:raise ValueError()
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(arg,-1)
            view.execute_editing_command('Paste')
    def handle(source,condition):
        try:c,_=server.accept()
        except BlockingIOError:return True
        with c:
            try:
                c.settimeout(.3)
                raw=c.makefile('rb').readline(4608)
                if not raw.endswith(b'\n'):return True
                line=raw[:-1].decode('utf-8')
                state['last']=time.monotonic()
                try:action(line)
                except (ValueError,OSError):message('invalid')
                screen=line.startswith('frame ')
                if not screen and not line.startswith('history'):
                    c.sendall(b'OK\n')
                    return True
                status='error' if state['error'] else 'loading' if view.is_loading() else 'ready'
                if state['until']>time.monotonic():status=state['message']
                if active:status='progress '+str(round(100*next(iter(active)).get_estimated_progress()))
                w,h=state['width'],state['height']
                rows=[status,text(view.get_uri(),2048),str(len(hist.items))]
                if screen:
                    surface=cairo.ImageSurface(cairo.FORMAT_RGB24,w,h)
                    cr=cairo.Context(surface)
                    Gdk.cairo_set_source_window(cr,window.get_window(),0,0)
                    cr.paint()
                    surface.flush()
                    c.sendall(('\n'.join(rows)+'\n').encode())
                    c.sendall(surface.get_data())
                else:
                    offset=max(0,int(line.split()[1]))
                    for uri,title in hist.items[offset:offset+5]:
                        rows.append(text(title,100)+'\t'+text(uri,300))
                    c.sendall(('\n'.join(rows)+'\n').encode())
            except (ConnectionError,OSError,ValueError,IndexError):pass
        return True
    def idle():
        if not active and (state['closed'] or time.monotonic()-state['last']>120):
            Gtk.main_quit()
            return False
        return True
    GLib.io_add_watch(server,GLib.IO_IN,handle)
    GLib.timeout_add_seconds(2,idle)
    Gtk.main()

if __name__=='__main__':start()
