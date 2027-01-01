"""Panel-only connection manager. No passwords in argv, replies, logs or application files."""
import hashlib,pwd,re,socket,struct,threading,time

NM='org.freedesktop.NetworkManager'
BASE='/org/freedesktop/NetworkManager'
WLAN='802-11-wireless'
SEC=WLAN+'-security'
PROPS='org.freedesktop.DBus.Properties'

def security(ap):
    flags=int(ap['RsnFlags'])|int(ap['WpaFlags'])
    if flags&0x100:return 'WPA-PSK'
    if flags&0x400:return 'SAE'
    if not flags and not int(ap['Flags'])&1:return 'OPEN'
    return 'OTHER'

def validate(mode,key,saved):
    if not key and saved:return
    if mode=='OPEN' and not key:return
    if mode not in ('WPA-PSK','SAE'):raise ValueError('不支持此加密方式')
    if mode=='WPA-PSK' and re.fullmatch('[0-9a-fA-F]{64}',key):return
    if not 1<=len(key)<=63 or (mode=='WPA-PSK' and len(key)<8) or not key.isprintable():
        raise ValueError('请检查密码长度')

def public_rows(found):
    rows=[]
    for ap in sorted(found.values(),key=lambda a:(not a['active'],-a['strength'])):
        name=''.join(c if c.isprintable() else '?' for c in ap['ssid'].decode('utf8','replace'))
        rows.append('\t'.join([ap['token'],name,str(ap['strength']),ap['mode'],
                               str(int(bool(ap['saved']))),str(int(ap['active']))]))
    return rows[:100]

class Manager:
    def __init__(self):
        import dbus
        self.dbus=dbus
        self.bus=dbus.SystemBus(private=True)
        self.nm=self.interface(BASE,NM)
        self.dev=self.nm.GetDeviceByIpIface('wlan0')
        self.wifi=self.interface(self.dev,NM+'.Device.Wireless')
    def interface(self,path,name):
        return self.dbus.Interface(self.bus.get_object(NM,path,introspect=False),name)
    def prop(self,path,kind,name):
        return self.interface(path,PROPS).Get(NM+'.'+kind,name)
    def scan(self):
        last=self.prop(self.dev,'Device.Wireless','LastScan')
        try:self.wifi.RequestScan(self.dbus.Dictionary({},signature='sv'))
        except self.dbus.DBusException:return
        for _ in range(18):
            time.sleep(.3)
            if self.prop(self.dev,'Device.Wireless','LastScan')!=last:break
    def discover(self):
        saved={}
        for path in self.interface(BASE+'/Settings',NM+'.Settings').ListConnections():
            try:cfg=self.interface(path,NM+'.Settings.Connection').GetSettings()
            except self.dbus.DBusException:continue
            if WLAN not in cfg:continue
            mode=cfg.get(SEC,{}).get('key-mgmt','none')
            kind={'wpa-psk':'WPA-PSK','sae':'SAE'}.get(mode,'OTHER' if SEC in cfg else 'OPEN')
            saved.setdefault((bytes(cfg[WLAN]['ssid']),kind),path)
        current=self.prop(self.dev,'Device.Wireless','ActiveAccessPoint')
        found={}
        for path in self.wifi.GetAllAccessPoints():
            try:ap=self.interface(path,PROPS).GetAll(NM+'.AccessPoint')
            except self.dbus.DBusException:continue
            ssid=bytes(ap['Ssid'])
            if not ssid:continue
            mode=security(ap)
            token=hashlib.sha256(ssid+b'\0'+mode.encode()).hexdigest()[:24]
            row=dict(token=token,ssid=ssid,mode=mode,active=path==current,path=path,
                     strength=int(ap['Strength']),saved=saved.get((ssid,mode)))
            if token not in found or (row['active'],row['strength'])>(found[token]['active'],found[token]['strength']):
                found[token]=row
        return found
    def join(self,ap,key):
        if ap['active']:return
        mode=ap['mode']
        validate(mode,key,ap['saved'])
        prev=self.prop(self.dev,'Device','ActiveConnection')
        old=self.prop(prev,'Connection.Active','Connection') if prev!='/' else None
        new=None
        try:
            if ap['saved'] and not key:
                active=self.nm.ActivateConnection(ap['saved'],self.dev,ap['path'])
            else:
                d=self.dbus
                config={'connection':{'type':WLAN,'autoconnect':True},
                        WLAN:{'ssid':d.ByteArray(ap['ssid']),'mode':'infrastructure'}}
                if mode!='OPEN':
                    config[SEC]={'key-mgmt':'sae' if mode=='SAE' else 'wpa-psk','psk':key}
                new,active,_=self.nm.AddAndActivateConnection2(d.Dictionary(config,signature='sa{sv}'),
                    self.dev,ap['path'],d.Dictionary({'persist':'memory'},signature='sv'))
            for _ in range(60):
                time.sleep(.5)
                state=int(self.prop(active,'Connection.Active','State'))
                if state==2:
                    if new:self.interface(new,NM+'.Settings.Connection').Save()
                    return
                if state>=3:break
            raise RuntimeError()
        except Exception:
            if new:
                try:self.interface(new,NM+'.Settings.Connection').Delete()
                except Exception:pass
            if old:
                try:self.nm.ActivateConnection(old,self.dev,self.dbus.ObjectPath('/'))
                except Exception:pass
            raise ValueError('连接失败，请检查密码和信号')

