# SadiqueOS

SadiqueOS is an experimental 64-bit PC desktop and disk installer. It uses Ubuntu Base 26.04.1, a Linux kernel, GRUB, Casper, LightDM, Openbox and a GTK 3 desktop shell. The default session uses the Midnight Indigo theme and Asia/Karachi time.

## Try the desktop

Open [SadiqueOS Desktop builds](https://github.com/sadique6571/SadiqueOS/actions/workflows/desktop.yml) and select a successful main build. Download the SadiqueOS-live-installer-amd64 artifact. Extract SadiqueOS.iso and SHA256SUMS into the same folder. On Linux, run the following command from that folder.

~~~sh
sha256sum -c SHA256SUMS
~~~

Start with a disposable 64-bit virtual machine and a blank 24 GiB virtual disk. Choose the live desktop to explore without installing. The installer is also reachable with Ctrl+Alt+I. After a successful installation, shut down the guest, disconnect the ISO and boot from the virtual disk. Sign in as sadique with the password you chose. Read the [disk and dual boot notes](MIDNIGHT.md) before working with existing partitions.

## Desktop

The dock opens the launcher, Files, NetSurf, Photos, App Store, Writer, Player and Settings. The status controls open Control Center. The forecast requests a fixed location in Okara from [Open-Meteo](https://open-meteo.com/) over HTTPS every 30 minutes. Offline requests retry. Account, drive, network and process details come from the active session.

Writer and Sheets handle a subset of DOCX and XLSX. Keep backups of existing documents and save edited files as copies. The viewer opens local photos and PDFs. The media player uses mpv. For music, it displays a matching JPG or a folder cover and samples the first ten minutes of audio for a waveform. Use the menu next to the title for volume, opening another track and more controls. Store actions use the configured APT repositories and show package transactions in a terminal. Changes in the live session are temporary.

## Verification

GitHub Actions builds the ISO and exercises two virtual machines. The preview artifact includes the QEMU recording, native screenshots, application tests, validation logs and durations. An EFI test application and a test NTFS volume exercise the Windows boot path. Real Windows, BitLocker, Secure Boot and physical PC compatibility remain unverified.

The [desktop guide](MIDNIGHT.md) describes shortcuts, disk constraints and test coverage. The [design workspace](design/linux/) contains historical mockups. The desktop wallpaper is in [linux/midnight.jpg](linux/midnight.jpg) and the ribbon mark in [logo.svg](design/linux/assets/logo.svg). The desktop, Creative tools artwork and Hunza document test picture were generated from the project's design references.

The sun image is a cropped, brightened/yellow-graded derivative of the NASA SDO/HMI Quick-Look Continuum frame from 2020-01-16 16:15 UTC (https://sdo.gsfc.nasa.gov/assets/img/browse/2020/01/16/20200116_161500_4096_HMIIC.jpg); the frame timestamp was cropped out and the original solar texture was retained. Lunar images are derived from [NASA SVS 2026 Moon phases](https://svs.gsfc.nasa.gov/5587/) by Ernie Wright. NASA does not endorse this project.

## License

SadiqueOS GPL-3.0 ke under licensed hai: dekho [LICENSE](LICENSE). Bundled icons aur
artwork ke apne licenses hain; unki list
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) me hai.
