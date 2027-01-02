#!/bin/bash
set -euo pipefail
X=$(dirname "$(realpath "$0")")
P=$(realpath "$X/../..")
W=${W:-$P/temp/tspi-terminal-2204-r1}
cd "$W"
[[ $(realpath .) == "$P"/temp/tspi-terminal-* && ! -L root && -e root/etc/tspi-release ]]
export TMPDIR="$W/tmp" LC_ALL=C TZ=Asia/Shanghai
test -z "$(findmnt -rn -o TARGET|grep -F "$W/root/"||:)"
date -Is
out=$(mktemp -d "$W/firmware-XXXXXX")
dest="$W/dist-r1.2"
test ! -e "$dest"
mkdir -m755 "$dest"
cp -L sdk/rockdev/{uboot.img,boot.img,recovery.img,MiniLoaderAll.bin,misc.img} "$out/"
cp "$P/firmware/phase2/package-file" "$out/"
cp sdk/device/rockchip/.chip/parameter-buildroot-fit.txt "$out/parameter.txt"
cp -L sdk/kernel/tspi-debug.dtb "$out/boot.dtb"
cp sdk/kernel/.config "$out/kernel.config"
cp root/etc/tspi-packages.tsv "$out/"
truncate -s 2816M "$out/rootfs.img"
sudo -n mkfs.ext4 -q -F -m1 -L rootfs -d root "$out/rootfs.img"
truncate -s 32M "$out/userdata.img"
truncate -s 16M "$out/oem.img"
for i in userdata oem;do mkfs.ext4 -q -F -m1 -L "$i" "$out/$i.img";done
cd "$out"
for f in rootfs oem userdata;do e2fsck -fn "$f.img";done
tools="$W/sdk/tools/linux/Linux_Pack_Firmware/rockdev"
tag=RK$(dd if=MiniLoaderAll.bin bs=1 count=4 skip=21 status=none|rev)
"$tools/afptool" -pack ./ "$W/update-r1.2.raw.img"
"$tools/rkImageMaker" -"$tag" MiniLoaderAll.bin "$W/update-r1.2.raw.img" update.img -os_type:androidos
unpack=$(mktemp -d "$W/verify-XXXXXX")
cd "$unpack"
"$tools/rkImageMaker" -unpack "$out/update.img" .
"$tools/afptool" -unpack firmware.img .
for item in MiniLoaderAll.bin boot.img recovery.img misc.img oem.img parameter.txt rootfs.img uboot.img userdata.img; do cmp "$item" "$out/$item";done
for item in boot recovery;do dumpimage -T flat_dt -p 0 -o "$item.dtb" "$item.img" >/dev/null;cmp "$item.dtb" "$out/boot.dtb";done
dumpimage -T flat_dt -p 2 -o recovery.cpio.gz recovery.img >/dev/null
cmp recovery.cpio.gz "$W/tspi.cpio.gz"
cd "$out"
test $(stat -c%s boot.img) -le 67108864
test $(stat -c%s recovery.img) -le 134217728
test $(stat -c%s uboot.img) -le 4194304
grep -q '0x01800000@0x00078000(rootfs)' parameter.txt
grep -q '0x018b8000(userdata:grow)' parameter.txt
d=boot.dtb
[[ $(fdtget $d /chosen bootargs) == *'PARTUUID=614e0000-0000-4b53-8000-1d28000054a9'* ]]
for node in /dsi@fe070000 /dsi@fe070000/panel@0 /ethernet@fe010000 /mmc@fe2b0000 /mmc@fe310000 /i2c@fe5a0000;do [[ $(fdtget $d "$node" status) == okay ]];done
[[ $(fdtget $d /i2c@fe5a0000/myts@38 compatible) == my,touch ]]
panel=/dsi@fe070000/panel@0/display-timings/timing0
[[ $(fdtget $d "$panel" hactive) == 480 && $(fdtget $d "$panel" vactive) == 800 ]]
[[ $(fdtget $d /usbdrd/usb@fcc00000 dr_mode) == otg && $(fdtget $d /usbdrd/usb@fcc00000 status) == okay ]]
for flag in TUN DRM_FBDEV_EMULATION USB_NET_QMI_WWAN USB_SERIAL_OPTION USB_SERIAL_CH341 FB EXFAT_FS INPUT_EVDEV USB_CONFIGFS_RNDIS USB_CONFIGFS_NCM USB_DWC3_DUAL_ROLE USB_F_RNDIS USB_F_NCM;do grep -qx "CONFIG_$flag=y" kernel.config;done
grep -qx '# CONFIG_USB_DUMMY_HCD is not set' kernel.config
debugfs -R 'cat /etc/tspi-release' rootfs.img 2>/dev/null|grep 'R1.2 / Jammy / LVGL 9.0.0'
debugfs -R 'cat /etc/fstab' rootfs.img 2>/dev/null|grep -F '614e0000-0000-4b53-8000-1d28000054a9'
debugfs -R 'cat /usr/local/bin/tspi-ui' rootfs.img 2>/dev/null|cmp - "$W/root/usr/local/bin/tspi-ui"
sha256sum *.img *.bin *.txt *.dtb *.tsv kernel.config package-file >SHA256SUMS
for f in usr/local/libexec/tspi/{hub,disk,control,otg,usbnet,share,backup,isp,upgrade,workbench,workfiles,viewer,agent,usbdrive,engine,netcheck,wireless,tailnet}.py etc/udev/rules.d/90-tspi-usb.rules etc/systemd/system/tspi-usb@.service usr/local/libexec/tspi/update-public.key.txt etc/samba/smb.conf etc/systemd/system/smbd.service.d/tspi.conf etc/systemd/timesyncd.conf.d/80-tspi-time.conf usr/local/libexec/tspi-cell etc/tspi-release usr/share/cockpit/tspi/{index.html,app.js,engine.js,modbus.js,agent.js,network.js,screen.js,en.json,style.css} usr/local/bin/tspi-ctl etc/systemd/network/05-tspi-otg.{link,network} etc/systemd/system/tspi-{network.service,network.socket,work.socket,work.service,control.socket,control@.service,disk.service,otg.service,update-clear.service};do
 debugfs -R "cat /$f" rootfs.img 2>/dev/null | cmp - "$W/root/$f"
