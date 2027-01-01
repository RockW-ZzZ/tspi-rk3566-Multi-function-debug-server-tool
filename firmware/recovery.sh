#!/bin/bash
set -euo pipefail
src=$(dirname "$(realpath "$0")")
source "$src/workspace.sh"
cd "${B:-$nas_temp/nas-build}"
ref="${TSPI_RESOURCES:-$src/..}/ref/系统镜像/kernel6.1/【镜像】Ubuntu22/tspi-1m-kernel6.1-ubuntu22-hdmi-20261203.img"
# RKFW header offset 0x21 points to RKAF. Extract just the recovery FIT.
python3 - "$ref" <<'PY'
import struct,sys
with open(sys.argv[1],'rb') as f:
    header=f.read(102)
    assert header[:4]==b'RKFW'
    offset=struct.unpack_from('<I',header,33)[0]
    f.seek(offset)
    header=f.read(140)
    assert header[:4]==b'RKAF'
    count=struct.unpack_from('<I',header,136)[0]
    assert 0<count<32
    for i in range(count):
        name,_,start,_,_,size=struct.unpack('<32s64s4I',f.read(112))
        if name.rstrip(b'\0')==b'recovery':
            assert 0<size<=128*1024**2
            f.seek(offset+start)
            open('ref-recovery.img','wb').write(f.read(size))
            break
    else: raise ValueError('Recovery not found')
PY
dumpimage -T flat_dt -p 2 -o ref.cpio.gz ref-recovery.img
echo '72435f9206bfe92442654db7ecef69e720f57a4737e276e1146eabbc3d93bf89  ref.cpio.gz' | sha256sum -c -
gzip -t ref.cpio.gz
ram=$PWD/ref.cpio.gz
cd "$SDK"
device/rockchip/common/scripts/mk-fitimage.sh output/firmware/recovery.img device/rockchip/.chip/boot4recovery.its kernel/arch/arm64/boot/Image "kernel/${1:-rk3566-nas-v1.dtb}" kernel/resource.img "$ram"
