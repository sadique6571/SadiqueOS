"""Exercise the installed GRUB Windows hotkey on a second, disk-only UEFI boot."""
import socket, json, time, os
from pathlib import Path
s=socket.socket(socket.AF_UNIX)
for _ in range(100):
    try:
        s.connect('test.sock')
        break
    except (FileNotFoundError,ConnectionRefusedError):
        time.sleep(.1)
stream=s.makefile('rwb',buffering=0)
assert 'QMP' in json.loads(stream.readline())
def cmd(name,**args):
    stream.write((json.dumps(dict(execute=name,arguments=args))+'\n').encode())
    while True:
        data=json.loads(stream.readline())
        if 'return' in data:return
        if 'error' in data:raise RuntimeError(data)
cmd('qmp_capabilities')
cmd('cont')
try:
    for n in range(200):
        time.sleep(.45)
        if b'EFI_HANDOFF_OK' in Path('handoff.log').read_bytes():break
        cmd('send-key',keys=[dict(type='qcode',data='w')])
        if n%6==4:cmd('screendump',filename=os.path.abspath('chain.png'),format='png')
    else:raise RuntimeError('Firmware handoff not observed')
finally:cmd('quit')
