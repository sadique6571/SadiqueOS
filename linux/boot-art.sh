#!/bin/bash
# Pre-render large artwork once. GRUB only draws the menu, selector and timer.
set -euo pipefail
share=$1
dir="$share/grub"
mkdir -p "$dir"
cp linux/theme.txt "$dir"
grub-mkfont --name=Sadique --size=30 --range=0x20-0x7e,0x2190-0x2193 /usr/share/fonts/truetype/dejavu/DejaVuSans.ttf -o "$dir/sadique.pf2"
convert -background none -fill white -font DejaVu-Sans -pointsize 90 label:SadiqueOS -depth 8 "PNG32:$share/title.png"
convert "$share/wall.jpg" -resize 1920x1080! -fill '#01041a' -colorize 36% \
    \( "$share/mark.png" -resize 180x180 \) -gravity north -geometry +0+141 -composite \
    -font DejaVu-Sans -pointsize 68 -fill white -annotate +0+327 'SadiqueOS' \
    -strip -interlace none -sampling-factor 4:4:4 -quality 94 "$dir/menu.jpg"
# The centre stretches independently of the corner radius.
tile() {
    local name=$1 color=$2 line=$3
    convert -size 32x32 xc:none -fill "$color" -stroke "$line" -strokewidth 1 \
        -draw 'roundrectangle 0,0 31,31 10,10' -depth 8 "PNG32:$dir/tile.png"
    for part in nw:0:0:12:12 n:12:0:8:12 ne:20:0:12:12 w:0:12:12:8 c:12:12:8:8 e:20:12:12:8 sw:0:20:12:12 s:12:20:8:12 se:20:20:12:12; do
        IFS=: read -r side x y w h <<< "$part"
        convert "$dir/tile.png" -crop "$w"x"$h"+"$x"+"$y" +repage "PNG32:$dir/$name"_"$side.png"
    done
    rm "$dir/tile.png"
}
tile panel '#091138ee' '#3a5588'
tile active '#00a6ce' '#22dffc'
# Soft high-resolution dots: the old 8x8 hard circles looked pixelated/beaded.
convert -size 64x64 radial-gradient:'#19f6ff-#19f6ff00' "PNG32:$share/ray.png"
convert -size 64x64 radial-gradient:'#8837ff-#8837ff00' "PNG32:$share/violet.png"
# Smooth antialiased loading ring, supersampled 4x then downscaled.
convert -size 1024x1024 xc:none -stroke '#06dff7' -strokewidth 22 -fill none \
    -draw 'arc 92,92 932,932 182,357' -stroke '#7241ff' \
    -draw 'arc 92,92 932,932 2,177' -resize 512x512 "PNG32:$share/ring.png"
convert "$share/wall.jpg" -resize 1920x1080! -crop 1920x290+0+790 +repage -resize 1280x120! \
    -fill '#030419' -colorize 24% \( -size 1280x120 gradient:black-white \) \
    -alpha off -compose CopyOpacity -composite "PNG32:$share/edge.png"
# GRUB can spend several seconds reading the initrd from optical media.
# Render a still of the initial Plymouth state in that interval, after menu selection.
convert -size 1920x1080 gradient:'#020312-#030419' \
    \( "$share/edge.png" -resize 1920x167! \) -gravity south -geometry +0+0 -composite \
    \( "$share/mark.png" -resize 388x388 \) -gravity north -geometry +0+225 -composite \
    \( "$share/title.png" -resize 480x113! \) -gravity north -geometry +0+635 -composite \
    \( "$share/ring.png" -resize 90x90 \) -gravity north -geometry +0+841 -composite \
    -strip -interlace none -sampling-factor 4:4:4 -quality 96 "$dir/loading.jpg"
