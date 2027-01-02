#!/usr/bin/python3 -B
"""OpenCode launcher and per-account Cockpit adapter. Secrets never travel in argv."""
import os,sys,re,json,socket,subprocess,threading,time,signal,sqlite3,tempfile,ipaddress
import urllib.request,urllib.error
from urllib.parse import urlsplit
from pathlib import Path

BIN='/usr/local/libexec/tspi/opencode-bin'
HOME=Path.home()
STATE=HOME/'.local/state/tspi-agent'
PROFILE=STATE/'profiles.json'
WORK=HOME/'AI'
SOCKET='/run/tspi-agent.sock'
OFFICIAL=('openai','opencode','opencode-go')
MODES=OFFICIAL+('custom',)
TYPES=('text','image','audio','video','pdf')
EFFORT=('default','none','minimal','low','medium','high','xhigh','max')
class Invalid(Exception):pass

def read_json(path):
    try:
        if path.is_file() and path.stat().st_size<1024*1024:
            value=json.loads(path.read_bytes())
            if isinstance(value,dict):return value
    except (OSError,ValueError):pass
    return {}

def load():
    data=read_json(PROFILE)
    custom=data.get('profiles',{}).get('custom')
    if custom and re.fullmatch('[a-f0-9]{24}',custom.get('ref','')):
        try:custom['key']=(STATE/custom['ref']).read_text()
        except OSError:custom['key']=''
    return dict(mode=data.get('mode','opencode'),profiles=data.get('profiles',{}))

def persist(data):
    STATE.mkdir(parents=True,mode=0o700,exist_ok=True)
    if STATE.is_symlink() or not STATE.is_dir():raise Invalid('storage')
    STATE.chmod(0o700)
    with tempfile.NamedTemporaryFile(mode='w',dir=STATE,delete=False) as f:
        json.dump({**data,'profiles':{k:{a:b for a,b in v.items() if a!='key'} for k,v in data['profiles'].items()}},f)
    os.replace(f.name,PROFILE)

def official():
    auth=read_json(HOME/'.local/share/opencode/auth.json')
    return {p:('oauth' if auth[p].get('type')=='oauth' else 'key') if isinstance(auth.get(p),dict) else '' for p in OFFICIAL}

def public(data):
    return {'mode':data['mode'],'auth':official(),'profiles':{
        k:{**{a:b for a,b in v.items() if a not in ('key','ref')},'saved':bool(v.get('key'))}
        for k,v in data['profiles'].items()}}

def endpoint(raw):
    if not isinstance(raw,str) or len(raw)>512 or re.search(r'[\s\\?#{}]',raw):raise Invalid('url')
    try:
        u=urlsplit(raw)
        if not u.hostname or u.username!=None or u.password!=None or u.port==0:raise Invalid('url')
        if u.scheme!='https':
            if u.scheme!='http':raise Invalid('url')
            if u.hostname!='localhost':
                ip=ipaddress.ip_address(u.hostname)
                if not (ip.is_loopback or (ip.is_private and not ip.is_link_local and not ip.is_unspecified)):
                    raise Invalid('url')
    except ValueError:raise Invalid('url') from None
    return raw.rstrip('/')+('/v1' if not u.path.strip('/') else '')

def credential(job,old):
    url=endpoint(job.get('url'))
    key=job.get('key','')
    if not isinstance(key,str) or len(key)>4096 or re.search(r'[^!-~]',key):raise Invalid('key')
    # Never forward a saved credential to an edited URL.
    if not key and old.get('url')==url and not job.get('noKey'):key=old.get('key','')
    if not key and not job.get('noKey'):raise Invalid('key')
    return url,key

class Direct(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args):return None

def models(url,key):
    headers={'Accept':'application/json'}
    if key:headers['Authorization']='Bearer '+key
    req=urllib.request.Request(url+'/models',headers=headers)
    try:
        with urllib.request.build_opener(Direct()).open(req,timeout=10) as res:
            data=json.loads(res.read(2*1024**2))
        result=[]
        for m in data.get('data',[])[:1500]:
            if not isinstance(m,dict) or not valid_id(m.get('id')):continue
            row={'id':m['id']}
            for k in ('context_length','context_window','max_context_length','max_input_tokens'):
                if type(m.get(k)) is int:
                    row['context']=m[k];break
            arch=m.get('architecture',{})
            for k in ('input','output'):
                vals=m.get(k+'_modalities') or (arch.get(k+'_modalities') if isinstance(arch,dict) else None)
                if isinstance(vals,list):row[k]=[v for v in vals if v in TYPES]
            if type(m.get('max_output_tokens')) is int:row['max']=m['max_output_tokens']
            result.append(row)
        if not result:raise Invalid('empty')
        return result
    except urllib.error.HTTPError as e:raise Invalid('HTTP '+str(e.code)) from None
    except (OSError,ValueError,AttributeError,TypeError):raise Invalid('upstream') from None

