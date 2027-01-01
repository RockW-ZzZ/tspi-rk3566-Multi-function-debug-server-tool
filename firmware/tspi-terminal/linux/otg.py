#!/usr/bin/python3
"""Only manage the TSPI gadget. Never displace another function on the UDC."""
import grp
import hashlib
import os
import stat
import subprocess
import sys
import time
from pathlib import Path

G = Path('/sys/kernel/config/usb_gadget/tspi')
C = G/'configs/c.1'
MODE = Path('/var/lib/tspi-otg/mode')
UDCS = Path('/sys/class/udc')


def put(path, value):
    path.write_text(value + '\n', encoding='ascii')


# Standard boot keyboard, eight-byte input and a one-byte LED output report.
KEYBOARD=bytes.fromhex("""
05 01 09 06 a1 01 05 07 19 e0 29 e7 15 00 25 01 75 01 95 08 81 02
95 01 75 08 81 01 95 05 75 01 05 08 19 01 29 05 91 02 95 01 75 03 91 01
95 06 75 08 15 00 25 65 05 07 19 00 29 65 81 00 c0
""")
# Relative mouse with three buttons and vertical wheel. No absolute touch coordinates.
MOUSE=bytes.fromhex("""
05 01 09 02 a1 01 09 01 a1 00 05 09 19 01 29 03 15 00 25 01 95 03
75 01 81 02 95 01 75 05 81 01 05 01 09 30 09 31 09 38 15 81 25 7f
75 08 95 03 81 06 c0 c0
""")
HID={'keyboard':(1,1,8,KEYBOARD),'mouse':(0,0,4,MOUSE)}
RUNTIME=Path('/run/tspi-hid')


def setup_inputs():
    if not Path('/sys/module/usb_f_hid').is_dir():
        subprocess.run(['modprobe','usb_f_hid'],check=True,timeout=3)
    for name,(subclass,protocol,length,desc) in HID.items():
        function=G/('functions/hid.'+name)
        function.mkdir()
        for field,value in [('subclass',subclass),('protocol',protocol),('no_out_endpoint',1),('report_length',length)]:
            put(function/field,str(value))
        (function/'report_desc').write_bytes(desc)
        (C/name).symlink_to(function)


def expose_inputs():
    gid=grp.getgrnam('tspi-display').gr_gid
    RUNTIME.mkdir(mode=0o750,exist_ok=True)
    os.chown(RUNTIME,0,gid)
    for name in HID:
        major,minor=map(int,(G/('functions/hid.'+name)/'dev').read_text().split(':'))
        device=Path('/dev/hidg'+str(minor))
        for _ in range(40):
            if device.exists():break
            time.sleep(.025)
        st=device.lstat()
        if not stat.S_ISCHR(st.st_mode) or st.st_rdev!=os.makedev(major,minor):
            raise RuntimeError('Unexpected HID node')
        os.chown(device,0,gid)
        device.chmod(0o620)
        (RUNTIME/name).symlink_to(device)
    (RUNTIME/'state').symlink_to(UDCS/(G/'UDC').read_text().strip()/'state')


def release():
    """Best-effort all-up reports on panel stop, including an unexpected exit."""
    for name,(_,_,length,_) in HID.items():
        try:
            fd=os.open(RUNTIME/name,os.O_WRONLY|os.O_NONBLOCK)
            try:
                for _ in range(5):
                    try:
                        os.write(fd,bytes(length))
                        break
                    except BlockingIOError:
                        time.sleep(.02)
            finally:
                os.close(fd)
        except OSError:
            pass


def stop():
    for name in (*HID,'state'):
        (RUNTIME/name).unlink(missing_ok=True)
    if not G.exists():
        return
    if (G/'UDC').read_text().strip():
        put(G/'UDC', '')
    for link in (G/'os_desc/c.1', C/'mouse', C/'keyboard', C/'net'):
        link.unlink(missing_ok=True)
    for path in (C/'strings/0x409', C, G/'functions/rndis.usb0',
                 G/'functions/ncm.usb0', G/'functions/hid.mouse', G/'functions/hid.keyboard', G/'strings/0x409', G):
        if path.exists():
            path.rmdir()


def configure(with_hid):
    mode = MODE.read_text().strip() if MODE.exists() else 'rndis'
    if mode not in ('rndis', 'ncm'):
        raise ValueError('Unknown USB protocol')
    stop()
    for _ in range(50):
        controllers = list(UDCS.glob('*'))
        if controllers:
            break
        time.sleep(.2)
    if len(controllers) != 1 or Path('/sys/class/net/otg0').exists():
        raise RuntimeError('Expected a unique UDC and an unused otg0')
    machine = Path('/etc/machine-id').read_text().strip()
    if not machine:
        raise RuntimeError('Missing machine identity')
    serial = hashlib.sha256(('tspi-otg/' + machine).encode()).hexdigest()[:16]
    suffix = ':'.join(serial[i:i+2] for i in range(0, 10, 2))
    G.mkdir()
    # Linux Ethernet gadget IDs. Use distinct identities for Windows driver caching.
    for key, value in dict(idVendor='0x0525', idProduct='0xa4a2' if mode=='rndis' else '0xa4a1',
                           bcdUSB='0x0200', bcdDevice='0x0120', bDeviceClass='0xEF',
                           bDeviceSubClass='0x02', bDeviceProtocol='0x01').items():
        put(G/key, value)
    strings = G/'strings/0x409'
    strings.mkdir()
    put(strings/'serialnumber', serial)
    put(strings/'manufacturer', 'TaiShan Pi')
    put(strings/'product', 'TaiShan Pi USB Ethernet ' + mode.upper())
    C.mkdir()
    (C/'strings/0x409').mkdir()
    put(C/'strings/0x409/configuration', mode.upper())
    put(C/'MaxPower', '500')
    f = G/('functions/' + mode + '.usb0')
    f.mkdir()
    put(f/'ifname', 'otg%d')
    put(f/'host_addr', '02:' + suffix)
    put(f/'dev_addr', '06:' + suffix)
    if mode == 'rndis':
        for key,value in [('class','0xef'), ('subclass','0x04'), ('protocol','0x01')]:
            put(f/key, value)
        put(G/'os_desc/use', '1')
        put(G/'os_desc/b_vendor_code', '0xcd')
        put(G/'os_desc/qw_sign', 'MSFT100')
        desc = f/'os_desc/interface.rndis'
        # Fixed-width IDs must not contain newlines.
        (desc/'compatible_id').write_bytes(b'RNDIS')
        (desc/'sub_compatible_id').write_bytes(b'5162001')
        (G/'os_desc/c.1').symlink_to(C)
    (C/'net').symlink_to(f)
    # Keep the network interfaces first so their Windows interface number is stable.
    if with_hid:setup_inputs()
    put(G/'UDC', controllers[0].name)
    if with_hid:expose_inputs()
    if not Path('/sys/class/net/otg0').exists():
        raise RuntimeError('USB interface was not registered')
    put(MODE, mode)


def start():
    if not (MODE.parent/'network-only').exists():
        try:
            configure(True)
            return
        except Exception as error:
            print('USB HID unavailable, retrying Ethernet alone:',error,file=sys.stderr)
    configure(False)


if __name__ == '__main__':
    if sys.argv[1:] == ['release']:
        release()
    elif sys.argv[1:] == ['stop']:
        stop()
    elif sys.argv[1:] == ['start']:
        try:
            start()
        except Exception:
            stop()
            raise
    else:
        raise SystemExit(2)
