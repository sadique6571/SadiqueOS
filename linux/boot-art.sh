#!/bin/bash
# Pre-render large artwork once. GRUB only draws the menu, selector and timer.
set -euo pipefail
share=$1
dir="$share/grub"
mkdir -p "$dir"
cp linux/theme.txt "$dir"
sed -i "s/__VERSION__/$(tr -d '[:space:]' < linux/version.txt)/g" "$dir/theme.txt"
# Font strike 30: theme.txt ki item/label font "Sadique Regular 30"
# ke saath match. Pehle 24 tha aur 1080p/1440p par text bohat chhota
# lagta tha; 30 par sab se lambi entry (~552px) 760px menu mein aur
# footer line (~700px) 800x600 fallback mein bhi poori aati hai
# (test_geometry.py har resolution par naapta hai).
# Range mein 0x00b7 (·) lazmi hai: har entry aur dono labels mein
# "·" hai, pehle woh glyph font mein tha hi nahi. grub-mkfont har
# comma hisse ko FROM-TO range maangta hai; akela 0x00b7 likhne par
# "invalid range" de kar build gira deta hai (build 227), is liye
# aik glyph bhi 0x00b7-0x00b7 likha hai.
grub-mkfont --name=Sadique --size=30 --range=0x20-0x7e,0x00b7-0x00b7,0x2190-0x2193 /usr/share/fonts/truetype/dejavu/DejaVuSans.ttf -o "$dir/sadique.pf2"
convert -background none -fill white -font DejaVu-Sans -pointsize 90 label:SadiqueOS -depth 8 "PNG32:$share/title.png"
# Menu art geometry (1920x1080 canvas, theme menu top = 54%-197):
# mark 120px @ y22..142, title 66px @ y150..216 — dono menu se
# poori tarah oopar (@1080p menu y386, @800x600 crop-cover par
# title y120 par khatam aur menu y127 se shuru). Pehle mark 144..309 aur title
# ~327..397 thay, yani translucent panel ke peeche/andar: wahi
# faint doosra title/entries jaisa doubling lagta tha. Title ab
# annotate ki bajaye title.png composite hai taake us ki jagah
# pixel-pakki ho (annotate offset ka matlab andaza tha).
# desktop-image crop-cover hai: 16:9 par pura canvas, 4:3/16:10 par
# side crop (title centre mein mehfooz), ultrawide par oopar/neeche
# crop — title phir bhi poora rehta hai (test_geometry.py check).
convert "$share/wall.jpg" -resize 1920x1080! -fill '#01041a' -colorize 36% \
    \( "$share/mark.png" -resize 120x120 \) -gravity north -geometry +0+22 -composite \
    \( "$share/title.png" -resize x66 \) -gravity north -geometry +0+150 -composite \
    -strip -interlace none -sampling-factor 4:4:4 -quality 94 "$dir/menu.jpg"
# The centre stretches independently of the corner radius.
# Slice size is GRUB's frame padding: panel 12px insets the first
# row; item/active slices BARABAR (12px) lazmi hain — GRUB row ka
# text pixmap ke top slice se shift karta hai, ghair-barabar slices
# par selected row agli entry ke oopar print hoti thi (build 233
# doubling). Panel transparent hai: demo ki tarah har entry apni
# pill hai, gird koi khaali dabba nahi. Item pill halki glass,
# active pill cyan — dono ka radius 12 (46px row ke andar).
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
tile panel none none 48 12 12
tile active '#00a8cc' '#35e6ff' 48 12 12
tile item '#0a1638b3' '#3d6ea8' 48 12 12
# Soft high-resolution dots: the old 8x8 hard circles looked pixelated/beaded.
# Bhara huwa disc: pehle safed circle ke oopar chota cyan circle
# ring bana deta tha (run 207 splash dot ring jaisa).
convert -size 128x128 radial-gradient:'#19f6ff-#19f6ff00' \
    -fill '#eaffff' -stroke none -draw 'circle 64,64 64,34' "PNG32:$share/ray.png"
# Splash background: desktop/greeter wali silk wallpaper, halki dark,
# taake splash se login tak aik hi tasveer rahe (black gap nahi).
convert "$share/wall.jpg" -resize 1920x1080! -fill '#040a24' -colorize 22% \
    -strip -quality 92 "$share/splash-wall.jpg"
# Plymouth PNG 960x540 quantized: initramfs halka, decode tez,
# silk gradient banding ke baghair (160 rang kaafi hain).
convert "$share/splash-wall.jpg" -resize 960x540! -colors 160 -strip \
    -define png:compression-level=9 "PNG8:$share/splash-wall.png"
# display-setup/session ke liye 1080p wallpaper: 4K decode greeter late karta tha.
convert "$share/wall.jpg" -resize 1920x1080! -strip -quality 85 "$share/wall-1080.jpg"
convert -size 64x64 radial-gradient:'#8837ff-#8837ff00' "PNG32:$share/violet.png"
convert "$share/wall.jpg" -resize 1920x1080! -crop 1920x290+0+790 +repage -resize 1280x120! \
    -fill '#030419' -colorize 24% \( -size 1280x120 gradient:black-white \) \
    -alpha off -compose CopyOpacity -composite "PNG32:$share/edge.png"
# GRUB can spend several seconds reading the initrd from optical media.
# Render a still of the initial Plymouth state in that interval, after menu selection.
convert "$share/splash-wall.jpg" -resize 1920x1080! \
    \( "$share/edge.png" -resize 1920x167! \) -gravity south -geometry +0+0 -composite \
    \( "$share/mark.png" -resize 388x388 \) -gravity north -geometry +0+225 -composite \
    \( "$share/title.png" -resize x106 \) -gravity north -geometry +0+648 -composite \
    \( "$share/ray.png" -resize 64x64 \) -gravity north -geometry +42+854 -composite \
    -strip -interlace none -sampling-factor 4:4:4 -quality 96 "$dir/loading.jpg"
