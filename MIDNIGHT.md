# Midnight Indigo

The live desktop opens without a password. Installed sessions use the SadiqueOS LightDM greeter and the password set during installation. Openbox supplies the following shortcuts on a fresh profile.

| Keys | Action |
| --- | --- |
| Ctrl+Alt+M | S menu |
| Ctrl+Alt+C | Control Center |
| Ctrl+Alt+F | Files |
| Ctrl+Alt+S | Settings |
| Ctrl+Alt+I | Installer |
| Ctrl+Alt+T | Task Manager |
| Ctrl+Alt+P | Power |
| Ctrl+Alt+A | Store |
| Ctrl+Alt+W | Writer |
| Ctrl+Alt+X | Sheets |
| Ctrl+Alt+V | Player |

The desktop renders wallpaper and glass textures from local assets. Clock, date, system usage, storage and device state update independently. Hover over Files for a preview. Window controls and shortcuts are designed for a keyboard and mouse.

Writer supports styled text and inline pictures. Sheets shows A1 through P100 and includes SUM, AVERAGE, MIN, MAX and COUNT over a range. Put headings in row 1 and category names in column A to insert a grouped column chart. Preserve original files when importing advanced Office content.

## Storage

Back up first. Manual partitioning opens the built-in partition manager, which previews changes before applying them. Inspect the selected device carefully. Existing partitions can lose data through manual edits. An unrecognised disk is not proof of an empty disk. Only use guided setup on a genuinely empty internal disk. It creates GPT, BIOS boot, EFI, ext4 root and 4 GiB recovery partitions (plus /boot when encrypted). Enter decimal MB or leave the size blank to allocate remaining space. Manual sizing in GParted uses MiB.

For manual installation use GPT, a FAT32 ESP marked esp, an unmounted Linux filesystem partition of at least 16,000 MB and, for BIOS, a bios_grub partition of at least 2 MiB. Only an empty ext4 root may be reused without formatting. Selecting Format erases the selected Linux partition. No swap is the default. A swap file or an existing inactive swap partition is optional.

Windows integration is experimental and requires booting in UEFI mode (Secure Boot support is new and untested on real hardware), an existing Windows Boot Manager on the same drive, and a separate Linux partition. Save recovery keys before changing firmware or partitions. Create free space from Windows first and shut it down fully. Do not format the existing EFI or Windows partitions. Check the EFI choice and root path in review. The installer adds a SadiqueOS boot entry and a Windows chainloader. No automatic resizing or rollback is provided. Test on a spare virtual disk first.

## Verification

The CI run uses two disposable regular files. The BIOS test types 20000 MB into the live installer, checks free space and the absence of swap, then boots the installed system without the ISO and signs in. The UEFI test uses a pre-partitioned GPT disk with an NTFS sentinel, an existing empty ext4 root, an inactive swap partition and an EFI test application at the Windows boot manager path. It compares the GPT, NTFS image and EFI application before and after installation, verifies both UUIDs, then boots installed GRUB and selects the Windows entry. This checks the boot handoff only. It does not run Windows, BitLocker or Secure Boot.

Desktop checks use real GTK windows under Xvfb at 1920 × 1080 and 1366 × 768. They cover document and spreadsheet round trips, formulas, charts, image rotation, PDF page changes, setup validation and settings sections. The mpv tests use a silent WAV, a sample video and a null audio output. Physical speakers and hardware decoding require testing on a PC.

The QEMU screencast samples the guest in 720p. The encoder uses wall-clock timestamps. The timings file measures VM startup, login, app detection including OCR, and installation in elapsed seconds. Automation includes explicit pauses and the two VMs share the runner. Compare results on the same accelerator and hardware before drawing conclusions about local performance.
