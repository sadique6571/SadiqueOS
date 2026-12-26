#!/bin/bash
# Disposable UEFI fixture. No host partitioning, mounts or block devices.
set -euo pipefail
mkdir -p work/dual
cd work/dual
source ../../linux/accelerator.sh
: > timings.txt
truncate -s 30G scratch.raw
sgdisk -n 1:2048:+256M -t 1:ef00 -n 2:0:+512M -t 2:0700 -n 3:0:+22G -t 3:8300 -n 4:0:+1024M -t 4:8200 scratch.raw
sfdisk --dump scratch.raw > before.txt
sfdisk -J scratch.raw > before.json
offset() {
    sfdisk -J scratch.raw | python3 -c "import sys,json;print(json.load(sys.stdin)['partitiontable']['partitions'][$1]['start']//2048)"
}
# A test EFI app at the Windows path proves an actual firmware handoff.
# It contains no Microsoft files and cannot start Windows.
cat > marker.cfg <<'GRUB'
serial --unit=0 --speed=115200
terminal_output serial
echo EFI_HANDOFF_OK
sleep 60
GRUB
grub-mkstandalone -O x86_64-efi --modules='serial part_gpt fat' --locales='' --fonts='' -o fixture.efi 'boot/grub/grub.cfg=marker.cfg'
mkfs.vfat -F32 -C efi.img 262144
mmd -i efi.img ::EFI ::EFI/Microsoft ::EFI/Microsoft/Boot
mcopy -i efi.img fixture.efi ::EFI/Microsoft/Boot/bootmgfw.efi
truncate -s 512M data.img
mkntfs -FQ -L Windows data.img
printf 'keep this data\n' > sentinel
ntfscp -f data.img sentinel /sentinel.txt
truncate -s 22G root.img
mkfs.ext4 -q -F root.img
blkid -p -s UUID -o value root.img > root.id
truncate -s 1G swap.img
mkswap swap.img
blkid -p -s UUID -o value swap.img > swap.id
i=0
for part in efi data root swap; do
    dd if="$part.img" of=scratch.raw bs=1M seek="$(offset "$i")" conv=notrunc,sparse status=none
    i=$((i+1))
done
cp /usr/share/OVMF/OVMF_VARS_4M.fd vars.fd
guest=
trap 'if [[ -n $guest ]]; then kill "$guest" 2>/dev/null || :; fi' EXIT
boot() {
    accelerator
    rm -f test.sock
    qemu-system-x86_64 -machine q35 "${acceleration[@]}" -cpu max -m 4096 -smp 2 -display none \
        -drive if=pflash,format=raw,unit=0,file=/usr/share/OVMF/OVMF_CODE_4M.fd,readonly=on \
        -drive if=pflash,format=raw,unit=1,file=vars.fd \
        -drive file=scratch.raw,format=raw,if=virtio -nic none -vga none -device virtio-vga,xres=1920,yres=1080 \
        -device qemu-xhci -device usb-tablet \
        -qmp unix:test.sock,server=on,wait=off -S "$@" &
    guest=$!
}
boot -serial file:live.log -cdrom ../SadiqueOS.iso -boot order=d
timeout 1200 /usr/bin/python3 ../../linux/record.py dual
wait "$guest"
guest=
sfdisk -J scratch.raw > after.json
python3 - <<'PYEOF'
import json
before=json.load(open('before.json'))['partitiontable']['partitions']
parts=json.load(open('after.json'))['partitiontable']['partitions']
assert len(parts)==5,parts
# ESP, Windows and swap geometry/type byte-for-byte identical.
for old,new in [(before[0],parts[0]),(before[1],parts[1]),(before[3],parts[3])]:
    assert (old['start'],old['size'],old['type'])==(new['start'],new['size'],new['type']),(old,new)
root=parts[2]; recovery=[p for p in parts if p.get('name')=='SadiqueRecovery'][0]
assert root['start']==before[2]['start']
assert abs(recovery['size']*512-4*1024**3)<1048576,recovery
assert recovery['start']>=root['start']+root['size']
assert recovery['start']+recovery['size']<=before[2]['start']+before[2]['size']
print('PASS recovery carved from selected root only; Windows untouched')
PYEOF
dd if=scratch.raw bs=1M skip="$(offset 1)" count=512 status=none | cmp - data.img
dd if=scratch.raw of=after.img bs=1M skip="$(offset 0)" count=256 status=none
mcopy -i after.img ::EFI/Microsoft/Boot/bootmgfw.efi after.efi
cmp fixture.efi after.efi
mdir -i after.img ::EFI/SadiqueOS/grubx64.efi
bash ../../linux/check-disk.sh dual
echo 'PASS GPT layout, full NTFS image and original EFI payload unchanged' | tee -a validation.txt
boot -serial file:handoff.log
timeout 125 /usr/bin/python3 ../../linux/handoff.py
wait "$guest"
guest=
if ! grep -aq EFI_HANDOFF_OK handoff.log; then
    echo 'FAIL dual handoff: EFI_HANDOFF_OK not found in handoff.log' >&2
    tail -c 2000 handoff.log >&2 || :
    exit 1
fi
echo 'PASS OVMF to installed GRUB to EFI test payload' | tee -a validation.txt
