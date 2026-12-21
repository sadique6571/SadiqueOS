# Midnight Indigo

The live and installer entries share SadiqueOS.iso. The live desktop opens without a password. Use Ctrl+Alt+I for the installer, Ctrl+Alt+F for Files or Ctrl+Alt+S for Settings. Installed sessions use LightDM and the password set during installation. The original S artwork is retained. The shell uses pre-rendered glass surfaces and a separately drawn clock. The editor and spreadsheet support a subset of Office features. The chart action writes a chart into the saved file.

## Storage

Back up first. Manual partitioning starts GParted, whose pending changes have a separate Apply step. Inspect the selected device carefully. Existing partitions can lose data through manual edits. An unrecognised disk is not proof of an empty disk. Only use guided setup on a genuinely empty internal disk. It creates GPT, BIOS boot, EFI and ext4 root partitions. Enter decimal MB or leave the size blank to allocate remaining space. Manual sizing in GParted uses MiB.

For manual installation use GPT, a FAT32 ESP marked esp, an unmounted Linux filesystem partition of at least 16,000 MB and, for BIOS, a bios_grub partition of at least 2 MiB. Only an empty ext4 root may be reused without formatting. Selecting Format erases the selected Linux partition. No swap is the default. A swap file or an existing inactive swap partition is optional.

Windows integration is experimental and requires booting in UEFI mode with Secure Boot disabled, an existing Windows Boot Manager on the same drive, and a separate Linux partition. Save recovery keys before changing firmware or partitions. Create free space from Windows first and shut it down fully. Do not format the existing EFI or Windows partitions. Check the EFI choice and root path in review. The installer adds a SadiqueOS boot entry and a Windows chainloader. No automatic resizing or rollback is provided. Test on a spare virtual disk first.

## Verification

The CI run uses two disposable regular files. The BIOS test types 20000 MB into the live installer, checks free space and the absence of swap, then boots the installed system without the ISO and signs in. The UEFI test uses a pre-partitioned GPT disk with an NTFS sentinel, an existing empty ext4 root, an inactive swap partition and an EFI test application at the Windows boot manager path. It compares the GPT, NTFS image and EFI application before and after installation, verifies both UUIDs, then boots installed GRUB and selects the Windows entry. This checks the boot handoff only. It does not run Windows, BitLocker or Secure Boot.

Wall-clock measurements are in timings.txt. The 720p screencast samples QEMU and leaves out intervals such as keyboard input and OCR. Do not treat media duration as boot or install time. Only compare timestamps captured with the same accelerator and hardware.
