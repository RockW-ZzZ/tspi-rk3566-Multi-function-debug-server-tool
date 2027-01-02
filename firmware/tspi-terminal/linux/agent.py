#!/usr/bin/python3 -B
"""OpenCode launcher and per-account Cockpit adapter. Secrets never travel in argv."""
import os,sys,re,json,socket,subprocess,threading,time,signal,sqlite3,tempfile,ipaddress
import urllib.request,urllib.error
import ledger,cloud_asr,balances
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
    for _,p in custom_rows({'profiles':data.get('profiles',{})}):
        p['key']=secret_value(p.get('ref',''))
    return dict(mode=data.get('mode','opencode'),profiles=data.get('profiles',{}))

def persist(data):
    STATE.mkdir(parents=True,mode=0o700,exist_ok=True)
    if STATE.is_symlink() or not STATE.is_dir():raise Invalid('storage')
    STATE.chmod(0o700)
    with tempfile.NamedTemporaryFile(mode='w',dir=STATE,delete=False) as f:
        json.dump({**data,'profiles':{k:{a:b for a,b in v.items() if a!='key'} for k,v in data['profiles'].items()}},f)
    os.replace(f.name,PROFILE)

def official():
    directory=HOME/'.local/share/opencode'
    auth=read_json(directory/'auth.json')
    info={p:('oauth' if auth[p].get('type')=='oauth' else 'key') if isinstance(auth.get(p),dict) else '' for p in OFFICIAL}
    db=directory/'opencode.db'
    if db.is_file():
        try:
            c=sqlite3.connect(db.as_uri()+'?mode=ro',uri=True,timeout=.2)
            try:
                # Only read the integration name and type, never return credential values.
                for name,kind in c.execute("select integration_id,json_extract(value,'$.type') from credential where coalesce(active,1)=1 order by time_updated"):
                    if name in info:info[name]='oauth' if kind=='oauth' else 'key'
            finally:c.close()
        except sqlite3.Error:pass
    return info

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
    headers={'Accept':'application/json','User-Agent':'tspi-models/1.2'}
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
        if name:
            effort=p.get('effort','default')
            cfg['model']=mode+'/'+name+('#'+effort if effort!='default' else '')
    env['OPENCODE_CONFIG_CONTENT']=json.dumps(cfg,separators=(',',':'))
    return env

def session_state(c,sid,at,v2,busy,idle,outcome):
    # Imported V1 sessions have messages but initially lack V2 idle/busy timestamps.
    if v2:
        if busy and busy>(idle or 0):return 'running' if time.time()*1000-max(at,busy)<300000 else 'idle'
        if outcome:
            if outcome=='succeeded':return 'done'
            if outcome in ('cancelled','canceled','aborted','interrupted','stopped'):return 'stopped'
            return 'failed'
        query="select type,json_extract(data,'$.time.completed'),json_extract(data,'$.error') from session_message where session_id=? order by seq desc limit 1"
    else:
        query="select json_extract(data,'$.role'),json_extract(data,'$.time.completed'),json_extract(data,'$.error.name') from message where session_id=? order by time_created desc limit 1"
    row=c.execute(query,(sid,)).fetchone()
    if not row:return 'idle'
    if row[0]=='error' or row[2]:return 'failed'
    if row[1]:return 'done'
    return 'running' if time.time()*1000-at<300000 else 'idle'

def session_rows(c,kind):
    tables={name for name, in c.execute("select name from sqlite_master where type='table'")}
    fields="id,time_updated,tokens_input,tokens_output,tokens_reasoning,tokens_cache_read"
    for table in ('session_v2','session'):
        if table not in tables:continue
        v2=table=='session_v2'
        extra="time_busy,time_idle,idle_outcome" if v2 else "null,null,null"
        where="time_archived is null and parent_id is null"
        if not v2 and 'session_v2' in tables:
            # V2 copies sessions incrementally. Never revive archived entries via V1.
            where+=" and not exists (select 1 from session_v2 where session_v2.id=session.id)"
        sql=f"select {fields},{extra} from {table} where {where} order by time_updated desc limit 30"
        for sid,at,inp,out,think,cache,busy,idle,outcome in c.execute(sql):
            if not re.fullmatch('ses_[a-zA-Z0-9_-]+',sid):continue
            state=session_state(c,sid,at,v2,busy,idle,outcome)
            yield dict(id=sid,state=state,time=at,source=kind,input=inp or 0,output=out or 0,
                       reasoning=think or 0,cache=cache or 0)

