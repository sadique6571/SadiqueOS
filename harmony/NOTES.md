# SadiqueOS Live

Experimental, boot unverified. This ISO uses the Deepin 6.18.27 kernel
with a minimal Debian live host to open Eclipse Oniro v7.0.6 (OpenHarmony)
in a fullscreen QEMU guest. Guest files are prebuilt by Eclipse Oniro.
This is a virtual session, not a native PC port or an installer.

Use x86-64 with virtualization enabled and preferably 8 GB RAM or more.
The guest gets 4 GB and two virtual CPUs. Changes are temporary.
Guest networking is disabled. No physical disk is passed to the guest.
The ISO is unsigned. The previous hardware preview remains separate.

If split, concatenate parts in numeric order before checking SHA256SUMS.
Source: https://github.com/eclipse-oniro4openharmony/device_board_oniro/releases/tag/v7.0.6
