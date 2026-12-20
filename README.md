# SadiqueOS

Experimental OpenHarmony PC distribution for x86-64. First hardware target:
Intel Core i5-4590 with HD Graphics 4600. No bootable release yet.

## First milestone

Reproduce the [OPHM](https://gitcode.com/auroraos/OPHM) virtual machine
baseline before changing the kernel. The upstream project reports a foundation
service failure around 100 seconds after startup. Capture the first failure
in work/serial.log. A kernel boot alone does not establish desktop support.

## Build on an x86-64 Linux host

Prepare an OpenHarmony 7.0 build host with Git, Google repo, ccache,
QEMU, GRUB ISO tools and xorriso. Budget 150 GB free and at least 16 GB RAM.
Use a fresh checkout. From this directory run each stage separately:

    ./sadique sync
    ./sadique build
    ./sadique iso
    ./sadique boot /absolute/path/to/image.iso

Set SADIQUE_WORK to a dedicated directory on a larger disk if needed.
Sync records the resolved upstream revisions in work/port.commit and
work/sources.xml. Inspect the downloaded OPHM scripts and patches before
building. The wrapper follows the upstream README and expects its scripts
and patches folders to be available at the source root. Integration has
not been run. For a failed patch application use a clean work directory.
The boot command attaches no host disk. Exit the serial console with Ctrl-A X.

## PC kernel experiment

Keep the default 6.6 kernel for the VM baseline. Compare Deepin 6.18
configuration and OpenHarmony HDF changes separately after stable startup.
From a configured Linux source tree with OpenHarmony patches, use:

    scripts/kconfig/merge_config.sh -m .config /absolute/path/to/haswell.config
    make ARCH=x86_64 olddefconfig

Check the final .config for rejected options. The fragment is for physical
hardware only. It does not supply firmware, graphics userspace, audio services
or an installer. Identify network adapters by PCI/USB ID before adding drivers.

## PC inventory utility

Run ./sadique inventory on x86-64 Linux with GCC and GNU ld (i386pep)
to build EFI/BOOT/BOOTX64.EFI. The archive includes the unsigned binary.
It uses UEFI PCI I/O to read vendor, device and class IDs, then returns to
firmware after a keypress. It does not install anything or write to disks.
It does not enumerate individual USB accessories. No boot has been verified.
For a spare empty FAT32 USB, copy the EFI folder to its root and select
the USB in the one-time UEFI boot menu. Do not replace another bootloader.
Secure Boot may reject unsigned applications. Leave security settings intact.

Run ./sadique doctor before the full OS sync for common build tools and
free space. It is a preliminary check, not a complete dependency installer.
