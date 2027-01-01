#!/usr/bin/python3
"""Root helper for fixed verbs from the tspi group. No shell or caller-supplied paths."""
import re
import subprocess
import sys
from pathlib import Path
import disk
import upgrade

def execute(line):
    if line in ('otg-off','otg-rndis','otg-ncm'):
        unit='tspi-otg.service'
        def service(op):
            subprocess.run(['systemctl',op,unit],check=True,stdout=sys.stderr,timeout=25)
        service('stop')
        if line!='otg-off':
            folder=Path('/var/lib/tspi-otg')
            folder.mkdir(exist_ok=True)
            (folder/'mode').write_text(line[4:]+'\n')
            service('start')
    elif line=='verify':
        return upgrade.request()
    elif re.fullmatch('upgrade [a-f0-9]{64} APPLY',line):
        return upgrade.request(line.split()[1])
    elif re.fullmatch(r'mount [a-f0-9]{24}|format [a-f0-9]{24} ERASE',line):
        disk.manage(*line.split()[:2])
    else:
        raise ValueError('拒绝请求')

if __name__=='__main__':
    try:
        line=sys.stdin.readline(96)
        if not line.endswith('\n'):raise ValueError('拒绝请求')
        print(execute(line[:-1]) or 'OK')
    except ValueError as error:
        print(error,file=sys.stderr)
        print(str(error) if not str(error).isascii() else '操作失败')
    except Exception as error:
        print(error,file=sys.stderr)
        print('操作失败，请检查设备')
