#!/usr/bin/python3
"""Local Modbus RTU master, frame viewer and slave. No network listener."""
import json
import math
import re
import socket
import struct
import threading
import time
import serial

FORMATS={'int16':'h','uint16':'H','int32':'i','uint32':'I','float':'f','long':'q','double':'d'}
FUNCTIONS=(3,4,6,16)

def packet(pdu):
    crc=0xffff
    for octet in pdu:
        crc^=octet
        for _ in range(8):
            crc=(crc>>1)^(0xa001 if crc&1 else 0)
    return pdu+struct.pack('<H',crc)

def checked(frame):
    if not 4<=len(frame)<=256:raise ValueError('length')
    if packet(frame[:-2])!=frame:raise ValueError('crc')
    return frame[:-2]

def width(dtype):
    if dtype not in FORMATS:raise ValueError('type')
    return struct.calcsize('>'+FORMATS[dtype])//2

def reorder(data,order):
    if order not in range(4):raise ValueError('order')
    words=[data[i:i+2] for i in range(0,len(data),2)]
    if order&2:words.reverse()
    return b''.join(w[::-1] if order&1 else w for w in words)

def encode(text,dtype,order):
    width(dtype)
    fmt=FORMATS[dtype]
    data=bytearray()
    try:
        for token in text.split(','):
            token=token.strip()
            if fmt in ('f','d'):
                n=float(token)
                if not math.isfinite(n):raise ValueError()
            else:
                n=int(token,16 if token.lower().startswith(('0x','-0x')) else 10)
            data.extend(reorder(struct.pack('>'+fmt,n),order))
    except (struct.error,ValueError,OverflowError):
        raise ValueError('value') from None
    return bytes(data)

def decode(data,dtype,order):
    size=2*width(dtype)
    if not data or len(data)%size:raise ValueError('alignment')
    values=[]
    for off in range(0,len(data),size):
        raw=reorder(data[off:off+size],order)
        value=struct.unpack('>'+FORMATS[dtype],raw)[0]
        values.append(format(value,'.9g' if dtype=='float' else '.17g') if isinstance(value,float) else str(value))
    return values

def limits(fc,reg,count):
    if fc not in FUNCTIONS:raise ValueError('function')
    if not 1<=count<={3:125,4:125,6:1,16:123}[fc]:raise ValueError('quantity')
    if reg<0 or reg+count>65536:raise ValueError('address')

def request(unit,fc,reg,count,kind,order,values):
    if not 0<=unit<=247 or (not unit and fc in (3,4)):raise ValueError('unit')
    limits(fc,reg,count)
    if count%width(kind):raise ValueError('alignment')
    buf=struct.pack('>BBH',unit,fc,reg)
    if fc in (3,4):return packet(buf+struct.pack('>H',count))
    data=encode(values,kind,order)
    if len(data)!=2*count:raise ValueError('mismatch')
    return packet(buf+(data if fc==6 else struct.pack('>HB',count,len(data))+data))

def reply(tx,rx,kind,order):
    pdu=checked(rx)
    if pdu[0]!=tx[0]:raise ValueError('unit')
    if pdu[1]==(tx[1]|128) and len(pdu)==3:raise ValueError('exception %02X'%pdu[2])
    if pdu[1]!=tx[1]:raise ValueError('function')
    if tx[1] in (3,4):
        length=2*int.from_bytes(tx[4:6],'big')
        if len(pdu)!=3+length or pdu[2]!=length:raise ValueError('length')
        return decode(pdu[3:],kind,order)
    if pdu!=tx[:6]:raise ValueError('echo')
    return decode(tx[4:6] if tx[1]==6 else tx[7:-2],kind,order)

