"""Locate only the drive names in GRUB and vendor mount metadata on a fresh build."""
import re,subprocess as sp,sys
from pathlib import Path
raw=Path('SadiqueOS.raw')
def start(idx):
    text=sp.check_output(['sgdisk','-i',str(idx),str(raw)],text=True)
    return int(re.search(r'First sector: (\d+)',text)[1])*512
with raw.open('rb') as disk:
    def scan(offset,n,patterns):
        disk.seek(offset)
        data=disk.read(n)
        for item in patterns:
            if data.count(item)!=1: raise RuntimeError(str(item))
            pos=offset+data.index(item)+item.index(b'sda')+2
            disk.seek(pos-2)
            assert disk.read(3)==b'sda'
            print(pos)
    scan(start(1),96*1048576,[b'sdq.disk=sda']+[b'/dev/block/sda'+i+b'@' for i in [b'2',b'3',b'4']])
    base=start(4)
    for variant in ['emulator','x86_general']:
        for filename in ['fstab.'+variant,'init.'+variant+'.cfg']:
            block=int(sp.check_output(['debugfs','-R','blocks /etc/'+filename,'images/vendor.img'],stderr=sp.DEVNULL))
            scan(base+4096*block,4096,[b'/dev/block/sda5'])
