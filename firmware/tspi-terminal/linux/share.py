#!/usr/bin/python3
"""Issue a per-device Samba PIN on first boot or one-time migration."""
import os,secrets,subprocess,sys,grp
from pathlib import Path
from hub import media

def provision(reset=False):
    path=Path('/var/lib/tspi-smb/initial-password')
    path.parent.mkdir(mode=0o700,exist_ok=True)
    gid=grp.getgrnam('tspi-display').gr_gid
    os.chown(path.parent,0,gid)
    os.chmod(path.parent,0o750)
    migrated=path.with_name('pin8-v1')
    if not reset and migrated.is_file() and subprocess.run(['pdbedit','-L','-u','nas'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0:
        if path.exists():
            os.chown(path,0,gid)
            os.chmod(path,0o640)
        return
    os.umask(0o077)
    password=f'{secrets.randbelow(100_000_000):08d}'
    tmp=path.with_suffix('.new')
    try:
        tmp.write_text(password+'\n')
        os.chown(tmp,0,gid)
        os.chmod(tmp,0o640)
        subprocess.run(['smbpasswd','-s','-a','nas'],input=(password+'\n')*2,text=True,check=True)
        tmp.replace(path)
        # The marker is independent of the saved password. A later manual
        # password change or removal of the display file must survive reboots.
        migrated.touch(mode=0o600,exist_ok=True)
    finally:
        tmp.unlink(missing_ok=True)

if __name__=='__main__':
    if sys.argv[1:]==['init']:provision()
    elif sys.argv[1:]==['reset']:provision(True)
    elif sys.argv[1:]==['check']:raise SystemExit(0 if media()['state'] in ('mounted','readonly') else 1)
    else:raise SystemExit(2)
