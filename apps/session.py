"""Install the SadiqueOS boot session and matching artwork on a fresh image."""
from pathlib import Path
import json,subprocess as sp,tempfile
image=Path('images/system.img')
if image.is_symlink() or not image.is_file() or image.stat().st_size!=3072*1048576:
    raise ValueError("Expected fresh Oniro system.img")
def debug(cmd,write=False):
    return sp.check_output(['debugfs']+(['-w'] if write else [])+['-R',cmd,str(image)],stderr=sp.DEVNULL)
def install(src,path,mode='0644'):
    if debug('stat '+path):debug('rm '+path,True)
    debug('write '+str(src)+' '+path,True)
    debug('set_inode_field '+path+' mode 010'+mode,True)
    if debug('cat '+path)!=src.read_bytes():raise ValueError(path)
with tempfile.TemporaryDirectory(dir='.') as tmp:
    folder=Path(tmp)
    # Use stock Keyguard's wallpaper layer. No unlock calls or captured input.
    source=Path('harmony/visual/art.cpp').read_text().split('int main(')[0]
    code=folder/'session.cpp'
    code.write_text(source+"""
int main(){
 Canvas scene; sky(scene); scene.save("wallpaperdefault.png");
 ink(0x050C27,.22); cairo_paint(c);
 box(403,94,474,356,48); grad(405,95,860,448,0x263F88,0x382767,0x09204B,.49); cairo_fill(c);
 box(403,94,474,356,48); ink(0xA3CCFF,.48); stroke(1.4);
 brand(640,362,.62);
 label("SadiqueOS",640,421,22,0xEFF5FF,true);
 scene.save("wallpaperlockdefault.png");
}
""")
    sp.run(['g++','-O2',code,'-l:libcairo.so.2','-o',folder/'art'],check=True)
    sp.run(['./art'],cwd=folder,check=True)
    for name in ['wallpaperdefault','wallpaperlockdefault']:
        output=folder/(name+'.jpeg')
        sp.run(['ffmpeg','-loglevel','error','-i',folder/(name+'.png'),'-q:v','2',output],check=True)
        install(output,'/system/etc/'+output.name)
    install(Path('apps/home.sh'),'/system/etc/sadique-home.sh')
    for path in ['/system/etc','/system/etc/param','/system/app','/system/priv-app','/system/etc/wallpaper','/system/etc/wallpaper_service','/system/etc/theme','/system/product/etc','/system/etc/global']:
        for line in debug('ls -p '+path).decode().splitlines():
            if any(word in line.lower() for word in ('wall','theme','lock','scene','background')):
                print(path,line,flush=True)
    name='sadique_desktop'
    trigger='bootevent.boot.completed=true'
    service={'name':name,'path':['/system/bin/sh','/system/etc/sadique-home.sh'],
             'once':1,'disabled':1,'start-mode':'condition','uid':'shell','gid':['shell','log'],
             'permission':['ohos.permission.START_ABILITIES_FROM_BACKGROUND','ohos.permission.DUMP']}
    cfg=folder/'sadique.cfg'
    cfg.write_text(json.dumps({'jobs':[{'name':'param:'+trigger,'condition':trigger,'cmds':['start '+name]}],'services':[service]}))
    install(cfg,'/system/etc/init/sadique.cfg','0500')
