#!/usr/bin/python3
"""Hotplug volumes. Only the systemd service mounts devices, never the file browser."""
import grp,hashlib,os,pwd,re,stat,subprocess,sys
from pathlib import Path

BASE=Path('/run/tspi-usb')
BLOCK=Path('/sys/class/block')
NAME=r'sd[a-z]+[0-9]*'
TYPES=('vfat','exfat','ext4','ntfs')
FLAGS='nodev,nosuid,noexec,noatime'

def identify(name):
    if not re.fullmatch(NAME,name):raise ValueError('invalid device')
    sysdev=(BLOCK/name).resolve(strict=True)
    if not re.search(r'/usb[0-9]+/',str(sysdev)):raise ValueError('not USB')
    attrs=dict(line.split('=',1) for line in (sysdev/'uevent').read_text().splitlines() if '=' in line)
    seq=attrs['DISKSEQ']
    if attrs.get('DEVTYPE') not in ('disk','partition') or not seq.isdecimal():raise ValueError('unknown disk')
    return seq,(sysdev/'dev').read_text().strip()

def mounts():
    with open('/proc/self/mountinfo') as f:
        for line in f:
            left,right=line.split(' - ',1)
            cols=left.split()
            fs,src=right.split()[:2]
            yield cols[0],cols[2],cols[4],cols[5].split(','),fs,src

def candidates(name):
    """Reject stacked, already mounted and partitioned whole disks."""
    seq,number=identify(name)
    dev=Path('/dev')/name
    st=dev.stat()
    if not stat.S_ISBLK(st.st_mode) or f'{os.major(st.st_rdev)}:{os.minor(st.st_rdev)}'!=number:
        raise ValueError('device changed')
    node=BLOCK/name
    if any((node/'holders').iterdir()) or any(node.glob(name+'[0-9]*/partition')):raise ValueError('busy disk')
    if any(row[1]==number for row in mounts()):raise ValueError('already mounted')
    return seq,number

def options(fs,readonly):
    if fs not in TYPES:raise ValueError('unsupported filesystem')
    opts=FLAGS
    if fs!='ext4':
        opts+=f',uid={pwd.getpwnam("nas").pw_uid},gid={grp.getgrnam("tspi").gr_gid},fmask=0117,dmask=0007'
    if fs=='vfat':opts+=',utf8=1'
    if readonly and fs=='ext4':opts+=',noload'
    return opts+(',ro' if readonly or fs=='ntfs' else ',rw')

def details(fs,number,name):
    """Labels are display text only. udev escapes spaces and non-ASCII bytes."""
    try:
        lines=(Path('/run/udev/data')/('b'+number)).read_bytes().splitlines()
    except OSError:lines=[]
    attrs=dict(s[2:].split(b'=',1) for s in lines if s.startswith(b'E:') and b'=' in s)
    def field(key):
        raw=attrs.get(key+b'_ENC')
        if raw:
            raw=re.sub(rb'\\x([a-fA-F0-9]{2})',lambda m:bytes([int(m[1],16)]),raw)
        else:raw=attrs.get(key,b'')
        text=raw.decode('utf8','replace')
        return ''.join(c if c.isprintable() else ' ' for c in text).strip()[:120]
    label=field(b'ID_FS_LABEL') or field(b'ID_MODEL') or name
    version=attrs.get(b'ID_FS_VERSION')
    if fs=='vfat' and version in (b'FAT12',b'FAT16',b'FAT32'):fs=version.decode()
    return dict(fs=fs.upper(),label=label)

def volumes():
    """Return opaque mount identities. Never trust a device name supplied by a client."""
    entries={}
    for mid,num,path,flags,fs,src in mounts():
        m=re.fullmatch(re.escape(str(BASE))+'/('+NAME+r')-([0-9]+)',path)
        if not m or fs not in TYPES:continue
        name,seq=m.groups()
        if src!='/dev/'+name or not {'nodev','nosuid','noexec'}.issubset(flags):continue
        try:
            if identify(name)!=(seq,num):continue
            size=int((BLOCK/name/'size').read_text())*512
        except (OSError,KeyError,ValueError):continue
        key=hashlib.sha256(f'{mid}:{num}:{path}'.encode()).hexdigest()[:20]
        entries[key]=dict(name=name,path=path,mid=mid,size=size,kind='r' if 'ro' in flags else 'u',**details(fs,num,name))
    for marker in BASE.glob('*.failed'):
        m=re.fullmatch('('+NAME+r')-([0-9]+)\.failed',marker.name)
        if not m:continue
        name,seq=m.groups()
        try:
            current,num=identify(name)
            if current!=seq:continue
            size=int((BLOCK/name/'size').read_text())*512
        except (OSError,KeyError,ValueError):continue
        entries['!'+name]=dict(name=name,size=size,kind='e',**details('',num,name))
    return entries

def attach(name):
    seq,number=candidates(name)
    BASE.mkdir(mode=0o755,exist_ok=True)
    point=BASE/f'{name}-{seq}'
    marker=point.with_suffix('.failed')
    marker.unlink(missing_ok=True)
    point.mkdir(mode=0o755,exist_ok=True)
    if point.is_symlink() or os.path.ismount(point) or any(point.iterdir()):raise ValueError('occupied')
    dev='/dev/'+name
    try:
        fs=subprocess.check_output(['blkid','-p','-s','TYPE','-o','value',dev],text=True,timeout=10).strip()
        if fs not in TYPES:raise ValueError('unsupported filesystem')
        ro=fs=='ntfs' or (BLOCK/name/'ro').read_text().strip()!='0'
        for readonly in ([True] if ro else [False,True]):
            if candidates(name)!=(seq,number):raise ValueError('device changed')
            result=subprocess.run(['mount','-i','-t',fs,'-o',options(fs,readonly),dev,str(point)],timeout=20)
            if result.returncode:continue
            if any(v.get('path')==str(point) for v in volumes().values()):return
            subprocess.run(['umount',str(point)],check=True,timeout=15)
            raise ValueError('unexpected mount')
        raise ValueError('mount failed')
    except (OSError,ValueError,subprocess.SubprocessError) as e:
        marker.touch()
        print(name,'not mounted:',e,file=sys.stderr)

def eject(key):
    record=volumes().get(key)
    if not record or record['kind'] not in ('u','r'):raise ValueError('device changed')
    # No forced/lazy unmount on a user request. Busy volumes stay visible.
    subprocess.run(['umount',record['path']],check=True,timeout=30)

def detach(name):
    if not re.fullmatch(NAME,name):raise ValueError('invalid device')
    for path in BASE.glob(name+'-*'):
        if not re.fullmatch(name+r'-[0-9]+(\.failed)?',path.name):continue
        if path.suffix=='.failed':
            path.unlink(missing_ok=True)
            continue
        if os.path.ismount(path):
            # Only a physically removed medium may be detached lazily.
            try:present=identify(name)[0]==path.name.split('-')[1]
            except (FileNotFoundError,KeyError):present=False
            subprocess.run(['umount']+([] if present else ['-l'])+[str(path)],check=True,timeout=25)
        path.rmdir()

if __name__=='__main__':
    action,name=sys.argv[1:]
    {'attach':attach,'detach':detach}[action](name)
