#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p work
base=ubuntu-base-26.04.1-base-amd64.tar.gz
if [[ ! -f work/$base ]]; then
    curl -fSL "https://cdimage.ubuntu.com/ubuntu-base/releases/26.04/release/$base" -o "work/$base.part"
    mv "work/$base.part" "work/$base"
fi
echo "a496a960472ce474a59590b8987d3a1135d3cbef1991f3b1abe8cacfea8bf85a  work/$base" | sha256sum -c -
overlay=$(mktemp -d)
install -Dm755 linux/notepad.py "$overlay/usr/local/bin/sadique-notepad"
install -Dm644 design/linux/assets/wall.jpg "$overlay/usr/local/share/sadique/wall.jpg"
install -Dm644 design/linux/assets/logo.svg "$overlay/usr/local/share/sadique/logo.svg"
install -Dm644 linux/notepad.desktop "$overlay/usr/local/share/applications/sadique-notepad.desktop"
mkdir -p "$overlay/etc"
version=$(tr -d '[:space:]' < linux/version.txt)
printf 'NAME=SadiqueOS\nPRETTY_NAME="SadiqueOS %s"\nVERSION="%s"\nVERSION_ID="%s"\nID=sadiqueos\nID_LIKE="ubuntu debian"\nVERSION_CODENAME=resolute\nUBUNTU_CODENAME=resolute\n' "$version" "$version" "$version" > "$overlay/etc/os-release"
printf 'SadiqueOS %s \\n \\l\n' "$version" > "$overlay/etc/issue"
printf 'SadiqueOS %s\n' "$version" > "$overlay/etc/issue.net"
printf 'sadiqueos\n' > "$overlay/etc/hostname"
gzip -dc "work/$base" > work/stage.tar
tar --delete -f work/stage.tar etc/os-release etc/issue etc/issue.net
tar --owner=0 --group=0 -rf work/stage.tar -C "$overlay" etc usr
gzip -1c work/stage.tar > work/sadique-stage1.tar.gz
tar -xOf work/sadique-stage1.tar.gz etc/os-release
