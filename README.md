# SadiqueOS

A lightweight PC desktop concept based on **Ubuntu 26.04 LTS**. This branch is for design review. It has no bootable Linux distribution or installer yet.

## Visual identity

The [design workspace](design/linux/) includes the original [wallpaper](design/linux/assets/wall.jpg), [mark](design/linux/assets/logo.svg), window controls, [login prototype](design/linux/SadiqueOS-Login.html), [browser start page](design/linux/browser-start.html) and [reference captures](design/linux/references/). The captures document the previous system. They are visual references, not Linux test results.

Keep the purple and cyan wave background, centered glass dock, blue folder icons, dark window frames, white Writer page and dark Sheets grid. Retain the branded boot, GRUB and installation layouts. System Settings should use desktop navigation and standard minimize, maximize and close controls.

## Performance targets

Design for a Core i5-4590, Intel HD Graphics 4600 and 8 GB of RAM. Prefer pre-rendered glass surfaces and short transitions. Support a mouse and keyboard first, with touch controls visible only on compatible hardware. The proposed local assistant should load a small open model on demand and release memory when closed. Hardware performance and AI output still need testing.

The solar and lunar samples in [assets/nasa](design/linux/assets/nasa) are derived from NASA/SDO AIA imagery and [NASA SVS 2026 Moon phases](https://svs.gsfc.nasa.gov/5587/) by Ernie Wright. NASA does not endorse this project.