class Wifi:
    def __init__(self):
        self.rows=[]
        self.phase=''
        self.busy=False
        self.last=0
        self.polling=False
        self.pending=None
        self.lock=threading.Lock()
    def update(self,op,token,key):
        result=''
        try:
            m=Manager()
            try:
                if op=='scan':m.scan()
                if op=='join':
                    ap=m.discover().get(token)
                    if not ap:raise ValueError('网络已变化，请重试')
                    m.join(ap,key)
                    result='已连接'
                rows=public_rows(m.discover())
                with self.lock:self.rows=rows
            finally:m.bus.close()
        except ValueError as e:result=str(e)
        except Exception:result='无线网卡不可用'
        with self.lock:
            if op!='list' or result or self.phase in ('无线网卡不可用','已连接'):self.phase=result
            self.busy=self.polling=False
            self.last=time.monotonic()
            if self.pending:
                args,self.pending=self.pending,None
                self.busy=True
                self.phase='正在扫描' if args[0]=='scan' else '正在连接'
                threading.Thread(target=self.update,args=args,daemon=True).start()
    def handle(self,request):
        op,token,key='list','',''
        if request=='wifi scan':op='scan'
        elif request!='wifi list':
            match=re.fullmatch(r'wifi join ([0-9a-f]{24}) (-|(?:[0-9a-f]{2}){1,64})',request)
            if not match:raise ValueError()
            op='join'
            token=match[1]
            if match[2]!='-':key=bytes.fromhex(match[2]).decode('ascii')
        with self.lock:
            if self.polling and op!='list' and not self.pending:self.pending=(op,token,key)
            if not self.busy and (op!='list' or time.monotonic()-self.last>5):
                self.busy=True
                self.polling=op=='list'
                if op!='list':self.phase='正在扫描' if op=='scan' else '正在连接'
                threading.Thread(target=self.update,args=(op,token,key),daemon=True).start()
            return '\n'.join([self.phase,str(int(self.busy and self.phase in ('正在扫描','正在连接'))),*self.rows])

def serve():
    listener=socket.socket(fileno=3)
    from tailnet import Mesh
    mesh=Mesh()
    wifi=Wifi()
    uid=pwd.getpwnam('tspi').pw_uid
    while True:
        with listener.accept()[0] as conn:
            conn.settimeout(.5)
            peer=struct.unpack('3i',conn.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))[1]
            if peer not in (0,uid):continue
            try:
                line=conn.makefile('rb').readline(200)
                if not line.endswith(b'\n'):continue
                if line.startswith(b'mesh '):reply=mesh.handle(line[5:-1].decode('ascii'))
                elif peer==uid:reply=wifi.handle(line[:-1].decode('ascii'))
                else:continue
                conn.sendall(reply.encode())
            except (ValueError,OSError):pass
            finally:line=None

if __name__=='__main__':serve()
