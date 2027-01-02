#!/usr/bin/python3
"""Shared device state for LVGL and authenticated Cockpit sessions. No TCP listener."""
import os,json,sys,socket,socketserver,time,threading,subprocess,re,collections,shutil
from pathlib import Path
import disk,usbnet,upgrade,isp,netcheck
SOCKET='/run/tspi/core.sock'
DATA=Path('/data')
BAUD=(9600,19200,38400,57600,115200,230400,460800,921600,1500000)
FOLDERS=('img-update','logs','reports','captures','scripts','downloads','projects','database','backup')
def run(*args,default='',timeout=3):
    try:return subprocess.check_output(args,stderr=subprocess.DEVNULL,timeout=timeout,text=True).strip()
    except (subprocess.SubprocessError,OSError,UnicodeError):return default
def read(f,default=''):
    try:return Path(f).read_text().strip()
    except OSError:return default
def media():
    d={'state':'missing','fs':'','total':0,'free':0,'log_ok':False}
    try:
        if not os.path.ismount(DATA):return d
        line=next((l for l in read('/proc/self/mountinfo').splitlines() if l.split(' ')[4]==str(DATA)),None)
        if not line:return d
        fs,dev,_=line.split(' - ',1)[1].split(' ',2)
        if not re.fullmatch('/dev/mmcblk[0-9]+(p[0-9]+)?',dev):return d
        if read('/sys/class/block/'+re.sub('p[0-9]+$','',dev[5:])+'/device/type')!='SD':return d
        s=os.statvfs(DATA)
        d.update(fs=fs,total=s.f_blocks*s.f_frsize,free=s.f_bavail*s.f_frsize,
                 state='readonly' if s.f_flag&os.ST_RDONLY else 'mounted')
        q=DATA/'logs'
        d['log_ok']=(d['state']=='mounted' and d['free']>=32*1024**2 and not q.is_symlink() and
                     q.stat().st_dev==DATA.stat().st_dev and os.access(q,os.W_OK))
    except (OSError,IndexError,ValueError):pass
    return d
def wired():
    out={'name':'','address':'','speed':0,'gateway':'','up':False}
    entries=json.loads(run('ip','-j','-4','address',default='[]'))
    routes=json.loads(run('ip','-j','-4','route','show','default',default='[]'))
    for p in sorted(Path('/sys/class/net').iterdir()):
        if not re.fullmatch(r'(eth\d+|en\w+)',p.name):continue
        # Never use a cellular data interface as a test target.
        if (p/'device/driver').resolve().name in ('qmi_wwan','cdc_mbim','cdc_ncm','cdc_ether','rndis_host'):continue
        addr=next((a['local'] for item in entries if item.get('ifname')==p.name for a in item.get('addr_info',[]) if a.get('family')=='inet'),'')
        gw=next((r.get('gateway','') for r in routes if r.get('dev')==p.name),'')
        speed=read(p/'speed')
        out.update(name=p.name,address=addr,speed=int(speed) if speed.isdigit() else 0,gateway=gw,up=read(p/'carrier')=='1')
        if out['up']:break
    if not out['up']:out.update(address='',gateway='',speed=0)
    return out
def ec20():
    # QMI may report a generic product name. Use the model or firmware revision,
    # never the shared USB PID alone. Refuse ambiguous multi-modem setups.
    listing=run('mmcli','-L')
    found=[]
    for idx,label in re.findall(r'/Modem/(\d+)\b([^\n]*)',listing):
        try:
            obj=json.loads(run('mmcli','-m',idx,'-J',default='{}')).get('modem',{}).get('generic',{})
        except ValueError:
            continue
        if not obj:continue
        if not (obj.get('plugin')=='quectel' or 'quectel' in label.lower()):continue
        if any(re.search(r'\bEC20(?!\d)',str(name),re.I) for name in
               (label,obj.get('revision',''),obj.get('model',''))):
            found.append(obj)
    return found[0] if len(found)==1 else {}
