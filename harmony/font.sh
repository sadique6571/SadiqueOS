#!/bin/bash
set -euo pipefail
base=https://raw.githubusercontent.com/google/fonts/main/ofl/notonastaliqurdu
curl -fsSL --retry 3 "$base/NotoNastaliqUrdu%5Bwght%5D.ttf" -o NotoNastaliqUrdu.ttf
curl -fsSL --retry 3 "$base/OFL.txt" -o OFL.txt
sha256sum -c <<'CHECK'
98a4787f34eb6fde57fb9a1121a8f216301196ab0da98ea110cad581be8abbcd  NotoNastaliqUrdu.ttf
e90279e3fb2003c4d54f8685e25274bd7838b1b21c891520d71dbdb1d4a98907  OFL.txt
CHECK
