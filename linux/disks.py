"""Only return whole blank disks or explicitly eligible Linux partitions."""
import json, subprocess, re

EFI='c12a7328-f81f-11d2-ba4b-00a0c93ec93b'
BIOS='21686148-6449-6e6f-744e-656564454649'
LINUX='0fc63daf-8483-4772-8e79-3d69d8477de4'
SWAP='0657fd6d-a4ab-43c4-84e5-0933c84b4f4f'
MS='ebd0a0a2-b9e5-4433-87c0-68b6b72699c7'
GIB=1024**3

def idle(d):
    return not d.get('ro',True) and not any(d['mountpoints']) and not d.get('children')

def live_disk():
    # Live boot medium (USB/SD jis se boot huwa) kabhi install target
    # nahi banna chahiye, warna apni hi live disk mit jayegi. Casper
    # medium /cdrom ya /run/live/medium par mount karta hai.
    for mount in ('/cdrom','/run/live/medium','/isodevice'):
        try:
            src=subprocess.check_output(['findmnt','-no','SOURCE',mount],
                                        text=True).strip()
        except Exception:
            continue
        m=re.fullmatch(r'(/dev/(?:sd[a-z]+|vd[a-z]+|nvme[0-9]+n[0-9]+|mmcblk[0-9]+))(?:p?[0-9]+)?',src)
        if m:return m.group(1)
    return ''

def safe_disk(d):
    # Sab storage (user 2027-01-02): NVMe, M.2 SATA/SATA (sd), USB
    # storage, eMMC aur SD card (mmcblk), virtio (vd, VM). Sirf live
    # boot medium aur mounted/read-only disk bahir rehti hai.
    return bool(re.fullmatch(r'/dev/(sd[a-z]+|vd[a-z]+|nvme[0-9]+n[0-9]+|mmcblk[0-9]+)',d['path'])
                and d['type']=='disk' and d['path']!=live_disk()
                and not d['ro'] and not any(d['mountpoints']) and not d.get('fstype')
                and all(c['type']=='part' and idle(c) for c in d.get('children',[])))

def eligible(d):
    return safe_disk(d) and not d.get('children') and not d.get('pttype') and d['size']>=20*GIB

def disks():
    fields='NAME,PATH,TYPE,RM,RO,SIZE,MODEL,SERIAL,TRAN,FSTYPE,FSAVAIL,MOUNTPOINTS,PTTYPE,PARTTYPE,UUID,PARTUUID,MAJ:MIN,START,LABEL,PARTLABEL,LOG-SEC'
    data=subprocess.check_output(['lsblk','--tree','-Jbpo',fields])
    return [d for d in json.loads(data)['blockdevices'] if safe_disk(d)]

def kind(p):
    return (p.get('parttype') or '').lower()

def plans(d,uefi):
    if not safe_disk(d):return []
    if eligible(d):return [dict(disk=d,root='',efi='',dual=False)]
    if d.get('pttype')!='gpt':return []
    parts=d.get('children',[])
    # Only our own crypto_LUKS root is listed (partlabel SadiqueOS or
    # adjacent labelled recovery), so an encrypted install can be
    # recovered/reinstalled.  A foreign LUKS partition is never
    # offered as a format target.
    def has_recovery(root):
        # Already split on a previous install/recovery: the adjacent
        # labelled 4 GiB partition is reused, never carved again.
        try:
            sector=int(root.get('log-sec') or 512)
            root_end=int(root.get('start') or 0)*sector+root['size']
        except (TypeError,ValueError):
            return False
        for part in parts:
            if part is root:continue
            label=(part.get('partlabel') or part.get('label') or '')
            if label!='SadiqueRecovery' or part['size']<3800*1024**2:continue
            try:start=int(part.get('start') or 0)*int(part.get('log-sec') or sector)
            except (TypeError,ValueError):continue
            if abs(start-root_end)<=2*1024**2:return True
        return False
    def own_luks(p):
        return (p.get('fstype')=='crypto_LUKS' and
                ((p.get('partlabel') or p.get('label') or '')=='SadiqueOS'
                 or has_recovery(p)))
    roots=[p for p in parts
           if ((kind(p)==LINUX and p['fstype'] in ('ext4',None,''))
               or own_luks(p))
           and (p['size']>=16_000_000_000+4*GIB
                or (p['size']>=16_000_000_000 and has_recovery(p)))]
    esps=[p for p in parts if kind(p)==EFI and p['fstype']=='vfat' and p['size']>=95*1024**2]
    windows=any(kind(p)==MS or p.get('fstype') in ('ntfs','BitLocker') for p in parts)
    if not uefi and (windows or not any(kind(p)==BIOS and p['size']>=1048576 for p in parts)):return []
    return [dict(disk=d,root=p['path'],efi=e['path'],dual=dual)
            for p in roots for e in esps for dual in ([True,False] if uefi and windows else [False])]

def swaps(plan):
    return [p['path'] for p in plan['disk'].get('children',[])
            if kind(p)==SWAP and p['fstype']=='swap' and p.get('uuid')]

def valid_size(plan,mb):
    # Reserve ESP 512 MiB + BIOS 2 MiB + layout slack 64 MiB +
    # recovery 4 GiB, matching system_tools.layout_reserve_bytes.
    reserve=(512+2+64)*1024**2+4*GIB
    return type(mb) is int and (mb==0 or (not plan['root'] and
        16000<=mb<=(plan['disk']['size']-reserve)//1000000))

def available():
    import os
    return [plan for d in disks() for plan in plans(d,os.path.isdir('/sys/firmware/efi'))]