def sessions():
    """Summaries only. Never pass prompt text, provider secrets or paths to LVGL."""
    rows=[]
    for base,kind in ((STATE/'data','custom'),(HOME/'.local/share','official')):
        db=base/'opencode/opencode.db'
        if not db.is_file():continue
        try:
            c=sqlite3.connect(db.as_uri()+'?mode=ro',uri=True,timeout=.2)
            try:
                c.execute('begin')
                rows.extend(session_rows(c,kind))
            finally:c.close()
        except sqlite3.Error:pass
    return sorted(rows,key=lambda r:r['time'],reverse=True)[:30]

def custom_rows(data):
    for slot,p in data['profiles'].items():
        if slot=='custom' or slot.startswith('custom:'):
            yield slot,p

def find_custom(data,uid):
    if uid=='new':return None,{}
    if uid is None:return 'custom',data['profiles'].get('custom',{})
    for slot,p in custom_rows(data):
        if p.get('uid','original')==uid:return slot,p
    raise Invalid('profile')

def select_custom(data,slot):
    profiles=data['profiles']
    chosen=profiles.pop(slot)
    old=profiles.get('custom')
    if old:profiles['custom:'+old.get('uid','original')]=old
    profiles['custom']=chosen
    data['mode']='custom'

def secret_value(ref):
    if not isinstance(ref,str) or not re.fullmatch('[a-f0-9]{24}',ref):return ''
    try:
        path=STATE/ref
        if not path.is_symlink() and path.is_file() and path.stat().st_size<=4096:
            return path.read_text()
    except (OSError,UnicodeError):pass
    return ''

def codex_reference():
    # Recognize only the local file-backed provider used by this device. Never execute auth commands.
    try:
        path=HOME/'.codex/config.toml'
        if path.stat().st_size>1048576:return ''
        text=path.read_text('utf-8')
    except (OSError,UnicodeError):return ''
    provider,url,_=codex_settings()
    if not url or not valid_id(provider):return ''
    section=''
    for line in text.splitlines():
        line=line.strip()
        if line.startswith('['):section=line.split(']',1)[0][1:]
        if section!='model_providers.'+provider+'.auth':continue
        m=re.fullmatch(r'args\s*=\s*\[\s*"'+re.escape(str(STATE))+r'/([a-f0-9]{24})"\s*\]',line)
        if m:return m[1]
    return ''

def release_key(data,p):
    ref=p.get('ref','')
    if not re.fullmatch('[a-f0-9]{24}',ref) or any(ref==q.get('ref') for _,q in custom_rows(data)):return
    if ref!=codex_reference():(STATE/ref).unlink(missing_ok=True)

def inventory(data):
    """Explicit per-user Web view only. Do not attach secrets to status or task responses."""
    records=[]
    for slot,p in custom_rows(data):
        records.append(dict(uid=p.get('uid','original'),name=p.get('name',''),model=p['model'],
                       url=p['url'],key=p.get('key',''),active=slot=='custom' and data['mode']=='custom'))
    provider,url,model=codex_settings()
    ref=codex_reference()
    codex=dict(model=model,url=url,key=secret_value(ref),provider=provider)
    asr=cloud_asr.load()
    bills={k:dict(url=v.get('url',balances.URL[k]),key=v['key']) for k,v in balances.load().items() if k in balances.URL}
    return dict(records=records,codex=codex,bills=bills,asr={k:asr.get(k,'') for k in ('url','key','model')})

