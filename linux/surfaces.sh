#!/bin/bash
# Rasterize static artwork only at image assembly time.
set -euo pipefail
dest=$1
# The demo wallpaper is the silk-wave artwork in linux/midnight.jpg.  Keep
# that exact composition; upscale/sharpen once at assembly time so runtime
# displays downscale a 4K master instead of stretching the reference file.
convert linux/midnight.jpg -filter Lanczos -resize 3840x2160 -unsharp 0x0.65+0.45+0.02 -strip -quality 96 -interlace none "$dest/wall.jpg"
convert "$dest/wall.jpg" -resize 1280x720 -blur 0x5 -resize 2560x1440 -quality 93 "$dest/lock.jpg"
convert "$dest/wall.jpg" -resize 1280x720 -blur 0x6 -fill '#050c2c' -colorize 75% -resize 2560x1440 -quality 92 "$dest/panel.jpg"
folder() {
    cat >"$dest/$1.svg" <<SVG
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">
<defs><linearGradient id="bg" x2=".22" y2="1"><stop stop-color="$2"/><stop offset="1" stop-color="$3"/></linearGradient></defs>
<path d="M2 19Q2 8 10 8H22Q25 8 30 14H55Q62 14 62 23V49Q62 58 53 58H10Q2 58 2 50Z" fill="$2"/>
<rect x="6" y="17" width="52" height="22" rx="4" fill="#fff" opacity=".89"/>
<rect x="2" y="19" width="60" height="39" rx="9" fill="url(#bg)" stroke="$2"/>
<path stroke="white" stroke-width="2.45" fill="none" stroke-linecap="round" stroke-linejoin="round" d="$4"/></svg>
SVG
}
folder folder '#ffe876' '#ff8908' 'M10 25h44'
folder documents '#ffd453' '#f47d0c' 'M23 33h18M23 39h18M23 45h13'
folder downloads '#10dcff' '#0769fa' 'M32 29v15m-7-6 7 6 7-6M23 49h18'
folder images '#ff83ef' '#9b25f4' 'M20 45l9-12 6 7 4-5 6 10ZM38 31h1'
folder audio '#33f3dc' '#017897' 'M27 44V33l11-3v12m-11 2a3 2 0 1 1-6 0 3 2 0 1 1 6 0m11-2a3 2 0 1 1-6 0 3 2 0 1 1 6 0'
folder movies '#c778ff' '#6c22e6' 'M27 31v16l14-8Z'
folder games '#49ff93' '#04954b' 'M19 43L21 34Q22 30 26 30L32 32L38 30Q42 30 43 34L45 43Q45 49 41 47L36 42H28L23 47Q19 49 19 43ZM24 36H30M27 33V39M38 35H39M35 38H36'
folder projects '#57ffa4' '#059a5f' 'M26 34l-5 5 5 5m12-10 5 5-5 5m-4-12-4 14'
cat >"$dest/store.svg" <<'SVG'
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64"><defs><linearGradient id="b" x2=".28" y2="1"><stop stop-color="#19faff"/><stop offset=".54" stop-color="#354bfc"/><stop offset="1" stop-color="#bd32ed"/></linearGradient></defs><path d="M21 22V16a11 11 0 0 1 22 0v6" fill="none" stroke="#57eaff" stroke-width="4"/><rect x="5" y="16" width="54" height="44" rx="11" fill="url(#b)"/><path fill="white" d="M22 28h9v9h-9zm11 0h9v9h-9zM22 39h9v9h-9zm11 0h9v9h-9z"/></svg>
SVG
cat >"$dest/photos.svg" <<'SVG'
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64"><g opacity=".9" transform="translate(32,32)">
SVG
angle=0
for color in '#ffac00' '#ff3c46' '#ff188c' '#9f31ff' '#1473fa' '#19e7fc' '#00de63' '#e5f718'; do
    echo "<rect x='-9' y='-31' width='18' height='31' rx='9' transform='rotate($angle)' fill='$color'/>" >>"$dest/photos.svg"
    angle=$((angle+45))
