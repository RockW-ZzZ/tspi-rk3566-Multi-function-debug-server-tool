#!/bin/bash
# A minimal esptool ROM client. pyserial is installed by the target OS.
set -euo pipefail
: "${W:?build directory required}"
cache=${TSPI_ISP_CACHE:-$W/isp-cache}
mkdir -p "$cache"
cd "$cache"
source_pkg(){
    local name=$1 hash=$2 path=$3
    if [ ! -f "$name.tar.gz" ]; then
        curl -fsSL --retry 2 "https://files.pythonhosted.org/packages/$path" -o "$name.part"
        echo "$hash  $name.part" | sha256sum -c -
        mv "$name.part" "$name.tar.gz"
    fi
    echo "$hash  $name.tar.gz" | sha256sum -c -
    tar -xzf "$name.tar.gz"
}
source_pkg esp dc4ef26b659e1a8dcb019147c0ea6d94980b34de99fbe09121c7941c8b254531 5c/6b/3ce9bb7f36bdef3d6ae71646a1d3b7d59826a478f3ed8a783a93a2f8f537/esptool-4.8.1.tar.gz
source_pkg intel 892b7361a719f4945237da8ccf754e9513db32f5628852785aea108dcd250093 66/37/1e7522494557d342a24cb236e2aec5d078fac8ed03ad4b61372586406b01/intelhex-2.3.0.tar.gz
dir="$W/root/usr/local/libexec/tspi"
sudo -n install -d "$dir"
sudo -n cp -R esptool-4.8.1/esptool intelhex-2.3.0/intelhex "$dir/"
sudo -n install -m644 esptool-4.8.1/LICENSE "$dir/esptool/LICENSE"
sudo -n install -m644 intelhex-2.3.0/LICENSE.txt "$dir/intelhex/LICENSE.txt"
sudo -n chroot "$W/root" /usr/bin/python3 -B -c 'import sys; sys.path.insert(0,"/usr/local/libexec/tspi");from esptool.targets.esp32s3 import ESP32S3ROM;assert ESP32S3ROM.IMAGE_CHIP_ID==9'
