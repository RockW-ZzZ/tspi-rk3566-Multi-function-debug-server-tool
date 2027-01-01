"""Single-target ICMP measurements and bounded throughput tests on one selected interface."""
import ipaddress,json,re,subprocess

TARGETS={'google':'www.google.com','baidu':'www.baidu.com','aliyun':'www.aliyun.com','github':'github.com'}
# Public internet test endpoints. Every optional server is in mainland China.
SERVERS={'cloudflare':'speed.cloudflare.com','shanghai':'speedtest1.online.sh.cn',
         'kunshan':'speedtest.dukekunshan.edu.cn','nanjing':'speed.nuaa.edu.cn'}

def normalized(text):
    text=text.strip().rstrip('.').lower()
    try:
        ip=ipaddress.ip_address(text)
    except ValueError:
        if (not text or len(text)>253 or re.fullmatch('[0-9.]+',text) or
            any(not re.fullmatch('[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',s) for s in text.split('.'))):
            raise ValueError('请检查 IP 或域名')
        return text
    if ip.is_multicast or ip.is_unspecified or ip.is_loopback or '%' in text or str(ip)=='255.255.255.255':
        raise ValueError('请检查 IP 或域名')
    return str(ip)

def choose(eth,wireless):
    if eth.get('up'):return eth
    return next((w for w in wireless if w.get('up') and w.get('address')),eth)

def connected(eth,run,read):
    if eth.get('up'):return eth.copy()
    devices=json.loads(run('ip','-j','-4','address',default='[]'))
    routes=json.loads(run('ip','-j','-4','route','show','default',default='[]'))
    wifi=[]
    for dev in devices:
        name=dev['ifname']
        if not re.fullmatch(r'wl[\w]+',name):continue
        addr=next((a['local'] for a in dev.get('addr_info',[]) if a.get('family')=='inet'),'')
        gw=next((r.get('gateway','') for r in routes if r.get('dev')==name),'')
        wifi.append(dict(name=name,address=addr,gateway=gw,up=read('/sys/class/net/'+name+'/carrier')=='1',speed=0))
    return choose(eth,wifi).copy()

def checked(link):
    if not link.get('up') or not link.get('address') or not re.fullmatch(r'eth\d+|en\w+|wl\w+',link.get('name','')):
        raise ValueError('请连接网线或 Wi-Fi')
    return link['name']

def query(argv,timeout=8,data=None):
    try:
        return subprocess.run(argv,timeout=timeout,input=data,stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL,env={'PATH':'/usr/bin:/usr/sbin:/bin','LC_ALL':'C'})
    except (OSError,subprocess.TimeoutExpired):
        raise ValueError('测试超时或服务不可用')

def resolve(link,name):
    dev=checked(link)
    name=normalized(name)
    try:return str(ipaddress.ip_address(name))
    except ValueError:pass
    r=query(['resolvectl','-i',dev,'-p','dns','-4','--legend=no','query',name])
    if not r.returncode:
        for token in r.stdout.decode(errors='replace').split():
            try:ip=ipaddress.IPv4Address(token)
            except ValueError:continue
            return normalized(str(ip))
    raise ValueError('域名解析失败')

def ping(link,host):
    dev=checked(link)
    if host=='gateway':
        host=link['gateway']
        if not host:raise ValueError('没有可用网关')
    name=TARGETS.get(host,host)
    ip=resolve(link,name)
    report=query(['ping','-6' if ':' in ip else '-4','-I',dev,'-n','-c','5','-i','0.4','-W','2',ip],9)
    result=parse_ping(report.stdout.decode(errors='replace'))
    return dict(target=name,ip=ip,**result)

def parse_ping(data):
    stat=re.search(r'(\d+) packets transmitted, (\d+) received,.*?([\d.]+)% packet loss',data)
    if not stat or int(stat[1])!=5:raise ValueError('无法发送 Ping')
    result=dict(loss=stat[3]+'%',received=stat[2]+'/5')
    times=re.search(r' = ([0-9.]+)/([0-9.]+)/([0-9.]+)/([0-9.]+) ms',data)
    if times:
        result.update(dict(zip(('min','avg','max','mdev'),[f'{float(x):.2f}' for x in times.groups()])))
    return result