def save(data,mode,p,uid=None,name=''):
    import secrets
    STATE.mkdir(parents=True,mode=0o700,exist_ok=True)
    if STATE.is_symlink():raise Invalid('storage')
    profiles=data['profiles']
    if mode!='custom':
        profiles[mode]=p
        data['mode']=mode
        persist(data)
        return
    slot,old=find_custom(data,uid)
    if not old and sum(1 for _ in custom_rows(data))>=100:raise Invalid('full')
    if not isinstance(name,str) or len(name)>64 or not name.isprintable():raise Invalid('profile')
    p.update(uid=old.get('uid','original') if old else secrets.token_hex(8),name=name.strip())
    reuse=old and p['key']==old.get('key') and old.get('ref') and p['url']==old['url']
    if reuse:p['ref']=old['ref']
    else:
        p['ref']=secrets.token_hex(12)
        with os.fdopen(os.open(STATE/p['ref'],os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'w') as f:f.write(p['key'])
    slot=slot or 'custom:'+p['uid']
    profiles[slot]=p
    select_custom(data,slot)
    try:persist(data)
    except OSError:
        if not reuse:(STATE/p['ref']).unlink(missing_ok=True)
        raise
    release_key(data,old)

def forget_custom(data,uid):
    slot,p=find_custom(data,uid)
    if not p:raise Invalid('profile')
    del data['profiles'][slot]
    if slot=='custom':
        if data['mode']=='custom':data['mode']='opencode'
        # Keep a saved profile available for editing, but never switch active accounts on deletion.
        first=next(custom_rows(data),None)
        if first:data['profiles']['custom']=data['profiles'].pop(first[0])
    persist(data)
    release_key(data,p)

def login_detail(provider):
    """One login selected by its owner. Never return refresh tokens, cookies or an auth document."""
    if provider=='codex':
        login=read_json(HOME/'.codex/auth.json')
        value=login.get('OPENAI_API_KEY') or (login.get('tokens') or {}).get('access_token')
    elif provider in OFFICIAL:
        base=HOME/'.local/share/opencode'
        login=read_json(base/'auth.json').get(provider,{})
        db=base/'opencode.db'
        if db.is_file():
            try:
                c=sqlite3.connect(db.as_uri()+'?mode=ro',uri=True,timeout=.2)
                try:
                    row=c.execute('select value from credential where integration_id=? and coalesce(active,1)=1 order by time_updated desc limit 1',(provider,)).fetchone()
                    if row:login=json.loads(row[0])
                finally:c.close()
            except (ValueError,sqlite3.Error):pass
        value=login.get('access') if login.get('type')=='oauth' else login.get('key')
    else:raise Invalid('profile')
    return dict(login=value if isinstance(value,str) and len(value)<=32768 else '')

def codex_settings():
    """Read only the model and active provider URL. Do not run config auth commands."""
    path=HOME/'.codex/config.toml'
    try:
        if path.stat().st_size>1048576:return '','',''
        text=path.read_text('utf-8')
    except (OSError,UnicodeError):return '','',''
    settings={}
    section=''
    for line in text.splitlines():
        line=line.strip()
        if line.startswith('['):
            section=line.split(']',1)[0][1:]
            continue
        m=re.fullmatch(r"""(model_provider|model|base_url)\s*=\s*(['"])([^'"\\]+)\2\s*(?:#.*)?""",line)
        if m:settings[section,m[1]]=m[3]
    provider=settings.get(('','model_provider'),'openai')
    model=settings.get(('','model'),'')
    return provider,settings.get(('model_providers.'+provider,'base_url'),''),model if valid_id(model) else ''

def profile_identity(data):
    mode=data['mode']
    p=data['profiles'].get(mode,{})
    return mode,p.get('uid','original'),p.get('url'),p.get('ref')

def screen_source(engine,data):
    if engine=='codex':
        provider,url,name=codex_settings()
        return (engine,provider,url.rstrip('/')),name
    provider=data['mode']
    profile=data['profiles'].get(provider,{})
    return (engine,provider,profile.get('url','').rstrip('/')),profile.get('model','')

def screen_models(source,data):
    engine,provider,url=source
    if url:
        p=data['profiles'].get('custom',{})
        # Only use an already configured credential against its exact endpoint.
        if engine=='codex':
            ref=codex_reference()
            if ref:p=next((q for _,q in custom_rows(data) if q.get('ref')==ref),{})
        if p.get('url','').rstrip('/')!=url:raise Invalid('manual')
        return models(url,p.get('key',''))
    if engine=='codex':
        if provider!='openai':raise Invalid('manual')
        cached=read_json(HOME/'.codex/models_cache.json')
        return [dict(id=m['slug']) for m in cached.get('models',[]) if isinstance(m,dict)
                and valid_id(m.get('slug')) and m.get('visibility','list')=='list']
    if provider not in OFFICIAL:raise Invalid('manual')
    cmd=[BIN,'models',provider,'--standalone']
    out=subprocess.run(cmd,env=environment(data,True),stdin=subprocess.DEVNULL,
              stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=12,check=True)
    prefix=provider+'/'
    return [dict(id=s[len(prefix):]) for s in out.stdout.decode().splitlines() if s.startswith(prefix)]

class ModelCatalog:
    """Bounded list for the panel. A slow provider must not block typing or a running turn."""
    def __init__(self):
        self.lock=threading.Lock()
        self.source=None
        self.rows={}
        self.state='idle'
        self.stamp=0
    def fetch(self,source,data):
        state='error'
        rows={}
        try:
            for m in screen_models(source,data)[:1500]:
                name=m.get('id')
                if valid_id(name) and 'text' in m.get('input',['text']) and 'text' in m.get('output',['text']):
                    rows[name]=m
            state='ready' if rows else 'empty'
        except Invalid as e:
            if str(e)=='manual':state='manual'
        except (OSError,ValueError,TypeError,AttributeError,subprocess.SubprocessError):pass
        with self.lock:
            if self.source==source:
                if state in ('ready','empty'):self.rows=rows
                self.state=state
                self.stamp=time.monotonic()
    def page(self,engine,data,last,job):
        source,default=screen_source(engine,data)
        query=job.get('filter','')
        if not isinstance(query,str) or len(query)>159:raise Invalid('model')
        offset=max(0,min(1501,int(job.get('offset',0))))
        action=job['action']
        with self.lock:
            if self.source!=source:
                self.source,self.rows,self.state,self.stamp=source,{},'idle',0
            if self.state!='loading' and (action=='refresh' or (action=='list' and (self.state=='idle' or time.monotonic()-self.stamp>300))):
                self.state='loading'
                threading.Thread(target=self.fetch,args=(source,data),daemon=True).start()
            current=last.get('model','')
            ids=list(dict.fromkeys(n for n in (default,current,*self.rows) if valid_id(n) and query.lower() in n.lower()))
            return dict(default=default,current=current,total=len(ids),names=ids[offset:offset+6],state=self.state)
    def options(self,engine,data,name):
        source,_=screen_source(engine,data)
        with self.lock:
            return dict(self.rows.get(name,{})) if self.source==source else {}

def for_model(data,name,metadata):
    # This copy belongs to one screen turn. Web and native CLI settings stay intact.
    mode=data['mode']
    profile=dict(data['profiles'].get(mode,{}),model=name)
    if mode=='custom':
        context=metadata.get('context',profile['context'])
        if 1<context<=10000000:profile['context']=context
        limit=metadata.get('max',profile['max'])
        if limit>0:profile['max']=min(limit,profile['context']-1)
    return {**data,'profiles':{**data['profiles'],mode:profile}}

def screen_ref(engine,last=None):
    """Save only an ID and the model override. Never duplicate chat bodies or credentials."""
    path=STATE/('panel-'+engine+'.json')
    if last is not None:
        try:
            if STATE.is_symlink():return
            STATE.mkdir(parents=True,mode=0o700,exist_ok=True)
            with tempfile.NamedTemporaryFile('w',dir=STATE,delete=False) as f:
                json.dump({k:last.get(k,'') for k in ('id','mode','model','state')},f)
            os.replace(f.name,path)
        except OSError:pass
        return
    info=read_json(path)
    if not info.get('id') or (info.get('model') and not valid_id(info['model'])):return
    if info.get('state') not in ('done','failed','stopped'):return
    if info.get('mode')!=('codex' if engine=='codex' else load()['mode']):return
    rows=ledger.sessions(HOME) if engine=='codex' else sessions()
    if any(r['id']==info['id'] for r in rows):
        return dict(id=info['id'],mode=info['mode'],state=info['state'],answer='',model=info.get('model',''))

class Runner:
    def __init__(self,screen=None):
        self.screen=screen
        if screen:self.catalog=ModelCatalog()
        self.lock=threading.RLock()
        self.proc=None
        self.last={'state':'idle','answer':'','id':''}
        if screen:self.last=screen_ref(screen) or self.last
        self.stop=False
    def start(self,job,data,terminal=False,engine='opencode'):
        with self.lock:
            if self.proc:raise Invalid('busy')
            prompt=job.get('prompt')
            if not isinstance(prompt,str) or not prompt.strip() or len(prompt)>8000:raise Invalid('prompt')
            mode='codex' if engine=='codex' else data['mode']
            override=job.get('model','') if self.screen else ''
            if override and not valid_id(override):raise Invalid('model')
            if override and engine=='opencode':
                data=for_model(data,override,self.catalog.options(engine,data,override))
            p=data['profiles'].get(mode,{})
            sid=job.get('session','')
            if sid and (sid!=self.last['id'] or self.last.get('mode')!=mode):raise Invalid('session')
            if mode=='codex':
                args=['/usr/local/bin/codex','exec','--json','--skip-git-repo-check',
                      '--sandbox','read-only']
                if sid:args+=['resume',sid]
                else:args+=['--no-subagents']
                name=override or (codex_settings()[2] if sid else '')
                if name:args+=['--model',name]
                args+=['-']
                env=os.environ.copy()
            else:
                if mode!='custom' and not official().get(mode):raise Invalid('login')
                args=[BIN,'run','--standalone','--format','json','--title','TSPI Terminal' if terminal else 'TSPI Web']
                if self.screen and p.get('model'):
                    provider='tspi' if mode=='custom' else mode
                    variant='#'+p['effort'] if mode!='custom' and p.get('effort','default')!='default' else ''
                    args+=['--model',provider+'/'+p['model']+variant]
                if sid:args+=['--session',sid]
                env=environment(data,True)
            WORK.mkdir(mode=0o700,exist_ok=True)
            if WORK.is_symlink():raise Invalid('storage')
            self.proc=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                       env=env,start_new_session=True,cwd=WORK)
            self.last=dict(state='running',answer='',id=sid,mode=mode,model=override,question=prompt if terminal else '')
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
                if not isinstance(ev,dict):continue
                if self.last['mode']=='codex':
                    kind=ev.get('type')
                    if kind=='thread.started':
                        tid=ev.get('thread_id','')
                        if re.fullmatch(ledger.SESSION,tid):
                            with self.lock:self.last['id']=tid
                    if kind=='turn.failed':failed=True
                    item=ev.get('item') or {}
                    if kind!='item.completed' or item.get('type')!='agent_message':continue
                    ev={'type':'text','part':{'text':item.get('text','')}}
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
                if self.screen:screen_ref(self.screen,self.last)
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
        uid=job.get('uid')
        if op=='models':
            return {'models':models(*credential(job,find_custom(data,uid)[1]))}
        if op in ('balance_save','balance_query','balance_remove'):
            try:balances.action(job)
            except ValueError as e:raise Invalid(str(e)) from None
        elif op in ('asr_save','asr_remove'):
            try:cloud_asr.configure(job)
            except ValueError as e:raise Invalid(str(e)) from None
        elif op in ('save','switch','forget','activate'):
            if self.proc:raise Invalid('busy')
            if op=='forget':forget_custom(data,uid)
            elif op=='activate':
                slot,p=find_custom(data,uid)
                if not p:raise Invalid('profile')
                select_custom(data,slot)
                persist(data)
            elif op=='switch':
                if mode not in OFFICIAL:raise Invalid('mode')
                data['mode']=mode
                persist(data)
            else:
                old=find_custom(data,uid)[1] if mode=='custom' else {}
                save(data,mode,validate(job,old),uid,job.get('name',''))
            self.last={'state':'idle','answer':'','id':''}
        elif op=='run':self.start(job,data)
        elif op=='cancel':self.cancel()
        elif op not in ('status','panel'):raise Invalid('invalid')
        rows=sessions()
        with self.lock:last=dict(self.last)
        if op=='panel':
            return {'state':last['state'],'mode':data['mode'],'sessions':rows,'id':last['id']}
        return {**public(data),'asr':cloud_asr.public(),'balances':balances.public(),'task':last,'sessions':rows,'codex_sessions':ledger.sessions(HOME)}