def valid_id(value):
    return isinstance(value,str) and re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9.:_+/@-]{0,158}',value) and '..' not in value

def validate(job,old):
    mode=job.get('mode')
    if mode not in MODES:raise Invalid('mode')
    name=job.get('model','')
    if (name or mode=='custom') and not valid_id(name):raise Invalid('model')
    if job.get('effort','default') not in EFFORT:raise Invalid('effort')
    p={'model':name,'effort':job.get('effort','default')}
    if mode=='custom':
        p['url'],p['key']=credential(job,old)
        for k in ('context','max'):
            n=job.get(k)
            if type(n)!=int or not 1<=n<=10000000:raise Invalid('limit')
            p[k]=n
        if p['context']<=p['max']:raise Invalid('limit')
        for k in ('input','output'):
            types=job.get(k)
            if not isinstance(types,list) or not types or any(t not in TYPES for t in types):raise Invalid('types')
            p[k]=types
    return p

def environment(data,web=False):
    mode=data['mode']
    p=data['profiles'].get(mode,{})
    env=os.environ.copy()
    for k in ('OPENCODE_CONFIG_CONTENT','OPENCODE_CONFIG','OPENCODE_SERVER_PASSWORD','OPENCODE_SERVER_USERNAME'):
        env.pop(k,None)
    env.update(OPENCODE_DISABLE_AUTOUPDATE='1',OPENCODE_DISABLE_LSP_DOWNLOAD='1',
               OPENCODE_DISABLE_PROJECT_CONFIG='1')
    cfg={'autoupdate':False,'share':'disabled'}
    if web:
        cfg['permission']={'*':'deny','read':'allow','glob':'allow','grep':'allow','external_directory':'deny'}
        cfg['instructions']=[]
    else:cfg['permission']={'bash':'ask','edit':'ask','external_directory':'ask'}
    name=p.get('model')
    if mode=='custom':
        env.update(XDG_DATA_HOME=str(STATE/'data'),XDG_CONFIG_HOME=str(STATE/'config'),XDG_CACHE_HOME=str(STATE/'cache'),
                   XDG_STATE_HOME=str(STATE/'state'),OPENCODE_DISABLE_MODELS_FETCH='1',OPENCODE_DISABLE_DEFAULT_PLUGINS='1')
        m={'name':name,'limit':{'context':p['context'],'output':p['max']},
           'modalities':{'input':p['input'],'output':p['output']}}
        if p['effort']!='default':
            m.update(reasoning=p['effort']!='none',options={'reasoningEffort':p['effort']})
        cfg['enabled_providers']=['tspi']
        cfg['model']=cfg['small_model']='tspi/'+name
        # The actual key lives only in a private file. The environment holds a reference.
        ref=STATE/p['ref']
        cfg['provider']={'tspi':{'npm':'@ai-sdk/openai-compatible','name':'Custom',
            'options':{'baseURL':p['url'],'apiKey':'{file:'+str(ref)+'}' if p['key'] else 'local'},'models':{name:m}}}
    else:
        cfg['enabled_providers']=[mode]
        if name:cfg['model']=mode+'/'+name
    env['OPENCODE_CONFIG_CONTENT']=json.dumps(cfg,separators=(',',':'))
    return env

def sessions():
    """Summaries only. Never pass prompt text, provider secrets or paths to LVGL."""
    rows=[]
    for base,kind in ((STATE/'data','custom'),(HOME/'.local/share','official')):
        db=base/'opencode/opencode.db'
        if not db.is_file():continue
        try:
            c=sqlite3.connect(db.as_uri()+'?mode=ro',uri=True,timeout=.2)
            try:
                for sid,at,inp,out,think,cache in c.execute(
                  "select id,time_updated,tokens_input,tokens_output,tokens_reasoning,tokens_cache_read "
                  "from session where time_archived is null and parent_id is null order by time_updated desc limit 30"):
                    if not re.fullmatch('ses_[a-zA-Z0-9_-]+',sid):continue
                    row=c.execute("select json_extract(data,'$.role'),json_extract(data,'$.time.completed'),json_extract(data,'$.error.name') from message where session_id=? order by time_created desc limit 1",(sid,)).fetchone()
                    state='idle'
                    if row:
                        state='failed' if row[2] else 'done' if row[1] else 'running' if time.time()*1000-at<300000 else 'idle'
                    rows.append(dict(id=sid,state=state,time=at,source=kind,input=inp or 0,output=out or 0,
                                     reasoning=think or 0,cache=cache or 0))
            finally:c.close()
        except sqlite3.Error:pass
    return sorted(rows,key=lambda r:r['time'],reverse=True)[:30]