def modem():
    out={'model':'EC20','present':False,'signal':None,'online':False,'state':'unavailable','bytes':None}
    obj=ec20()
    if not obj:return out
    quality=str(obj.get('signal-quality',{}).get('value',''))
    out.update(present=True,state=obj.get('state','unknown'),signal=int(quality) if quality.isdigit() else None,online=obj.get('state')=='connected')
    for port in obj.get('ports',[]):
        match=re.fullmatch(r'([a-zA-Z0-9_][a-zA-Z0-9_.-]{0,14})\s+\(net\)',port)
        if match:
            out['interface']=match[1]
            break
    return out

class CellTraffic:
    """Only read the net port reported by this EC20. Counters belong to the interface."""
    def __init__(self):
        self.last=None
        self.rates=(None,None)
    def snapshot(self,cell):
        dev=cell.get('interface','')
        out=dict(cell,interface=dev,bytes=None,rx_bytes=None,tx_bytes=None,rx_bps=None,tx_bps=None)
        path=Path('/sys/class/net')/dev
        try:
            if not dev:raise ValueError()
            idx=int(read(path/'ifindex'))
            rx,tx=(int(read(path/'statistics'/(d+'_bytes'))) for d in ('rx','tx'))
            if idx!=int(read(path/'ifindex')) or min(rx,tx)<0:raise ValueError()
        except ValueError:
            self.last=None
            return out
        now=time.monotonic()
        key=(dev,idx)
        if self.last:
            prev,stamp,r,t=self.last
            dt=now-stamp
            if prev!=key or rx<r or tx<t or dt>6:self.last=None
            elif dt>=.75:
                self.rates=(round((rx-r)/dt),round((tx-t)/dt))
                self.last=(key,now,rx,tx)
        if not self.last:
            self.last=(key,now,rx,tx)
            self.rates=(None,None)
        out.update(rx_bytes=rx,tx_bytes=tx,bytes=rx+tx,rx_bps=self.rates[0],tx_bps=self.rates[1])
        return out
def backups():
    base=DATA/'img-update'
    try:
        if base.is_symlink() or not os.path.ismount(DATA):return []
        with os.scandir(base) as files:
            import heapq
            return heapq.nlargest(12,(e.name[:-4] for e in files if
                re.fullmatch(upgrade.BACKUP+r'\.img',e.name) and e.is_file(follow_symlinks=False)))
    except OSError:return []
def stats():
    mem={k:int(v) for k,v in re.findall(r'^(MemTotal|MemAvailable):\s*(\d+)',read('/proc/meminfo'),re.M)}
    disk=shutil.disk_usage('/')
    now=time.time()
    local=time.localtime(now)
    zone=os.path.realpath('/etc/localtime').removeprefix('/usr/share/zoneinfo/')
    return dict(language='en' if read('/run/tspi-panel/language')=='en' else 'zh',
                clock=time.strftime('%H:%M:%S',local),date=time.strftime('%Y-%m-%d',local),
                epoch=now,timezone=zone,utc_offset=time.strftime('%z',local),
                synced=Path('/run/systemd/timesync/synchronized').exists(),uptime=int(float(read('/proc/uptime','0').split()[0])),
                ram=mem.get('MemTotal',0)*1024,avail=mem.get('MemAvailable',0)*1024,
                load=os.getloadavg()[0],root_free=disk.free,root_total=disk.total,
                kernel=os.uname().release,host=socket.gethostname(),tf=media())
def chip_name(vid,pid,product,driver):
    # Several USB-to-UART chips use CDC ACM. Prefer the vendor's product ID.
    key=(vid.lower(),pid.lower())
    wch={'55d2':'CH342','55d3':'CH343','55d4':'CH9102','55d5':'CH344',
         '55d7':'CH9103','55d8':'CH9101','55db':'CH347','55dd':'CH347',
         '55da':'CH347','55de':'CH347','55df':'CH9104','55e7':'CH339',
         '7523':'CH340','5523':'CH341'}
    if key[0]=='1a86' and key[1] in wch:return wch[key[1]]
    match=re.search(r'(FT(?:232|2232|4232|231|230)|CH(?:34[0-9]|910[1-4])|CP210[1-9]|PL2303)',product.upper())
    if match:return match[1]
    ids={('0403','6001'):'FT232',('0403','6010'):'FT2232',('0403','6011'):'FT4232',
         ('0403','6014'):'FT232H',('0403','6015'):'FT-X',('10c4','ea60'):'CP210x',
         ('067b','2303'):'PL2303'}
    return ids.get(key,{'ch341':'CH34x','ch341-uart':'CH34x','ftdi_sio':'FTDI',
                        'cdc_acm':'CDC ACM','cp210x':'CP210x','pl2303':'PL2303'}.get(driver,'UART'))

