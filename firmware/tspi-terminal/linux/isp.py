"""Plain UART programming for external MCUs. Never accepts a device path from the TF card."""
import hashlib,io,json,os,re,stat,struct
from pathlib import Path

CHIPS={'esp32s3':9,'ch584m':0x84,'ch585':0x85}
ESP_LIMIT=16<<20
CH_LIMIT=448<<10
class Error(Exception):pass
def check(ok,msg='固件文件无效'):
    if not ok:raise Error(msg)

def read_file(base,name,limit):
    # Traverse each relative component by descriptor, including ESP-IDF subdirectories.
    check(re.fullmatch(r'[A-Za-z0-9_./-]{1,240}',name))
    parts=name.removeprefix('./').split('/')
    check(all(p not in ('','.','..') for p in parts))
    flags=os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK
    fd=os.open(base,flags|os.O_DIRECTORY)
    try:
        dev=os.fstat(fd).st_dev
        check(dev==base.parent.stat().st_dev)
        for p in parts[:-1]:
            other=os.open(p,flags|os.O_DIRECTORY,dir_fd=fd)
            os.close(fd);fd=other
            check(os.fstat(fd).st_dev==dev)
        with os.fdopen(os.open(parts[-1],flags,dir_fd=fd),'rb') as f:
            st=os.fstat(f.fileno())
            check(stat.S_ISREG(st.st_mode) and st.st_dev==dev and 0<st.st_size<=limit)
            data=f.read(limit+1)
            check(len(data)==st.st_size)
            return data
    finally:os.close(fd)

def plan(base,chip):
    check(chip in CHIPS)
    names=[chip+'.bin','esp32s3/flasher_args.json' if chip=='esp32s3' else chip+'.hex']
    present=[s for s in names if (base/s).is_file()]
    check(len(present)==1,'请放入一个匹配的固件')
    name=present[0]
    if chip!='esp32s3':
        if name.endswith('.hex'):
            from intelhex import IntelHex
            h=IntelHex(io.StringIO(read_file(base,name,2<<20).decode('ascii')))
            check(h.minaddr()==0 and h.maxaddr()<CH_LIMIT)
            data=h.tobinstr()
        else:data=read_file(base,name,CH_LIMIT)
        check(len(data)>=8 and len(set(data))>1)
        return name,[(0,data)]
    if name.endswith('.bin'):
        parts=[(0,read_file(base,name,ESP_LIMIT))]
    else:
        obj=json.loads(read_file(base,name,256<<10))
        check(obj.get('extra_esptool_args',{}).get('chip','esp32s3')=='esp32s3')
        check(not any('encrypt' in str(x).lower() for x in obj.get('write_flash_args',[])))
        check(not any(isinstance(x,dict) and str(x.get('encrypted','')).lower()=='true' for x in obj.values()))
        files=obj['flash_files']
        check(isinstance(files,dict) and 1<=len(files)<=32)
        parts=[];left=ESP_LIMIT
        for addr,file in files.items():
            check(re.fullmatch('0[xX][0-9a-fA-F]+|[0-9]+',addr) and file.endswith('.bin'))
            data=read_file(base,'esp32s3/'+file.removeprefix('./'),left)
            parts.append((int(addr,16 if 'x' in addr.lower() else 10),data));left-=len(data)
        parts.sort()
    end=0
    for address,data in parts:
        check(address%4096==0 and address>=end and address+len(data)<=ESP_LIMIT)
        if not address or data[0]==0xe9:
            check(len(data)>=24 and data[0]==0xe9 and data[12:14]==b'\x09\0','芯片型号不匹配')
        end=(address+len(data)+4095)&~4095
    check(parts[0][0]==0)
    return name,parts

def inspect(base,chip,port):
    name,parts=plan(base,chip)
    h=hashlib.sha256()
    for addr,data in parts:
        h.update(struct.pack('<II',addr,len(data)));h.update(data)
    device=Path('/sys/class/tty')/port
    identity=f'{device.resolve()}:{device.stat().st_ino}:{base.stat().st_dev}'
    token=hashlib.sha256((identity+chip+name+h.hexdigest()).encode()).hexdigest()[:24]
    return dict(chip=chip,port=port,name=name,size=sum(len(b) for _,b in parts),token=token),parts