def save(data,mode,p):
    import secrets
    STATE.mkdir(parents=True,mode=0o700,exist_ok=True)
    if STATE.is_symlink():raise Invalid('storage')
    old=data['profiles'].get(mode,{})
    if mode=='custom':
        p['ref']=secrets.token_hex(12)
        with os.fdopen(os.open(STATE/p['ref'],os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'w') as f:f.write(p['key'])
    data['profiles'][mode]=p
    data['mode']=mode
    persist(data)
    if mode=='custom' and re.fullmatch('[a-f0-9]{24}',old.get('ref','')):
        (STATE/old['ref']).unlink(missing_ok=True)

class Runner:
    def __init__(self):
        self.lock=threading.RLock()
        self.proc=None
        self.last={'state':'idle','answer':'','id':''}
        self.stop=False
    def start(self,job,data,terminal=False):
        with self.lock:
            if self.proc:raise Invalid('busy')
            prompt=job.get('prompt')
            if not isinstance(prompt,str) or not prompt.strip() or len(prompt)>8000:raise Invalid('prompt')
            mode=data['mode']
            p=data['profiles'].get(mode,{})
            if mode!='custom' and not official().get(mode):raise Invalid('login')
            args=[BIN,'run','--format','json','--title','TSPI Terminal' if terminal else 'TSPI Web']
            sid=job.get('session','')
            if sid:
                if sid!=self.last['id'] or self.last.get('mode')!=mode:raise Invalid('session')
                args+=['--session',sid]
            if p.get('effort','default')!='default' and mode!='custom':args+=['--variant',p['effort']]
            WORK.mkdir(mode=0o700,exist_ok=True)
            if WORK.is_symlink():raise Invalid('storage')
            self.proc=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                       env=environment(data,True),start_new_session=True,cwd=WORK)
            self.last=dict(state='running',answer='',id=sid,mode=mode)
            self.stop=False
            threading.Thread(target=self.run,args=(prompt,p.get('key','')),daemon=True).start()
    def run(self,prompt,key):
        proc=self.proc
        success=failed=False
        try:
            proc.stdin.write((prompt+'\n').encode())
            proc.stdin.close()
            for line in proc.stdout:
                try:ev=json.loads(line)
                except ValueError:continue
                part=ev.get('part') or {}
                with self.lock:
                    sid=ev.get('sessionID') or part.get('sessionID','')
                    if re.fullmatch(r'ses_[a-zA-Z0-9_-]+',sid):self.last['id']=sid
                    if ev.get('type')=='error':failed=True
                    if ev.get('type')=='text':
                        answer=part.get('text','')
                        if key:answer=answer.replace(key,'***')
                        self.last['answer']=(self.last['answer']+answer+'\n')[:32000]
                        success=True
            proc.wait()
        except Exception:failed=True
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
            with self.lock:
                self.last['state']='stopped' if self.stop else 'done' if success and not failed and proc.returncode==0 else 'failed'
                self.proc=None
    def cancel(self):
        with self.lock:
            if self.proc:
                self.stop=True
                try:os.killpg(self.proc.pid,signal.SIGTERM)
                except ProcessLookupError:pass
    def handle(self,job):
        if not isinstance(job,dict):raise Invalid('invalid')
        data=load()
        mode=job.get('mode')
        op=job.get('op')
        if op=='models':
            return {'models':models(*credential(job,data['profiles'].get('custom',{})))}
        if op in ('save','switch','forget'):
            if self.proc:raise Invalid('busy')
            if op=='forget':
                old=data['profiles'].pop('custom',{})
                if data['mode']=='custom':data['mode']='opencode'
                persist(data)
                if re.fullmatch('[a-f0-9]{24}',old.get('ref','')):(STATE/old['ref']).unlink(missing_ok=True)
            elif op=='switch':
                if mode not in OFFICIAL:raise Invalid('mode')
                data['mode']=mode
                persist(data)
            else:save(data,mode,validate(job,data['profiles'].get(mode,{})))
            self.last={'state':'idle','answer':'','id':''}
        elif op=='run':self.start(job,data)
        elif op=='cancel':self.cancel()
        elif op not in ('status','panel'):raise Invalid('invalid')
        rows=sessions()
        with self.lock:last=dict(self.last)
        if op=='panel':
            return {'state':last['state'],'mode':data['mode'],'sessions':rows,'id':last['id']}
        return {**public(data),'task':last,'sessions':rows}

