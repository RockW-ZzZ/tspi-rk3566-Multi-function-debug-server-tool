#!/bin/bash
set -euo pipefail
cd "${W:?}"
test "$(realpath root)" = "$PWD/root"
test -f root/etc/nas-packages.tsv
mkdir -p agent-debs
archive=agent-debs/cli-linux-arm64-2.7.0.tgz
hash=c6ce12e19eb0f8fd62f2f6e9c711c468ffded55ab4c1e76dc1b44c034f8446e6
if ! echo "$hash  $archive"|sha256sum -c --status -;then
    curl -fsSL --proto '=https' --retry 3 --max-time 180 -o "$archive" https://registry.npmjs.org/@opencode/cli-linux-arm64/-/cli-linux-arm64-2.7.0.tgz
fi
echo "$hash  $archive"|sha256sum -c -
tar xzf "$archive" -C agent-debs package/bin/opencode
echo "e29b27b0ac43d013952c163ad1162c5fed9cf1f5155ecb4dfa66bc3d4321458e  agent-debs/package/bin/opencode" |sha256sum -c -
sudo -n install -Dm755 agent-debs/package/bin/opencode root/usr/local/libexec/tspi/opencode-bin

# Preserve Codex's native package layout, including its sandbox and TUI helpers.
archive=agent-debs/codex-0.180.0-linux-arm64.tgz
hash=c023b0091a4ecbd300f3dccdda38c65b325149569afd3b23878a151ee6372c12
if ! echo "$hash  $archive"|sha256sum -c --status -;then
    curl -fsSL --proto '=https' --retry 3 --max-time 240 -o "$archive" https://registry.npmjs.org/@openai/codex/-/codex-0.180.0-linux-arm64.tgz
fi
echo "$hash  $archive"|sha256sum -c -
dest=root/usr/local/libexec/tspi/codex-0.180.0
sudo -n install -d -m755 "$dest" root/usr/local/bin
sudo -n tar --no-same-owner -xzf "$archive" -C "$dest" --strip-components=3 package/vendor/aarch64-unknown-linux-musl
echo "d18547f82cd1c96d6610efd397cf313a64da3803bc2ee037fe20002ff65d624e  $dest/bin/codex"|sha256sum -c -
sudo -n ln -sfn ../libexec/tspi/codex-0.180.0/bin/codex root/usr/local/bin/codex