def serve():
    runner=Runner()
    panel_jobs={key:Runner(key) for key in ('opencode','codex')}
    def handle(job):
        if not isinstance(job,dict) or job.get('op')!='screen':
            change=isinstance(job,dict) and job.get('op') in ('save','switch','forget','activate')
            panel=panel_jobs['opencode']
            if change:
                if panel.proc:raise Invalid('busy')
                before=profile_identity(load())
            result=runner.handle(job)
            if change:
                for worker in panel_jobs.values():worker.catalog=ModelCatalog()
                if before!=profile_identity(load()):
                    panel.last={'state':'idle','answer':'','id':''}
                    (STATE/'panel-opencode.json').unlink(missing_ok=True)
            if 'sessions' in result:
                result['panel_tasks']={key:{k:worker.last.get(k,'') for k in ('id','state','model')} for key,worker in panel_jobs.items()}
            return result
        key=job.get('engine')
        if key not in panel_jobs:raise Invalid('engine')
        other=panel_jobs[key]
        action=job.get('action')
        if action in ('meta','list','refresh'):
            with other.lock:last=dict(other.last)
            return other.catalog.page(key,load(),last,job)
        if action=='send':other.start(job,load(),terminal=True,engine=key)
        elif action=='stop':other.cancel()
        elif action!='poll':raise Invalid('action')
        with other.lock:last=dict(other.last)
        rows=ledger.sessions(HOME) if key=='codex' else sessions()
        return {'task':last,'sessions':rows}
    server=socket.socket(fileno=3)
    guard=threading.Lock()
    def respond(c):
        with c:
            c.settimeout(15)
            try:
                line=c.makefile('rb').readline(65536)
                if not line.endswith(b'\n'):raise Invalid('invalid')
                job=json.loads(line)
                if isinstance(job,dict) and job.get('op') in ('status','panel','models'):answer=handle(job)
                else:
                    with guard:answer=handle(job)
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

