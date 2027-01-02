#!/bin/bash
set -euo pipefail
X=$(dirname "$(realpath "$0")")
P=$(realpath "$X/../..")
W=${W:-$P/temp/tspi-terminal-2204-r1}
cd "$W"
[[ $(realpath .) == "$P"/temp/tspi-terminal-* && ! -L root && -e root/etc/nas-packages.tsv ]]
export TMPDIR=$W/tmp
W="$W" bash "$X/hid-module.sh"
W="$W" bash "$X/isp-deps.sh"
W="$W" bash "$X/desktop-deps.sh"
W="$W" bash "$X/agent-deps.sh"
W="$W" bash "$X/voice-deps.sh"
W="$W" bash "$X/tailscale-deps.sh"
sudo -n bash -se -- "$X" <<'ROOT'
set -euo pipefail
x=$1
test "$(realpath root)" = "$PWD/root"
test ! -e root/etc/ssh/ssh_host_rsa_key
test -d sdk/output/kernel-modules/lib/modules/6.1.141
if [[ ! -e ./original-modules && -d root/usr/lib/modules/6.1.141 ]]; then mv root/usr/lib/modules/6.1.141 ./original-modules;fi
cp -a sdk/output/kernel-modules/lib/modules/. root/usr/lib/modules/
install -Dm644 hid-module/usb_f_hid.ko root/usr/lib/modules/6.1.141/extra/usb_f_hid.ko
depmod -b "$PWD/root" 6.1.141
install -dm755 root/usr/local/libexec/tspi
install -m755 "$x"/linux/{hub,browser,modbus,disk,otg,usbnet,control,share,backup,isp,upgrade,workbench,workfiles,viewer,agent,ledger,voice,cloud_asr,balances,usbdrive,engine,netcheck,wireless,tailnet}.py root/usr/local/libexec/tspi/
install -Dm644 "$x/linux/90-tspi-usb.rules" root/etc/udev/rules.d/90-tspi-usb.rules
install -m644 "$x/linux/update-public.key.txt" root/usr/local/libexec/tspi/
install -Dm644 "$x/linux/80-tspi-time.conf" root/etc/systemd/timesyncd.conf.d/80-tspi-time.conf
install -Dm644 "$x/linux/smbd-override.conf" root/etc/systemd/system/smbd.service.d/tspi.conf
install -m644 "$x"/linux/05-tspi-otg.{network,link} root/etc/systemd/network/
install -m755 "$x"/linux/tspi-{cell,panel,ethernet} root/usr/local/libexec/
install -m755 "$x/linux/tspi-ctl" root/usr/local/bin/
install -m755 arm/tspi_ui root/usr/local/bin/tspi-ui
aarch64-linux-gnu-strip root/usr/local/bin/tspi-ui
install -dm755 root/usr/share/cockpit/tspi root/data
install -m644 "$x"/web/* root/usr/share/cockpit/tspi/
install -Dm644 "$x/licenses/DejaVu.txt" root/usr/share/doc/tspi/DejaVu.txt
install -Dm644 "$x/licenses/opencode-LICENSE.txt" root/usr/share/doc/tspi/opencode-LICENSE.txt
install -m644 "$x"/licenses/codex-{LICENSE,NOTICE}.txt root/usr/share/doc/tspi/
ln -sfn ../libexec/tspi/agent.py root/usr/local/bin/opencode
install -m644 "$x"/units/* root/etc/systemd/system/
install -Dm600 "$x/linux/tspi-ec20.nmconnection" root/etc/NetworkManager/system-connections/tspi-ec20.nmconnection
install -Dm644 "$x/../git-nas/web-lan.conf" root/etc/systemd/system/cockpit.socket.d/lan.conf
install -Dm644 "$x/../git-nas/cockpit.conf" root/etc/cockpit/cockpit.conf
sed -i 's/RK3566 NAS/TaiShan Pi Terminal/' root/etc/cockpit/cockpit.conf
sed -i 's/^Driver=qmi_wwan .*/Driver=qmi_wwan cdc_mbim cdc_ether cdc_ncm rndis_host/' root/etc/systemd/network/10-nas-modem.network
for file in root/etc/systemd/network/{20-gmac,30-wired}.network; do
 # With only Wi-Fi or a modem, networkd otherwise reports offline to timesyncd.
 if ! grep -qxF '[Link]' "$file"; then printf '\n[Link]\nRequiredForOnline=no\n' >>"$file"; fi
 grep -qx 'RequiredForOnline=no' "$file"
 sed -i '/^LinkLocalAddressing=/d;/^\[Network\]/a LinkLocalAddressing=yes' "$file"
