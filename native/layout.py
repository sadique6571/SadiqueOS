"""Set stable GPT references in both vendor profiles on fresh build images."""
import subprocess as sp
from pathlib import Path
image=Path('images/vendor.img')
def read(cmd):
    return sp.check_output(['debugfs','-R',cmd,str(image)],stderr=sp.DEVNULL)
for variant in ('emulator','x86_general'):
    for name in ('fstab.{}','init.{}.cfg'):
        path='/etc/'+name.format(variant)
        original=read('cat '+path)
        new=b'/dev/block/dm-3'
        if new in original: continue
        old=b'/dev/block/vdd' if b"/dev/block/vdd" in original else b"/dev/block/sda5"
        assert original.count(old)==1
        data=original.replace(old,new)
        pad=len(data)-len(original)
        if pad>0:
            assert b" "*pad in data
            data=data.replace(b" "*pad,b"",1)
        elif pad<0: data=data.replace(new,new+b" "*(-pad),1)
        assert len(data)==len(original)<=4096
        off=int(read('blocks '+path).strip())*4096
        with image.open('r+b') as f:
            f.seek(off)
            assert f.read(len(original))==original
            f.seek(off)
            f.write(data)
        assert read('cat '+path)==data
