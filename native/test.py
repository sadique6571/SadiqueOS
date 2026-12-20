"""Boot a disposable copy twice through UEFI. No host filesystem sharing."""
from pathlib import Path
import re, secrets, shutil, subprocess, time
from PIL import Image
out=Path("proof")
out.mkdir(exist_ok=True)
token=secrets.token_hex(16)
marker="/data/local/tmp/sadique-check"
for boot in (1,2):
    subprocess.run(["sudo","setfacl","-m","u:"+subprocess.check_output(["id","-un"],text=True).strip()+":rw","/dev/kvm"],check=True)
    shutil.copyfile("/usr/share/OVMF/OVMF_VARS_4M.fd","vars.fd")
    log=out/f"boot{boot}.log"
    with log.open("wb") as stream:
        p=subprocess.Popen("""qemu-system-x86_64 -machine q35 -cpu host -accel kvm -smp 2 -m 4096
            -display none -vga none -device virtio-gpu-pci,xres=1280,yres=720,addr=08.0,max_outputs=1
            -device virtio-tablet-pci -device virtio-keyboard-pci -serial stdio -monitor pipe:mon
            -nic none -no-reboot -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd
            -drive if=pflash,format=raw,file=vars.fd -drive file=test.raw,format=raw,if=ide,index=0""".split(),
            stdin=subprocess.PIPE,stdout=stream)
        try:
            start=time.monotonic()
            for tick in range(1,301):
                time.sleep(max(0,start+tick/2-time.monotonic()))
                n=tick//2
                assert p.poll() is None, "UEFI boot stopped"
                if boot==2 or tick%30==0:
                    frame=Path("frame.ppm")
                    frame.unlink(missing_ok=True)
                    with open("mon.in","w") as monitor:
                        monitor.write("screendump frame.ppm\n")
                    for _ in range(40):
                        try:
                            with Image.open(frame) as im:
                                im.load()
                                if tick%30==0:
                                    im.save(out/f"boot{boot}-{n}.png")
                                if boot==2:
                                    im.resize((1280,720)).save(out/f"frame-{tick:03}.jpg",quality=88)
                            break
                        except OSError:
                            time.sleep(.01)
                if tick%2: continue
                if n%15==5 and n>=20:
                    cmd="power-shell wakeup\ncat /proc/mounts | grep sda\nparam get bootevent.boot.completed\n"
                    if boot==1:
                        cmd+=f"echo {token} > {marker}; sync\n"
                    cmd+=f'echo CHECK-$(cat {marker})\n'
                    p.stdin.write(cmd.encode())
                    p.stdin.flush()
                if n%15==13 and n>=28:
                    p.stdin.write(b"uinput -T -m 640 694 640 120 350\n")
                    p.stdin.flush()
                if n%15: continue
                s=log.read_text(errors="ignore")
                if (n>=45 and "SAD_NATIVE:" in s and "sda5 /data ext4 rw" in s
                        and "CHECK-"+token in s and re.search(r"(?m)^true\s*$",s)):
                    print("Writable SATA data verified on boot",boot,flush=True)
                    break
            else:
                raise RuntimeError("Missing persistent data or SATA mount")
        finally:
            p.terminate()
            p.wait(timeout=15)
