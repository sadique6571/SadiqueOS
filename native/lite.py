"""Shrink fresh Oniro build images only. No host disks or installed files."""
import json,subprocess as sp
from pathlib import Path
root=Path('images')
system=root/'system.img'
vendor=root/'vendor.img'
data=root/'userdata.img'
for path,mib in ((system,3072),(vendor,500),(data,4096)):
    if path.is_symlink() or not path.is_file() or path.stat().st_size!=mib*1048576:
        raise ValueError(f'Expected a fresh v7.0.6 build image: {path}')
def inspect(cmd):
    return sp.check_output(['debugfs','-R',cmd,str(system)],stderr=sp.DEVNULL)
def update(cmd):
    sp.run(['debugfs','-w','-R',cmd,str(system)],check=True)
def blocks(path):
    return list(map(int,inspect('blocks '+path).split()))
def replace(path,content):
    original=inspect('cat '+path)
    chunks=blocks(path)
    if len(chunks)!=(len(original)+4095)//4096 or len(content)>len(original):
        raise ValueError(path)
    content=content.ljust(len(original))
    with system.open('r+b') as f:
        for i,b in enumerate(chunks):
            piece=slice(i*4096,(i+1)*4096)
            f.seek(b*4096)
            if f.read(len(original[piece]))!=original[piece]: raise ValueError(path)
            f.seek(b*4096)
            f.write(content[piece])
    if inspect('cat '+path)!=content: raise ValueError(path)
apps={
 'com.ohos.callsetting':'CallSetting.hap',
 'com.ohos.callui':'CallUI.hap',
 'com.ohos.callrecorder':'CallRecorder.hap',
 'com.ohos.simcardmanagement':'simcardmanagement.hap',
 'com.ohos.mms':'Mms.hap',
 'com.huawei.ohos.superbrightflashlight':'SuperBrightFlashlight.hap',
 'com.ohos.distributedmusicplayer':'Music_Demo.hap',
 'com.ohos.tips':'Tips.hap',
}
remove=set(apps)|{'ohos.samples.flashlight'}
for name in ('install_list','install_list_capability','install_list_permissions'):
    path='/system/etc/app/'+name+'.json'
    obj=json.loads(inspect('cat '+path))
    rows=obj if isinstance(obj,list) else obj['install_list']
    rows[:]=[r for r in rows if r.get('bundleName',r.get('app_dir','').split('/')[-1]) not in remove]
    if name=='install_list' and Path('preload').is_dir():
        for title in ('Browser','Video','Desktop','Store'):
            source=Path('preload')/(title+'.hap')
            folder='/system/app/org.sadique.'+title.lower()
            dest=folder+'/'+source.name
            if not source.is_file() or source.is_symlink() or not source.stat().st_size:
                raise ValueError(source)
            update('mkdir '+folder)
            update('write '+str(source)+' '+dest)
            update('set_inode_field '+dest+' mode 0100644')
            if inspect('cat '+dest)!=source.read_bytes(): raise ValueError(dest)
            rows.append(dict(app_dir=folder,removable=title not in ('Desktop','Store')))
    replace(path,json.dumps(obj,separators=(',',':')).encode())
total=0
files=['/system/etc/demo.wav','/system/etc/dynamic.wav']
for bundle,hap in apps.items():
    folder='/system/app/'+bundle
    listing=inspect('ls -p '+folder).decode().splitlines()
    names=[s.split('/')[5] for s in listing if s and s.split('/')[5] not in ('.','..','')]
    if names!=[hap]: raise ValueError((bundle,names))
    files.append(folder+'/'+hap)
for path in files:
    original=inspect('cat '+path)
    if not original: raise ValueError(path)
    total+=len(original)
    update('rm '+path)
    if inspect('stat '+path): raise ValueError(path)
    if path.endswith('.hap'): update('rmdir '+path.rsplit('/',1)[0])
print('Removed payload bytes:',total)
if len(inspect("stats")) == 0: raise ValueError("missing filesystem")
# The pinned ext4 image overestimates its minimum size. Only shrink a checked scratch image.
import re
stats=inspect("stats").decode()
if 786432-int(re.search(r"Free blocks:\s+(\d+)",stats)[1])>470000: raise ValueError("insufficient spare blocks")
for img,mib in [(system,2048),(vendor,256),(data,5760)]:
    sp.run(['e2fsck','-fp','-E','discard',str(img)],check=True)
    sp.run(['resize2fs','-f',str(img),str(mib)+'M'],check=True)
    sp.run(['e2fsck','-fn',str(img)],check=True)
    if img.stat().st_size!=mib*1048576: raise ValueError(img)
print('User data: 4096 -> 5760 MiB')
