#!/bin/bash
# Build the SDK's stock HID gadget function against the exact running kernel.
set -euo pipefail
: "${W:?set W to the isolated firmware build directory}"
k=$(realpath "$W/sdk/kernel")
m="$W/hid-module"
test -s "$k/Module.symvers"
test -f "$k/drivers/usb/gadget/function/f_hid.c"
grep -qx 'CONFIG_USB_CONFIGFS=y' "$k/.config"
grep -qx 'CONFIG_MODULES=y' "$k/.config"
grep -qx '6.1.141' "$k/include/config/kernel.release"
if grep -q '^CONFIG_USB_F_HID=' "$k/.config";then
 echo 'This build expects the stock kernel without a built-in HID function' >&2
 exit 1
fi
mkdir -p "$m"
cp "$k/drivers/usb/gadget/function/f_hid.c" "$m/"
cat > "$m/Makefile" <<'EOF'
obj-m := usb_f_hid.o
usb_f_hid-y := f_hid.o
ccflags-y += -I$(srctree)/drivers/usb/gadget -I$(srctree)/drivers/usb/gadget/function
EOF
make -C "$k" M="$m" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- modules
aarch64-linux-gnu-strip --strip-debug "$m/usb_f_hid.ko"
test -s "$m/usb_f_hid.ko"
