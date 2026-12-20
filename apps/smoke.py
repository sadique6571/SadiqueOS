"""Offline desktop test on a fresh virtual SATA disk."""
from pathlib import Path
from PIL import Image
import shutil,subprocess,time,os
out=Path("screens")
out.mkdir(exist_ok=True)
shutil.copyfile("/usr/share/OVMF/OVMF_VARS_4M.fd","vars.fd")
p=subprocess.Popen("""qemu-system-x86_64 -machine q35 -cpu host -accel kvm -smp 2 -m 4096
 -display none -vga none -device virtio-gpu-pci,xres=1280,yres=720,addr=08.0,max_outputs=1
 -device virtio-tablet-pci -device virtio-keyboard-pci -serial stdio -monitor pipe:mon
 -netdev user,id=n0,restrict=on,hostfwd=tcp:127.0.0.1:55555-:55555 -device virtio-net-pci,netdev=n0,romfile= -no-reboot -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd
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
tool=os.environ['OHOS_BASE_SDK_HOME']+'/toolchains/hdc'
target="127.0.0.1:55555"
base=[tool,"-s","127.0.0.1:8710"]
server=subprocess.Popen([*base,"-l","5","-m"],stdout=(out/"server.log").open('wb'),stderr=subprocess.STDOUT)
def hdc(*args):
    result=subprocess.run([*base,*args],capture_output=True,text=True,timeout=45)
    text=result.stdout+result.stderr
    print(text[:600],flush=True)
    with (out/'hdc.log').open("a") as f: f.write(text)
    return text
def shell(cmd):
    return hdc("-t",target,"shell",cmd)
try:
    time.sleep(22)
    capture("boot")
    if server.poll() is not None:
        print((out/"server.log").read_text(errors="ignore")[-1500:])
        raise RuntimeError("HDC server failed")
    for n in range(4):
        hdc("tconn",target)
        time.sleep(3)
        if target in hdc("list","targets"): break
    else: raise RuntimeError('No HDC target')
    for n in range(12):
        if 'true' in shell("param get bootevent.boot.completed"): break
        time.sleep(3)
    shell("power-shell wakeup")
    time.sleep(3)
    shell("uinput -T -m 640 694 640 120 350")
    time.sleep(5)
    capture("home")
    results=[]
    for name in ("Browser","Video","Desktop"):
        bundle="org.sadique."+name.lower()
        if bundle not in shell("bm dump -a | grep "+bundle):
            print("Package missing on first boot",bundle,flush=True)
            hdc("-t",target,"install",str(Path("apps",name+".hap").resolve()))
        else:
            print("Preinstalled",bundle,flush=True)
        shell("power-shell wakeup")
        time.sleep(1)
        shell("uinput -T -m 640 694 640 120 350")
        time.sleep(2)
        bundle="org.sadique."+name.lower()
        result=shell("aa start -a EntryAbility -b "+bundle)
        time.sleep(9)
        capture(name)
        results.append(bundle in shell("aa dump -a | grep "+bundle))
        if name=="Desktop":
            for label,x,y in [('Files',532,666),('Control',747,666),('NewFolder',718,67)]:
                shell(f"uinput -T -c {x} {y}")
                time.sleep(2)
                capture(label)
        if name=="Video":
            shell("uinput -T -c 640 392")
            time.sleep(4)
            capture("playing")
            time.sleep(4)
            capture("progress")
    assert all(results), "Apps did not launch"
finally:
    server.terminate()
    p.terminate()
    p.wait(timeout=10)