def labels(devices):
    result={}
    used=set()
    def order(dev):
        return (not dev.startswith('ttyUSB'),int(re.search('[0-9]+$',dev)[0]))
    for dev in sorted(devices,key=order):
        idx=order(dev)[1]
        while idx in used:idx+=1
        used.add(idx)
        node=(Path('/sys/class/tty')/dev/'device').resolve()
        usb=next((p for p in node.parents if (p/'idVendor').exists()),node)
        chip=chip_name(read(usb/'idVendor'),read(usb/'idProduct'),read(usb/'product'),(node/'driver').resolve().name)
        result[dev]=f'usb{idx} {chip}'
    return result

def ports():
    # A modem exposes AT/diagnostic ttyUSB ports. Exclude the whole USB device.
    out=[]
    for f in sorted(Path('/sys/class/tty').glob('tty*')):
        if not re.fullmatch('tty(ACM|USB)[0-9]+',f.name):continue
        sysdev=(f/'device').resolve()
        if any(read(p/'idVendor').lower() in ('2c7c','05c6','1e0e') for p in sysdev.parents):continue
        if not os.path.exists('/dev/'+f.name):continue
        out.append(f.name)
    return out

def serial_text(raw):
    # Decode a whole line, including chunks split inside one character.
    for encoding in ('utf-8','gb2312'):
        try:return raw.decode(encoding)
        except UnicodeDecodeError:pass
    return raw.decode('gb18030','replace')

