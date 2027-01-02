#!/bin/bash
set -euo pipefail
cd "${W:?}"
test "$(realpath root)" = "$PWD/root"
test -f root/etc/nas-packages.tsv
mkdir -p agent-debs
archive=agent-debs/opencode.tgz
hash=a5931cbf47a2ddd72b966e2e46b7752902026f54d088736337a524ee198232e3
if ! echo "$hash  $archive"|sha256sum -c --status -;then
    curl -fsSL --proto '=https' --retry 3 --max-time 180 -o "$archive" https://registry.npmjs.org/opencode-linux-arm64/-/opencode-linux-arm64-1.19.6.tgz
fi
echo "$hash  $archive"|sha256sum -c -
tar xzf "$archive" -C agent-debs package/bin/opencode
echo "0dc19cfbfaa07fbde5a8b574aab2319e898e2215a138618d7a7bd41ae7dee567  agent-debs/package/bin/opencode" |sha256sum -c -
sudo -n install -Dm755 agent-debs/package/bin/opencode root/usr/local/libexec/tspi/opencode-bin
