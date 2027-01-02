"""Read local Codex usage summaries without exporting conversation content."""
import functools,json,os,re,sqlite3,stat,time
from pathlib import Path

SESSION=r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}'
EVENTS={'task_started':'running','turn_started':'running','task_complete':'done',
        'turn_completed':'done','turn_aborted':'stopped','task_aborted':'stopped',
        'turn_failed':'failed','error':'failed'}

@functools.lru_cache(maxsize=90)
def tail(path,ino,size,mtime):
    # Read the newest complete usage and state independently. Keep just the numbers.
    state=None
    tokens=None
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as stream:
        info=os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_ino!=ino:raise ValueError()
        pos=size
        rest=b''
        while pos and size-pos<8*1024*1024 and (state is None or tokens is None):
            n=min(pos,65536)
            pos-=n
            stream.seek(pos)
            lines=(stream.read(n)+rest).split(b'\n')
            rest=lines.pop(0) if pos else b''
            if len(rest)>262144:rest=b''
            for raw in reversed(lines):
                if b'event_msg' not in raw or len(raw)>262144:continue
                try:event=json.loads(raw)
                except (ValueError,RecursionError):continue
                if not isinstance(event,dict) or event.get('type')!='event_msg':continue
                msg=event.get('payload')
                if not isinstance(msg,dict):continue
                kind=msg.get('type')
                if not isinstance(kind,str):continue
                if state is None:state=EVENTS.get(kind)
                if tokens is None and kind=='token_count':
                    detail=msg.get('info')
                    usage=detail.get('total_token_usage') if isinstance(detail,dict) else None
                    if isinstance(usage,dict):
                        keys=('input_tokens','output_tokens','reasoning_output_tokens','cached_input_tokens')
                        tokens=tuple(max(0,v) if type(v)==int else 0 for v in (usage.get(k,0) for k in keys))
                if tokens is not None and state:break
    return state or 'idle',tokens

def sessions(home):
    base=home/'.codex'
    directory=base/'sessions'
    if directory.is_symlink():return []
    dbs=[p for p in base.glob('state_*.sqlite') if re.fullmatch(r'state_\d+\.sqlite',p.name) and not p.is_symlink()]
    if not dbs:return []
    db=max(dbs,key=lambda p:int(p.stem.split('_')[-1]))
    rows=[]
    try:
        c=sqlite3.connect(db.as_uri()+'?mode=ro',uri=True,timeout=.1)
        try:
            fields={r[1] for r in c.execute('pragma table_info(threads)')}
            clock='coalesce(updated_at_ms,updated_at*1000)' if 'updated_at_ms' in fields else 'updated_at*1000'
            items=c.execute(f"select id,rollout_path,{clock} as stamp from threads where archived=0 order by stamp desc limit 30").fetchall()
        finally:c.close()
    except sqlite3.Error:return []
    for sid,path,stamp in items:
        if not isinstance(sid,str) or not re.fullmatch(SESSION,sid):continue
        if not isinstance(path,str) or not isinstance(stamp,int):continue
        state,tokens='idle',None
        try:
            file=Path(path)
            if not file.name.endswith('-'+sid+'.jsonl') or not file.name.startswith('rollout-'):continue
            if not file.is_relative_to(directory) or file.resolve(strict=True)!=file:continue
            st=file.stat()
            state,tokens=tail(file,st.st_ino,st.st_size,st.st_mtime_ns)
            stamp=max(stamp,st.st_mtime_ns//1000000)
        except (OSError,RuntimeError,ValueError):pass
        if state=='running' and time.time()*1000-stamp>300000:state='idle'
        inp,out,think,cache=tokens or (None,)*4
        rows.append(dict(id=sid,time=stamp,state=state,source='codex',input=inp,output=out,
                         reasoning=think,cache=cache))
    return sorted(rows,key=lambda r:r['time'],reverse=True)
