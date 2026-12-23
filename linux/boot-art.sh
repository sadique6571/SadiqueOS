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
    \( "$share/mark.png" -resize 165x165 \) -gravity north -geometry +0+144 -composite \
    -font DejaVu-Sans -pointsize 70 -fill white -annotate +0+327 'SadiqueOS' \
    -strip -interlace none -sampling-factor 4:4:4 -quality 94 "$dir/menu.jpg"
# The centre stretches independently of the corner radius.
# Slice size is GRUB's frame padding: panel 28px insets the first row and
# the pill exactly as in demo 18; active 18px + item_height 39 = 75px pill.
tile() {
    local name=$1 color=$2 line=$3 size=$4 radius=$5 pad=$6
    local mid=$((size-2*pad)) far=$((size-pad)) edge=$((size-1))
    convert -size ${size}x${size} xc:none -fill "$color" -stroke "$line" -strokewidth 1 \
        -draw "roundrectangle 0,0 $edge,$edge $radius,$radius" -depth 8 "PNG32:$dir/tile.png"
    for part in nw:0:0:$pad:$pad n:$pad:0:$mid:$pad ne:$far:0:$pad:$pad w:0:$pad:$pad:$mid c:$pad:$pad:$mid:$mid e:$far:$pad:$pad:$mid sw:0:$far:$pad:$pad s:$pad:$far:$mid:$pad se:$far:$far:$pad:$pad; do
        IFS=: read -r side x y w h <<< "$part"
        convert "$dir/tile.png" -crop "$w"x"$h"+"$x"+"$y" +repage "PNG32:$dir/$name"_"$side.png"
    done
    rm "$dir/tile.png"
}
tile panel '#0a1638d9' '#3d6ea8' 64 26 28
tile active '#00b9dd' '#35e6ff' 44 16 18
# Soft high-resolution dots: the old 8x8 hard circles looked pixelated/beaded.
convert -size 64x64 radial-gradient:'#19f6ff-#19f6ff00' "PNG32:$share/ray.png"
convert -size 64x64 radial-gradient:'#8837ff-#8837ff00' "PNG32:$share/violet.png"
convert "$share/wall.jpg" -resize 1920x1080! -crop 1920x290+0+790 +repage -resize 1280x120! \
    -fill '#030419' -colorize 24% \( -size 1280x120 gradient:black-white \) \
    -alpha off -compose CopyOpacity -composite "PNG32:$share/edge.png"
# GRUB can spend several seconds reading the initrd from optical media.
# Render a still of the initial Plymouth state in that interval, after menu selection.
convert -size 1920x1080 gradient:'#020312-#030419' \
    \( "$share/edge.png" -resize 1920x167! \) -gravity south -geometry +0+0 -composite \
    \( "$share/mark.png" -resize 388x388 \) -gravity north -geometry +0+225 -composite \
    \( "$share/title.png" -resize 480x106! \) -gravity north -geometry +0+648 -composite \
    \( "$share/ray.png" -resize 36x36 \) -gravity north -geometry +27+868 -composite \
    -strip -interlace none -sampling-factor 4:4:4 -quality 96 "$dir/loading.jpg"
