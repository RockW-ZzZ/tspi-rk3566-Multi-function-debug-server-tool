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
# The board enumerates two mounts at the same path. Only identical layers
# may be unmounted. Exercise the actual mount_tf flow with mocked utilities.
(
    dev=mmcblk1p1;fs=exfat
    echo "$line" > "$info"
    echo "$line" >> "$info"
    udevadm(){ :; }
    cat(){ echo 179:33; }
    umount(){ [ "$1" = /mnt/sdcard ]; echo "$line" > "$info"; }
    mount(){ echo "25 1 179:33 / /mnt/sdcard ro,nosuid,nodev,noexec - exfat /dev/mmcblk1p1 ro" > "$info"; }
    # Run an isolated copy with mountinfo supplied by this fixture.
    sed "s|info=/proc/self/mountinfo|info=$info|" "$1" > "$info.mock"
    . "$info.mock"
    rm "$info.mock"
    mount_tf
    [ "$tf_root" = /mnt/sdcard ]
)
