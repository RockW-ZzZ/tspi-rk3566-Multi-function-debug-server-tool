#!/bin/bash
# Resolve dependencies against the target's signed Ubuntu package indexes.
set -euo pipefail
cd "${W:?}"
test "$(realpath root)" = "$PWD/root"
test -f root/etc/nas-packages.tsv
mkdir -p desktop-debs
W="$W" python3 "$(dirname "$(realpath "${BASH_SOURCE[0]}")")/tools/browser_debs.py"
pkgs=(docker.io python3-pyte ethtool mobile-broadband-provider-info)
sudo -n chroot root apt-get --print-uris --no-install-recommends -y install "${pkgs[@]}" >desktop-debs/list
while read -r url deb length rest; do
    [[ $url == \'https://*\' ]] || continue
    url=${url//\'/}
    [[ "$deb" != */* && "$deb" == *.deb ]]
    pkg=${deb%%_*}
    ver=${deb#*_}
    hash=$(sudo -n chroot root apt-cache show "$pkg=${ver%_*}" | awk '/^SHA256: / && !n++ {print $2}')
    [[ $hash =~ ^[0-9a-f]{64}$ ]]
    file="desktop-debs/$deb"
    if ! echo "$hash  $file"|sha256sum -c --status -; then
        curl -fLsS --proto '=https' --retry 3 -o "$file" "$url"
    fi
    echo "$hash  $file"|sha256sum -c -
    sudo -n install -m644 "$file" root/var/cache/apt/archives/
done <desktop-debs/list
sudo -n unshare -m -n --propagation private bash -se <<'ROOT'
set -eu
mount -t proc proc root/proc
mount -t devpts devpts root/dev/pts -o newinstance,ptmxmode=0666,mode=0620,gid=5
test ! -e root/usr/sbin/policy-rc.d
trap 'rm -f root/usr/sbin/policy-rc.d' EXIT
printf '#!/bin/sh\nexit 101\n' >root/usr/sbin/policy-rc.d
chmod 755 root/usr/sbin/policy-rc.d
chroot root /usr/bin/env DEBIAN_FRONTEND=noninteractive LC_ALL=C bash -se <<'APT'
apt-get -o Dpkg::Use-Pty=0 --no-download -y --no-install-recommends install docker.io python3-pyte ethtool mobile-broadband-provider-info gir1.2-webkit2-4.0 xvfb python3-gi python3-gi-cairo xauth libxtst6 fonts-wqy-zenhei python3-pil poppler-utils catdoc ffmpeg python3-defusedxml
update-alternatives --set iptables /usr/sbin/iptables-legacy
update-alternatives --set ip6tables /usr/sbin/ip6tables-legacy
systemctl enable docker.service
python3 -B -c 'import pyte'
docker --version
apt-get clean
dpkg-query -W -f='${Package}\t${Version}\n' > /etc/tspi-packages.tsv
APT
ROOT