def panel(engine='opencode',action='poll',*args):
    if engine=='balance':
        if action not in ('poll','query'):return 'err'
        job=dict(op='status') if action=='poll' else dict(op='balance_query',provider=args[0])
        values=call(json.dumps(job).encode()).get('balances',{})
        return '\n'.join(v['state']+' '+str(v.get('time',0))+' '+v.get('amount','') for v in values.values())
    job=dict(op='screen',engine=engine,action=action)
    if action=='send':
        sid,raw,*tail=args
        if tail:
            if len(tail)!=1 or not valid_id(tail[0]):raise Invalid('model')
            job['model']=tail[0]
        job.update(prompt=bytes.fromhex(raw).decode('utf8'),session=sid if sid!='-' else '')
    elif action in ('list','refresh'):
        start,*needle=args
        job.update(offset=int(start),filter=needle[0] if needle else '')
    elif args:raise Invalid('action')
    status=call(json.dumps(job).encode())
    if 'error' in status:return 'err\n'+status['error']
    if action in ('meta','list','refresh'):
        return '\n'.join(['models',status['default'] or '-',status['current'] or '-',status['state'],
                         str(status['total']),*status['names']])
    task=status['task']
    rows=['ok',task['state'],task['id'] or '-', ' '.join(task['answer'].split()) or '-', ' '.join(task.get('question','').split()) or '-']
    for r in status['sessions']:
        rows.append(' '.join(str(r[k]) if r[k]!=None else '-' for k in ('id','time','input','output','reasoning','cache','state')))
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
            print('opencode auth login '+current)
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
        try:
            raw=sys.stdin.buffer.read(65536)
            job=json.loads(raw)
            # These explicit views run as the signed-in Cockpit user, outside the shared agent socket.
            if job.get('op')=='inventory':reply=inventory(load())
            elif job.get('op')=='login_detail':reply=login_detail(job.get('provider'))
            else:reply=call(raw)
            print(json.dumps(reply))
        except Exception:print('{"error":"offline"}')
    elif sys.argv[1:]==['--chat'] or (len(sys.argv)==1 and panel_terminal()):chat()
    else:
        data=load()
        args=sys.argv[1:]
        if args[:1]==['--tui']:args=args[1:]
        if args[:1]==['auth']:
            # Accept the old shortcut for users following the V1 printed instructions.
            if args[:3]==['auth','login','-p']:del args[2]
            env=os.environ.copy()
            env['OPENCODE_DISABLE_AUTOUPDATE']='1'
        else:env=environment(data)
        # V2 normally shares a server across clients. It must not reuse another
        # account's XDG directories, credentials or tool permissions.
        if not any(a in ('--standalone','--server','--help','-h','--version','-v','--') or a.startswith('--server=') for a in args):
            args.append('--standalone')
        os.execve(BIN,['opencode',*args],env)

if __name__=='__main__':main()