def serve():
    runner=Runner()
    server=socket.socket(fileno=3)
    guard=threading.Lock()
    def respond(c):
        with c:
            c.settimeout(15)
            try:
                line=c.makefile('rb').readline(65536)
                if not line.endswith(b'\n'):raise Invalid('invalid')
                job=json.loads(line)
                if isinstance(job,dict) and job.get('op') in ('status','panel','models'):answer=runner.handle(job)
                else:
                    with guard:answer=runner.handle(job)
            except Invalid as e:answer={'error':str(e)}
            except Exception:answer={'error':'failed'}
            try:c.sendall(json.dumps(answer,ensure_ascii=False).encode())
            except OSError:pass
    while True:
        client,_=server.accept()
        threading.Thread(target=respond,args=(client,),daemon=True).start()

def call(data):
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(15)
        s.connect(SOCKET)
        s.sendall(data.strip()+b'\n')
        return json.loads(s.makefile('rb').read(1024*1024))

def panel():
    status=call(b'{"op":"panel"}')
    rows=[status['state'],status['mode'],status['id'] or '-']
    for r in status['sessions']:
        rows.append(' '.join(str(r[k]) for k in ('id','time','input','output','reasoning','cache','state')))
    return '\n'.join(rows)

def panel_terminal():
    # Only the LCD shell runs in this service. Do not change SSH or Cockpit.
    if not sys.stdin.isatty() or not sys.stdout.isatty():return False
    try:return any('tspi-work.service' in line.split('/') for line in Path('/proc/self/cgroup').read_text().splitlines())
    except OSError:return False

def show_answer(answer):
    import unicodedata,shutil
    used=0
    for line in answer.expandtabs(4).splitlines():
        row=''
        cells=0
        cols,rows=shutil.get_terminal_size()
        for ch in line+'\n':
            if ch!='\n' and not ch.isprintable():continue
            width=2 if unicodedata.east_asian_width(ch) in ('W','F') else 1
            if ch=='\n' or cells+width>=cols:
                if used>=max(1,rows-2):
                    if input('Enter / q > ').strip().lower()=='q':return
                    used=0
                    cols,rows=shutil.get_terminal_size()
                print(row)
                used+=1
                row=''
                cells=0
            row+=ch
            cells+=width

def chat():
    print('OpenCode | /help /exit',flush=True)
    runner=Runner()
    sid=''
    profile=None
    def hangup(*_):
        runner.cancel()
        raise SystemExit()
    signal.signal(signal.SIGHUP,hangup)
    def info(data):
        current=data['mode']
        print(current,'|',data['profiles'].get(current,{}).get('model') or 'default')
        if current!='custom' and not official().get(current):
            print('Set Web > AI or exit & run')
            print('opencode auth login -p '+current)
    info(load())
    while True:
        try:
            prompt=input('You> ').strip()
            if prompt in ('/exit','/quit'):return
            if not prompt:continue
            data=load()
            if profile!=data:
                profile=data
                sid=''
            if prompt=='/new':
                sid=''
                print('New chat')
            elif prompt=='/status':info(data)
            elif prompt.startswith('/'):
                print('Read-only | ~/AI\n/new /status /exit\nCtrl+C: cancel')
            else:
                runner.start({'prompt':prompt,'session':sid},data,terminal=True)
                print('Working... Ctrl+C stops',flush=True)
                while runner.proc is not None:time.sleep(.1)
                sid=runner.last['id']
                if runner.last['answer']:show_answer(runner.last['answer'])
                if runner.last['state']!='done':print('Failed. Check Web > AI and network.')
        except Invalid as e:
            if str(e)=='login':info(data)
            else:print('Error:',e)
        except KeyboardInterrupt:
            runner.cancel()
            print('\nCancelled')
        except EOFError:return
        except OSError:print('Check workspace and OpenCode.')

def main():
    os.umask(0o077)
    if sys.argv[1:]==['--tspi-serve']:serve()
    elif sys.argv[1:]==['--tspi-api']:
        try:print(json.dumps(call(sys.stdin.buffer.read(65536))))
        except Exception:print('{"error":"offline"}')
    elif sys.argv[1:]==['--chat'] or (len(sys.argv)==1 and panel_terminal()):chat()
    else:
        data=load()
        if sys.argv[1:]==['--tui']:sys.argv.pop()
        if sys.argv[1:2]==['auth']:
            env=os.environ.copy()
            env['OPENCODE_DISABLE_AUTOUPDATE']='1'
        else:env=environment(data)
        os.execve(BIN,['opencode',*sys.argv[1:]],env)

if __name__=='__main__':main()
