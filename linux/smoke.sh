#!/bin/bash
set -euo pipefail
cd work
accel=tcg
if [[ -w /dev/kvm ]]; then accel=kvm; fi
qemu-img create -f qcow2 scratch.qcow2 24G
guest=
trap 'if [[ -n $guest ]]; then kill "$guest" 2>/dev/null || :; fi' EXIT
for mode in live installed; do
    media=()
    if [[ $mode == live ]]; then media=(-cdrom SadiqueOS.iso -boot d); fi
    rm -f test.sock
    qemu-system-x86_64 -S -qmp unix:test.sock,server=on,wait=off -accel "$accel" -m 4096 -smp 2 -cpu max \
        -nic user,model=e1000 -vga none -device virtio-vga,xres=1920,yres=1080 -display none \
        -device qemu-xhci -device usb-tablet -serial "file:$mode-boot.log" \
        -drive file=scratch.qcow2,format=qcow2,if=virtio "${media[@]}" &
    guest=$!
    timeout 1100 /usr/bin/python3 ../linux/record.py "$mode"
    wait "$guest"
    guest=
done
printf "file 'live.mp4'\nfile 'installed.mp4'\n" > parts.txt
ffmpeg -loglevel error -y -f concat -safe 0 -i parts.txt -c copy -movflags +faststart SadiqueOS-QEMU.mp4
test "$(ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0 SadiqueOS-QEMU.mp4)" = 1280,720
sha256sum -c SHA256SUMS
