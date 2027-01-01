#!/bin/bash
# Official Ubuntu Jammy ARM64 package, pinned against the signed repository index.
set -euo pipefail
cd "${W:?}"
test "$(realpath root)" = "$PWD/root"
test -f root/etc/nas-packages.tsv
test ! -e root/var/lib/tailscale/tailscaled.state
mkdir -p tailscale-debs
deb=tailscale-debs/tailscale.deb
hash=cbf3afe1b26f91d0330efd9df0078893b9914912f7ec93c62a68ad61237f06be
if ! echo "$hash  $deb" | sha256sum -c --status -; then
    curl -fLsS --proto '=https' --retry 3 -o "$deb" https://pkgs.tailscale.com/stable/ubuntu/pool/tailscale_1.106.6_arm64.deb
fi
echo "$hash  $deb" | sha256sum -c -
sudo -n install -m644 "$deb" root/tmp/tailscale.deb
sudo -n unshare -m -n --propagation private bash -se <<'ROOT'
set -eu
mount -t proc proc root/proc
test ! -e root/run/systemd/system
trap 'rm -f root/tmp/tailscale.deb' EXIT
chroot root /usr/bin/env DEBIAN_FRONTEND=noninteractive LC_ALL=C bash -se <<'DEB'
dpkg -i /tmp/tailscale.deb
systemctl disable tailscaled.service
tailscale version
dpkg-query -W -f='${Package}\t${Version}\n' > /etc/tspi-packages.tsv
DEB
ROOT