def internet(link,ip,down,host='speed.cloudflare.com'):
    # A short initial transfer avoids timing out on slow uplinks. Cap the two rounds at 12 MiB.
    if host!='speed.cloudflare.com' and down:
        # Allow a partial timed download only when the response is real test data.
        duration,amount=transfer(link,ip,True,host,4<<20)
        return f'{amount*8/duration/1e6:.2f}'
    size=(512 if down else 128)<<10
    elapsed,amount=transfer(link,ip,down,host,size)
    if elapsed<1.4:
        extra=min(size*(15 if down else 31),int(size*3/elapsed))
        elapsed+=transfer(link,ip,down,host,extra)[0]
        amount+=extra
    return f'{amount*8/elapsed/1e6:.2f}'

def transfer(link,ip,down,host,amount):
    regional=host!=SERVERS['cloudflare']
    form=False
    if host==SERVERS['nanjing']:
        port='80'
        path='/backend/garbage.php?ckSize=4' if down else '/backend/empty.php'
        mime='application/octet-stream'
    elif regional:
        port='8080'
        path='/speedtest/random1000x1000.jpg' if down else '/speedtest/upload.php'
        mime='image/jpeg'
        form=True
    else:
        port='443'
        path='/__down?bytes='+str(amount) if down else '/__up'
    url=('http://' if port=='80' else 'https://')+host+':'+port+path
    args=['curl','-q','-4','-fsS','--noproxy','*','--interface','if!'+checked(link),
          '--resolve',host+':'+port+':'+ip,'--connect-timeout','8','--max-time','15' if down and regional else '30',
          '--output','/dev/null','--write-out','%{http_code} %{local_ip} %{size_download} %{size_upload} %{time_pretransfer} %{time_total} %{content_type}']
    data=None
    if not down:
        content='application/x-www-form-urlencoded' if form else 'application/octet-stream'
        args+=['-H','Content-Type: '+content,'--data-binary','@-']
        data=b'content='+b'0'*(amount-8) if form else bytes(amount)
    r=query(args+[url],34,data)
    cols=r.stdout.decode(errors='replace').split()
    timed=regional and down and r.returncode==28
    if (r.returncode and not timed) or len(cols)<6 or cols[0] not in ('200','204') or cols[1]!=link['address']:
        raise ValueError('公网测速失败，请重试')
    duration=float(cols[5])-float(cols[4])
    if regional and down:
        size=int(cols[2])
        if (duration<=0 or size<32768 or size>amount or len(cols)<7 or not cols[6].startswith(mime)
            or (not timed and not form and size!=amount)):
            raise ValueError('测速数据不完整')
        return duration,size
    if int(cols[2 if down else 3])!=amount or duration<=0:raise ValueError('测速数据不完整')
    return duration,amount

def lan(link,ip,down):
    # The shipped iperf3 3.9 supports source binding. Also require a direct route on that NIC.
    dev=checked(link)
    if ':' in ip:raise ValueError('局域网测速需要 IPv4')
    route=query(['ip','-j','-4','route','get',ip,'from',link['address']])
    rows=[] if route.returncode else json.loads(route.stdout)
    if not rows or rows[0].get('dev')!=dev or 'gateway' in rows[0]:raise ValueError('请使用同网段测速服务器')
    args=['iperf3','-4','-J','-t','5','--connect-timeout','3500','-c',ip,'-B',link['address']]
    r=query(args+(['-R'] if down else []),13)
    try:rate=json.loads(r.stdout)['end']['sum_received']['bits_per_second']
    except (KeyError,ValueError,TypeError):raise ValueError('请检查 iperf3 服务')
    if r.returncode or not rate:raise ValueError('请检查 iperf3 服务')
    return f'{rate/1e6:.2f}'

def speed(link,target,update,verify):
    target=target or 'cloudflare'
    local=target not in SERVERS
    host=SERVERS.get(target,target)
    ip=resolve(link,host)
    for down in (True,False):
        verify()
        update(phase='正在下载' if down else '正在上传',server=host)
        rate=lan(link,ip,down) if local else internet(link,ip,down,host)
        verify()
        update(**{'down' if down else 'up':rate})
    update(phase='测速完成')