class Hub:
    def __init__(self):
        self.lock=threading.RLock()
        self.port=None
        self.log=False
        self.lines=collections.deque(maxlen=80)
        self.fragment=b''
        self.kernel=collections.deque(maxlen=180)
        self.notice_until=0
        self.cell_traffic=CellTraffic()
        self.rx=self.tx=0
        self.status={'net':{'name':'','address':'','gateway':'','speed':0,'up':False},
                     'cell':{'present':False,'online':False,'signal':None,'state':'unknown','bytes':None},
                     'otg':dict(enabled=False,state='starting',address='',peer='',mode='rndis'),
                     'card':{'status':'absent'},'update':{},'isp':{},'space_alert':0,'backups':[],'link':{},'probe':{},'throughput':{},'ping':'','notice':'','busy':'','ports':[],'labels':{}}
    def journal(self):
        while True:
            try:
                with subprocess.Popen(['journalctl','-b','-k','-f','-n','120','--no-pager','-o','short-monotonic'],
                                      stdout=subprocess.PIPE,text=True,errors='replace') as proc:
                    for line in proc.stdout:
                        line=re.sub(r'^\[\s*(\d+)\.\d+\]\s+\S+ kernel: ',r'[\1] ',line)
                        with self.lock:self.kernel.append(line.strip()[:256])
            except OSError:pass
            time.sleep(5)
    def devices(self):
        while True:
            for key,fn in [('otg',lambda:usbnet.status(run,read)),('card',disk.info),('backups',backups)]:
                try:val=fn()
                except (OSError,ValueError,KeyError,subprocess.SubprocessError):
                    val={'status':'blocked'} if key=='card' else dict(enabled=False,state='failed',address='',peer='',mode='rndis')
                with self.lock:
                    if key=='card' and val.get('token')!=self.status['card'].get('token'):
                        self.status['update']={}
                        self.status['isp']={}
                    self.status[key]=val
            with self.lock:
                if self.notice_until and not self.status['busy'] and time.monotonic()>self.notice_until:
                    self.status['notice']='';self.notice_until=0
            time.sleep(1.5)
    def poll(self):
        while True:
            for key,fn in [('ports',ports),('net',wired),('cell',modem)]:
                try:
                    val=fn()
                    if key=='net':link=netcheck.connected(val,run,read)
                    with self.lock:
                        if key=='net':self.status['link']=link
                        self.status[key]=val
                        if key=='ports':self.status['labels']=labels(val)
                except Exception as err:print('poll',key,type(err).__name__,flush=True)
            time.sleep(4)
    def close(self):
        if self.port:self.port.close()
        self.port=None
        self.log=False
    def serial_input(self,raw):
        if self.fragment:self.lines.pop()
        parts=(self.fragment+raw).replace(b'\r',b'\n').split(b'\n')
        for block in parts:
            if block:self.lines.append(serial_text(block)[:180])
        self.fragment=parts[-1] if len(parts[-1])<720 else b''
    def receive(self):
        while True:
            time.sleep(.05)
            with self.lock:
                if not self.port:continue
                try:
                    raw=self.port.read(4096)
                except OSError:
                    self.close()
                    self.status['notice']='串口已断开'
                    continue
                if not raw:continue
                self.rx+=len(raw)
                self.serial_input(raw)
                if self.log:
                    try:self.save(raw)
                    except OSError:
                        self.log=False
                        self.status['notice']='数据盘不可写，已停存日志'
    def save(self,raw):
        if not media()['log_ok']:raise OSError('TF unavailable')
        d=os.open(DATA/'logs',os.O_NOFOLLOW|os.O_DIRECTORY|os.O_RDONLY)
        try:
            if os.fstat(d).st_dev!=os.stat(DATA).st_dev or not os.path.ismount(DATA):raise OSError('removed')
            name=time.strftime('serial-%Y%m%d.bin')
            fd=os.open(name,os.O_WRONLY|os.O_APPEND|os.O_CREAT|os.O_NOFOLLOW|os.O_NONBLOCK,0o660,dir_fd=d)
            try:
                import stat
                if not stat.S_ISREG(os.fstat(fd).st_mode):raise OSError('not a regular file')
                if os.write(fd,raw)!=len(raw):raise OSError('incomplete write')
            finally:os.close(fd)
        finally:os.close(d)
    def work(self,op,*params):
        try:
            if op in ('isp-check','isp-write'):
                if op=='isp-check':
                    job,_=isp.inspect(DATA/'img-update',*params)
                    self.status['isp']=job
                    self.status['notice']='固件已读取，请确认型号'
                else:
                    try:
                        def progress(n):self.status['notice']=f'ISP   {n}%'
                        isp.program(DATA/'img-update',params[0],progress)
                        self.status['notice']='烧录校验完成，请复位目标板'
                    finally:self.status['isp']={}
            elif op in ('ping','speed'):
                slot='probe' if op=='ping' else 'throughput'
                host=params[0] if params else ('gateway' if op=='ping' else '')
                self.status[slot]={'phase':'处理中'}
                def progress(**values):
                    with self.lock:self.status[slot]={**self.status[slot],**values}
                try:
                    link=netcheck.connected(wired(),run,read)
                    self.status['link']=link
                    dev=netcheck.checked(link)
                    progress(device=dev,**({'target':netcheck.TARGETS.get(host,host)} if op=='ping' else {'server':netcheck.SERVERS.get(host or 'cloudflare',host)}))
                    def verify():
                        now=netcheck.connected(wired(),run,read)
                        if (now.get('name'),now.get('address'),now.get('up'))!=(dev,link['address'],True):
                            raise ValueError('网络已变化，请重试')
                    if op=='ping':
                        self.status['ping']=''
                        result=netcheck.ping(link,host)
                        verify()
                        phase='测试完成' if 'avg' in result else '未响应'
                        progress(phase=phase,**result)
                        self.status['ping']=result['avg']+' ms' if 'avg' in result else phase
                    else:
                        netcheck.speed(link,host,progress,verify)
                except ValueError as e:
                    progress(phase=str(e))
                except Exception:
                    progress(phase='请求失败，请检查设备和服务')
                self.status['notice']=self.status[slot]['phase']
            elif op in ('otg','mount','format','verify','upgrade','backup','timezone','timesync'):
                line='otg-'+params[0] if op=='otg' else ' '.join([op,*params])
                with socket.socket(socket.AF_UNIX) as c:
                    c.settimeout(901);c.connect('/run/tspi-control.sock')
                    c.sendall((line+'\n').encode())
                    result=c.makefile('rb').readline(256).decode().strip()
                if op=='verify':
                    found=re.fullmatch(r'OK (R[0-9.]+) ([a-f0-9]{64})',result)
                    if not found:raise ValueError('请检查固件和签名')
                    self.status['update']=dict(version=found[1],sha256=found[2])
                    if params:self.status['update']['backup']=params[0]
                    self.status['notice']='备份校验通过' if params else '固件校验通过'
                    return
                if op=='backup':
                    if result=='NOSPACE':
                        self.status['space_alert']=time.monotonic_ns()
                        raise ValueError('空间不足，已终止备份')
                    if result=='OK':
                        self.status['backups']=backups()
                        self.status['notice']='备份已保存并校验'
                        return
                if result!='OK':raise ValueError(result or '操作失败')
                if op=='timesync':
                    self.status['notice']='校时成功'
                    return
                if op=='timezone':
                    time.tzset()
                    self.status['notice']='本地时区已更新'
                    return
                if op=='upgrade':
                    self.status['notice']='重启更新中'
                    return
                if op=='otg':self.status['otg']=usbnet.status(run,read)
                else:self.status['card']=disk.info()
                self.status['notice']={'otg':'OTG 已关闭' if params[0]=='off' else 'OTG 已开启',
                                       'mount':'TF 卡已挂载','format':'格式化完成，已挂载'}[op]
            else:
                with socket.socket(socket.AF_UNIX) as c:
                    c.settimeout(38);c.connect('/run/tspi-cell.sock')
                    c.sendall((op+'\n').encode())
                    if c.recv(128).strip()!=b'OK':raise ValueError('EC20 操作未成功，请检查 SIM 和 APN')
                self.status['cell']=modem()
                self.status['notice']='蜂窝操作已完成'
        except isp.Error as e:self.status['notice']=str(e)
        except ValueError as e:
            if op=='timesync':self.status['notice']='校时失败，请检查网络'
            else:self.status['notice']='固件文件无效' if op.startswith('isp-') else str(e)
        except Exception:self.status['notice']='请检查文件、接线和下载模式' if op.startswith('isp-') else '请求失败，请检查设备和服务'
        finally:
            self.notice_until=time.monotonic()+8
            self.status['busy']=''
    def cmd(self,args):
        import serial
        op,*params=args
        with self.lock:
            if op=='logs':
                if params not in (['kernel'],['serial'],['kernel','panel'],['serial','panel']):raise ValueError('参数错误')
                return {'lines':list(self.kernel if params[0]=='kernel' else self.lines)}
            if op in ('otg','mount','format','verify','upgrade','backup','timezone','timesync'):
                if self.status['busy']:raise ValueError('已有操作正在运行')
                if op in ('verify','upgrade','backup'):
                    state=media()['state']
                    if state=='missing':raise ValueError('请先挂载 TF 卡')
                    if op=='verify' and params and (len(params)!=1 or params[0] not in self.status['backups']):
                        raise ValueError('参数错误')
                    if op=='backup':
                        if self.log:raise ValueError('请先停止记录')
                        if state!='mounted':raise ValueError('数据盘不可写')
                        if params not in (['system','SAVE'],['full','SAVE']):raise ValueError('参数错误')
                    if op=='upgrade':
                        if self.log:raise ValueError('请先停止记录')
                        if params!=[self.status['update'].get('sha256'),'APPLY']:raise ValueError('请重新校验固件')
                        if 'backup' in self.status['update']:params.append(self.status['update']['backup'])
                    self.status['update']={}
                elif op=='timesync':
                    if params:raise ValueError('参数错误')
                elif op=='timezone':
                    if len(params)!=1 or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_+/-]{0,63}',params[0]):raise ValueError('时区无效')
                elif op=='otg':
                    if params not in (['off'],['rndis'],['ncm']):raise ValueError('参数错误')
                else:
                    card=self.status['card']
                    if (not card.get(op) or params!=[card.get('token')]+(['ERASE'] if op=='format' else [])):
                        raise ValueError('请重新确认 TF 卡')
                    if op=='format' and self.log:raise ValueError('请先停止记录')
                self.status.update(busy=op,notice='校验中，请勿拔卡' if op in ('verify','upgrade') else '备份中，请勿拔卡' if op=='backup' else '正在校时' if op=='timesync' else '处理中')
                threading.Thread(target=self.work,args=(op,*params),daemon=True).start()
            elif op in ('ping','speed','up','down'):
                if self.status['busy']:raise ValueError('已有操作正在运行')
                if op in ('ping','speed'):
                    if len(params)>1:raise ValueError('参数错误')
                    if params:params=[netcheck.normalized(params[0])]
                elif not self.status['cell']['present'] or params!=['EC20']:raise ValueError('请先确认 EC20')
                self.status.update(busy=op,notice='处理中')
                threading.Thread(target=self.work,args=(op,*params),daemon=True).start()
            elif op in ('isp-check','isp-write'):
                if self.port or self.log:raise ValueError('请先关闭当前串口')
                if self.status['busy']:raise ValueError('已有操作正在运行')
                if media()['state']=='missing':raise ValueError('请先挂载 TF 卡')
                if op=='isp-check':
                    if len(params)!=2 or params[0] not in isp.CHIPS or params[1] not in ports():raise ValueError('参数错误')
                    self.status['isp']={}
                else:
                    job=self.status['isp']
                    if not job or params!=[job['token'],'BURN'] or job['port'] not in ports():raise ValueError('请重新校验固件')
                    params=[job]
                self.status.update(busy=op,notice='读取固件中' if op=='isp-check' else '连接下载模式中')
                threading.Thread(target=self.work,args=(op,*params),daemon=True).start()
            elif op=='open':
                if self.status['busy'] in ('isp-check','isp-write'):raise ValueError('已有操作正在运行')
                if len(params)!=2 or params[0] not in ports() or int(params[1]) not in BAUD:raise ValueError('串口或波特率无效')
                if self.port:raise ValueError('请先关闭当前串口')
                self.port=serial.Serial('/dev/'+params[0],int(params[1]),timeout=0,write_timeout=.4,exclusive=True)
                self.lines.clear();self.fragment=b'';self.rx=self.tx=0;self.status['notice']='串口已打开'
            elif op=='close':
                self.close();self.status['notice']='串口已关闭'
            elif op=='files':
                if len(params)!=1 or params[0] not in FOLDERS or media()['state']=='missing':raise ValueError('数据盘未挂载')
                path=DATA/params[0]
                fd=os.open(path,os.O_DIRECTORY|os.O_NOFOLLOW|os.O_RDONLY)
                try:
                    if os.fstat(fd).st_dev!=DATA.stat().st_dev:raise ValueError('目录错误')
                    with os.scandir(fd) as seq:
                        import itertools
                        return {'files':[dict(name=e.name,size=e.stat(follow_symlinks=False).st_size)
                            for e in itertools.islice((q for q in seq if q.is_file(follow_symlinks=False)),50)]}
                finally:os.close(fd)
            elif op in ('tx','hex'):
                if op=='hex' and len(params)==2:
                    if not self.port or Path(self.port.port).name!=params[1]:raise ValueError('串口已变化')
                    params=params[:1]
                if not self.port or len(params)!=1 or not 0<len(params[0])<=512:raise ValueError('请先连接串口并填写发送内容')
                payload=bytes.fromhex(params[0]) if op=='hex' else params[0].encode()
                if not payload:raise ValueError('不能发送空内容')
                self.tx+=self.port.write(payload)
                self.status['notice']='已发送'
            elif op=='log':
                if self.status['busy'] in ('format','upgrade','backup'):raise ValueError('请稍后操作')
                if params not in (['on'],['off']):raise ValueError('日志参数无效')
                if params==['on'] and not (self.port and media()['log_ok']):raise ValueError('请连接串口并检查数据盘')
                self.log=params==['on']
                self.status['notice']='正在记录' if self.log else '已停止记录'
            elif op not in ('status','panel'):raise ValueError('未知操作')
            d={**self.status,**stats()}
            d['cell']=self.cell_traffic.snapshot(d['cell'])
            if d['tf']['state']=='readonly':d['card']=dict(d['card'],format=False)
            if not d['tf']['log_ok']:self.log=False
            d['serial']=dict(port=Path(self.port.port).name if self.port else '',baud=self.port.baudrate if self.port else 115200,
                             rx=self.rx,tx=self.tx,log=self.log,lines=list(self.lines))
            return d
