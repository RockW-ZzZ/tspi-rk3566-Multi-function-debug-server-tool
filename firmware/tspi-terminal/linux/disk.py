#!/usr/bin/python3
"""Mount one physical SD volume. Only a confirmed, unchanged target may be formatted."""
import fcntl, grp, hashlib, json, os, pwd, re, stat, subprocess, sys, time
from pathlib import Path
SYS=Path('/sys/class/block')
STATE=Path('/var/lib/tspi-disk')
TARGET=Path('/data')
ALLOWED={'vfat','exfat','ext4'}
FOLDERS=('logs','img-update','reports','captures','scripts','downloads','projects','database','backup')

def valid(r):
    return (r['kind']=='SD' and re.fullmatch('mmcblk[0-9]+',r['disk']) and
            re.fullmatch('[0-9a-fA-F]{32}',r['cid']) and len(r['parts'])==1 and
            re.fullmatch(r['disk']+'(p[0-9]+)?',r['parts'][0][0]) and not r['busy'])

def select(rows,bound,manual=False):
    candidates=[]
    for r in rows:
        if not valid(r) or r.get('mounted'):continue
        # A fresh installation may bind one supported SD volume of any capacity.
        # Legacy identities lacking size were issued only for 64 GB cards.
        if not manual and bound is not None:
            if 'size' in bound:
                if r['size']!=bound['size']:continue
            elif not 58_000_000_000 <= r['size'] <= 69_000_000_000:continue
        dev,fs,uuid=r['parts'][0]
        if fs not in ALLOWED or not re.fullmatch('[0-9a-fA-F-]{8,40}',uuid):continue
        identity={'cid':r['cid'],'uuid':uuid,'type':fs}
        if bound is None or all(bound.get(k)==v for k,v in identity.items()):
            candidates.append((dev,dict(identity,size=r['size'])))
    return candidates[0] if len(candidates)==1 else None

def rows():
    for block in SYS.glob('mmcblk*'):
        if not re.fullmatch('mmcblk[0-9]+',block.name):continue
        if (block/'device/type').read_text().strip()!='SD':continue
        cid=(block/'device/cid').read_text().strip()
        seq=(block/'diskseq').read_text().strip()
        opts='NAME,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS,RO,MAJ:MIN,PTTYPE'
        ds=json.loads(subprocess.check_output(['lsblk','-bJ','-o',opts,'/dev/'+block.name],timeout=4))['blockdevices']
        if len(ds)!=1 or ds[0]['name']!=block.name or ds[0]['type']!='disk':continue
        d=ds[0]
        children=d.get('children') or [d]
        p=children[0]
        mounts=[m for m in p.get('mountpoints') or [] if m]
        here=mounts==[str(TARGET)] and os.path.ismount(TARGET)
        busy=(len(children)!=1 or bool(mounts and not here) or bool(p.get('children')) or
              (p is not d and (p['type']!='part' or any(d.get('mountpoints') or []))) or
              (p is d and bool(d.get('pttype')) and p.get('fstype') not in ALLOWED) or any((block/'holders').iterdir()) or
              any((SYS/p['name']/'holders').iterdir()))
        yield dict(disk=d['name'],kind='SD',size=int(d['size']),cid=cid,seq=seq,
                   busy=busy,mounted=here,ro=bool(d['ro'] or p['ro']),number=p['maj:min'],
                   volume=int(p['size']),start=0 if p is d else int((SYS/p['name']/'start').read_text()),
                   parts=[(q['name'],q['fstype'] or '',q['uuid'] or '') for q in children])

def token(r):
    fields=('cid','seq','disk','size','parts','number','start','volume')
    return hashlib.sha256(json.dumps([r[k] for k in fields]).encode()).hexdigest()[:24]

def can_format(r):
    return bool(valid(r) and not r['ro'] and r['volume']>=32*1024**2 and
                r['parts'][0][1] in (ALLOWED|{''}))

def info():
    cards=list(rows())
    if not cards:return {'status':'absent'}
    if len(cards)!=1 or not valid(cards[0]):return {'status':'blocked'}
    r=cards[0]
    dev,fs,_=r['parts'][0]
    return dict(status='mounted' if r['mounted'] else 'ready',device=dev,fs=fs,
                size=r['volume'],suffix=r['cid'][-8:],token=token(r),
                mount=bool(select(cards,None,True)),format=can_format(r))

def checked(key):
    cards=list(rows())
    if len(cards)!=1 or not valid(cards[0]) or token(cards[0])!=key:
        raise ValueError('TF 卡已变化或被占用')
    return cards[0]

def empty_target():
    if TARGET.is_symlink() or os.path.ismount(TARGET) or any(TARGET.iterdir()):
        raise ValueError('挂载目录已占用')

