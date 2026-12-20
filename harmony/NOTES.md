# SadiqueOS Live

Experimental, boot unverified. This ISO uses the Deepin 6.18.27 kernel
with a minimal Debian live host to open Eclipse Oniro v7.0.6 (OpenHarmony)
in a fullscreen QEMU guest. Guest files are based on Eclipse Oniro with local language and font changes.
This is a virtual session, not a native PC port or an installer.

Use x86-64 with virtualization enabled and preferably 8 GB RAM or more.
The guest gets 4 GB and two virtual CPUs. Changes are temporary.
Guest networking is disabled. No physical disk is passed to the guest.
The ISO is unsigned. The previous hardware preview remains separate.

If split, concatenate parts in numeric order before checking SHA256SUMS.
Source: https://github.com/eclipse-oniro4openharmony/device_board_oniro/releases/tag/v7.0.6

## Pakistan edition
The host uses US English and Asia/Karachi time. The OpenHarmony language
and locale lists are restricted to English and Pakistan. The guest is
configured for Pakistan time. Neither setting spoofs GPS location.

Choose Office in GRUB for LibreOffice Writer or Calc on the host.
Alt+Shift toggles US and Urdu (Pakistan phonetic). Select Noto Nastaliq Urdu
for Urdu text. This is an independent live session, with no persistent storage.
The Roman Urdu prompt at /etc/sadique/ai-language.txt is for a future AI
integration. No AI inference service is bundled.
