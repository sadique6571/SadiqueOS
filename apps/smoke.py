"""Offline desktop test on a fresh virtual SATA disk."""
from pathlib import Path
from PIL import Image
import shutil,subprocess,time
out=Path("screens")
out.mkdir(exist_ok=True)
shutil.copyfile("/usr/share/OVMF/OVMF_VARS_4M.fd","vars.fd")
p=subprocess.Popen("""qemu-system-x86_64 -machine q35 -cpu host -accel kvm -smp 2 -m 4096
 -display none -vga none -device virtio-gpu-pci,xres=1280,yres=720,addr=08.0,max_outputs=1
 -device virtio-tablet-pci -device virtio-keyboard-pci -serial stdio -monitor pipe:mon
 -nic none -no-reboot -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd
 -drive if=pflash,format=raw,file=vars.fd -drive file=test.raw,format=raw,if=ide,index=0""".split(),
 stdin=subprocess.PIPE,stdout=(out/"serial.log").open('wb'))
def send(cmd):
    p.stdin.write((cmd+'\n').encode())
    p.stdin.flush()
def capture(name):
    path=Path("frame.ppm")
    path.unlink(missing_ok=True)
    with open('mon.in','w') as m:
        m.write("screendump frame.ppm\n")
    time.sleep(.7)
    with Image.open(path) as im:
        im.save(out/(name+'.png'))
try:
    time.sleep(24)
    send('power-shell wakeup')
    time.sleep(7)
    send('uinput -T -m 640 694 640 120 350')
    time.sleep(9)
    capture("home")
    for name in ("Browser","Video"):
        send("power-shell wakeup")
        send("bm install -p /system/etc/Sadique"+name+".hap")
        time.sleep(5)
        send("aa start -a EntryAbility -b org.sadique."+name.lower())
        time.sleep(10)
        capture(name)
        if name=="Video":
            send("uinput -T -c 640 392")
            time.sleep(4)
            capture("playing")
            time.sleep(4)
            capture("progress")
        send("aa dump -a | grep org.sadique")
        time.sleep(2)
    send("hilog -x -z 100 | tail -60")
    time.sleep(2)
    log=(out/"serial.log").read_text(errors="replace")
    for line in log.splitlines():
        if 'success' in line.lower() or 'error:' in line.lower(): print(line[:140])
    assert log.lower().count("install bundle successfully")>=2
finally:
    p.terminate()
    p.wait(timeout=10)
