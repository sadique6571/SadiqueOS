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
<path d="M3 20Q3 11 11 11H24Q27 11 31 16H53Q61 16 61 24V50Q61 57 54 57H10Q3 57 3 50Z" fill="$2"/>
<rect x="3" y="20" width="58" height="37" rx="8" fill="url(#bg)"/>
<path stroke="white" stroke-width="2.45" fill="none" stroke-linecap="round" stroke-linejoin="round" d="$4"/></svg>
SVG
}
# Dock/Files folder icons: Papirus assets in design/linux/assets/folder.svg and files-*.svg (not generated here)
folder documents '#ffd453' '#f47d0c' 'M23 33h18M23 39h18M23 45h13'
folder downloads '#10dcff' '#0769fa' 'M32 29v15m-7-6 7 6 7-6M23 49h18'
folder images '#ff83ef' '#9b25f4' 'M20 45l9-12 6 7 4-5 6 10ZM38 31h1'
folder audio '#33f3dc' '#017897' 'M27 44V33l11-3v12m-11 2a3 2 0 1 1-6 0 3 2 0 1 1 6 0m11-2a3 2 0 1 1-6 0 3 2 0 1 1 6 0'
folder movies '#c778ff' '#6c22e6' 'M27 31v16l14-8Z'
folder games '#49ff93' '#04954b' 'M19 43L21 34Q22 30 26 30L32 32L38 30Q42 30 43 34L45 43Q45 49 41 47L36 42H28L23 47Q19 49 19 43ZM24 36H30M27 33V39M38 35H39M35 38H36'
folder projects '#57ffa4' '#059a5f' 'M26 34l-5 5 5 5m12-10 5 5-5 5m-4-12-4 14'
# store.svg: Colloid asset, not generated here
# browser.svg: Colloid asset, not generated here
# dock_control.svg: Colloid asset, not generated here
# photos.svg: Colloid asset, not generated here
# switches.svg: Colloid asset, not generated here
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
glyph update '#0beafd' '#06158c' '<rect x="4" y="4" width="72" height="72" rx="17" fill="url(#b)" stroke="#35c8ff" stroke-width="2"/><g fill="none" stroke="url(#s)" stroke-width="7" stroke-linecap="round"><path d="M21 33 A20 20 0 0 1 54 24"/><path d="M59 47 A20 20 0 0 1 26 56"/></g><g fill="#00e5ff"><path d="M63 17 L64 33 L48 27 Z"/><path d="M17 63 L16 47 L32 53 Z"/></g>'
glyph drive '#e3f2fb' '#859ab8' '<defs><linearGradient id="m" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e8f1fa"/><stop offset=".55" stop-color="#a9bdd4"/><stop offset="1" stop-color="#6d86a8"/></linearGradient></defs><path d="M17 14H63Q67 14 68 19L78 48H2L12 19Q13 14 17 14Z" fill="url(#m)" stroke="#e6f3ff" stroke-width="1.5"/><ellipse cx="40" cy="31" rx="17" ry="7" fill="none" stroke="#7d97b5" stroke-width="1.6" opacity=".65"/><path d="M8 44H72" stroke="#5d7598" stroke-width="1.4" opacity=".7"/><rect x="2" y="48" rx="6" width="76" height="15" fill="#22365c"/><rect x="4" y="51" rx="4" width="72" height="10" fill="#0a1838"/><rect x="63" y="54" rx="2" width="9" height="4" fill="#12efff"/>'
glyph drive-hdd '#e3f2fb' '#859ab8' '<defs><linearGradient id="m" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e8f1fa"/><stop offset=".55" stop-color="#a9bdd4"/><stop offset="1" stop-color="#6d86a8"/></linearGradient></defs><path d="M17 14H63Q67 14 68 19L78 48H2L12 19Q13 14 17 14Z" fill="url(#m)" stroke="#e6f3ff" stroke-width="1.5"/><ellipse cx="40" cy="31" rx="16" ry="8" fill="#c3d4e8" stroke="#7d97b5" stroke-width="1.6"/><ellipse cx="40" cy="31" rx="8" ry="4" fill="none" stroke="#8aa4c0" stroke-width="1.4"/><circle cx="40" cy="31" r="2.2" fill="#5d7598"/><circle cx="15" cy="20" r="1.8" fill="#425a7a"/><circle cx="65" cy="20" r="1.8" fill="#425a7a"/><rect x="2" y="48" rx="6" width="76" height="15" fill="#22365c"/><rect x="4" y="51" rx="4" width="72" height="10" fill="#0a1838"/><rect x="63" y="54" rx="2" width="9" height="4" fill="#12efff"/>'
