"""Desktop and online catalog test on a fresh virtual SATA disk."""
from pathlib import Path
from PIL import Image
import shutil,subprocess,time,os,re,json
out=Path("screens")
out.mkdir(exist_ok=True)
shutil.copyfile("/usr/share/OVMF/OVMF_VARS_4M.fd","vars.fd")
p=subprocess.Popen("""qemu-system-x86_64 -machine q35 -cpu host -accel kvm -smp 2 -m 4096
 -display none -vga none -device virtio-gpu-pci,xres=1280,yres=720,addr=08.0,max_outputs=1
 -device virtio-tablet-pci -device virtio-keyboard-pci -serial stdio -monitor pipe:mon
 -netdev user,id=n0,hostfwd=tcp:127.0.0.1:55555-:55555 -device virtio-net-pci,netdev=n0,romfile= -no-reboot -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd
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
def tap_text(label):
    path='/data/local/tmp/sadique-ui.json'
    shell("rm -f "+path+"; uitest dumpLayout -p "+path)
    res=subprocess.run([*base,"-t",target,"shell","cat "+path],capture_output=True,text=True,timeout=20)
    try:
        tree=json.loads(res.stdout)
    except ValueError:
        return False
    stack=[tree]
    while stack:
        node=stack.pop()
        attrs=node.get('attributes',{})
        if attrs.get('text')==label or attrs.get('description')==label:
            points=list(map(int,re.findall(r'\d+',attrs['bounds'])))
            if len(points)!=4:continue
            x1,y1,x2,y2=points
            shell(f"uinput -T -c {(x1+x2)//2} {(y1+y2)//2}")
            time.sleep(1)
            return True
        stack.extend(node.get('children',[]))
    return False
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
    time.sleep(7)
    capture("Keyguard")
    time.sleep(4)
    capture("LockReady")
    shell("hilog -x | grep -E 'SadiqueHome|sadique.desktop' | tail -30")
    def focus():
        return shell('hidumper -s WindowManagerService -a "-a" | head -35')
    # Wait for the test account's gesture lock, then swipe only while it has focus.
    swiped=False
    for attempt in range(6):
        state=focus()
        locked=re.search(r'(?m)^SCBScreenLock\d*\s+\d+\s+\d+\s+(\d+)',state)
        focused=re.search(r'(?m)^Focus window: (\d+)',state)
        if locked and focused and locked[1]==focused[1]:
            shell("power-shell wakeup")
            time.sleep(.6)
            swiped=True
            send("uinput -T -m 640 640 640 106 480")
            for frame in range(24):
                with open('mon.in','w') as m:
                    m.write("screendump unlock.ppm\n")
                time.sleep(.12)
                with Image.open("unlock.ppm") as im:
                    im.save(out/f"Unlock-{attempt}-{frame:02}.jpg",quality=94)
        time.sleep(4)
        capture("Direct")
        with Image.open(out/"Direct.png") as im:
            r,g,b=im.getpixel((386,668))
            if swiped and b>150 and r<95 and g<155: break
    else:
        raise RuntimeError("Direct desktop did not appear after Keyguard")
    capture("home")
    focus()
    shell("hilog -x | grep -iE 'sadique_desktop|sadique.desktop' | tail -15")
    shell("uinput -K -d 1 -u 1")
    time.sleep(3)
    capture("HomeKey")
    time.sleep(2)
    capture("WeatherMotion")
    if tap_text("Weather unavailable  ·  Retry"):
        time.sleep(10)
        capture("WeatherRetry")
    with Image.open(out/"HomeKey.png") as shot:
        r,g,b=shot.getpixel((386,668))
        assert b>150 and r<95 and g<155, "Sadique dock missing after Home"
    focus()
    shell("param get persist.time.timezone; aa dump -a | grep org.sadique.desktop")
    shell("bm dump -n org.sadique.store | grep -i -E 'ability|mainElement' | head -30")
    shell("uinput -T -c 312 666")
    time.sleep(1)
    capture("AppsMenu")
    assert tap_text("App Store"), "Store missing from Desktop menu"
    time.sleep(7)
    capture("Store")
    assert "org.sadique.store" in shell("aa dump -a | grep org.sadique.store"), "Glass Store missing"
    # Only try the official catalog's verified Oniro Browser on this throwaway image.
    def packages():
        return set(shell('bm dump -a').splitlines())
    before=packages()
    if tap_text("Oniro Browser"):
        time.sleep(2)
        capture("StoreDetails")
        if tap_text("Get") or tap_text("Install"):
            time.sleep(6)
            capture("StoreGet")
            if tap_text("Install"):time.sleep(5)
            time.sleep(6)
            capture("InstallResult")
            print("New packages",sorted(packages()-before),flush=True)
    results=[]
    for name in ("Browser","Video","Desktop"):
        bundle="org.sadique."+name.lower()
        if bundle not in shell("bm dump -a | grep "+bundle):
            raise RuntimeError("Package missing on first boot: "+bundle)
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
            for label,x,y in [('Files',388,666),('Control',891,666),('NewFolder',628,67)]:
                if label!='NewFolder' or not tap_text('New folder'):shell(f"uinput -T -c {x} {y}")
                time.sleep(2)
                capture(label)
                if label=='Control':
                    shell('uinput -T -c 1145 465')
                    time.sleep(2)
                    capture('Volume')
                    time.sleep(2)
                    capture('SkyMotion')
                    shell("hilog -x | grep -iE 'setvolume|api.open-meteo|setstreamvolume' | tail -10")
            for title in ['List','Grid','Stay awake','Dim desktop','New document','Save','Close','New sheet','Save','Close']:
                if title=='Close':
                    # The active document is above the Files and Control Center buttons.
                    shell('uinput -T -c 1197 78')
                    time.sleep(1)
                elif not tap_text(title):
                    print('No matching control',title,flush=True)
                    continue
                capture('Action-'+title.replace(' ','-'))
                if title=='Save':
                    shell('ls -la /data/app/el2/100/base/org.sadique.desktop/haps/entry/files/Documents')
                if title=='Close' and tap_text('Discard'):time.sleep(1)
            shell('uinput -T -c 312 666')
            time.sleep(1)
            capture('Launcher')
            if tap_text('PDF guide'):
                time.sleep(5)
                capture('Reader')
            shell('uname -a; cat /proc/1/comm; cat /proc/mounts | grep /dev/block/dm-; param get const.ohos.fullname')
            shell('uinput -T -c 1196 67')
            time.sleep(2)
            shell('uinput -T -c 312 666')
            time.sleep(1)
            if tap_text('App Store'):
                time.sleep(4)
                capture('MenuStore')
        if name=="Browser":
            shell("uinput -T -c 1138 71")
            time.sleep(1)
            capture("Maximized")
            shell("uinput -T -c 1180 35")
            time.sleep(1)
            capture("Restored")
            shell("uinput -T -c 1089 71")
            time.sleep(2)
            capture("Minimized")
        if name=="Video":
            if not tap_text("▶   Play sample"):shell("uinput -T -c 640 361")
            time.sleep(4)
            capture("playing")
            time.sleep(4)
            capture("progress")
    assert all(results), "Apps did not launch"

finally:
    server.terminate()
    p.terminate()
    p.wait(timeout=10)
