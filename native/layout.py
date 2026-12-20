"""Map the two vendor fstab variants to the checked SATA data partition."""
import subprocess as sp
from pathlib import Path
image=Path('images/vendor.img')
def read(cmd):
    return sp.check_output(['debugfs','-R',cmd,str(image)],stderr=sp.DEVNULL)
for variant in ('emulator','x86_general'):
    for name,old,new in [('fstab.{}','/dev/block/vdd ','/dev/block/sda5'),
                          ('init.{}.cfg',' "syncexec /system/bin/resize2fs /dev/block/vdd"','"syncexec /system/bin/resize2fs /dev/block/sda5"')]:
        path='/etc/'+name.format(variant)
        original=read('cat '+path)
        if new.encode() in original: continue
        assert original.count(old.encode())==1
        data=original.replace(old.encode(),new.encode())
        assert len(data)==len(original)<=4096
        off=int(read('blocks '+path).strip())*4096
        with image.open('r+b') as f:
            f.seek(off)
            assert f.read(len(original))==original
            f.seek(off)
            f.write(data)
        assert read('cat '+path)==data