def exchange(port,cmd,data):
    body=struct.pack('<BH',cmd,len(data))+data
    frame=b'\x57\xab'+body+bytes([sum(body)&255])
    check(port.write(frame)==len(frame),'串口写入失败')
    port.flush()
    port.timeout=30 if cmd==0xa4 else 2
    head=port.read(6)
    check(len(head)==6 and head[:3]==bytes([0x55,0xaa,cmd]),'请检查接线和下载模式')
    length=int.from_bytes(head[4:6],'little')
    check(length<=1024 and (head[3]==0 or (head[3]==0x82 and cmd in (0xa1,0xa7))),'下载响应异常')
    tail=port.read(length+1)
    check(len(tail)==length+1 and (sum(head[2:])+sum(tail[:-1]))&255==tail[-1],'下载响应异常')
    return tail[:-1]

def wch(port,chip,data,progress):
    # Same CH58x ISP commands as CircuitBench, with UART framing and a per-model ID.
    ident=bytes([CHIPS[chip],0x16])
    for probe in (bytes(2),ident):
        check(exchange(port,0xa1,probe+b'MCU ISP & WCH.CN')[:2]==ident,'芯片型号不匹配')
    cfg=exchange(port,0xa7,b'\x1f\0')
    check(len(cfg)>=26 and cfg[15]==2,'下载响应异常')
    uid=cfg[18:26]
    a,b,c,s=struct.unpack('<4H',uid)
    check((a+b+c)&65535==s,'下载响应异常')
    mask=bytes([(sum(uid)+ (ident[0] if i==7 else 0))&255 for i in range(8)])
    def session():
        check(exchange(port,0xa3,bytes(30))[:1]==bytes([sum(mask)&255]),'下载响应异常')
    def status(cmd,body):
        check(exchange(port,cmd,body)[:1]==b'\0','写入或校验失败')
    session()
    size=(len(data)+1023)&~1023
    data=data.ljust(size,b'\xff')
    ack=exchange(port,0xa4,struct.pack('<I',max(8,size//1024)))
    check(not ack or ack[0]==0,'擦除失败')
    for i,cmd in enumerate((0xa5,0xa6)):
        session()
        for addr in range(0,size,56):
            encoded=bytes(v^mask[j%8] for j,v in enumerate(data[addr:addr+56]))
            status(cmd,struct.pack('<IB',addr,0)+encoded)
            progress(i*50+addr*50//size)
        if not i:status(cmd,struct.pack('<IB',size,0))
    progress(100)

def esp(port,parts,progress):
    from esptool.targets.esp32s3 import ESP32S3ROM
    loader=ESP32S3ROM(port=port)
    loader.connect(mode='no_reset',attempts=3,warnings=False)
    check(not loader.secure_download_mode and loader.get_security_info()['chip_id']==9,'芯片型号不匹配')
    check(not loader.get_flash_encryption_enabled() and not loader.get_secure_boot_enabled(),'只支持普通明文烧录')
    loader.flash_spi_attach(0)
    exp=(loader.flash_id()>>16)&255
    check(19<=exp<=26 and all(a+len(b)<=1<<exp for a,b in parts),'芯片容量不足或未知')
    loader.flash_set_parameters(1<<exp)
    total=sum(len(b) for _,b in parts);done=0
    for address,data in parts:
        loader.flash_begin(len(data),address)
        step=loader.FLASH_WRITE_SIZE
        for seq,start in enumerate(range(0,len(data),step)):
            block=data[start:start+step]
            loader.flash_block(block.ljust(step,b'\xff'),seq)
            done+=len(block);progress(done*99//total)
        check(loader.flash_md5sum(address,len(data)).lower()==hashlib.md5(data).hexdigest(),'写入或校验失败')
    loader.flash_finish(reboot=False)
    progress(100)

def program(base,job,progress):
    import serial
    chip,port=job['chip'],job['port']
    current,parts=inspect(base,chip,port)
    check(current==job,'文件或串口已变化')
    with serial.Serial('/dev/'+port,115200,timeout=2,write_timeout=3,exclusive=True) as link:
        link.reset_input_buffer()
        if chip=='esp32s3':esp(link,parts,progress)
        else:wch(link,chip,parts[0][1],progress)
