#!/bin/bash
# Rasterize static artwork only at image assembly time.
set -euo pipefail
dest=$1
convert linux/midnight.jpg -resize 1920x1080! -strip -quality 96 -interlace none "$dest/wall.jpg"
convert "$dest/wall.jpg" -resize 960x540 -blur 0x5 -resize 1920x1080 -quality 93 "$dest/lock.jpg"
convert "$dest/wall.jpg" -resize 960x540 -fill '#030726' -colorize 68% -quality 92 "$dest/panel.jpg"
folder() {
    cat >"$dest/$1.svg" <<SVG
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">
<defs><linearGradient id="bg" x2=".22" y2="1"><stop stop-color="$2"/><stop offset="1" stop-color="$3"/></linearGradient></defs>
<path d="M3 20Q3 11 10 11H23L29 16H54Q61 16 61 24V47Q61 55 53 55H11Q3 55 3 47Z" fill="$2"/>
<rect x="6" y="19" width="52" height="22" rx="4" fill="#fff" opacity=".89"/>
<rect x="2" y="22" width="60" height="34" rx="7" fill="url(#bg)" stroke="$2"/>
<path stroke="white" stroke-width="2.8" fill="none" stroke-linecap="round" stroke-linejoin="round" d="$4"/></svg>
SVG
}
folder folder '#ffe876' '#ff8908' 'M10 25h44'
folder documents '#ffd453' '#f47d0c' 'M23 33h18M23 39h18M23 45h13'
folder downloads '#10dcff' '#0769fa' 'M32 29v15m-7-6 7 6 7-6M23 49h18'
folder images '#ff83ef' '#9b25f4' 'M20 45l9-12 6 7 4-5 6 10ZM38 31h1'
folder audio '#33f3dc' '#017897' 'M27 44V33l11-3v12m-11 2a3 2 0 1 1-6 0 3 2 0 1 1 6 0m11-2a3 2 0 1 1-6 0 3 2 0 1 1 6 0'
folder movies '#c778ff' '#6c22e6' 'M27 31v16l14-8Z'
folder projects '#57ffa4' '#059a5f' 'M26 34l-5 5 5 5m12-10 5 5-5 5m-4-12-4 14'
cat >"$dest/store.svg" <<'SVG'
<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64"><defs><linearGradient id="b" x2=".28" y2="1"><stop stop-color="#19faff"/><stop offset=".54" stop-color="#354bfc"/><stop offset="1" stop-color="#bd32ed"/></linearGradient></defs><path d="M21 22V16a11 11 0 0 1 22 0v6" fill="none" stroke="#57eaff" stroke-width="4"/><rect x="5" y="16" width="54" height="44" rx="11" fill="url(#b)"/><path fill="white" d="M22 28h9v9h-9zm11 0h9v9h-9zM22 39h9v9h-9zm11 0h9v9h-9z"/></svg>
SVG
cat >"$dest/photos.svg" <<'SVG'
<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64"><g opacity=".9" transform="translate(32,32)">
SVG
angle=0
for color in '#ffac00' '#ff3c46' '#ff188c' '#9f31ff' '#1473fa' '#19e7fc' '#00de63' '#e5f718'; do
    echo "<rect x='-9' y='-31' width='18' height='31' rx='9' transform='rotate($angle)' fill='$color'/>" >>"$dest/photos.svg"
    angle=$((angle+45))
done
echo '</g></svg>' >>"$dest/photos.svg"
