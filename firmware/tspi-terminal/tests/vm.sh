#!/bin/bash
set -euo pipefail
base=${TSPI_RESOURCES:-$P}/temp/gitnas-20261231-r1/vm
cd "$W"
test ! -e vm
mkdir -m700 vm
cd vm
ssh-keygen -q -t ed25519 -N '' -f local
sudo -n cp -ax ../root guest
echo '/dev/vda / ext4 defaults,noatime 0 1'|sudo -n tee guest/etc/fstab >/dev/null
sudo -n install -o root -g root -m700 -d guest/root/.ssh
sudo -n install -o root -g root -m600 local.pub guest/root/.ssh/authorized_keys
truncate -s 2560M guest.img
sudo -n mkfs.ext4 -q -F -d guest guest.img
export LD_LIBRARY_PATH=$base/amd64/usr/lib/x86_64-linux-gnu:$base/amd64/lib/x86_64-linux-gnu
kernel=(-kernel "$base/Image" -initrd "$base/initrd" -append "console=ttyAMA0 loglevel=3 net.ifnames=0 panic=-1")
if [[ -e ../virt-kernel/arch/arm64/boot/Image ]];then
    # Only the isolated test kernel has dummy_hcd and a PCI SD controller.
    truncate -s 1G test-sd.img
    echo '2048,,7' | sfdisk test-sd.img
    kernel=(-kernel ../virt-kernel/arch/arm64/boot/Image
            -append "console=ttyAMA0 earlycon=pl011,0x9000000 initcall_blacklist=rockchip_drm_init net.ifnames=0 root=/dev/vda rootwait rw panic=-1"
            -device sdhci-pci -drive file=test-sd.img,if=none,format=raw,id=testsd -device sd-card,drive=testsd)
fi
exec "$base"/amd64/usr/bin/qemu-system-aarch64 -L "$base/amd64/usr/share/qemu" -M virt -cpu cortex-a72 -m 1792 -smp 4 -nographic -monitor none -device virtio-net-device,netdev=network -netdev user,id=network,restrict=on,hostfwd=tcp:127.0.0.1:10242-:22,hostfwd=tcp:127.0.0.1:19094-:9090 -drive file=guest.img,if=none,format=raw,id=os -device virtio-blk-device,drive=os "${kernel[@]}" -no-reboot -pidfile qemu.pid