def panel(d):
    t,n,m,s=d['tf'],d['net'],d['cell'],d['serial']
    values=[d['clock'],n['address'],n['speed'],n['gateway'],d['ping'],d['busy'],t['state'],t['fs'],t['free']//1048576,
            t['total']//1048576,int(t['log_ok']),int(m['present']),int(m['online']),m['signal'] if m['signal'] is not None else '-',
            d['avail']//1048576,d['root_free']//1048576,d['uptime']//60,s['port'],s['baud'],s['rx'],s['tx'],int(s['log']),
            ','.join(d['ports']),d['notice'],int(n['up']),n['name'],d['kernel']]
    lines=s['lines'][-5:]
    values.extend(str(x)[:180] for x in lines)
    values.extend(['']*(5-len(lines)))
    u,k=d['otg'],d['card']
    values.extend([u['state'],u['address'],u['peer'],u['mode'],int(u['enabled']),
                   k['status'],k.get('device',''),k.get('fs',''),k.get('size',0)//1048576,
                   k.get('suffix',''),k.get('token',''),int(k.get('mount',False)),int(k.get('format',False))])
    values.extend([d['date'],int(d['synced']),d['update'].get('version',''),d['update'].get('sha256','')])
    values.append(','.join(d['labels'].get(dev,dev) for dev in d['ports'][:16]))
    values.extend([','.join(d['backups']),d['update'].get('backup',''),d['space_alert']])
    values.extend(d['isp'].get(k,'') for k in ('chip','port','name','size','token'))
    for key,fields in [('link',('name','address','gateway')),
                       ('probe',('device','target','ip','min','avg','max','mdev','loss','received','phase')),
                       ('throughput',('device','server','down','up','phase'))]:
        values.extend(d[key].get(k,'') for k in fields)
    values.extend(m.get(k) if m.get(k) is not None else '' for k in
                  ('interface','rx_bytes','tx_bytes','bytes','rx_bps','tx_bps'))
    return '\n'.join(re.sub(r'[\x00-\x1f\x7f]',' ',str(v))[:512] for v in values)+'\n'
