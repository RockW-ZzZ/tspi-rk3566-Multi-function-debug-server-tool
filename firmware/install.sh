#!/bin/bash
# Invoke via sudo unshare -m --propagation private from the build directory.
set -euo pipefail
src=$(dirname "$(realpath "$0")")
test -f root/etc/os-release && test -d apt/lists
test "$(readlink /proc/self/ns/mnt)" != "$(readlink /proc/1/ns/mnt)"
cp apt/sources.list root/etc/apt/sources.list
cp apt/lists/*_{Packages,InRelease} root/var/lib/apt/lists/
cp apt/archives/*.deb root/var/cache/apt/archives/
cp "$src/packages.txt" root/tmp/nas-packages
printf '#!/bin/sh\nexit 101\n' >root/usr/sbin/policy-rc.d
chmod 755 root/usr/sbin/policy-rc.d
mount -t proc proc root/proc
mount -t devpts devpts root/dev/pts -o newinstance,ptmxmode=0666,mode=0620,gid=5
chroot root /usr/bin/env -i PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin HOME=/root LC_ALL=C DEBIAN_FRONTEND=noninteractive /bin/bash -se <<'CHROOT'
apt-get -o Dpkg::Use-Pty=0 -o Dpkg::Options::=--force-confold -y --no-install-recommends --no-download install $(cat /tmp/nas-packages) $(dpkg-query -W -f='${Package}\n')
apt-get check
dpkg --audit
rm -f /usr/sbin/policy-rc.d /tmp/nas-packages
echo PACKAGES_READY
CHROOT
