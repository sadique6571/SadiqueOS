#!/bin/bash
set -eu
src=$(dirname "$(realpath "$0")")
dest=$1
g++ -O2 "$src/../harmony/visual/art.cpp" -l:libcairo.so.2 -o "$dest/render"
(cd "$dest"; ./render native mark)
cp "${GRUB_FONT:-/usr/share/grub/unicode.pf2}" "$dest/sadique.pf2"