hub=Hub()
class Request(socketserver.StreamRequestHandler):
    def handle(self):
        self.request.settimeout(2)
        packet=self.rfile.readline(4096)
        if not packet.endswith(b'\n'):return
        try:
            args=json.loads(packet)
            if not isinstance(args,list) or not 1<=len(args)<=3 or not all(isinstance(x,str) for x in args):raise ValueError('参数错误')
            data=hub.cmd(args)
            if args[0]=='panel':reply=panel(data)
            elif args[0]=='logs' and len(args)==3 and args[2]=='panel':
                reply='\n'.join(re.sub(r'[\x00-\x1f\x7f]',' ',x) for x in data['lines'])
            else:reply=json.dumps(data,ensure_ascii=False)
        except Exception as e:
            message=str(e) if type(e) is ValueError and str(e)[:1] and not str(e)[:1].isascii() else '设备不可用或参数无效'
            hub.status['notice']=message
            reply=json.dumps({'error':message},ensure_ascii=False)
        self.wfile.write(reply.encode()+b'\n')
class LocalServer(socketserver.ThreadingUnixStreamServer):
    daemon_threads=True
def serve():
    os.umask(0o007)
    Path(SOCKET).unlink(missing_ok=True)
    with LocalServer(SOCKET,Request) as server:
        os.chmod(SOCKET,0o660)
        for f in (hub.poll,hub.receive,hub.devices,hub.journal):threading.Thread(target=f,daemon=True).start()
        server.serve_forever()
if __name__=='__main__':
    if sys.argv[1:]==['--ec20-port']:
        port=ec20().get('primary-port','')
        if re.fullmatch(r'(?:cdc-wdm|ttyUSB|wwan)[0-9]+',port):
            print(port)
    elif len(sys.argv)==1:
        serve()
    else:
        raise SystemExit(2)
