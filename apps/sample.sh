#!/bin/bash
set -eu
out=Video/entry/src/main/resources/rawfile
mkdir -p "$out"
ffmpeg -loglevel error -y -f lavfi -i 'gradients=s=960x540:r=24:n=4:c0=0x0C1842:c1=0x43329F:c2=0x7635D7:c3=0x12CDE6:speed=0.02:seed=3:d=18' \
  -vf "drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:text='SadiqueOS':fontcolor=white:fontsize=67:x=(w-tw)/2:y=(h-th)/2,drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:text='VIDEO   /   01':fontcolor=white:fontsize=20:x=(w-tw)/2:y=h/2+62,format=yuv420p" \
  -c:v libx264 -profile:v baseline -threads 2 -preset veryfast -movflags +faststart "$out/demo.mp4"
