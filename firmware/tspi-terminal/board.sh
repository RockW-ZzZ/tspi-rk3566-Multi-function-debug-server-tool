#!/bin/bash
set -euo pipefail
X=$(dirname "$(realpath "$0")")
P=$(realpath "$X/../..")
W=${W:-$P/temp/tspi-terminal-2204-r1}
export W SDK=$W/sdk TMPDIR=$W/tmp B=$W TZ=Asia/Shanghai CCACHE_DISABLE=1
[[ "$W" == "$P"/temp/tspi-terminal-* && $(realpath "$SDK") == "$W/sdk" && $(realpath "$SDK/kernel") == "$W/sdk/kernel-6.1" && $(realpath "$SDK/u-boot") == "$W/sdk/u-boot" ]]
cd "$SDK"
date -Is
if [ ! -e "$W/clean.ok" ]; then
 for sub in kernel-6.1 u-boot;do
  make -C "$sub" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- distclean
 done
 touch "$W/clean.ok"
fi
chip=device/rockchip/.chips/rk3566_rk3568
d=kernel/arch/arm64/boot/dts/rockchip
sed -e '/^.*#include "tspi-rk3566-dsi-v10.dtsi"/c#include "tspi-rk3566-dsi-v10.dtsi"' -e '/^#include "tspi-rk3566-hdmi-v10.dtsi"/d' -e 's/lckfb tspi V10 Board/TaiShan Pi RK3566 Debug Terminal 3.1/' "$d/tspi-rk3566-user-v10-linux.dts" >"$d/tspi-debug.dts"
cat >>"$d/tspi-debug.dts" <<'DTS'
/ {
    chosen {
        bootargs = "earlycon=uart8250,mmio32,0xfe660000 console=ttyFIQ0 root=PARTUUID=614e0000-0000-4b53-8000-1d28000054a9 rootfstype=ext4 rw rootwait";
    };
};
DTS
grep -q '^#include "tspi-rk3566-dsi' "$d/tspi-debug.dts"
cat "$X/../nas.config" "$X/../phase2/peripherals.config" "$X/terminal.config" > kernel/arch/arm64/configs/tspi-terminal.config
sed -e 's/"taishanpi"/"tspi-terminal"/' -e 's/tspi-rk3566-user-v10-linux/tspi-debug/' -e 's/JOBS="88"/JOBS="14"/' "$chip/rockchip_rk3566_taishanpi_1m_v10_defconfig" >"$chip/rockchip_rk3566_tspi_debug_defconfig"
printf '\nRK_KERNEL_CFG_FRAGMENTS="rockchip_linux_docker.config tspi-terminal.config"\n' >> "$chip/rockchip_rk3566_tspi_debug_defconfig"
./build.sh lunch:rockchip_rk3566_tspi_debug_defconfig
grep -qx 'RK_CHIP="rk3566"' output/.config
./build.sh kernel
./build.sh uboot
./build.sh misc
./build.sh modules
bash "$X/../recovery.sh" tspi-debug.dtb
export X W
bash "$X/recovery-overlay.sh"
date -Is
echo TSPI_BOARD_OK
