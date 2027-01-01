#!/usr/bin/python3
"""Build and verify a signed, board-specific manifest. Queue an offline update only on explicit confirmation."""
import hashlib,json,os,re,stat,struct,subprocess,sys,tempfile
from pathlib import Path
import disk

MODEL='TaiShan Pi RK3566 Debug Terminal 3.1'
PUBLIC=Path(__file__).with_name('update-public.key.txt')
DATA=Path('/data/img-update')
BACKUP=r'backup-[0-9]{14}-[sf]-[a-f0-9]{8}'
STATE=Path('/userdata/.tspi-update')
LAYOUT={'boot':(0x8000,64<<20),'rootfs':(0x78000,12<<30)}
def require(ok):
    if not ok:raise ValueError('固件或设备不匹配')

def digest(f,start,size):
    f.seek(start)
    h=hashlib.sha256()
    while size:
        block=f.read(min(size,4<<20))
        require(block)
        h.update(block)
        size-=len(block)
    return h.hexdigest()

def describe(f,version):
    require(re.fullmatch(r'R\d+\.\d+(?:\.\d+)?',version))
    size=os.fstat(f.fileno()).st_size
    require(64<<20 < size < 4<<30)
    f.seek(0)
    head=f.read(102)
    require(head[:4]==b'RKFW')
    base=struct.unpack_from('<I',head,33)[0]
    f.seek(base)
    table=f.read(2048)
    require(table[:4]==b'RKAF' and len(table)==2048)
    count=struct.unpack_from('<I',table,136)[0]
    require(1<=count<=16)
    parts={}
    for i in range(count):
        name,path,start,lba,_,length=struct.unpack_from('<32s64s4I',table,140+i*112)
        name=name.rstrip(b'\0').decode('ascii')
        if name not in LAYOUT:continue
        addr=base+start
        require(name not in parts and lba==LAYOUT[name][0] and
                0<length<=LAYOUT[name][1] and start>=2048 and addr+length<=size)
        f.seek(addr+(1080 if name=='rootfs' else 0))
        require(f.read(2)==(b'\x53\xef' if name=='rootfs' else b'\xd0\x0d'))
        parts[name]=[addr,length,digest(f,addr,length)]
    require(parts.keys()==LAYOUT.keys() and sum(parts['boot'][:2])<=parts['rootfs'][0])
    return dict(model=MODEL,version=version,bytes=size,sha256=digest(f,0,size),parts=parts)

def auth(meta,private=None,signature=None):
    data=json.dumps(meta,sort_keys=True,separators=(',',':')).encode()
    with tempfile.TemporaryDirectory() as d:
        body,sig=Path(d)/'body',Path(d)/'sig'
        body.write_bytes(data)
        args=['openssl','pkeyutl','-rawin','-in',str(body)]
        if private:
            subprocess.run(args+['-sign','-inkey',str(private),'-out',str(sig)],check=True)
            return sig.read_bytes().hex()
        return verify_signature(args,sig,signature)

def verify_signature(args,sig,meta_signature):
    sig.write_bytes(bytes.fromhex(meta_signature))
    require(subprocess.run(args+['-verify','-pubin','-inkey',str(PUBLIC),'-sigfile',str(sig)],
                           stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0)

def verify(folder):
    require(not folder.is_symlink())
    def regular(name):
        stream=os.fdopen(os.open(folder/name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb')
        require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode))
        return stream
    with regular('update.json') as stream:
        require(os.fstat(stream.fileno()).st_size<4096)
        meta=json.loads(stream.read())
    signature=meta.pop('signature')
    auth(meta,signature=signature)
    require(meta['model']==MODEL)
    with regular('update.img') as image:
        require(meta==describe(image,meta['version']))
    return meta

def source():
    require(Path('/proc/device-tree/model').read_bytes().rstrip(b'\0').decode()==MODEL)
    for mount,part in (('/',6),('/userdata',8)):
        st=os.stat(mount)
        require(os.path.ismount(mount) and st.st_dev==os.stat('/dev/mmcblk0p'+str(part)).st_rdev)
    require((disk.SYS/'mmcblk0/device/type').read_text().strip()=='MMC')
    cards=list(disk.rows())
    require(len(cards)==1 and disk.valid(cards[0]) and cards[0]['mounted'])
    r=cards[0]
    dev,fs,_=r['parts'][0]
    require(fs in disk.ALLOWED and re.fullmatch('mmcblk1(p[0-9]+)?',dev))
    return [(disk.SYS/'mmcblk0/device/cid').read_text().strip(),r['cid'],dev,fs]

def state_dir():
    STATE.mkdir(mode=0o700,exist_ok=True)
    require(not STATE.is_symlink() and STATE.stat().st_uid==0 and STATE.stat().st_mode & 0o077==0)
    require(not any((STATE/n).exists() for n in ('writing','pending','pending.new')))

def data_dir():
    require(DATA.is_dir() and not DATA.is_symlink() and DATA.stat().st_dev==DATA.parent.stat().st_dev)

def rollback(name,media):
    # Receipts stay on eMMC. A file supplied on the share cannot authorize an unsigned restore.
    require(re.fullmatch(BACKUP,name))
    state_dir()
    record=json.loads((STATE/(name+'.json')).read_bytes())
    require(record['media']==media[:2] and record['name']==name)
    with os.fdopen(os.open(DATA/(name+'.img'),os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as f:
        st=os.fstat(f.fileno())
        require(stat.S_ISREG(st.st_mode) and st.st_size==record['bytes'])
        require(digest(f,0,st.st_size)==record['sha256'])
    return record

def request(expected=None,name='update'):
    before=source()
    data_dir()
    meta=verify(DATA) if name=='update' else rollback(name,before)
    require(before==source())
    if expected is None:return 'OK '+meta['version']+' '+meta['sha256']
    require(meta['sha256']==expected)
    state_dir()
    fields=before+[meta['sha256']]+meta['parts']['boot']+meta['parts']['rootfs']+[name]
    tmp=STATE/'pending.new'
    with tmp.open('x') as stream:stream.write(' '.join(map(str,fields))+'\n')
    pending=STATE/'pending'
    tmp.replace(pending)
    os.sync()
    try:
        subprocess.run(['systemctl','--no-block','--reboot-argument=recovery','reboot'],check=True)
    except Exception:
        pending.unlink(missing_ok=True)
        raise
    return 'OK'

if __name__=='__main__':
    if sys.argv[1:]==['clear']:
        if STATE.is_dir() and not STATE.is_symlink():
            for name in ('pending','pending.new'):(STATE/name).unlink(missing_ok=True)
    elif len(sys.argv)==4 and sys.argv[1]=='sign':
        dest=Path(sys.argv[2])
        with (dest/'update.img').open('rb') as image:meta=describe(image,sys.argv[3])
        meta['signature']=auth(meta,private=os.environ['TSPI_SIGNING_KEY'])
        (dest/'update.json').write_text(json.dumps(meta,indent=2)+'\n')
        print('SIGNED_IMAGE_VERIFIED',verify(dest)['sha256'])
    elif len(sys.argv)==3 and sys.argv[1]=='verify':
        print(verify(Path(sys.argv[2]))['sha256'])
    else:raise SystemExit(2)
