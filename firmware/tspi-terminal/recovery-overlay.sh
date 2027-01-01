#!/bin/bash
# Append a tiny cpio overlay, preserving the vendor ramdisk and its normal recovery path.
set -euo pipefail
cd "$W"
echo '72435f9206bfe92442654db7ecef69e720f57a4737e276e1146eabbc3d93bf89  ref.cpio.gz' | sha256sum -c -
dir=$(mktemp -d "$W/recovery-overlay-XXXXXX")
mkdir -p "$dir"/{etc/init.d,usr/sbin}
gzip -dc ref.cpio.gz | cpio -i --quiet --to-stdout etc/init.d/S40recovery > "$dir/usr/sbin/tspi-stock-recovery"
grep -q /usr/bin/recovery "$dir/usr/sbin/tspi-stock-recovery"
chmod 755 "$dir/usr/sbin/tspi-stock-recovery"
install -m755 "$X/linux/recovery-hook" "$dir/etc/init.d/S40recovery"
install -m755 "$X/linux/recovery-apply" "$dir/usr/sbin/tspi-apply"
install -m644 "$X/linux/recovery-transfer" "$dir/usr/sbin/tspi-transfer"
{ gzip -dc ref.cpio.gz; (cd "$dir" && find . -type f | cpio -o -H newc --owner=0:0 --quiet); } | gzip -n > "$W/tspi.cpio.gz"
cd "$SDK"
device/rockchip/common/scripts/mk-fitimage.sh output/firmware/recovery.img device/rockchip/.chip/boot4recovery.its kernel/arch/arm64/boot/Image kernel/tspi-debug.dtb kernel/resource.img "$W/tspi.cpio.gz"
