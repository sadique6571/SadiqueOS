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
 box(371,116,538,459,48); grad(372,117,908,573,0x263F88,0x382767,0x09204B,.49); cairo_fill(c);
 box(371,116,538,459,48); ink(0xA3CCFF,.48); stroke(1.4);
 brand(640,462,.72);
 label("SadiqueOS",640,531,24,0xEFF5FF,true);
 scene.save("wallpaperlockdefault.png");
}
""")
    sp.run(['g++','-O2',code,'-l:libcairo.so.2','-o',folder/'art'],check=True)
    sp.run(['./art'],cwd=folder,check=True)
    for name in ['wallpaperdefault','wallpaperlockdefault']:
        output=folder/(name+'.jpeg')
        sp.run(['ffmpeg','-loglevel','error','-i',folder/(name+'.png'),'-q:v','2',output],check=True)
        install(output,'/system/etc/'+output.name)
        layer = 'lock' if 'lock' in name else 'home'
        theme = '/system/resource/themes/theme/default/'+layer
        manifest = json.loads(debug('cat '+theme+'/manifest.json'))
        if manifest['image']['src'] != 'oniro_wallpaper.jpeg':
            raise ValueError('Unexpected wallpaper manifest')
        install(output,theme+'/base/resources/oniro_wallpaper.jpeg')
    install(Path('apps/home.sh'),'/system/etc/sadique-home.sh')
    name='sadique_desktop'
    trigger='bootevent.boot.completed=true'
    service={'name':name,'path':['/system/bin/sh','/system/etc/sadique-home.sh'],
             'once':1,'disabled':1,'start-mode':'condition','uid':'shell','gid':['shell','log'],
             'permission':['ohos.permission.START_ABILITIES_FROM_BACKGROUND','ohos.permission.DUMP']}
    cfg=folder/'sadique.cfg'
    cfg.write_text(json.dumps({'jobs':[{'name':'param:'+trigger,'condition':trigger,'cmds':['start '+name]}],'services':[service]}))
    install(cfg,'/system/etc/init/sadique.cfg','0500')

    # SceneBoard bind-mounts the active user's theme into /data/themes/a.
    # Provision only the pristine image, leaving subsequent theme changes alone.
    image=Path('images/userdata.img')
    if image.is_symlink() or not image.is_file() or image.stat().st_size!=4096*1048576:
        raise ValueError('Expected the stock userdata image')
    if debug('stat /service'):
        raise ValueError('Refusing to modify initialized user data')
    def directory(path, mode='0755', owner=3817):
        debug('mkdir '+path,True)
        debug('set_inode_field '+path+' mode 040'+mode[-3:],True)
        for field in ('uid','gid'):
            debug(f'set_inode_field {path} {field} {owner}',True)
    for path in ('/service','/service/el1','/service/el1/public'):
        directory(path,'0711',0)
    base='/service/el1/public/themes'
    for suffix in ('','/100','/100/a','/100/a/app','/100/a/system'):
        directory(base+suffix)
    active=base+'/100/a'
    flag=folder/'flag'
    flag.write_text('1')
    install(flag,active+'/app/flag')
    for layer,resource in [('lock','wallpaperlockdefault.jpeg'),('home','wallpaperdefault.jpeg')]:
        dest=active+'/system/'+layer
        for suffix in ('','/base','/base/resources'):
            directory(dest+suffix)
        manifest=folder/'manifest.json'
        manifest.write_text(json.dumps({'type':'image','image':{'src':'sadique.jpeg'}}))
        install(manifest,dest+'/manifest.json')
        install(folder/resource,dest+'/base/resources/sadique.jpeg')

    # Keyguard can use the bundled fallback before wallpaper_service is ready.
    # Theme its media through the resource manager, keeping SceneBoard signed.
    for root in ('/skin','/app/skin'):
        dest=active+root
        directory(dest)
        for part in ('com.ohos.sceneboard','phone_sceneboard','base','media'):
            dest+='/'+part
            directory(dest)
        install(folder/'wallpaperlockdefault.jpeg',dest+'/wallpaperdefault.jpeg')