def probe(name):
    proc=subprocess.run(['blkid','-p','-o','export',name],capture_output=True,text=True,timeout=6)
    if proc.returncode==2:return {}
    if proc.returncode:raise ValueError('无法识别分区')
    return dict(x.split('=',1) for x in proc.stdout.splitlines() if '=' in x)

def mount_card(r):
    empty_target()
    dev,identity=select([r],None,True) or (None,None)
    if not dev:raise ValueError('不能挂载此分区')
    name='/dev/'+dev
    meta=probe(name)
    fs=identity['type']
    if meta.get('UUID')!=identity['uuid'] or meta.get('TYPE')!=fs:
        raise ValueError('TF 卡已变化')
    opts='nosuid,nodev,noexec,noatime'
    uid=pwd.getpwnam('tspi').pw_uid
    gid=grp.getgrnam('tspi').gr_gid
    if fs!='ext4':opts+=',uid=%d,gid=%d,fmask=0117,dmask=0007'%(uid,gid)
    checked(token(r))
    subprocess.run(['mount','-t',fs,'-o',opts,name,str(TARGET)],check=True,timeout=15)
    try:
        if not checked(token(r))['mounted']:raise ValueError('挂载失败')
    except Exception:
        subprocess.run(['umount',str(TARGET)],check=True,timeout=10)
        raise
    tmp=STATE/'identity.new'
    tmp.write_text(json.dumps(identity));tmp.replace(STATE/'card.json')
    if os.statvfs(TARGET).f_flag & os.ST_RDONLY:return
    for directory in FOLDERS:
        try:(TARGET/directory).mkdir(mode=0o770)
        except FileExistsError:continue
        if fs=='ext4':
            fd=os.open(TARGET/directory,os.O_DIRECTORY|os.O_NOFOLLOW|os.O_RDONLY)
            try:os.fchown(fd,uid,gid);os.fchmod(fd,0o770)
            finally:os.close(fd)

def format_card(key):
    r=checked(key)
    if not can_format(r):raise ValueError('此卡不可格式化')
    if r['mounted']:
        if os.statvfs(TARGET).f_flag & os.ST_RDONLY:raise ValueError('数据盘只读')
        subprocess.run(['umount',str(TARGET)],check=True,timeout=15)
    empty_target()
    r=checked(key)
    dev,fs,uuid=r['parts'][0]
    name='/dev/'+dev
    meta=probe(name)
    # blkid may report PTTYPE=dos alongside an exFAT boot sector's 0x55aa.
    if (not can_format(r) or r['mounted'] or meta.get('TYPE','')!=fs or
        meta.get('UUID','')!=uuid or (meta.get('PTTYPE') and not fs)):
        raise ValueError('TF 卡已变化或被占用')
    # Pin the block device across the last identity check. Never accept a path from clients.
    fd=os.open(name,os.O_RDWR|os.O_NOFOLLOW)
    try:
        st=os.fstat(fd)
        if not stat.S_ISBLK(st.st_mode) or '%d:%d'%(os.major(st.st_rdev),os.minor(st.st_rdev))!=r['number']:
            raise ValueError('设备不匹配')
        current=checked(key)
        if current['mounted'] or not can_format(current):raise ValueError('分区忙')
        subprocess.run(['mkfs.exfat','-L','TSPI','/proc/self/fd/'+str(fd)],pass_fds=(fd,),
                       check=True,stdout=sys.stderr,timeout=45)
        os.fsync(fd)
    finally:os.close(fd)
    subprocess.run(['udevadm','trigger','--action=change','/sys/class/block/'+dev],check=True)
    subprocess.run(['udevadm','settle','--timeout=5'],check=True)
    cards=list(rows())
    same=('cid','disk','seq','number','volume','start')
    if (len(cards)!=1 or any(cards[0][k]!=r[k] for k in same) or
        cards[0]['parts'][0][1]!='exfat'):raise ValueError('请检查格式化结果')
    mount_card(cards[0])

def manage(op='boot',key=''):
    if os.geteuid()!=0:raise PermissionError()
    with (STATE/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if op=='format':return format_card(key)
        if op=='mount':return mount_card(checked(key))
        if op!='boot':raise ValueError('未知操作')
        empty_target()
        ident=STATE/'card.json'
        bound=json.loads(ident.read_text()) if ident.exists() else None
        for i in range(10):
            try:cards=list(rows())
            except (OSError,subprocess.SubprocessError):cards=[]
            if len(cards)==1 and select(cards,bound):return mount_card(cards[0])
            time.sleep(1)
        print('No matching single-volume data card. Continue without /data.')

if __name__=='__main__':manage()
