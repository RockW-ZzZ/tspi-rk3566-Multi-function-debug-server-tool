#!/bin/bash
# Execute in a new network and mount namespace, never touch host services.
set -euo pipefail
W=$(realpath "$PWD")
P=$(realpath "$(dirname "$0")/../../..")
[[ $W == "$P"/temp/tspi-terminal-* && -e root/etc/tspi-release ]]
[[ "$(readlink /proc/self/ns/mnt)" != "$(readlink /proc/1/ns/mnt)" ]]
sh "$P/firmware/tspi-terminal/tests/recovery.sh" "$P/firmware/tspi-terminal/linux/recovery-transfer"
test -s root/usr/lib/modules/6.1.141/extra/usb_f_hid.ko
test -x root/usr/local/libexec/tspi/otg.py
test -s root/usr/share/mobile-broadband-provider-info/serviceproviders.xml
test -x root/usr/sbin/ethtool
test -x root/usr/bin/Xvfb
test -x root/usr/bin/xvfb-run
test -s root/usr/share/cockpit/tspi/modbus.js
grep -qx 'SocketGroup=tspi' root/etc/systemd/system/tspi-modbus.socket
grep -qx 'SocketMode=0660' root/etc/systemd/system/tspi-modbus.socket
test -s root/usr/share/cockpit/tspi/agent.js
test -x root/usr/local/bin/opencode
test -x root/usr/local/bin/codex
test -x root/usr/local/libexec/tspi/codex-0.180.0/codex-resources/bwrap
test ! -e root/home/nas/.local/state/tspi-agent
test ! -e root/home/nas/.local/share/opencode
test ! -e root/home/nas/.codex
test -x root/usr/bin/ffmpeg
test -x root/usr/bin/pdftoppm
test -x root/usr/local/libexec/tspi/opencode-bin
test -s root/usr/local/libexec/tspi/ledger.py
for file in infer model.int8.onnx tokens.txt libonnxruntime.so libsherpa-onnx-c-api.so;do
 test -s "root/usr/local/share/tspi/speech/$file"
done
test -s root/usr/local/libexec/tspi/balances.py
test -s root/usr/local/libexec/tspi/cloud_asr.py
test -L root/etc/systemd/system/sockets.target.wants/tspi-asr.socket
test -s root/usr/local/share/fonts/tspi/PlangothicP1-Regular.ttf
for feature in browser modbus agent voice; do
 test -L "root/etc/systemd/system/sockets.target.wants/tspi-$feature.socket"
 test -x "root/usr/local/libexec/tspi/$feature.py"
done
test -d root/home/nas/Downloads/Browser
grep -q '^gir1.2-webkit2-4.0' root/etc/tspi-packages.tsv
test -x root/usr/local/libexec/tspi-ethernet
test -L root/etc/systemd/system/multi-user.target.wants/tspi-ethernet.service
mount -t proc proc root/proc
mount -t tmpfs tmpfs root/run
mount -t tmpfs tmpfs root/tmp
mount -t tmpfs tmpfs root/sys
for net in 20-gmac 30-wired 05-tspi-otg;do
 grep -qx 'RequiredForOnline=no' "root/etc/systemd/network/$net.network"
done
mkdir -p root/sys/class/{net,tty}
# Exercise both temperature labels when rendering inside the isolated sysfs fixture.
mkdir -p root/sys/class/thermal/thermal_zone{0,1} root/sys/class/devfreq/fde60000.gpu
printf '12@200000000Hz\n' > root/sys/class/devfreq/fde60000.gpu/load
printf 'soc-thermal\n' > root/sys/class/thermal/thermal_zone0/type
printf '51250\n' > root/sys/class/thermal/thermal_zone0/temp
printf 'gpu-thermal\n' > root/sys/class/thermal/thermal_zone1/type
printf '46111\n' > root/sys/class/thermal/thermal_zone1/temp
mkdir -p root/run/{tspi,sshd}
chown 999:999 root/run/tspi
chmod 750 root/run/tspi
chroot root /usr/bin/systemd-analyze verify --man=no tspi-asr.socket tspi-asr.service tspi-voice.socket tspi-voice.service tspi-agent.socket tspi-agent.service tspi-browser.socket tspi-browser.service tspi-modbus.socket tspi-modbus.service tspi-ethernet.service tailscaled.service tspi-network.service tspi-network.socket tspi-work.socket tspi-work.service tspi-usb@sda1.service tspi-core.service tspi-panel.service tspi-cell.socket tspi-disk.service tspi-control.socket tspi-control@check.service tspi-otg.service tspi-update-clear.service smbd.service systemd-timesyncd.service cockpit.socket 2>logs/units.log
chroot --userspec=tspi:tspi root /usr/bin/python3 -B /usr/local/libexec/tspi/hub.py >logs/core.log 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || :; wait "$pid" || :' EXIT
for i in {1..40};do [ -S root/run/tspi/core.sock ] && break;sleep .2;done
ctl(){ chroot --userspec=nas --groups=999 root /usr/local/bin/tspi-ctl "$@"; }
chroot --userspec=tspi:tspi root /usr/bin/python3 -B - <<'PY'
import sys,pyte,dbus,shutil
assert all(shutil.which(cmd) for cmd in ('resolvectl','iperf3','curl','ping','tailscale'))
sys.path.insert(0,'/usr/local/libexec/tspi')
from workbench import resize_grid
s=pyte.Screen(80,20)
stream=pyte.Stream(s)
stream.feed('first\r\nsecond\r\n$ ')
resize_grid(s,54,6)
assert s.cursor.y==2 and s.display[0].startswith('first')
stream.feed('a\r\nb\r\nc\r\nd\r\ne')
resize_grid(s,54,5)
assert s.cursor.y==4 and s.display[4].startswith('e')
resize_grid(s,90,19)
assert s.display[4].startswith('e')
print('Terminal resizing OK')
PY
test ! -e root/etc/systemd/system/multi-user.target.wants/tailscaled.service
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
