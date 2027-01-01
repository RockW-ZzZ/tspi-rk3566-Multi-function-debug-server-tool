#!/usr/bin/python3
"""Engine HTTP transport via the local Docker socket. The Cockpit caller requires admin."""
import http.client,json,os,re,socket,sys,urllib.parse

class UnixHTTP(http.client.HTTPConnection):
    def connect(self):
        self.sock=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect('/run/docker.sock')

def request(method,path,body=None,timeout=20,limit=2**20):
    if method not in ('GET','POST','PUT','DELETE','HEAD','PATCH') or not re.fullmatch('/[!-~]*',path):
        raise ValueError('Invalid request')
    data=json.dumps(body,separators=(',',':')).encode() if body is not None else None
    http=UnixHTTP('localhost',timeout=timeout)
    try:
        http.request(method,path,data,{'Content-Type':'application/json','Connection':'close'})
        r=http.getresponse()
        b=r.read(limit+1)
        if len(b)>limit:raise ValueError('Response too large')
        if r.getheader('Content-Type','').startswith('application/vnd.docker.raw-stream'):
            pieces=[]
            while len(b)>=8 and b[:1] in (b'\x01',b'\x02') and b[1:4]==b'\x00'*3:
                n=int.from_bytes(b[4:8],'big')
                pieces.append(b[8:8+n]);b=b[8+n:]
            b=b''.join(pieces)+b
        value=b.decode('utf8','replace')
        try:value=json.loads(value)
        except ValueError:pass
        return {'status':r.status,'data':value}
    finally:http.close()

def panel(cmd):
    # This reduced entry point is used only by the physical panel.
    def get(path,method='GET'):
        r=request(method,path)
        if r['status']>=400:raise OSError()
        return r['data']
    if cmd!='list':
        action,cid=cmd.split()
        if action not in ('start','stop','restart','logs') or not re.fullmatch('[0-9a-f]{64}',cid):raise ValueError()
        path='/containers/'+cid+'/'+action
        if action=='logs':
            text=get(path+'?stdout=1&stderr=1&tail=30')
            return 'logs\n'+'\n'.join(''.join(c for c in line if c.isprintable())[:240] for line in str(text).splitlines()[-30:])
        get(path,'POST')
    ver=get('/version')['Version']
    rows=get('/containers/json?all=1')
    out=['ok',ver,str(len(rows)),str(sum(r['State']=='running' for r in rows))]
    for r in sorted(rows,key=lambda v:v['Id'])[:128]:
        fields=[r['Id'],r['State'],(r['Names'] or [r['Id'][:12]])[0].lstrip('/'),r['Image']]
        out.append('\t'.join(''.join(c for c in f if c.isprintable())[:160] for f in fields))
    return '\n'.join(out)

if __name__=='__main__':
    # Never reachable through the panel command parser. Cockpit supplies the elevated process.
    if os.geteuid()!=0:sys.exit('Administrator access required')
    args=json.load(sys.stdin)
    print(json.dumps(request(args['method'],args['path'],args.get('body'),timeout=180,limit=8<<20)))
