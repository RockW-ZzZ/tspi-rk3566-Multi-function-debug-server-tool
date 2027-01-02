"""On-demand balance lookups. Never infer the provider from a model name."""
from decimal import Decimal
import json,os,re,tempfile,threading,time,urllib.request,urllib.error
from pathlib import Path
from urllib.parse import urlsplit
from cloud_asr import NoRedirect

FILE=Path.home()/'.local/state/tspi-agent/balances.json'
URL={'fan':'https://apikey.fan/api/usage/v1/balance',
     'mimo':'https://api.xiaomimimo.com/v1/platform/balance',
     'deepseek':'https://api.deepseek.com/user/balance','custom':''}
lock=threading.RLock()
cache={}

def load():
    if FILE.is_symlink() or not FILE.is_file():return {}
    return json.loads(FILE.read_bytes())

def public():
    with lock:
        data=load()
        return {k:dict(url=data.get(k,{}).get('url',url),saved=k in data,
                path=data.get(k,{}).get('path',''),unit=data.get(k,{}).get('unit',''),
                auth=data.get(k,{}).get('auth','bearer'),
                **cache.get(k,dict(state='idle' if k in data else 'missing')))
                for k,url in URL.items()}

def amount(value,unit):
    if not re.fullmatch(r'[A-Za-z0-9¥￥$€._-]{1,16}',str(unit)):raise ValueError()
    if not re.fullmatch(r'-?\d{1,20}(?:\.\d{1,16})?',str(value)):raise ValueError()
    return f'{value} {unit}'

def parse(name,data,cfg):
    if name=='fan':
        if data['code']!=0:raise ValueError()
        d=data['data']
        return amount(d['balance'],d.get('display_currency') or d.get('unit','credits'))
    if name in ('deepseek','mimo'):
        rows=[]
        for d in data['balance_infos'][:4]:
            if name=='mimo':
                n=Decimal(str(d['total_available']))-Decimal(str(d.get('frozen_balance',0)))
                value=format(n,'.2f')
            else:value=d['total_balance']
            rows.append(amount(value,d['currency']))
        if not rows:raise ValueError()
        return ' / '.join(rows)
    for part in cfg['path'].split('.'):
        data=data[int(part)] if isinstance(data,list) else data[part]
    return amount(data,cfg['unit'])

def fetch(name,cfg):
    result=dict(state='failed')
    try:
        auth={'api-key':cfg['key']} if cfg['auth']=='api-key' else {'Authorization':'Bearer '+cfg['key']}
        req=urllib.request.Request(cfg['url'],headers={**auth,'Accept':'application/json',
                                                     'User-Agent':'tspi-balance/1.2'})
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
        with opener.open(req,timeout=8) as resp:
            value=parse(name,json.loads(resp.read(65536),parse_float=str),cfg)
        if cfg['key'] not in value:result=dict(state='done',amount=value,time=int(time.time()))
    except urllib.error.HTTPError as e:
        if e.code in (401,403):result=dict(state='denied')
    except Exception:pass
    with lock:
        if load().get(name)==cfg:cache[name]=result

def action(job):
    name=job.get('provider')
    if name not in URL:raise ValueError('invalid')
    with lock:
        data=load()
        if cache.get(name,{}).get('state')=='running':raise ValueError('busy')
        if job['op']=='balance_query':
            if name not in data:raise ValueError('key')
            cache[name]=dict(state='running')
            threading.Thread(target=fetch,args=(name,data[name]),daemon=True).start()
            return
        if FILE.parent.is_symlink():raise ValueError('storage')
        if job['op']=='balance_remove':data.pop(name,None)
        elif job['op']=='balance_save':
            url=URL[name] or job.get('url','')
            try:
                u=urlsplit(url)
                if (not url.isascii() or len(url)>512 or u.scheme!='https' or not u.hostname or
                        u.username is not None or u.port==0 or re.search(r'[\s\\?#\x00-\x1f\x7f]',url)):
                    raise ValueError()
            except (ValueError,TypeError,AttributeError):raise ValueError('url') from None
            key=job.get('key','')
            if not key and data.get(name,{}).get('url')==url:key=data[name]['key']
            if not isinstance(key,str) or not re.fullmatch('[!-~]{1,512}',key):raise ValueError('key')
            cfg=dict(url=url,key=key,auth='bearer')
            if name=='custom':
                cfg.update(path=job.get('path') or 'balance',unit=job.get('unit') or 'CNY',
                           auth=job.get('auth','bearer'))
                if not re.fullmatch(r'[A-Za-z0-9_.-]{1,128}',cfg['path']) or cfg['auth'] not in ('bearer','api-key'):
                    raise ValueError('invalid')
                amount(0,cfg['unit'])
            data[name]=cfg
        else:raise ValueError('invalid')
        FILE.parent.mkdir(parents=True,mode=0o700,exist_ok=True)
        with tempfile.NamedTemporaryFile('w',dir=FILE.parent,delete=False) as f:json.dump(data,f)
        os.replace(f.name,FILE)
        cache.pop(name,None)
