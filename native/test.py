"""Boot a disposable copy twice through UEFI. No host filesystem sharing."""
from pathlib import Path
import os, re, secrets, shutil, subprocess, time
from PIL import Image
out=Path("proof")
out.mkdir(exist_ok=True)
token=secrets.token_hex(16)
marker="/data/local/tmp/sadique-check"
second=Path("other.raw").exists()
disk="sdb" if second else "sda"
devices="-drive file=test.raw,format=raw,if=ide,index=0"
if second:
    devices="-drive file=other.raw,format=raw,if=ide,index=0 -drive file=test.raw,format=raw,if=ide,index=1"
nvme=os.getenv("TARGET")=="nvme"
if nvme:
    devices="-drive file=test.raw,format=raw,if=none,id=nv -device nvme,drive=nv,serial=SDQtest"
    disk="nvme0n1p"
for boot in (1,2):
    if boot==2 and second and not nvme:
        devices="-drive file=test.raw,format=raw,if=ide,index=0"
        disk="sda"
    subprocess.run(["sudo","setfacl","-m","u:"+subprocess.check_output(["id","-un"],text=True).strip()+":rw","/dev/kvm"],check=True)
    shutil.copyfile("/usr/share/OVMF/OVMF_VARS_4M.fd","vars.fd")
    log=out/f"boot{boot}.log"
    with log.open("wb") as stream:
        p=subprocess.Popen(f"""qemu-system-x86_64 -machine q35 -cpu host -accel kvm -smp 2 -m 4096
            -display none -vga none -device virtio-gpu-pci,xres=1280,yres=720,addr=08.0,max_outputs=1
            -device virtio-tablet-pci -device virtio-keyboard-pci -serial stdio -monitor pipe:mon
            -nic none -no-reboot -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd
            -drive if=pflash,format=raw,file=vars.fd {devices}""".split(),
            stdin=subprocess.PIPE,stdout=stream)
        try:
            start=time.monotonic()
            for tick in range(1,901):
                time.sleep(max(0,start+tick/6-time.monotonic()))
                n=tick//6
                assert p.poll() is None, "UEFI boot stopped"
                if boot==2 or tick%2==0:
                    frame=Path("frame.ppm")
                    frame.unlink(missing_ok=True)
                    with open("mon.in","w") as monitor:
                        monitor.write("screendump frame.ppm\n")
                    for _ in range(40):
                        try:
                            with Image.open(frame) as im:
                                im.load()
                                if tick%90==0:
                                    im.save(out/f"boot{boot}-{n}.png")
                                im.save(out/f"run{boot}-{tick:03}.jpg",quality=92)
                            break
                        except OSError:
                            time.sleep(.01)
                if boot==2 and tick in (49*6,54*6,59*6,62*6):
                    with Image.open(out/f"run2-{tick:03}.jpg") as shot:
                        r,g,b=shot.getpixel((530,668))
                        assert b>150 and r<95 and g<155, "Sadique dock missing"
                        if tick>=54*6:
                            assert max(shot.getpixel((60,120)))<145, "Files window missing"
                        print("Desktop capture verified",tick,flush=True)
                if tick%6: continue
                if boot==2 and n>=40:
                    commands={
                        40:"bm dump -a | grep org.sadique\nls /system/app | grep sadique",
                        42:"uinput -T -c 640 483",
                        50:"uinput -T -c 532 666",
                        55:"uinput -T -c 747 666",
                        60:"uinput -T -c 628 67",
                        63:"aa dump -a | grep org.sadique.desktop",
                    }
                    if n in commands:
                        p.stdin.write((commands[n]+"\n").encode())
                        p.stdin.flush()
                if n in (20,35,65,80,95,110,125,140):
                    cmd="power-shell wakeup\ncat /proc/mounts | grep ' /data '\ndf -k /data\nparam get bootevent.boot.completed\n"
                    if n==35:
                        cmd+=("uname -a\ncat /proc/1/comm\ncat /proc/mounts | grep /dev/block/dm-\n"
                              "param get const.ohos.fullname\n"
                              "param get const.product.model\n"
                              "if [ -e /etc/debian_version ] || [ -e /usr/bin/dpkg ]; then echo FOUND-debian; else echo SDQ-no-debian-files; fi\n")
                    if boot==1:
                        cmd+=f"echo {token} > {marker}; sync\n"
                    cmd+=f'echo CHECK-$(cat {marker})\n'
                    p.stdin.write(cmd.encode())
                    p.stdin.flush()
                if n in (28,73,88,103,118,133):
                    p.stdin.write(b"uinput -T -m 640 694 640 120 350\n")
                    p.stdin.flush()
                if n%15: continue
                s=log.read_text(errors="ignore")
                if (n>=(75 if boot==2 else 45) and f"SAD_NATIVE: GPT partition labels verified {disk}" in s and f"SAD_MAP: {disk}5 mapped to dm-3" in s and "dm-3 /data ext4 rw" in s
                        and "CHECK-"+token in s and re.search(r"(?m)^true\s*$",s)):
                    for mount in ('dm-1 / ext4 ro','dm-2 /vendor ext4 ro','dm-3 /data ext4 rw'):
                        assert mount in s, mount
                    assert re.search(r"(?m)^SDQ-no-debian-files\s*$",s)
                    evidence=[line for line in s.splitlines() if line.startswith(('Linux ','OpenHarmony','SAD_MAP:', 'SAD_NATIVE:', '/dev/block/dm-', 'SDQ-no-debian-files')) and '/mnt/' not in line]
                    (out/f'identity-{boot}.txt').write_text('\n'.join(dict.fromkeys(evidence))+'\n')
                    print("Writable data verified on boot",boot,disk,flush=True)
                    break
            else:
                raise RuntimeError("Missing persistent data or SATA mount")
        finally:
            p.terminate()
            p.wait(timeout=15)
