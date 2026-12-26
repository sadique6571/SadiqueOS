#!/bin/sh
# LightDM display-setup: X root par silk wallpaper paint karo taake
# Plymouth ke baad kaala frame na aye.  Solid indigo pehle paint
# nahi karte (woh alag frame ban jata tha) aur 1080p copy use hoti
# hai taake 4K decode greeter ko late na kare.
for img in /usr/local/share/sadique/wall-1080.jpg /usr/local/share/sadique/wall.jpg; do
    if [ -f "$img" ] && command -v feh >/dev/null 2>&1; then
        feh --bg-fill "$img" 2>/dev/null
        break
    fi
done
exit 0
