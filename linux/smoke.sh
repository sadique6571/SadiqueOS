#!/bin/bash
set -eu
cd work
if [[ -w /dev/kvm ]]; then accel=kvm; else accel=tcg; fi
{
  sleep 55
  echo 'screendump start.ppm'
  sleep 10
  echo 'screendump early.ppm'
  sleep 12
  echo 'screendump middle.ppm'
  sleep 83
  echo 'screendump desktop.ppm'
  sleep 2
  echo quit
} | timeout 200 qemu-system-x86_64 -accel "$accel" -m 3072 -smp 2 -cpu max -nic user,model=e1000 -vga std -display none -monitor stdio -serial file:boot.log -cdrom SadiqueOS.iso -boot d > monitor.log
for shot in start early middle desktop; do convert "$shot.ppm" "$shot.png"; done
tail -20 boot.log
