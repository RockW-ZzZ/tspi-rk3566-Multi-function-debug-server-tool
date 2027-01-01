#!/usr/bin/python3
"""Manual, unencrypted boot + ext4 backup. Build from a private view, never from the share."""
import errno,hashlib,json,os,secrets,shutil,stat,subprocess,sys,tempfile,time
from pathlib import Path
import upgrade as u

MIB=1<<20
BOOT=64*MIB
RESERVE=64*MIB
# Keep the operating system and account database. Omit personal files and
# device-specific network/remote-access credentials from a system-only copy.
PERSONAL=('home','root','srv','var/mail','var/log','var/backups','var/lib/tspi-panel',
          'var/lib/tspi-smb','var/lib/NetworkManager','etc/NetworkManager/system-connections',
          'var/lib/samba','var/cache/samba','etc/cockpit/ws-certs.d','var/lib/tspi-disk')
def run(*args):
    subprocess.run(args,check=True,stdout=sys.stderr)

def capacity(used,card_free,scratch_free,fs):
    size=max(1024*MIB,((used*5//4+128*MIB+MIB-1)//MIB)*MIB)
    if (size>u.LAYOUT['rootfs'][1] or size+BOOT+RESERVE>card_free or
            size+RESERVE>scratch_free or (fs=='vfat' and size+BOOT>=1<<32)):
        raise OSError(errno.ENOSPC,'capacity')
    return size

def build(base,dest,mode,fs):
    # A nonrecursive bind excludes TF, userdata, proc, sys, dev and run mounts.
    # A private tmpfs upperdir means exclusions never modify the live system.
    u.require(os.readlink('/proc/self/ns/mnt')!=os.readlink('/proc/1/ns/mnt'))
    run('mount','-t','tmpfs','-o','mode=0700,size=64m','tmpfs',base)
    lower,upper,work,view=[base/n for n in ('lower','upper','work','view')]
    for p in (lower,upper,work,view):p.mkdir()
    run('mount','--bind','/',lower)
    run('mount','-o','remount,bind,ro',lower)
    run('mount','-t','overlay','-o',f'lowerdir={lower},upperdir={upper},workdir={work}','overlay',view)
    # Use empty mounts, not recursive deletion, to leave directory owners/modes intact.
    for sub in ('tmp','var/tmp','run')+(PERSONAL if mode=='system' else ()):
        p=view/sub
        if not p.exists():continue
        u.require(p.resolve()==p and p.is_dir())
        st=p.stat()
        run('mount','-t','tmpfs','-o',f'mode={stat.S_IMODE(st.st_mode):o},uid={st.st_uid},gid={st.st_gid}','tmpfs',p)
    if mode=='system':
        (view/'home/nas').mkdir(mode=0o750)
        os.chown(view/'home/nas',1000,1000)
        ssh=view/'etc/ssh'
        u.require(ssh.resolve()==ssh)
        for p in ssh.glob('ssh_host_*'):p.unlink()
    used=int(subprocess.check_output(['du','-s','-B1',view]).split()[0])
    size=capacity(used,shutil.disk_usage(u.DATA).free,shutil.disk_usage(dest.parent).free,fs)
    run('mkfs.ext4','-q','-F','-m1','-L','rootfs','-d',view,dest,str(size//1024)+'K')
    run('e2fsck','-fn',dest)

def export(name,root,media):
    size=root.stat().st_size
    if shutil.disk_usage(u.DATA).free<size+BOOT+RESERVE:raise OSError(errno.ENOSPC,'capacity')
    whole=hashlib.sha256()
    parts={}
    scratch=u.DATA/('.'+name+'.partial')
    target=u.DATA/(name+'.img')
    receipt=u.STATE/(name+'.json')
    u.require(not target.exists() and not receipt.exists())
    with scratch.open('xb') as out:
        try:
            for kind,path,count in [('boot',Path('/dev/mmcblk0p3'),BOOT),('rootfs',root,size)]:
                part=hashlib.sha256()
                start=out.tell()
                left=count
                with path.open('rb') as f:
                    while left:
                        b=f.read(min(4*MIB,left))
                        u.require(b)
                        whole.update(b);part.update(b);out.write(b)
                        left-=len(b)
                parts[kind]=[start,count,part.hexdigest()]
            out.flush();os.fsync(out.fileno())
            u.require(u.source()==media)
            with os.fdopen(os.open(scratch,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as check:
                u.require(os.path.samestat(os.fstat(check.fileno()),os.fstat(out.fileno())))
                u.require(u.digest(check,0,size+BOOT)==whole.hexdigest())
            record=dict(name=name,media=media[:2],version='R1.2',bytes=size+BOOT,
                        parts=parts,sha256=whole.hexdigest())
            with receipt.open('x') as f:
                json.dump(record,f)
                f.flush();os.fsync(f.fileno())
            u.require(not target.exists() and u.source()==media)
            scratch.rename(target)
            os.sync()
        finally:
            scratch.unlink(missing_ok=True)

def create(mode):
    u.require(mode in ('system','full'))
    media=u.source()
    u.state_dir();u.data_dir()
    u.require(not os.statvfs(u.DATA).f_flag & os.ST_RDONLY)
    if shutil.disk_usage(u.DATA).free<1024*MIB+BOOT+RESERVE:return 'NOSPACE'
    u.require(Path('/sys/class/block/mmcblk0p3/start').read_text().strip()=='32768')
    u.require(Path('/sys/class/block/mmcblk0p3/size').read_text().strip()=='131072')
    u.require('PARTNAME=boot' in Path('/sys/class/block/mmcblk0p3/uevent').read_text().splitlines())
    name='backup-'+time.strftime('%Y%m%d%H%M%S')+'-'+mode[0]+'-'+secrets.token_hex(4)
    # Keep scratch output on trusted storage, outside the tree being copied.
    scratch=max(('/userdata','/var/tmp'),key=lambda p:shutil.disk_usage(p).free)
    with tempfile.TemporaryDirectory(dir=scratch) as dest,tempfile.TemporaryDirectory(dir='/run') as tmp:
        image=Path(dest)/'rootfs.img'
        result=subprocess.run(['unshare','-m','--propagation','private',sys.executable,'-B',
                               __file__,'build',tmp,image,mode,media[3]],stdout=sys.stderr)
        if result.returncode==28:return 'NOSPACE'
        u.require(result.returncode==0 and media==u.source())
        try:export(name,image,media)
        except OSError as e:
            if e.errno in (errno.ENOSPC,errno.EFBIG):return 'NOSPACE'
            raise
    return 'OK'

if __name__=='__main__':
    if len(sys.argv)!=6 or sys.argv[1]!='build':raise SystemExit(2)
    try:build(Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4],sys.argv[5])
    except OSError as e:
        if e.errno==errno.ENOSPC:raise SystemExit(28)
        raise
