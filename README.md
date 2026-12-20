# SadiqueOS

Experimental OpenHarmony PC distribution for x86-64. First hardware target:
Intel Core i5-4590 with HD Graphics 4600. Experimental previews only. Physical boot remains unverified.

## Native UEFI test build

The [disk workflow](.github/workflows/native.yml) builds a Deepin 6.18.27
installer and an 8 GiB GPT disk with OpenHarmony system, vendor and writable
data partitions. The installed boot path is UEFI → GRUB → Linux 6.6 with
OpenHarmony extensions → OpenHarmony init. No VM or Debian host is installed.
The installed disk workflow selects the latest successful PC kernel build.
The application smoke test uses the stock Oniro kernel. Both use the
prebuilt Oniro v7.0.6 x86-64 userspace and emulator hardware profile.
Ubuntu packages on the build runners provide host utilities. The installer
extracts a Deepin kernel from a Debian package.
GitHub Actions uses QEMU to test the resulting disk.

### Graphical setup

Use **Get started**, select an internal SATA or NVMe drive by model, device name
and size, then choose **Check drive**. Setup reads the entire disk. Any
nonzero byte or read error blocks the installation. USB, removable,
partitioned and read-only drives are excluded. Review the GPT plan and
tick the confirmation before choosing **Install now**. You can use the
mouse or the arrow keys, Space, Enter and Esc. Wait for verification,
power off, remove the ISO and boot the selected disk using UEFI.

The x64-only installer requires UEFI with Secure Boot off, an RGB framebuffer
with four bytes per pixel and a dedicated zero-filled disk of at least 8 GiB
with 512-byte logical sectors. Data starts at 5.625 GiB. Use the arrow
keys to adjust capacity in 1 GiB steps or End to use the remaining space.
Any change resets confirmation. The other four partitions stay fixed.
This installer cannot resize an existing Windows volume or share its disk.

GRUB uses the SadiqueOS boot artwork. If GRUB detects the standard Windows
EFI path on another drive, it offers Windows Boot Manager. Menu detection
was checked with a test EFI path. Starting a real Windows installation
has not been validated. The initramfs checks unique GPT labels and uses
linear device-mapper targets, so changing SATA enumeration is supported.
Keep this experimental image away from personal disks. The engineering
build exposes a privileged serial console and has no production update path.

The [disk workflow](.github/workflows/native.yml) tests the same ISO on
two disposable setups. It rejects a drive containing data, verifies its
SHA-256 after installation and boots the target twice without the ISO.
One job changes the target from sdb to sda. The other expands user data
on a 10 GiB NVMe disk. Both verify a saved file across boots.

### Desktop applications

Packages in the ISO use public OpenHarmony sample signing credentials for
testing only. Their 30-day test profiles are unsuitable for distribution.

The [application workflow](.github/workflows/apps.yml) builds three ArkUI
applications and includes the signed [Sadique Store](.github/workflows/store.yml).
The boot session starts Sadique Desktop after SceneBoard starts. OpenHarmony
Keyguard retains control of account authentication. Its default wallpaper
comes from the same artwork as the desktop. After unlock, choose **Enter
desktop** on the glass welcome panel. This panel does not handle passwords.
The stock SceneBoard shell remains installed for system functions and recovery.

The S button on the centered dock opens the application menu. **App Store**
launches org.sadique.store, a modified build of the Eclipse Oniro F-OH client
with the SadiqueOS palette, wallpaper and window design. The upstream store
is kept as a fallback. Catalog availability depends on the network and provider.
Only install compatible packages. The Store has system installation privileges
on this experimental image.

Rebuild Glass store before the app workflow if its artifact expires or the
Store sources change. The Store workflow triggers the app test, which triggers
the native image build on success. Store-source.tar.gz alongside the ISO
contains the modified GPL client and build scripts. The Store license is
included in the source archive.

- The weather widget requests current conditions and six upcoming hours for
  Okara from [Open-Meteo](https://open-meteo.com/) every 30 minutes. Click
  to refresh. It does not request device location.
- Files works inside the Desktop sandbox. Use the system picker for import
  and export. The storage gauge measures the user data filesystem.
  Use the item menu to rename, copy, move or trash an item. Restore puts
  the item in Home and rejects name collisions.
- Writer edits plain text and Sheets edits CSV (200 rows by 26 columns,
  1 MiB maximum). Neither supports Office document formats or formulas.
- The local PDF reader uses bundled PDF.js with a 12 MiB file limit.
  Open PDF guide from the application menu for an offline example.
- Control Center shows network status and a media volume slider. Sound, Wi-Fi and
  Bluetooth configuration open system settings. Brightness and stay-awake
  apply to the current window.
- Files and the document viewers use in-app panels. Browser and Video are
  separate abilities with an in-app size toggle on fullscreen-only profiles.

The [login prototype](desktop/SadiqueOS-Login.html) is a visual preview
with sample text. It cannot authenticate users.

The [PC kernel workflow](.github/workflows/pc-kernel.yml) builds the
OpenHarmony kernel with Haswell i915, USB, HDA and Ethernet options.
Deepin's binary kernel modules run only under the Deepin installer kernel.
The x86 PAT compatibility patch adapts the corresponding functions from
[Linux 6.6 stable](https://github.com/gregkh/linux/blob/linux-6.6.y/arch/x86/mm/pat/memtype.c).
A successful kernel build does not establish real GPU, input or sound support.
The PC still needs display and input validation with OpenHarmony services.

## Legacy OpenHarmony Live
The [live build](.github/workflows/harmony.yml) uses the Deepin kernel
and a minimal Debian live filesystem to launch the pinned Eclipse Oniro
x86-64 guest. See [session limits](harmony/NOTES.md). Its guest images
are prebuilt and run in QEMU. The separate native port remains unfinished.

## Full source build on an x86-64 Linux host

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

### Weather artwork and motion

Weather conditions and six hourly forecasts use [Open-Meteo](https://open-meteo.com/).
The main widget uses the latest available [NASA/SDO AIA 171 Å](https://sdo.gsfc.nasa.gov/data/)
solar image in false colour or the UTC hour of [NASA Goddard Scientific
Visualization Studio's 2026 Moon Phase and Libration](https://svs.gsfc.nasa.gov/5587/)
visualization by Ernie Wright, based on Lunar Reconnaissance Orbiter data.
The Moon visualization is a simulation, not a live camera. The 2026 hourly
archive is only used in its date range. Offline artwork in apps/nasa includes
the 20 December 2026 SDO image and SVS frames 0060, 0149, 0237, 0326, 0415,
0503, 0592 and 0680 for eight approximate lunar phases. Cloud drift, glow
and precipitation are local animations driven by the reported conditions.
NASA does not sponsor or endorse SadiqueOS.
