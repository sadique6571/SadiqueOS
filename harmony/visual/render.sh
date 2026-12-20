#!/bin/bash
set -euo pipefail
dir=$(realpath harmony/visual)
sudo apt-get install -y --no-install-recommends libcairo2 fonts-dejavu-core
mkdir -p visual
cd visual
g++ -O2 "$dir/art.cpp" -l:libcairo.so.2 -o render
./render
