#!/usr/bin/python3
"""Issue a unique Samba credential once, never expose an unmounted /data."""
import os,secrets,subprocess,sys,grp
from pathlib import Path
from hub import media

def provision(reset=False):
    path=Path('/var/lib/tspi-smb/initial-password')
    path.parent.mkdir(mode=0o700,exist_ok=True)
    gid=grp.getgrnam('tspi-display').gr_gid
    os.chown(path.parent,0,gid)
    os.chmod(path.parent,0o750)
    if not reset and subprocess.run(['pdbedit','-L','-u','nas'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0:
        if path.exists():
            os.chown(path,0,gid)
            os.chmod(path,0o640)
        return
    os.umask(0o077)
    alphabet='23456789abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ'
    password=''.join(secrets.choice(alphabet) for _ in range(14))
    tmp=path.with_suffix('.new')
    tmp.write_text(password+'\n')
    subprocess.run(['smbpasswd','-s','-a','nas'],input=(password+'\n')*2,text=True,check=True)
    os.chown(tmp,0,gid)
    os.chmod(tmp,0o640)
    tmp.replace(path)

if __name__=='__main__':
    if sys.argv[1:]==['init']:provision()
    elif sys.argv[1:]==['reset']:provision(True)
    elif sys.argv[1:]==['check']:raise SystemExit(0 if media()['state'] in ('mounted','readonly') else 1)
    else:raise SystemExit(2)
