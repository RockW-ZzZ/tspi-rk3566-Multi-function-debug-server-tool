#!/bin/bash
set -euo pipefail
X=$(dirname "$(realpath "$0")")
P=$(realpath "$X/../..")
RESOURCES=${TSPI_RESOURCES:-$P}
W=${W:-$P/temp/tspi-terminal-2204-r1}
[[ "$(realpath "$W")" == "$P"/temp/tspi-terminal-* && ! -e "$W/root" ]]
export TMPDIR=$W/tmp
cd "$RESOURCES/firmware/phase2/output"
echo "7624d4bc2a1092fc29c22a8a4fc57a4233334f3077e36ff01386e3a8b320a20b  rootfs.img" | sha256sum -c -
cd "$W"
mkdir source-root
sudo -n unshare -m --propagation private bash -ec '
 mount -o loop,ro,noload "$1" source-root
 cp -ax source-root root
 umount source-root
' _ "$RESOURCES/firmware/phase2/output/rootfs.img"
cp -a "$RESOURCES/temp/gitnas-20261231-r1/apt" .
cp "$P/firmware/install.sh" apt-install.sh
echo 'cockpit-ws cockpit-bridge cockpit-system cockpit-storaged cockpit-networkmanager udisks2 exfatprogs avahi-daemon acl' >packages.txt
sudo -n unshare -m --propagation private bash apt-install.sh
sudo -n chroot root /usr/bin/python3 -c 'import serial,json,subprocess;print("Python serial ready")'
echo TSPI_ROOT_READY
