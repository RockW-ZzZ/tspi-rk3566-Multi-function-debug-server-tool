#!/bin/bash
set -euo pipefail
cd "${W:?}"
test "$(realpath root)" = "$PWD/root"
test -f root/etc/nas-packages.tsv
mkdir -p voice-cache
fetch(){
    if ! echo "$3  voice-cache/$1"|sha256sum -c --status -;then
        curl -fsSL --proto '=https' --retry 2 --max-time 600 -o "voice-cache/$1" "$2"
    fi
    echo "$3  voice-cache/$1"|sha256sum -c -
}
fetch vosk.whl https://files.pythonhosted.org/packages/a4/23/3130a69fa0bf4f5566a52e415c18cd854bf561547bb6505666a6eb1bb625/vosk-0.3.45-py3-none-manylinux2014_aarch64.whl 54efb47dd890e544e9e20f0316413acec7f8680d04ec095c6140ab4e70262704
base=https://alphacephei.com/vosk/models
fetch vosk-model-small-cn-0.22.zip "$base/vosk-model-small-cn-0.22.zip" 3af8b0e7e0f835ae9d414ce5df580237a3cfb08d586c9fbbb0f7ff29ad5b14ba
fetch vosk-model-small-en-us-0.15.zip "$base/vosk-model-small-en-us-0.15.zip" 30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498
sudo -n python3 - <<'PY'
from zipfile import ZipFile
from pathlib import Path
dest=Path('root/usr/local/share/tspi/speech')
dest.mkdir(parents=True,exist_ok=True)
with ZipFile('voice-cache/vosk.whl') as z:z.extract('vosk/libvosk.so',dest)
for code,model in [('zh','cn-0.22'),('en','en-us-0.15')]:
    name='vosk-model-small-'+model
    with ZipFile('voice-cache/'+name+'.zip') as z:z.extractall(dest)
    target=dest/code
    if target.is_symlink():target.unlink()
    target.symlink_to(name)
    assert (target/'am/final.mdl').is_file()
PY
sudo -n ln -sfn /usr/share/common-licenses/Apache-2.0 root/usr/local/share/tspi/speech/LICENSE
