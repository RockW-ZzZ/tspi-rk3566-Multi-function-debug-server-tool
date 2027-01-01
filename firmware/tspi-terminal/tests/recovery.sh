#!/bin/sh
# Run on the build host and under the recovery BusyBox shell. No device access.
set -eu
. "$1"
info=$(mktemp)
trap 'rm -f "$info"' EXIT
expect_rejection(){
    if tf_mountpoint 179:33 exfat "$1" "$info" >/dev/null; then exit 1; fi
}
[ -z "$(tf_mountpoint 179:33 exfat 0 "$info")" ]
expect_rejection 1
line='24 1 179:33 / /mnt/sdcard rw,nosuid shared:2 - exfat /dev/mmcblk1p1 rw'
echo "$line" > "$info"
[ "$(tf_mountpoint 179:33 exfat 0 "$info")" = /mnt/sdcard ]
expect_rejection 1
for path in /mnt/sdcard /run/upgrade; do
    echo "25 1 179:33 / $path ro,nosuid,nodev,noexec - exfat /dev/mmcblk1p1 ro" > "$info"
    [ "$(tf_mountpoint 179:33 exfat 1 "$info")" = "$path" ]
    echo "$line" >> "$info"
    expect_rejection 0
done
for change in 's/179:33/179:4/' 's| / | /subdir |' 's/exfat/ext4/'; do
    echo "$line" | sed "$change" > "$info"
    expect_rejection 0
done
echo 'Recovery TF mount checks passed'
