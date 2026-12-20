"""Exercise the real ISO against disposable SATA files only."""
from pathlib import Path
import shutil, subprocess, time
out=Path("proof")
out.mkdir(exist_ok=True)
for empty in (False,True):
    subprocess.run(["sudo","setfacl","-m","u:"+subprocess.check_output(["id","-un"],text=True).strip()+":rw","/dev/kvm"],check=True)
    disk=Path("test.raw" if empty else "nonempty.raw")
    with disk.open("xb") as f:
        f.truncate(8589934592)
        if not empty:
            f.seek(2097152)
            f.write(b"KEEP")
    shutil.copyfile("/usr/share/OVMF/OVMF_VARS_4M.fd","vars.fd")
    log=out/(disk.stem+".log")
    p=subprocess.Popen(f"""qemu-system-x86_64 -machine q35 -cpu host -accel kvm -smp 2 -m 3072
        -display none -vga std -serial file:{log} -monitor stdio -nic none -no-reboot
        -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd
        -drive if=pflash,format=raw,file=vars.fd -drive file={disk},format=raw,if=ide,index=0
        -cdrom SadiqueOS.iso -boot d""".split(),stdin=subprocess.PIPE,stdout=subprocess.DEVNULL)
    sent=False
    try:
        for n in range(600):
            time.sleep(1)
            if p.poll() is not None: break
            if n%15==0:
                p.stdin.write(b"screendump proof/setup.ppm\n")
                p.stdin.flush()
            if empty and not sent and "SDQ_CONFIRM" in log.read_text(errors="ignore"):
                sent=True
                time.sleep(1)
                for key in ["shift-"+x for x in "install"]+["spc","s","d","a","ret"]:
                    p.stdin.write(f"sendkey {key} 70\n".encode())
                    p.stdin.flush()
                    time.sleep(.25)
        assert p.poll()==0, "Setup timed out or crashed"
        s=log.read_text(errors="ignore")
        if empty:
            assert sent and "SDQ_VERIFIED" in s
        else:
            assert "SDQ_REFUSED" in s and "SDQ_CONFIRM" not in s
            with disk.open("rb") as f:
                f.seek(2097152)
                assert f.read(4)==b"KEEP"
        print("Passed",disk,flush=True)
    finally:
        if p.poll() is None:
            p.terminate()
            p.wait(timeout=15)
