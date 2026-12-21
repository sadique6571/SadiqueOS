#!/bin/bash
set -eu
theme=/usr/share/plymouth/themes/midnight
mkdir -p "$theme"
cp /usr/local/share/sadique/{mark,title,ray,violet,edge}.png "$theme/"
cp /usr/local/share/sadique/splash.script "$theme/"
cat > "$theme/midnight.plymouth" <<EOF
[Plymouth Theme]
Name=SadiqueOS
Description=Midnight Indigo ring
ModuleName=script
[script]
ImageDir=$theme
ScriptFile=$theme/splash.script
EOF
update-alternatives --install /usr/share/plymouth/themes/default.plymouth default.plymouth "$theme/midnight.plymouth" 200
update-alternatives --set default.plymouth "$theme/midnight.plymouth"
