"""Exercise the real ISO against two disposable SATA files only."""
from pathlib import Path
from PIL import Image
import os, re, shutil, subprocess, time, hashlib
nvme=os.getenv("TARGET")=="nvme"
out=Path("proof")
out.mkdir(exist_ok=True)
subprocess.run(["sudo","setfacl","-m","u:"+subprocess.check_output(["id","-un"],text=True).strip()+":rw","/dev/kvm"],check=True)
for name in ("other.raw","test.raw"):
    with open(name,"xb") as f:
        f.truncate(10*1024**3 if name=="test.raw" and nvme else 8589934592)
        if name=="other.raw":
            f.seek(2097152)
            f.write(b"KEEP")
def digest():
    with open("other.raw","rb") as f:
        return hashlib.file_digest(f,"sha256").digest()
before=digest()
shutil.copyfile("/usr/share/OVMF/OVMF_VARS_4M.fd","vars.fd")
log=out/"setup.log"
target=("-drive file=test.raw,format=raw,if=none,id=nv -device nvme,drive=nv,serial=SDQtest" if nvme else
        "-drive file=test.raw,format=raw,if=ide,index=1")
p=subprocess.Popen(f"""qemu-system-x86_64 -machine q35 -cpu host -accel kvm -smp 2 -m 3072
    -display none -vga std -serial file:{log} -monitor stdio -nic none -no-reboot
    -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd
    -drive if=pflash,format=raw,file=vars.fd -drive file=other.raw,format=raw,if=ide,index=0
    {target} -cdrom SadiqueOS.iso -boot d""".split(),
    stdin=subprocess.PIPE,stdout=subprocess.DEVNULL)
def send(s):
    p.stdin.write((s+"\n").encode())
    p.stdin.flush()
steps=[("0 0","click"),("1 0","ret"),("7 0","ret"),("1 0","down"),("1 0","ret"),
       ("3 1","spc"),("3 1","ret"),("6 1","ret")]
if nvme: steps.insert(5,("3 1","end"))
step=hold=0
last=0
try:
    for n in range(1200):
        time.sleep(.48)
        if p.poll() is not None: break
        frame=Path("setup.ppm")
        frame.unlink(missing_ok=True)
        send("screendump setup.ppm")
        for _ in range(40):
            try:
                with Image.open(frame) as im:
                    im.load()
                    im.save(out/f"setup-{n:04}.jpg",quality=94)
                break
            except OSError:
                time.sleep(.01)
        pages=re.findall(r"SDQ_PAGE (\d+ \d+)",log.read_text(errors="ignore"))
        page=pages[-1] if pages else ""
        if n-last>400 or page.startswith("8 "): break
        if step>=len(steps) or page!=steps[step][0]: continue
        hold+=1
        if hold<6: continue
        key=steps[step][1]
        print(n,page,key,flush=True)
        with Image.open(out/f"setup-{n:04}.jpg") as shot:
            pixels=list(shot.resize((64,36)).getdata())
            assert sum(b>55 and b>r+25 for r,g,b in pixels)>500, "Graphical installer not visible"
        if key=="click":
            send("mouse_button 1")
            time.sleep(.15)
            send("mouse_button 0")
        else:
            send("sendkey "+key)
        step+=1
        last=n
        hold=0
    assert p.poll()==0 and step==len(steps), "Setup timed out or crashed"
    assert before==digest(), "First drive changed"
    import json
    table=json.loads(subprocess.check_output(["sfdisk","--json","test.raw"]))["partitiontable"]
    data=table["partitions"][4]
    assert data["name"]=="sdqdata" and data["size"]>=11796480
    if nvme: assert data["size"]>15*1048576
    print("Verified installation on second drive and unchanged first drive")
finally:
    if p.poll() is None:
        p.terminate()
        p.wait(timeout=15)
    print(log.read_text(errors="ignore")[-1800:])
