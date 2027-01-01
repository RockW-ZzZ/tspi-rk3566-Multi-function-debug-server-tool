#!/bin/bash
# Execute in a new network and mount namespace, never touch host services.
set -euo pipefail
W=$(realpath "$PWD")
P=$(realpath "$(dirname "$0")/../../..")
[[ $W == "$P"/temp/tspi-terminal-* && -e root/etc/tspi-release ]]
[[ "$(readlink /proc/self/ns/mnt)" != "$(readlink /proc/1/ns/mnt)" ]]
sh "$P/firmware/tspi-terminal/tests/recovery.sh" "$P/firmware/tspi-terminal/linux/recovery-transfer"
mount -t proc proc root/proc
mount -t tmpfs tmpfs root/run
mount -t tmpfs tmpfs root/tmp
mount -t tmpfs tmpfs root/sys
for net in 20-gmac 30-wired 05-tspi-otg;do
 grep -qx 'RequiredForOnline=no' "root/etc/systemd/network/$net.network"
done
mkdir -p root/sys/class/{net,tty}
mkdir -p root/run/{tspi,sshd}
chown 999:999 root/run/tspi
chmod 750 root/run/tspi
chroot root /usr/bin/systemd-analyze verify --man=no tspi-work.socket tspi-work.service tspi-core.service tspi-panel.service tspi-cell.socket tspi-disk.service tspi-control.socket tspi-control@check.service tspi-otg.service tspi-update-clear.service smbd.service systemd-timesyncd.service cockpit.socket 2>logs/units.log
chroot --userspec=tspi:tspi root /usr/bin/python3 -B /usr/local/libexec/tspi/hub.py >logs/core.log 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || :; wait "$pid" || :' EXIT
for i in {1..40};do [ -S root/run/tspi/core.sock ] && break;sleep .2;done
ctl(){ chroot --userspec=nas --groups=999 root /usr/local/bin/tspi-ctl "$@"; }
ctl status >logs/server-before.json
chroot --userspec=tspi:tspi root /bin/sh -c 'cd /tmp && /usr/local/bin/tspi-ui --render'
mkdir -p frames
cp root/tmp/*.rgb frames/
ctl status >logs/server-after.json
ctl open ttyUSB999 115200 >logs/no-port.json
ctl log on >logs/no-tf.json
ctl up EC20 >logs/no-sim.json
ctl format 0123456789abcdef01234567 ERASE >logs/no-format.json
ctl mount 0123456789abcdef01234567 >logs/no-mount.json
ctl otg invalid >logs/bad-otg.json
python3 - <<'PY'
import json
for f in ('server-before','server-after'):
 s=json.load(open('logs/'+f+'.json'))
 assert s['tf']['state']=='missing' and not s['tf']['log_ok'] and not s['cell']['online']
 assert not s['serial']['port']
for f in ('no-port','no-tf','no-sim','no-format','no-mount','bad-otg'):
 assert 'error' in json.load(open('logs/'+f+'.json'))
PY
kill -0 "$pid"
echo 'Broker Web client before and after LVGL exit: OK'
