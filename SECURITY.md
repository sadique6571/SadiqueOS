# Security policy

SadiqueOS ek experimental, single-maintainer project hai. Ise default password ya
important data wale PC par install mat karo.

## Supported versions

Sirf `main` branch ke latest commits. Koi release branch ya backport nahi hai.

## Report kaise karo

**Public issue mat kholo.** GitHub ke private advisory form se report bhejo:
<https://github.com/sadique6571/SadiqueOS/security/advisories/new>
(Settings -> Security me "Private vulnerability reporting" on hona chahiye.)

Report me ye ho to accha:
- kya galat ho sakta hai aur kaun affect hota hai
- reproduce karne ke steps (VM, config, commands)
- version: `git rev-parse HEAD`
- proof-of-concept ya logs (secrets hata kar)

## Scope

Andar: `linux/` ke Python apps, desktop shell, greeter aur installer; `linux/*.sh`
build aur ISO scripts; `.github/workflows/desktop.yml`.
Bahar: upstream Ubuntu packages (upstream ko report karo), third-party icons aur
artwork (unki list `THIRD_PARTY_NOTICES.md` me), aur physical hardware par untested paths.

## Known design risks (bug nahi, documented hain)

- Live session bina password khulta hai: USB/ISO par physical access = root access.
- Installer partitions badal sakta hai; manual edits se data ja sakta hai. Backup pehle.
- Windows, BitLocker, Secure Boot aur physical PC compatibility abhi verify nahi hue.
- ISO sirf CI artifacts me hai (7 din retention). Checksum verify karke hi use karo.

## Timeline

Best effort, koi SLA nahi. Fix ke baad yahan aur release notes me mention karunga
(credit chahiye to bolo).