def parse(frame,kind,order):
    pdu=checked(frame)
    unit,fc=pdu[:2]
    if unit>247 or (unit==0 and fc not in (6,16)):raise ValueError('unit')
    if fc&128 and len(pdu)==3:raise ValueError('exception %02X'%pdu[2])
    if fc not in FUNCTIONS:raise ValueError('function')
    if fc in (3,4) and len(pdu)>=5 and pdu[2]==len(pdu)-3 and pdu[2]%2==0:
        limits(fc,0,pdu[2]//2)
        return unit,fc,None,decode(pdu[3:],kind,order)
    if len(pdu)<6:raise ValueError('length')
    reg,count=struct.unpack('>HH',pdu[2:6])
    limits(fc,reg,1 if fc==6 else count)
    if fc==6 and len(pdu)==6:return unit,fc,reg,decode(pdu[4:],kind,order)
    if len(pdu)==6: return unit,fc,reg,['N = %d'%count]
    if fc!=16 or pdu[6]!=2*count or len(pdu)!=7+2*count:raise ValueError('length')
    return unit,fc,reg,decode(pdu[7:],kind,order)

class Registers:
    def __init__(self):
        self.holding=bytearray(131072)
        self.inputs=bytearray(131072)
    def bank(self,fc):
        return self.inputs if fc==4 else self.holding
    def serve(self,frame,unit):
        pdu=checked(frame)
        dest,fc=pdu[:2]
        if dest not in (0,unit) or (dest==0 and fc not in (6,16)):return None
        def error(code):
            return packet(bytes((dest,fc|128,code))) if dest else None
        if fc not in FUNCTIONS:return error(1)
        if len(pdu)<6 or (fc!=16 and len(pdu)!=6):return error(3)
        reg,count=struct.unpack('>HH',pdu[2:6])
        if fc==6:count=1
        try:limits(fc,reg,count)
        except ValueError as e:return error(2 if str(e)=='address' else 3)
        if fc==16 and (len(pdu)!=7+2*count or pdu[6]!=2*count):return error(3)
        window=slice(2*reg,2*(reg+count))
        if fc in (3,4):
            return packet(bytes((unit,fc,count*2))+self.bank(fc)[window])
        self.holding[window]=pdu[4:6] if fc==6 else pdu[7:]
        return packet(pdu[:6]) if dest else None

def receive(port,wait):
    # Wait for a frame start, then an RTU silent interval. Read full USB bursts.
    deadline=time.monotonic()+wait
    gap=max(.00175,3.5*11/port.baudrate)
    data=bytearray()
    while len(data)<=256:
        left=deadline-time.monotonic()
        if left<=0:break
        port.timeout=min(gap if data else left,left)
        chunk=port.read(max(1,min(port.in_waiting,257-len(data))))
        if not chunk:break
        if not data:deadline=time.monotonic()+.15+257*11/port.baudrate
        data.extend(chunk)
    return bytes(data)

def connect(dev,baud,mode):
    from hub import ports,BAUD
    if dev not in ports() or baud not in BAUD or mode not in ('N1','N2','O1','E1'):
        raise ValueError('port')
    return serial.Serial('/dev/'+dev,baud,bytesize=8,parity=mode[0],stopbits=int(mode[1]),
                         timeout=.1,write_timeout=1,exclusive=True)

class Service:
    def __init__(self):
        self.bank=Registers()
        self.lock=threading.RLock()
        self.stop=threading.Event()
        self.running=False
        self.busy=False
        self.state='idle'
        self.count=self.bad=0
        self.tx=self.rx=b''
        self.values=[]
        self.details=''
        self.dev=''
    def describe(self,unit,fc,reg,kind,values):
        self.details=f'ID {unit}   FC {fc:02X}   {kind}'+(f'   @{reg}' if reg is not None else '')
        self.values=values
    def master(self,port,tx,kind,order):
        try:
            with port:
                port.reset_input_buffer()
                time.sleep(max(.00175,38.5/port.baudrate))
                if port.write(tx)!=len(tx):raise OSError()
                port.flush()
                if tx[0]==0:
                    self.state='broadcast'
                    return
                rx=receive(port,1.5)
                with self.lock:
                    self.rx=rx
                    if not rx:raise ValueError('timeout')
                    values=reply(tx,rx,kind,order)
                    self.describe(tx[0],tx[1],int.from_bytes(tx[2:4],'big'),kind,values)
                    self.state='ok'
        except ValueError as e:self.state=str(e)
        except OSError:self.state='port'
        finally:
            with self.lock:self.busy=False
    def simulate(self,port,unit):
        try:
            with port:
                while not self.stop.is_set():
                    frame=receive(port,.12)
                    if not frame or frame[0] not in (0,unit):continue
                    with self.lock:
                        self.rx=frame
                        try:self.tx=self.bank.serve(frame,unit) or b''
                        except ValueError:
                            self.bad+=1
                            self.tx=b''
                            continue
                        if self.tx:
                            port.write(self.tx)
                            port.flush()
                        self.count+=1
        except (OSError,ValueError):self.state='port'
        finally:
            with self.lock:
                self.running=False
                if self.state in ('listening','stopping'):self.state='stopped'
    def web(self,job):
        """Cockpit uses the same serial owner as LVGL. Polling and parsing are read-only."""
        with self.lock:
            def report(**fields):
                result=dict(state=self.state,active=self.running,busy=self.busy,
                            port=self.dev if self.busy or self.running else '',
                            details=self.details,values=self.values,tx=self.tx.hex(' ').upper(),
                            rx=self.rx.hex(' ').upper(),received=self.count,bad=self.bad)
                result.update(fields)
                return result
            def number(key):
                val=job.get(key)
                if type(val) is not int:raise ValueError('invalid')
                return val
            try:
                if not isinstance(job,dict):raise ValueError('invalid')
                op=job.get('op')
                if op=='status':return report()
                if op=='stop':
                    self.handle('stop')
                    return report()
                if op not in ('read','write','parse','slave','seed','peek'):raise ValueError('invalid')
                kind=job.get('kind')
                if not isinstance(kind,str):raise ValueError('type')
                order=number('order')
                if order not in range(2 if width(kind)==1 else 4):raise ValueError('order')
                payload=job.get('data','')
                if not isinstance(payload,str) or not payload.isascii() or len(payload)>2048:
                    raise ValueError('value')
                if op=='parse':
                    try:raw=bytes.fromhex(payload)
                    except ValueError:raise ValueError('invalid') from None
                    try:
                        unit,fc,reg,values=parse(raw,kind,order)
                        info=f'ID {unit}   FC {fc:02X}   {kind}'+(f'   @{reg}' if reg is not None else '')
                        return report(state='ok',tx='',rx=raw.hex(' ').upper(),values=values,details=info)
                    except ValueError as e:
                        return report(state=str(e),tx='',rx=raw.hex(' ').upper(),values=[],details='')
                unit,fc,reg,count=map(number,('unit','fc','reg','count'))
                if not 1<=unit<=247 and not (unit==0 and op=='write'):raise ValueError('unit')
                limits(fc,reg,count)
                if count%width(kind):raise ValueError('alignment')
                if op=='peek':
                    data=self.bank.bank(fc)[reg*2:(reg+count)*2]
                    return report(state='listening' if self.running else 'ok',
                                  details=f'FC {fc:02X}   {kind}   @{reg}',values=decode(data,kind,order))
                if self.busy or (self.running and op!='seed'):raise ValueError('occupied')
                if op=='seed':
                    dev,baud,mode='-',9600,'N1'
                else:
                    dev,mode,baud=job.get('dev'),job.get('mode'),number('baud')
                    if (not isinstance(dev,str) or not re.fullmatch(r'tty(?:USB|ACM)[0-9]+',dev)
                            or mode not in ('N1','N2','O1','E1')):raise ValueError('port')
                if op=='write' and job.get('confirm')!=('broadcast' if unit==0 else 'write'):
                    raise ValueError('confirm')
                if op in ('seed','write'):
                    if not payload or re.search(r'[^0-9a-fA-FxX,+.\- ]',payload):raise ValueError('value')
                else:payload='-'
                self.handle(f'{op} {dev} {baud} {mode} {unit} {fc} {reg} {count} {kind} {order} {payload}')
                return report()
            except ValueError as e:
                return report(state=str(e),details='',values=[],tx='',rx='')

    def handle(self,cmd):
        with self.lock:
            try:
                if cmd=='stop':
                    if self.running:
                        self.stop.set()
                        self.state='stopping'
                elif cmd!='status' and not self.busy:
                    op,dev,baud,mode,unit,fc,reg,count,dtype,order,raw=cmd.split(' ',10)
                    baud,unit,fc,reg,count,order=map(int,(baud,unit,fc,reg,count,order))
                    if order not in range(4):raise ValueError('order')
                    if op not in ('peek','seed') and self.running:raise ValueError('occupied')
                    if op not in ('peek','seed') or not self.running:
                        self.tx=self.rx=b''
                        self.values=[]
                        self.details=''
                    if op=='parse':
                        self.rx=bytes.fromhex(raw)
                        u,f,r,values=parse(self.rx,dtype,order)
                        self.describe(u,f,r,dtype,values)
                        self.state='ok'
                    elif op in ('seed','peek'):
                        limits(fc,reg,count)
                        bank=self.bank.bank(fc)
                        where=slice(2*reg,2*(reg+count))
                        if count%width(dtype):raise ValueError('alignment')
                        if op=='seed':
                            data=encode(raw,dtype,order)
                            if len(data)!=2*count:raise ValueError('mismatch')
                            bank[where]=data
                        self.describe(unit,fc,reg,dtype,decode(bank[where],dtype,order))
                        self.state='listening' if self.running else 'ok'
                    elif op=='slave':
                        if not 1<=unit<=247:raise ValueError('unit')
                        port=connect(dev,baud,mode)
                        self.dev=f'{dev} {baud} 8{mode} ID {unit}'
                        self.running=True
                        self.count=self.bad=0
                        self.rx=self.tx=b''
                        self.stop.clear()
                        self.state='listening'
                        threading.Thread(target=self.simulate,args=(port,unit),daemon=True).start()
                    elif op in ('read','write'):
                        if (op=='read')!=(fc in (3,4)):raise ValueError('function')
                        tx=request(unit,fc,reg,count,dtype,order,raw)
                        port=connect(dev,baud,mode)
                        self.dev=dev
                        self.busy=True
                        self.state='waiting'
                        self.rx=b''
                        self.tx=tx
                        self.describe(unit,fc,reg,dtype,[])
                        threading.Thread(target=self.master,args=(port,tx,dtype,order),daemon=True).start()
                    else:raise ValueError('invalid')
            except ValueError as e:
                self.values=[]
                self.details=''
                self.state=str(e) if re.fullmatch('[a-z]+|exception [0-9A-F]{2}',str(e)) else 'invalid'
            except OSError:
                self.state='port'
                self.values=[]
                self.details=''
            return '\n'.join([self.state,str(int(self.running)),str(int(self.busy)),self.dev,
                            self.details,self.tx.hex(' ').upper(),self.rx.hex(' ').upper(),
                            f'RX {self.count}   CRC/ERR {self.bad}']+self.values)+'\n'

def main():
    server=socket.socket(fileno=3)
    engine=Service()
    while True:
        client,_=server.accept()
        with client:
            client.settimeout(.5)
            try:
                raw=client.makefile('rb').readline(8192)
                if raw.startswith(b'web ') and raw.endswith(b'\n'):
                    result=engine.web(json.loads(raw[4:]))
                    client.sendall(json.dumps(result,separators=(',',':')).encode())
                elif raw.endswith(b'\n'):
                    client.sendall(engine.handle(raw[:-1].decode('ascii')).encode('ascii'))
            except (ValueError,RecursionError,OSError):pass

if __name__=='__main__':main()
