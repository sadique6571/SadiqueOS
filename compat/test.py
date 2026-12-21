"""Actual BIOS and UEFI live boots, deliberately with no guest hard disks."""
from pathlib import Path
import subprocess as sp,time,shutil
from PIL import Image
out=Path('proof')
out.mkdir(exist_ok=True)
for mode in ('bios','uefi'):
    extra=[]
    if mode=='uefi':
        shutil.copyfile('/usr/share/OVMF/OVMF_VARS_4M.fd','vars.fd')
        extra=['-drive','if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd',
               '-drive','if=pflash,format=raw,file=vars.fd']
    log=out/(mode+'.log')
    p=sp.Popen(['qemu-system-x86_64','-machine','q35','-cpu','host','-accel','kvm','-smp','2','-m','4096',
                '-vga','std' if mode=='bios' else 'virtio','-display','none','-serial','file:'+str(log),
                '-monitor','stdio','-nic','user,model=e1000e','-device','qemu-xhci','-device','usb-tablet',
                '-cdrom','SadiqueOS-Compatibility.iso','-boot','d',*extra],stdin=sp.PIPE,stdout=sp.DEVNULL)
    try:
        ready=False
        for t in range(150):
            time.sleep(1)
            assert p.poll() is None,mode
            if log.exists() and 'SAD_COMPAT_READY' in log.read_text(errors='replace'):
                ready=True
            if ready or t%15==14:
                time.sleep(1)
                frame=Path(mode+'.ppm')
                frame.unlink(missing_ok=True)
                p.stdin.write(f'screendump {frame}\n'.encode())
                p.stdin.flush()
                time.sleep(.6)
                if frame.exists():
                    with Image.open(frame) as im:
                        im.save(out/f'{mode}-{t}.png')
                        if ready:
                            assert len(set(im.resize((80,60)).getdata()))>64
            if ready:break
        assert ready,mode+' did not reach the hardware controls'
        print(mode,'live host reached the hardware controls',flush=True)
    finally:
        p.terminate()
        p.wait(timeout=15)
