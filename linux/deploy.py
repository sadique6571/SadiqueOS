#!/usr/bin/python3 -I
import sys, json, subprocess, os, fcntl
from pathlib import Path
sys.path.insert(0,'/usr/local/bin')
from disks import available, swaps, disks, valid_size

def deploy():
    if os.getuid()!=0 or 'boot=casper' not in Path('/proc/cmdline').read_text().split():
        raise SystemExit('Use a live session')
    with open('/run/sadique-install.lock','w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        req=json.load(sys.stdin)
        if req=='partition':
            paths=[d['path'] for d in disks()]
            if not paths:raise SystemExit('No available disks')
            env=dict(os.environ,GTK_THEME='Midnight',XDG_CONFIG_DIRS='/etc/xdg')
            subprocess.run(['/usr/sbin/gparted',*paths],check=True,env=env)
            return
        plan,password,swap,fmt,mb=req
        if plan not in available() or len(password)<10 or any(c in password for c in '\r\n:\0'):
            raise SystemExit('Invalid credentials or disk changed')
        if swap not in ['0','2','4','8',*swaps(plan)] or fmt not in ['format','reuse']:
            raise SystemExit('Invalid options')
        if not plan['root'] and fmt!='format':raise SystemExit('Blank disk requires format')
        if not valid_size(plan,mb):raise SystemExit("Invalid partition size")
        args=[plan['disk']['path'],plan['root'],plan['efi'],str(int(plan['dual'])),swap,fmt,str(mb)]
        with open('/var/log/sadique-install.log','w') as log:
            with subprocess.Popen(['/usr/local/sbin/sadique-copy',*args],stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace') as proc:
                proc.stdin.write(password+'\n')
                proc.stdin.close()
                for line in proc.stdout:
                    log.write(line)
                    if line.startswith('Installer failed at line '):print('FAIL '+line.strip(),flush=True)
                    if line.startswith('STAGE '):
                        log.flush()
                        print(line.strip(),flush=True)
                if proc.wait():raise SystemExit('Copy failed')
deploy()
