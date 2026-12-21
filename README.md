# SadiqueOS

A lightweight PC desktop in early development. The interface uses SadiqueOS branding. Technical metadata, upstream licenses and package sources are retained.

## First development build

Build through the SadiqueOS Desktop workflow on GitHub Actions. It starts with a checksum-verified Ubuntu Base 26.04.1 amd64 filesystem, adds the kernel, Casper, GRUB and a LightDM/Openbox session, then produces a live ISO. The live session is temporary. There is no disk installer yet.

The workflow uploads the ISO, SHA256SUMS and package list in the live artifact. Check the separate preview artifact for the QEMU boot log, two screen captures and a GTK editor test image. A successful workflow alone does not establish that the desktop loaded. Inspect the captures before testing on a PC.

The dock launches Sadique Files, Sadique Writer, Sadique Sheets, MuPDF, feh, NetSurf, Sadique Video and Settings. Use the SadiqueOS menu for Notepad and Terminal. The widget requests the forecast for fixed Okara coordinates from [Open-Meteo](https://open-meteo.com/) over HTTPS at startup and every 30 minutes. It retries when offline. No location detection is required.

Run `python3 linux/notepad.py` on a graphical Linux machine with python3-gi and gir1.2-gtk-3.0. Run `xvfb-run -a python3 linux/test_editor.py` with xvfb and xauth for a headless test and screenshot.

## Visual identity

The [design workspace](design/linux/) includes the original [wallpaper](design/linux/assets/wall.jpg), [mark](design/linux/assets/logo.svg), window controls, [login prototype](design/linux/SadiqueOS-Login.html), [browser start page](design/linux/browser-start.html) and [reference captures](design/linux/references/). The captures document the previous system. They are visual references, not Linux test results.

Keep the purple and cyan wave background, centered glass dock, blue folder icons, dark window frames, white Writer page and dark Sheets grid. Retain the branded boot, GRUB and installation layouts. System Settings should use desktop navigation and standard minimize, maximize and close controls.

## Performance targets

Design for a Core i5-4590, Intel HD Graphics 4600 and 8 GB of RAM. Prefer pre-rendered glass surfaces and short transitions. Support a mouse and keyboard first, with touch controls visible only on compatible hardware. The proposed local assistant should load a small open model on demand and release memory when closed. Hardware performance and AI output still need testing.

The solar and lunar samples in [assets/nasa](design/linux/assets/nasa) are derived from NASA/SDO AIA imagery and [NASA SVS 2026 Moon phases](https://svs.gsfc.nasa.gov/5587/) by Ernie Wright. NASA does not endorse this project.

## Preview features

Open [the icon gallery](design/linux/icons.html) locally. Select an icon to inspect the artwork and its dock appearance. The monitor target is 1920×1080 with fallback to the supported mode. The QEMU test records the guest display for 210 seconds at four frames per second. Check the original PNG dimensions to confirm the desktop mode.

Writer supports paragraphs and basic bold, italic and underline runs. Sheets edits the first 100 rows and 16 columns of the active worksheet and previews five simple range functions. Both are experimental. Use copies of DOCX and XLSX documents. Advanced formatting, macros, charts and other unsupported features may be lost on export. Sadique Video embeds mpv in a GTK window.
