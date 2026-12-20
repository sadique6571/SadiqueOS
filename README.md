# SadiqueOS

Experimental OpenHarmony PC distribution for x86-64. First hardware target:
Intel Core i5-4590 with HD Graphics 4600. Experimental previews only. No installer or verified physical boot.

## OpenHarmony Live
The [live build](.github/workflows/harmony.yml) uses the Deepin kernel
and a minimal Debian live filesystem to launch the pinned Eclipse Oniro
x86-64 guest. See [session limits](harmony/NOTES.md). Its guest images
are prebuilt and run in QEMU. The separate native port remains unfinished.

## Native port milestone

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
From this repository, supply a clean patched Linux source tree
and the x86-64 OpenHarmony kernel configuration:

    bash kernel/configure.sh /path/to/linux /path/to/openharmony.config

The script keeps the input unchanged, writes work/haswell/.config and
reports any requested hardware options dropped by Kconfig in work/haswell/missing.
Resolve those dependencies before adopting the result in the PC target.
The fragment is for physical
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


GitHub Actions builds the unsigned inventory tool and its SHA-256 checksum
on firmware pushes or manual dispatch. The run summary contains a Base64 ZIP and checksum to avoid consuming artifact storage. This utility is separate from the
OpenHarmony ISO and requires no checkout of external OS sources.

## GitHub-hosted builds

The capacity workflow reports actual disk, CPU, RAM and source access.
Prepare OpenHarmony sources fetches the manifest and port, then compiles
the ISO init executable. Neither job produces a full OS.

For the full candidate use a private organization repository with access
to a GitHub-hosted Ubuntu 24.04 x64 larger runner (8 cores, 300 GB).
In Actions choose Full OpenHarmony x86-64 ISO, Run workflow, main, and
enter its configured label. This is a metered job. Personal repositories
skip it. No self-hosted runner is needed. The build requires 150 GiB free
and must finish within the GitHub-hosted job time limit. The manifest
and OPHM revisions are pinned. Individual component revisions resolve at
sync and are recorded in sources.xml. Full compilation is still unverified.

By default the job creates a draft prerelease with 1800 MiB parts and
checksums. No Actions artifact storage is used. Download the parts and
both checksum files into an empty folder. On Linux:

    sha256sum -c PARTS.sha256
    cat SadiqueOS-x86_64.iso.part-* > SadiqueOS-x86_64.iso
    sha256sum -c ISO.sha256

If draft storage is disabled, the runner discards the ISO after the job.

## Distributed preview

The Distributed SadiqueOS workflow uses standard GitHub Linux runners.
One extracts the official Deepin amd64 kernel and its driver dependencies.
Another builds OPHM iso_init.c and stages BusyBox. A third builds the PCI
utility. The assembly runner restores three run-specific caches, checks
the SHA-256 lists and packages a GRUB ISO into a private draft release.

The preview boots to a RAM-only inventory by design. Boot is unverified.
The staged oh-init needs OpenHarmony partition images and is not PID 1.
This pipeline does not build the OpenHarmony desktop. The pinned port's
make-iso.sh requires bzImage, ramdisk.img, system.img and vendor.img.
The product also uses sys_prod, chip_prod and data. These must come from
a consistent x86_64_virt build with compatible kernel interfaces.
