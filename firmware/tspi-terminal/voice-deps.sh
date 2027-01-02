#!/bin/bash
set -euo pipefail
X=$(dirname "$(realpath "$0")")
cd "${W:?}"
test "$(realpath root)" = "$PWD/root"
test -f root/etc/nas-packages.tsv
mkdir -p mixed-cache unicode-cache
fetch(){
    if ! echo "$3  $1"|sha256sum -c --status -;then
        curl -fsSL --proto '=https' --proto-redir '=https' --retry 2 --max-time 1200 -o "$1" "$2"
    fi
    echo "$3  $1"|sha256sum -c -
}
fetch mixed-cache/core.whl https://files.pythonhosted.org/packages/5a/70/2f2e7e829a55e445dd63ab1833e4fdb7853f22eb35d165dff7175356ffec/sherpa_onnx_core-2.0.4-py3-none-manylinux2014_aarch64.whl a3660eb06de68740740877fc9362ef871f2ea37f9bc4b9daf1b6309f5ede54a0
fetch mixed-cache/sense24.tar.bz2 https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17.tar.bz2 7d1efa2138a65b0b488df37f8b89e3d91a60676e416f515b952358d83dfd347e
base=https://github.com/Fitzgerald-Porthmouth-Koenigsegg/Plangothic_Project/releases/download/V2.9.5795
fetch unicode-cache/PlangothicP1-Regular.ttf "$base/PlangothicP1-Regular.ttf" 550b5d0775b15405946b18f4843df439a51e69508d7e6778d94c1f7a53dc5ad6
fetch unicode-cache/PlangothicP2-Regular.ttf "$base/PlangothicP2-Regular.ttf" 681933370adfe0fc7253f77735275a82fea09fe4f8adba907bdeb46c110daf8f
base=https://unifoundry.com/pub/unifont/unifont-18.0.02/font-builds
fetch unicode-cache/unifont-18.0.02.otf "$base/unifont-18.0.02.otf" 0ff8da810d395c4211187c4a2dcb5e0daf93a97e175ffc68f1a96d99d622a8e7
fetch unicode-cache/unifont_upper-18.0.02.otf "$base/unifont_upper-18.0.02.otf" 3d2b61b5f5b30cd161932f5d0dd6c66a65bcb8e3a25d2430aebe21f2f875140d
(
    cd mixed-cache
    python3 -m zipfile -e core.whl runtime
    base=runtime/sherpa_onnx
    aarch64-linux-gnu-gcc -O2 -Wall -Wextra -I"$base/include" "$X/linux/speech.c" -L"$base/lib" \
       -Wl,-rpath,'$ORIGIN' -Wl,-rpath-link,"$base/lib" -lsherpa-onnx-c-api -o infer
    tar xjf sense24.tar.bz2 --strip-components=1 --wildcards '*/model.int8.onnx' '*/tokens.txt'
    echo 'c71f0ce00bec95b07744e116345e33d8cbbe08cef896382cf907bf4b51a2cd51  model.int8.onnx'|sha256sum -c -
    echo 'f449eb28dc567533d7fa59be34e2abca8784f771850c78a47fb731a31429a1dc  tokens.txt'|sha256sum -c -
)
dest=root/usr/local/share/tspi/speech
sudo -n install -d -m755 "$dest" root/usr/local/share/fonts/tspi root/usr/share/doc/tspi
sudo -n install -m755 mixed-cache/infer "$dest/"
sudo -n install -m644 mixed-cache/{model.int8.onnx,tokens.txt} mixed-cache/runtime/sherpa_onnx/lib/{libonnxruntime.so,libsherpa-onnx-c-api.so} "$dest/"
sudo -n install -m644 unicode-cache/{PlangothicP{1,2}-Regular.ttf,unifont{,_upper}-18.0.02.otf} root/usr/local/share/fonts/tspi/
sudo -n install -m644 "$X"/licenses/{panel-fonts-OFL,SenseVoice-LICENSE,sherpa-onnx-LICENSE,onnxruntime-LICENSE}.txt root/usr/share/doc/tspi/
