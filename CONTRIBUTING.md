# Contributing

Thanks! Ye chhota experimental project hai. Sabse useful contributions hain:
reproducible bug reports, installer aur partition safety reviews, aur docs fixes.

## Environment

- Linux with Python 3 + GTK 3 (`python3-gi`, `gir1.2-gtk-3.0`).
- ISO build aur VM tests ke liye sudo, QEMU/KVM aur ~25 GB free disk.
- CI entrypoint: `sudo bash linux/ci.sh` (rootfs aur ISO banata hai).

## Workflow

1. Bade change ke liye pehle issue kholo (ya draft PR me intent likho).
2. Branch banao: `git switch -c fix/short-name`.
3. Ek change = ek commit; message me "kya" aur "kyun" likho.
4. Local checks:
   - `python3 -m py_compile linux/*.py`
   - `bash -n linux/*.sh`
   - UI tests: `xvfb-run -a python3 linux/app_test.py <mode>` (modes file ke top par hain)
5. PR me likho: kya test kiya, kaunsa mode aur resolution, screenshot ya log.

## Code rules

- Python + GTK 3; naya heavy dependency add mat karo (ISO size ka dhyan rakho).
- User ke files ya disk par destructive kaam se pehle explicit confirmation lo.
- Naya user-visible text English me rakho; comments Roman Urdu ya Hinglish chalega.
- Secrets, passwords ya PIN log mat karo.
- Contributions GPL-3.0 ke under aate hain (dekho `LICENSE`).
