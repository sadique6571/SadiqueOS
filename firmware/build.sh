#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
mkdir -p work EFI/BOOT
gcc -m64 -mabi=ms -mno-red-zone -ffreestanding -fshort-wchar -fpie -fno-stack-protector -fno-asynchronous-unwind-tables -fno-ident -Os -Wall -Wextra -c firmware/inventory.c -o work/inventory.o
ld -mi386pep --subsystem 10 --image-base 0x100000 --no-insert-timestamp -e efi_main -o EFI/BOOT/BOOTX64.EFI work/inventory.o
