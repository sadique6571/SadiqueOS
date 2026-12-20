#!/bin/bash
set -euo pipefail
sudo apt-get update -qq
sudo apt-get install -y squashfs-tools
curl -fsSL --retry 3 https://github.com/eclipse-oniro4openharmony/device_board_oniro/releases/download/v7.0.6/oniro_emulator.zip -o guest.zip
echo 'a77a7c29b4a9fff3882906d13448c58bf895b51b72344ebe2866f7d33af2c744  guest.zip' | sha256sum -c -
mkdir -p images bundle
python3 - <<'PY'
import zipfile
with zipfile.ZipFile('guest.zip') as z:
    for name in ('system.img','vendor.img','userdata.img','updater.img','ramdisk.img','bzImage','LICENSE','README.md','run.sh','run.bat','eng_system.img'):
        with z.open('images/'+name) as src, open('images/'+name,'wb') as out:
            while block:=src.read(65536):
                if block.count(0)==len(block): out.seek(len(block),1)
                else: out.write(block)
            out.truncate()
PY
bash harmony/font.sh
python3 harmony/locales.py
mksquashfs images bundle/oniro.sfs -comp zstd -Xcompression-level 5 -b 1M -noappend -no-progress
(cd bundle && sha256sum oniro.sfs > guest.sha256)