done
printf 'tspi-terminal\n' > root/etc/hostname
sed -i 's/rk3566-nas/tspi-terminal/g' root/etc/hosts
sed -i 's/RK3566-NAS/TSPI-TERM/g' root/etc/samba/smb.conf
sed -i '/^# TSPI TF share/,$d' root/etc/samba/smb.conf
echo '# TSPI TF share' >>root/etc/samba/smb.conf
cat "$x/linux/tspi-smb.conf" >>root/etc/samba/smb.conf
printf 'bcmdhd\n' >root/etc/modules-load.d/nas-peripherals.conf
if ! grep -q '^account .*pam_succeed_if.so user = nas' root/etc/pam.d/cockpit;then
 sed -i '1a account required pam_succeed_if.so user = nas' root/etc/pam.d/cockpit
fi
chroot root /bin/bash -se <<'INSIDE'
export LC_ALL=C
getent group tspi >/dev/null || groupadd --system tspi
getent group tspi-display >/dev/null || groupadd --system tspi-display
getent passwd tspi >/dev/null || useradd -r -g tspi -G dialout,video,input -M -d /nonexistent -s /usr/sbin/nologin tspi
usermod -aG tspi nas
getent group tspi-browser >/dev/null || groupadd --system tspi-browser
getent passwd tspi-browser >/dev/null || useradd --system --home-dir /var/lib/tspi-browser -M -s /usr/sbin/nologin -g tspi-browser tspi-browser
test ! -L /home/nas/Downloads
if [ ! -d /home/nas/Downloads ];then install -d -o nas -g nas -m750 /home/nas/Downloads;fi
test ! -L /home/nas/Downloads/Browser
if [ ! -d /home/nas/Downloads/Browser ];then install -d -m2770 -o tspi-browser -g nas /home/nas/Downloads/Browser;fi
install -d -o tspi-browser -g tspi-browser -m700 /var/lib/tspi-browser
install -d -o tspi-browser -g tspi-browser -m700 /var/lib/tspi-browser/Downloads
systemctl enable tspi-browser.socket tspi-modbus.socket tspi-agent.socket tspi-voice.socket tspi-asr.socket
systemctl disable nas-bt.service
systemctl enable ssh systemd-networkd systemd-resolved NetworkManager.service ModemManager.service avahi-daemon.service cockpit.socket tspi-disk.service tspi-core.service tspi-cell.socket tspi-panel.service
systemctl enable tspi-ethernet.service tspi-network.socket tspi-work.socket tspi-control.socket tspi-otg.service
systemctl enable smbd.service systemd-timesyncd.service tspi-update-clear.service
testparm -s /etc/samba/smb.conf </dev/null
test -f /usr/share/zoneinfo/Asia/Shanghai
ln -sf /usr/share/zoneinfo/Asia/Shanghai /etc/localtime
echo Asia/Shanghai > /etc/timezone
systemctl disable NetworkManager-wait-online.service
systemctl mask getty@tty1.service NetworkManager-wait-online.service
systemctl set-default multi-user.target
dpkg --audit
apt-get clean
dpkg-query -W -f='${Package}\t${Version}\n' > /etc/tspi-packages.tsv
rm -f /usr/local/bin/nas-check /usr/local/bin/nas-sensors /usr/local/libexec/nas-bt /etc/nas-release
rm -f /var/lib/systemd/random-seed /etc/ssh/ssh_host_*key* /var/lib/NetworkManager/secret_key
: > /etc/machine-id
echo 'TSPI Debug R1.2 / Jammy / LVGL 9.0.0' > /etc/tspi-release
INSIDE
test ! -e root/etc/ssh/ssh_host_ed25519_key
du -sh root
ROOT
