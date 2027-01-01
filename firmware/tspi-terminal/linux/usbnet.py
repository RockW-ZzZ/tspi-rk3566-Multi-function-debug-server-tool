"""Actual USB link addresses and networkd DHCP server leases, for both UIs."""
import ipaddress
import json
import time
from pathlib import Path

IFACE='otg0'

def lease(reply,now):
    for family,client,addr,gateway,mac,expires in json.loads(reply)['data']:
        if family==2 and expires>now:
            return str(ipaddress.IPv4Address(bytes(addr)))
    return ''

def status(run,read):
    iface=Path('/sys/class/net')/IFACE
    mode=read('/var/lib/tspi-otg/mode','rndis')
    out=dict(enabled=iface.exists(),state='off',mode=mode,address='',peer='')
    if not out['enabled']:
        state=run('systemctl','show','tspi-otg.service','-p','ActiveState','--value',timeout=1)
        out['state']={'failed':'failed','activating':'starting'}.get(state,'off')
        return out
    out['state']='starting'
    result=run('ip','-j','-4','addr','show','dev',IFACE,default='[]')
    out['address']=next((a['local'] for i in json.loads(result) for a in i['addr_info']
                         if a['family']=='inet' and a['scope']=='global'),'')
    if not out['address']:return out
    out['state']='unplugged'
    if read(iface/'carrier')!='1':return out
    out['state']='waiting'
    idx=read(iface/'ifindex')
    # sd_bus_path_encode escapes the first numeric character, e.g. 12 -> _312.
    reply=run('busctl','--json=short','get-property','org.freedesktop.network1',
              '/org/freedesktop/network1/link/_3'+idx,'org.freedesktop.network1.DHCPServer',
              'Leases',timeout=1)
    if reply:
        try:out['peer']=lease(reply,time.clock_gettime_ns(time.CLOCK_BOOTTIME)//1000)
        except (KeyError,ValueError,TypeError):pass
    if out['peer']:out['state']='connected'
    return out
