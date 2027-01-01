#!/usr/bin/python3
"""Root helper for fixed verbs from the tspi group. No shell or caller-supplied paths."""
import re
import subprocess
import sys
import time
from pathlib import Path
import disk
import upgrade

def sync_stamp():
    try:return Path('/run/systemd/timesync/synchronized').stat().st_mtime_ns
    except FileNotFoundError:return None

def sync_now():
    # A previous NTP success can leave a marker. Require a fresh reply.
    before=sync_stamp()
    subprocess.run(['systemctl','restart','systemd-timesyncd.service'],
                   check=True,timeout=10,stdout=sys.stderr)
    for _ in range(100):
        stamp=sync_stamp()
        if stamp is not None and stamp!=before:return 'OK'
        time.sleep(0.25)
    return '校时失败，请检查网络'

def execute(line):
    if re.fullmatch(r'docker (?:list|(?:start|stop|restart|logs) [0-9a-f]{64})',line):
        import engine
        return engine.panel(line[7:])
    if line=='timesync':return sync_now()
    if re.fullmatch(r'timezone [A-Za-z][A-Za-z0-9_+/-]{0,63}',line):
        from zoneinfo import ZoneInfo
        zone=line.split()[1]
        if any(part in ('','posix','right') for part in zone.split('/')):raise ValueError('时区无效')
        ZoneInfo(zone)
        subprocess.run(['timedatectl','set-timezone',zone],check=True,timeout=10)
    elif line in ('otg-off','otg-rndis','otg-ncm'):
        unit='tspi-otg.service'
        def service(op):
            subprocess.run(['systemctl',op,unit],check=True,stdout=sys.stderr,timeout=25)
        service('stop')
        if line!='otg-off':
            folder=Path('/var/lib/tspi-otg')
            folder.mkdir(exist_ok=True)
            (folder/'mode').write_text(line[4:]+'\n')
            service('start')
    elif re.fullmatch(r'backup (system|full) SAVE',line):
        import backup
        return backup.create(line.split()[1])
    elif re.fullmatch(r'verify( '+upgrade.BACKUP+')?',line):
        return upgrade.request(name=line.split()[-1] if ' ' in line else 'update')
    elif re.fullmatch(r'upgrade [a-f0-9]{64} APPLY( '+upgrade.BACKUP+')?',line):
        args=line.split()
        return upgrade.request(args[1],args[3] if len(args)==4 else 'update')
    elif re.fullmatch(r'usb-eject [a-f0-9]{20}',line):
        import usbdrive
        usbdrive.eject(line.split()[1])
    elif re.fullmatch(r'mount [a-f0-9]{24}|format [a-f0-9]{24} ERASE',line):
        disk.manage(*line.split()[:2])
    else:
        raise ValueError('拒绝请求')

if __name__=='__main__':
    try:
        line=sys.stdin.readline(160)
        if not line.endswith('\n'):raise ValueError('拒绝请求')
        print(execute(line[:-1]) or 'OK')
    except OSError as error:
        print(error,file=sys.stderr)
        print('NOSPACE' if error.errno in (28,27) else '操作失败，请检查设备')
    except ValueError as error:
        print(error,file=sys.stderr)
        print(str(error) if not str(error).isascii() else '操作失败')
    except Exception as error:
        print(error,file=sys.stderr)
        print('操作失败，请检查设备')
