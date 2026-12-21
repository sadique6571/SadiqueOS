#!/bin/bash
set -euo pipefail
cd work
accel=tcg
cpu=max
if [[ -w /dev/kvm ]]; then accel=kvm; cpu=host; fi
echo "BIOS QEMU $accel" > timings.txt
truncate -s 24G scratch.raw
guest=
diagnose() {
    if [[ -n $guest ]]; then
        kill "$guest" 2>/dev/null || true
        wait "$guest" || true
        # Read only the ephemeral guest image, never a host block device.
        sector=$(sfdisk -J scratch.raw | python3 -c 'import json,sys;print(json.load(sys.stdin)["partitiontable"]["partitions"][2]["start"])') || return 0
        dd if=scratch.raw of=guest.img bs=512 skip="$sector" count=1 status=none
        tail -c +$((sector*512+1)) scratch.raw | cp --sparse=always /dev/stdin guest.img
        for log in lightdm/lightdm.log lightdm/seat0-greeter.log lightdm/x-0.log Xorg.0.log; do
            debugfs -R "cat /var/log/$log" guest.img 2>/dev/null | tail -60 || :
        done
    fi
}
trap diagnose EXIT
for mode in live installed; do
    media=()
    if [[ $mode == live ]]; then media=(-cdrom SadiqueOS.iso -boot d); fi
    rm -f test.sock
    qemu-system-x86_64 -S -qmp unix:test.sock,server=on,wait=off -accel "$accel" -m 4096 -smp 2 -cpu "$cpu" \
        -nic user,model=e1000 -vga none -device virtio-vga,xres=1920,yres=1080 -display none \
        -device qemu-xhci -device usb-tablet -serial "file:$mode-boot.log" \
        -drive file=scratch.raw,format=raw,if=virtio "${media[@]}" &
    guest=$!
    timeout 1400 /usr/bin/python3 ../linux/record.py "$mode"
    wait "$guest"
    guest=
done
bash ../linux/check-disk.sh manual
printf "file 'live.mp4'\nfile 'installed.mp4'\n" > parts.txt
ffmpeg -loglevel error -y -f concat -safe 0 -i parts.txt -c copy -movflags +faststart SadiqueOS-QEMU.mp4
test "$(ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0 SadiqueOS-QEMU.mp4)" = 1280,720
sha256sum -c SHA256SUMS
