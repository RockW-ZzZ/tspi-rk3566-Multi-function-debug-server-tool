#!/bin/bash
set -euo pipefail
X=$(dirname "$(realpath "$0")")
P=$(realpath "$X/../..")
W=${W:-$P/temp/tspi-terminal-2204-r1}
export TMPDIR=$W/tmp
cmake -S "$X" -B "$W/arm" -DCMAKE_SYSTEM_NAME=Linux -DCMAKE_SYSTEM_PROCESSOR=aarch64 -DCMAKE_C_COMPILER=aarch64-linux-gnu-gcc -DCMAKE_BUILD_TYPE=Release -DTSPI_ROOT="$W/root"
cmake --build "$W/arm" -j8
file "$W/arm/tspi_ui"
qemu-aarch64-static -L "$W/root" "$W/arm/tspi_ui" --test
