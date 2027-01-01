#!/usr/bin/python3
"""Only manage the TSPI gadget. Never displace another function on the UDC."""
import hashlib
import sys
import time
from pathlib import Path

G = Path('/sys/kernel/config/usb_gadget/tspi')
C = G/'configs/c.1'
MODE = Path('/var/lib/tspi-otg/mode')
UDCS = Path('/sys/class/udc')


def put(path, value):
    path.write_text(value + '\n', encoding='ascii')


def stop():
    if not G.exists():
        return
    if (G/'UDC').read_text().strip():
        put(G/'UDC', '')
    for link in (G/'os_desc/c.1', C/'net'):
        link.unlink(missing_ok=True)
    for path in (C/'strings/0x409', C, G/'functions/rndis.usb0',
                 G/'functions/ncm.usb0', G/'strings/0x409', G):
        if path.exists():
            path.rmdir()


def start():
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
    put(G/'UDC', controllers[0].name)
    if not Path('/sys/class/net/otg0').exists():
        raise RuntimeError('USB interface was not registered')
    put(MODE, mode)


if __name__ == '__main__':
    if sys.argv[1:] == ['stop']:
        stop()
    elif sys.argv[1:] == ['start']:
        try:
            start()
        except Exception:
            stop()
            raise
    else:
        raise SystemExit(2)
