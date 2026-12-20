"""Boot a disposable copy twice through UEFI. No host filesystem sharing."""
from pathlib import Path
import secrets, shutil, subprocess, time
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
            for n in range(1,151):
                time.sleep(1)
                assert p.poll() is None, "UEFI boot stopped"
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
                with open("mon.in","w") as monitor:
                    monitor.write("screendump frame.ppm\n")
                time.sleep(.5)
                with Image.open("frame.ppm") as im:
                    im.save(out/f"boot{boot}-{n}.png")
                s=log.read_text(errors="ignore")
                if n>=45 and "SAD_NATIVE:" in s and "sda5 /data ext4 rw" in s and "CHECK-"+token in s:
                    print("Writable SATA data verified on boot",boot,flush=True)
                    break
            else:
                raise RuntimeError("Missing persistent data or SATA mount")
        finally:
            p.terminate()
            p.wait(timeout=15)
