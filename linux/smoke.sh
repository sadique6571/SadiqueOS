#!/bin/bash
set -eu
cd work
if [[ -w /dev/kvm ]]; then accel=kvm; else accel=tcg; fi
qemu-system-x86_64 -S -qmp unix:test.sock,server=on,wait=off -accel "$accel" -m 3072 -smp 2 -cpu max -nic user,model=e1000 -vga none -device virtio-vga,xres=1920,yres=1080 -display none -device qemu-xhci -device usb-tablet -serial file:boot.log -cdrom SadiqueOS.iso -boot d &
guest=$!
trap 'kill "$guest" 2>/dev/null || true' EXIT
timeout 450 /usr/bin/python3 ../linux/record.py
wait "$guest"
trap - EXIT
tail -20 boot.log
