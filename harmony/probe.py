"""Record fresh guest frames in CI. A visible lock screen alone is not a desktop test."""
import subprocess as sp
import time
from pathlib import Path
from PIL import Image, ImageStat

out = Path('probe')
out.mkdir(exist_ok=True)
# Use the same disks, CPU, graphics adapter, input and command line as session.
cmd = Path('harmony/session').read_text().replace('/opt/oniro','images').replace(
    'gtk,gl=$gl,zoom-to-fit=on','none').replace('file:/tmp/oniro-serial.log','pipe:../console')
p = sp.Popen(['bash','-c',cmd], stdin=sp.PIPE, stdout=sp.DEVNULL)
def send(command):
    p.stdin.write((command+'\n').encode())
    p.stdin.flush()
try:
    start=time.monotonic()
    for n in range(90):
        time.sleep(max(0, start+n+1-time.monotonic()))
        if p.poll() is not None:
            raise RuntimeError('QEMU stopped')
        frame=out/f'{n:03}.ppm'
        send('screendump ../'+str(frame))
        for _ in range(60):
            if frame.exists() and frame.stat().st_size>2764800: break
            time.sleep(.02)
        if not frame.exists() or frame.stat().st_size<2764800: continue
        with Image.open(frame) as im:
            thumb=im.resize((480,270))
            stat=ImageStat.Stat(thumb)
            if n%5==0: print(n, 'mean RGB',tuple(round(x) for x in stat.mean),flush=True)
            if n % 2 == 0:
                thumb.save(frame.with_suffix('.jpg'),quality=87)
        frame.unlink()
        if n in (20,35,50,65,80):
            with open('console.in','w') as serial:
                serial.write('power-shell wakeup\nparam get bootevent.boot.completed\n')
        if n in (28,44,60):
            with open('console.in','w') as serial:
                serial.write('uinput -T -m 640 694 640 120 350\n')
        if n in (40,72,86):
            with open('console.in','w') as serial:
                serial.write('hidumper -s WindowManagerService -a "-a" | head -35\n')
finally:
    p.terminate()
    p.wait(timeout=10)
