"""Capture the guest display from QEMU. No desktop mockups or overlays."""
import json, socket, subprocess, time, os
from PIL import Image, ImageOps

s=socket.socket(socket.AF_UNIX)
for _ in range(100):
    try:
        s.connect("test.sock")
        break
    except (FileNotFoundError,ConnectionRefusedError):
        time.sleep(.1)
stream=s.makefile('rwb',buffering=0)
assert 'QMP' in json.loads(stream.readline())
def cmd(name, **kwargs):
    stream.write((json.dumps(dict(execute=name,arguments=kwargs))+'\n').encode())
    while True:
        data=json.loads(stream.readline())
        if 'error' in data:
            raise RuntimeError(data)
        if 'return' in data:
            return data['return']
cmd('qmp_capabilities')
def events(*args):
    cmd('input-send-event',events=list(args))
def move(x,y):
    events(*[dict(type='abs',data=dict(axis=k,value=int(32767*v))) for k,v in [('x',x),('y',y)]])
def mouse(down):
    events(dict(type='btn',data=dict(button='left',down=down)))
def close():
    cmd('send-key',keys=[dict(type='qcode',data=k) for k in ['alt','f4']])
fps=4
encoder=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080','-r',str(fps),'-i','-','-an','-c:v','libx264','-preset','ultrafast','-threads','2','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart','SadiqueOS-QEMU.mp4'],stdin=subprocess.PIPE)
shots={55:'start',65:'early',77:'middle',160:'desktop',174:'files',190:'control',206:'menu'}
actions={192:close,194:close}
for at,delta in [(162,-373),(178,465),(196,-488)]:
    actions[at]=lambda dx=delta:move(.5+dx/w,1-80/h)
    actions[at+1]=lambda:mouse(True)
    actions[at+2]=lambda:mouse(False)
    actions[at+3]=lambda:move(.68,.64)
start=time.monotonic()
cmd('cont')
try:
    for i in range(210*fps):
        t=i/fps
        time.sleep(max(0,start+t-time.monotonic()))
        if t in actions:
            actions[t]()
        cmd('screendump',filename=os.path.abspath('frame.ppm'))
        with Image.open('frame.ppm') as im:
            w,h=im.size
            if t in shots:
                im.save(shots[t]+'.png')
            frame=ImageOps.pad(im,(1920,1080)) if im.size!=(1920,1080) else im
            data=frame.tobytes()
        encoder.stdin.write(data)
finally:
    encoder.stdin.close()
    assert encoder.wait()==0
    cmd('quit')
print('Recorded seconds',round(time.monotonic()-start,1))
with Image.open('desktop.png') as shot:
    assert shot.size==(1920,1080),shot.size
    r,g,b=shot.convert('RGB').getpixel((200,380))
    assert b>r and b>35,'Desktop wallpaper did not load'
with Image.open('menu.png') as menu, Image.open('desktop.png') as desktop:
    from PIL import ImageChops
    change=ImageChops.difference(menu.convert('RGB'),desktop.convert('RGB')).crop((650,380,1250,850)).convert('L')
    assert sum(change.histogram()[25:])>10000,'Launcher did not open'
