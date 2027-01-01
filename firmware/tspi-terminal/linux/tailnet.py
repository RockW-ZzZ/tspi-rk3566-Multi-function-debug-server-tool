"""Narrow Tailscale controls shared by the panel and a privileged Cockpit channel."""
import json,os,re,socket,subprocess,sys,threading,time

ACTIONS={'status','connect','down','logout','allow','block'}
FIELDS=('state','ip','online','access','url','notice','version','name','peers')
def run(*args,timeout=5):
    return subprocess.check_output(['/usr/bin/tailscale',*args],timeout=timeout,stderr=subprocess.DEVNULL)

def clean_url(value):
    return value if re.fullmatch(r'https://login\.tailscale\.com/a/[A-Za-z0-9_-]{5,128}',value or '') else ''

def service(action):
    subprocess.run(['/usr/bin/systemctl',action,'--now','tailscaled.service'],timeout=25,check=True,
                   stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

def status():
    if not os.path.exists('/run/tailscale/tailscaled.sock'):
        return dict(state='Off',version=run('version').decode().splitlines()[0],url='')
    raw=json.loads(run('status','--json'))
    me=raw.get('Self') or {}
    peers=list((raw.get('Peer') or {}).values())
    up=raw.get('BackendState')=='Running'
    access='unknown'
    if up:
        prefs=json.loads(run('debug','prefs'))
        if type(prefs.get('ShieldsUp')) is bool:access='block' if prefs['ShieldsUp'] else 'allow'
    return dict(state=raw.get('BackendState','Unknown'),ip=next((s for s in raw.get('TailscaleIPs') or [] if ':' not in s),''),
                online=str(sum(bool(p.get('Online')) for p in peers)),peers=str(len(peers)),access=access,
                name=re.sub('[^a-zA-Z0-9._-]','?',me.get('HostName',''))[:64],
                version=raw.get('Version','').split('-')[0],url=clean_url(raw.get('AuthURL')))

class Mesh:
    def __init__(self):
        self.lock=threading.Lock()
        self.info={}
        self.busy=False
        self.notice=''
        self.until=self.last=0
        self.login=None
        self.pending=None
        self.polling=False
    def update(self,action):
        message=''
        try:
            if self.login and self.login.poll() is not None:
                if self.login.returncode and time.monotonic()<self.until:message='未完成登录，请重试'
                self.login=None
                self.until=0
            if action!='status':
                message='已更新'
                if self.login:
                    self.login.terminate()
                    self.login.wait(3)
                    self.login=None
                self.until=0
                if action=='connect':
                    service('enable')
                    state=status()['state']
                    args=['/usr/bin/tailscale','up','--timeout=120s']
                    if state in ('NeedsLogin','NoState'):
                        args+=['--shields-up','--accept-dns=false','--accept-routes=false']
                    self.login=subprocess.Popen(args,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                                                stdin=subprocess.DEVNULL)
                    self.until=time.monotonic()+120
                    message='等待授权'
                elif action in ('down','logout'):
                    try:
                        if status()['state']!='Off':run(action,timeout=12)
                    finally:service('disable')
                elif action in ('allow','block'):
                    if status()['state']!='Running':raise ValueError()
                    run('set','--shields-up='+('false' if action=='allow' else 'true'))
            info=status()
            if info['state']=='Running':
                self.until=0
                if message=='等待授权' or self.notice=='等待授权':message='已连接'
            if time.monotonic()>=self.until:info['url']=''
        except Exception:
            info={}
            message='请检查 Tailscale 服务'
        with self.lock:
            self.info=info
            if message or self.notice=='请检查 Tailscale 服务':self.notice=message
            self.busy=self.polling=False
            self.last=time.monotonic()
            if self.pending:
                action,self.pending=self.pending,None
                self.busy=True
                self.notice='处理中'
                threading.Thread(target=self.update,args=(action,),daemon=True).start()
    def handle(self,action):
        if action not in ACTIONS:raise ValueError()
        with self.lock:
            if self.polling and action!='status' and not self.pending:self.pending=action
            if not self.busy and (action!='status' or time.monotonic()-self.last>1):
                self.busy=True
                self.polling=action=='status'
                if action!='status':self.notice='处理中'
                threading.Thread(target=self.update,args=(action,),daemon=True).start()
            result=dict(self.info,notice=self.notice)
            if self.busy and not self.polling:result['url']=''
            if time.monotonic()>=self.until or action!='status':
                result['url']=''
                if result['notice']=='等待授权':result['notice']='未完成登录，请重试'
            return '\n'.join(result.get(k,'') for k in FIELDS)

if __name__=='__main__':
    if len(sys.argv)!=2 or sys.argv[1] not in ACTIONS:sys.exit(2)
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(3)
        client.connect('/run/tspi-network.sock')
        client.sendall(('mesh '+sys.argv[1]+'\n').encode())
        fields=client.makefile('rb').read(4096).decode().split('\n')
        if len(fields)!=len(FIELDS):sys.exit(1)
        print(json.dumps(dict(zip(FIELDS,fields))))
