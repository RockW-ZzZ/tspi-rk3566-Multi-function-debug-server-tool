"""Private per-device speech endpoint. The offline service has no network access."""
import base64,io,json,os,re,secrets,socket,tempfile,urllib.request,wave
from pathlib import Path
from urllib.parse import urlsplit

FILE=Path.home()/'.local/state/tspi-agent/asr.json'
SOCKET='/run/tspi-asr.sock'
LIMIT=20*16000*2

def load():
    try:
        if FILE.is_symlink():return {}
        obj=json.loads(FILE.read_bytes())
        if isinstance(obj,dict) and all(obj.get(k) for k in ('url','model','key','id')):return obj
    except (OSError,ValueError):pass
    return {}

def public():
    cfg=load()
    return dict(url=cfg.get('url',''),model=cfg.get('model',''),auth=cfg.get('auth','bearer'),saved=bool(cfg))

def configure(job):
    if FILE.parent.is_symlink():raise ValueError('storage')
    if job['op']=='asr_remove':
        FILE.unlink(missing_ok=True)
        return
    url,model,key,auth=(job.get(k,'') for k in ('url','model','key','auth'))
    if not all(isinstance(s,str) for s in (url,model,key,auth)):raise ValueError('invalid')
    try:
        u=urlsplit(url)
        if (u.scheme!='https' or not u.hostname or u.username is not None or u.port==0 or
            len(url)>512 or not url.isascii() or re.search(r'[\s\\?#\x00-\x1f\x7f]',url)):
            raise ValueError()
    except ValueError:raise ValueError('url') from None
    url=url.rstrip('/')
    if not u.path.strip('/'):url+='/v1/chat/completions'
    elif url.endswith('/v1'):url+='/chat/completions'
    if not re.fullmatch(r'[A-Za-z0-9_.:/-]{1,160}',model):raise ValueError('model')
    if auth not in ('bearer','api-key'):raise ValueError('key')
    old=load()
    if not key and old.get('url')==url:key=old['key']
    if not re.fullmatch('[!-~]{1,512}',key):raise ValueError('key')
    FILE.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile('w',dir=FILE.parent,delete=False) as f:
        json.dump(dict(url=url,key=key,model=model,auth=auth,id=secrets.token_hex(8)),f)
    os.replace(f.name,FILE)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def transcribe(cfg,pcm):
    buf=io.BytesIO()
    with wave.open(buf,'wb') as wav:
        wav.setparams((1,2,16000,0,'NONE',''))
        wav.writeframes(pcm)
    data='data:audio/wav;base64,'+base64.b64encode(buf.getvalue()).decode()
    audio={'type':'input_audio','input_audio':{'data':data}}
    payload=dict(model=cfg['model'],messages=[dict(role='user',content=[audio])],stream=False)
    headers={'Content-Type':'application/json'}
    if cfg['auth']=='api-key':headers['api-key']=cfg['key']
    else:headers['Authorization']='Bearer '+cfg['key']
    req=urllib.request.Request(cfg['url'],json.dumps(payload).encode(),headers)
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    with opener.open(req,timeout=10) as r:
        result=json.loads(r.read(65536))
    text=result['choices'][0]['message']['content']
    if not isinstance(text,str) or cfg['key'] in text:raise ValueError()
    return ' '.join(text.split())

def respond(stream):
    msg=stream.readline(96).decode('ascii').strip().split()
    cfg=load()
    if msg==['info']:return cfg.get('id','')
    if len(msg)!=3 or msg[0]!='send' or not cfg or cfg['id']!=msg[1]:return ''
    n=int(msg[2])
    if not 8000<=n<=LIMIT or n%2:return ''
    pcm=stream.read(n)
    if len(pcm)!=n:return ''
    return transcribe(cfg,pcm)

def serve():
    listener=socket.socket(fileno=3)
    listener.settimeout(45)
    while True:
        try:client,_=listener.accept()
        except socket.timeout:return
        with client:
            client.settimeout(2)
            try:
                with client.makefile('rb') as stream:
                    reply=respond(stream)
                client.sendall(reply.encode())
            except Exception:pass

if __name__=='__main__':serve()
