#!/bin/bash
set -eu
theme=/usr/share/plymouth/themes/midnight
mkdir -p "$theme" /usr/share/themes/Midnight/gtk-3.0 /usr/share/themes/Midnight/openbox-3 /etc/gtk-3.0
cp /usr/local/share/sadique/gtk-theme.css /usr/share/themes/Midnight/gtk-3.0/gtk.css
cp /usr/local/share/sadique/openbox-themerc /usr/share/themes/Midnight/openbox-3/themerc
cat > /etc/gtk-3.0/settings.ini <<'INI'
[Settings]
gtk-theme-name=Midnight
gtk-application-prefer-dark-theme=true
gtk-font-name=Lato 11
gtk-cursor-theme-size=24
INI
cp /usr/local/share/sadique/{mark,title,ray,violet,edge,splash-wall}.png "$theme/"
cp /usr/local/share/sadique/splash.script "$theme/"
cat > "$theme/midnight.plymouth" <<EOF
[Plymouth Theme]
Name=SadiqueOS
Description=Midnight Indigo orbiting dot
ModuleName=script
[script]
ImageDir=$theme
ScriptFile=$theme/splash.script
EOF
update-alternatives --install /usr/share/plymouth/themes/default.plymouth default.plymouth "$theme/midnight.plymouth" 200
update-alternatives --set default.plymouth "$theme/midnight.plymouth"