done
test ! -e "$W/root/var/lib/tailscale/tailscaled.state"
for file in usr/local/libexec/tspi/{ledger,voice,cloud_asr,balances}.py etc/systemd/system/tspi-{voice,asr}.{socket,service} \
 usr/local/share/tspi/speech/{infer,model.int8.onnx,tokens.txt,libonnxruntime.so,libsherpa-onnx-c-api.so} \
 usr/local/share/fonts/tspi/{PlangothicP{1,2}-Regular.ttf,unifont{,_upper}-18.0.02.otf} \
 usr/local/libexec/tspi/codex-0.180.0/{bin/codex,bin/codex-code-mode-host,codex-resources/bwrap,codex-path/rg} usr/share/doc/tspi/codex-{LICENSE,NOTICE}.txt \
 usr/local/libexec/tspi/{browser,modbus}.py etc/systemd/system/tspi-{browser,modbus,agent}.{service,socket} usr/local/libexec/tspi/opencode-bin usr/share/doc/tspi/opencode-LICENSE.txt usr/bin/ffmpeg usr/bin/pdftoppm \
 usr/bin/Xvfb usr/bin/xvfb-run usr/share/mobile-broadband-provider-info/serviceproviders.xml usr/sbin/ethtool \
 etc/systemd/system/tspi-ethernet.service usr/local/libexec/tspi-ethernet \
 usr/lib/modules/6.1.141/extra/usb_f_hid.ko usr/bin/tailscale usr/sbin/tailscaled lib/systemd/system/tailscaled.service;do
 debugfs -R "cat /$file" rootfs.img 2>/dev/null | cmp - "$W/root/$file"
done
for file in esptool/targets/esp32s3.py intelhex/__init__.py;do
 debugfs -R "cat /usr/local/libexec/tspi/$file" rootfs.img 2>/dev/null|cmp - "$W/root/usr/local/libexec/tspi/$file"
done
ln ./* "$dest/"
for network in 20-gmac 30-wired;do
 file="etc/systemd/network/$network.network"
 grep -qx 'RequiredForOnline=no' "$W/root/$file"
 debugfs -R "cat /$file" rootfs.img 2>/dev/null | cmp - "$W/root/$file"
done
gzip -1 -c update.img > "$dest/update.img.gz"
cd "$dest"
python3 -B "$X/linux/upgrade.py" sign . R1.2
sha256sum update.img.gz update.json >transfer.sha256
date -Is
echo TSPI_FIRMWARE_VERIFIED