done
echo '</g></svg>' >>"$dest/photos.svg"
cat >"$dest/browser.svg" <<'SVG'
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64"><defs>
<linearGradient id="a" x2=".75" y2="1"><stop stop-color="#24ffbe"/><stop offset=".54" stop-color="#04bdeb"/><stop offset="1" stop-color="#062998"/></linearGradient>
<linearGradient id="b" x2=".5" y2="1"><stop stop-color="#13effa"/><stop offset="1" stop-color="#0456d6"/></linearGradient></defs>
<circle cx="32" cy="32" r="30" fill="url(#a)"/><path d="M3 38C2 8 47 6 46 30Q45 36 39 36C46 19 19 20 21 40Q25 57 52 49C33 70 6 58 3 38" fill="url(#b)"/>
<path d="M50 51Q30 62 18 44Q12 31 28 25Q21 37 39 37Q60 36 52 20Q70 33 50 51" fill="url(#a)"/></svg>
SVG
cat >"$dest/dock_control.svg" <<'SVG'
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">
<defs><linearGradient id="b" x2=".6" y2="1"><stop stop-color="#526598"/><stop offset="1" stop-color="#0f1d40"/></linearGradient></defs>
<rect x="2" y="2" width="60" height="60" rx="15" fill="url(#b)" stroke="#7b93c5"/>
<g transform="translate(32,32)" stroke="white" fill="none"><circle r="15" stroke-width="7"/><circle r="19" stroke-width="8" stroke-dasharray="6 7.26"/></g></svg>
SVG
cat >"$dest/switches.svg" <<'SVG'
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" width="32" height="32" fill="none" stroke="white" stroke-width="2.2" stroke-linecap="round"><path d="M3 7h26M3 16h26M3 25h26"/><g fill="#0a1438"><circle cx="11" cy="7" r="3"/><circle cx="21" cy="16" r="3"/><circle cx="13" cy="25" r="3"/></g></svg>
SVG
glyph() {
    cat > "$dest/$1.svg" <<SVG
<svg xmlns="http://www.w3.org/2000/svg" width="80" height="80" viewBox="0 0 80 80">
 <defs>
 <linearGradient id="b" x1=".15" y1=".1" x2=".87" y2=".94"><stop stop-color="$2"/><stop offset=".65" stop-color="$3"/><stop offset="1" stop-color="#5319ee"/></linearGradient>
 <linearGradient id="s" x1=".1" x2=".74" y2="1"><stop stop-color="#85faff"/><stop offset=".6" stop-color="#00e2ff"/><stop offset="1" stop-color="#039fff"/></linearGradient>
 </defs>
 $4
</svg>
SVG
}
glyph display '#04f0ff' '#1651de' '<rect x="4" y="9" width="72" height="51" rx="6" fill="url(#b)" stroke="#a2deff" stroke-width="2"/><path fill="#85b5d9" d="M33 61h14l2 6h10v4H21v-4h10z"/><path d="M7 52Q40 49 73 15Q51 50 7 54" fill="#9cedff" opacity=".7"/>'
glyph network '#02eafd' '#1476ff' '<g fill="none" stroke="url(#s)" stroke-width="8" stroke-linecap="round"><path d="M6 28Q40 2 74 28M17 42Q40 22 63 42M29 54Q40 45 51 54"/></g><circle cx="40" cy="67" r="5" fill="#00fbff"/>'
glyph speaker '#ef74ff' '#6d38e2' '<path d="M6 30h15L42 11v58L21 51H6Z" fill="url(#b)" stroke="#dc94ff" stroke-width="2"/><path d="M52 27Q66 40 52 53M62 16Q85 40 62 64" fill="none" stroke="#ad8aff" stroke-width="6" stroke-linecap="round"/>'
glyph power '#00fdf9' '#02a2ff' '<path d="M40 7v30M24 19a28 28 0 1 0 32 0" stroke="url(#s)" stroke-width="8" fill="none" stroke-linecap="round"/>'
glyph update '#0beafd' '#06158c' '<rect x="3" y="3" width="74" height="74" rx="19" fill="url(#b)" stroke="#1a9ce6" stroke-width="2"/><path d="M17 36Q26 8 59 27L50 27M63 44Q54 72 21 53L31 53" fill="none" stroke="url(#s)" stroke-linecap="round" stroke-width="7"/><path fill="#35ecff" d="M64 15v18H46ZM16 65V47H34Z"/>'
glyph drive '#e3f2fb' '#859ab8' '<defs><linearGradient id="m" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#d7e4f2"/><stop offset=".55" stop-color="#93a9c4"/><stop offset="1" stop-color="#5d7598"/></linearGradient></defs><path d="M17 14H63Q67 14 68 19L78 48H2L12 19Q13 14 17 14Z" fill="url(#m)" stroke="#d9ecff" stroke-width="1.5"/><text x="40" y="38" text-anchor="middle" font-family="Lato,DejaVu Sans" font-size="13" font-weight="bold" fill="#24344d">SSD</text><circle cx="17" cy="22" r="2" fill="#425a7a"/><circle cx="63" cy="22" r="2" fill="#425a7a"/><rect x="2" y="48" rx="6" width="76" height="15" fill="#2b3f63"/><rect x="4" y="51" rx="4" width="72" height="10" fill="#0a1838"/><path d="M14 56h52" stroke="#12efff" stroke-linecap="round" stroke-width="4" opacity=".9"/><circle cx="69" cy="56" r="2.4" fill="#00ffff"/>'
