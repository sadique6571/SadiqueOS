# SadiqueOS Compatibility Live

This separate x86-64 USB image starts Debian 13 on the PC. Linux handles real
hardware. A copy of the tested SadiqueOS disk runs inside QEMU with virtual
display, keyboard, tablet, Ethernet and optional HDA sound. No installer or
host disk is attached to the virtual desktop. Changes are temporary.
This experimental image is unsigned. Use a spare USB and an x86-64 PC with
8 GiB RAM or more, preferably with Intel VT-x or AMD-V enabled. Write the
ISO as a disk image. This erases the selected USB. The native installer
is a different image.

Use automatic graphics first. If the display stays dark, reboot and select
basic graphics. Choose hardware check to set up Wi-Fi or sound before
starting the desktop. Hardware lists detected PCI and USB devices and active
Linux drivers. Software mode is slower and may hit guest timeouts. On a PC
with insufficient RAM, only the hardware controls are available.

Ctrl + Alt + F toggles full screen. Ctrl + Alt + G releases input. Use Alt + Tab
after releasing input to return to host controls. Bluetooth and wireless
settings belong to the host. The guest sees a wired network through NAT.
The guest does not have direct GPU acceleration or Bluetooth passthrough.
Not every adapter has a Linux driver or redistributable firmware.

The image includes Debian packages from main and non-free-firmware, with
their copyright files under /usr/share/doc. See packages.txt for exact
versions, https://sources.debian.org/ for Debian source packages and
Store-source.tar.gz for the modified GPL store. The SadiqueOS repository
contains the live build scripts. This is an engineering preview.
