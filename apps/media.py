from pathlib import Path
import subprocess as sp,shutil
res=Path('Desktop/entry/src/main/resources/base/media')
source=Path('../harmony/visual/art.cpp').read_text().replace('sky(pc);brand','sky(pc);pc.save("sky.png");brand')
Path('wall.cpp').write_text(source)
sp.run(['g++','-O2','wall.cpp','-l:libcairo.so.2','-o','wall'],check=True)
sp.run(['./wall','native','mark'],check=True)
for folder in (res,Path('Desktop/AppScope/resources/base/media')):
    (folder/'icon.svg').unlink()
    shutil.copyfile('brand.png',folder/'icon.png')
shutil.copyfile('sky.png',res/'sky.png')
shutil.copyfile('brand.png',res/'mark.png')
symbols={
'folder':('<path fill="#66efff" d="M6 82V26Q6 16 16 16H41L51 26H92Q102 26 102 37V82Z"/><rect x="6" y="34" width="96" height="62" rx="11" fill="url(#g)"/><path d="M38 71H70" stroke="white" stroke-width="5"/>','#14deff','#1146ee'),
'drive':('<path d="M8 65L23 23Q25 17 33 17H75Q83 17 85 23L100 65Z" fill="url(#g)"/><rect x="7" y="57" width="94" height="33" rx="12" fill="#557bff" stroke="#9dffff" stroke-width="3"/><circle cx="83" cy="74" r="4" fill="white"/>','#65faff','#2725be'),
'page':('<rect x="18" y="7" width="72" height="94" rx="11" fill="url(#g)"/><path d="M31 36H78 M31 53H78 M31 70H62" stroke="white" stroke-width="6"/>','#5396ff','#5425df'),
'switches':('<rect x="4" y="4" width="100" height="100" rx="28" fill="url(#g)"/><path d="M21 36H87M21 72H87" stroke="white" stroke-width="7"/><circle cx="41" cy="36" r="12" fill="white"/><circle cx="70" cy="72" r="12" fill="white"/>','#03bcf0','#6d25db')}
for name,(paths,a,b) in symbols.items():
    (res/(name+'.svg')).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="108" height="108" viewBox="0 0 108 108"><defs><linearGradient id="g" x2="0.35" y2="1"><stop stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient></defs>{paths}</svg>')
for app in ['Browser','Video']:
    shutil.copyfile(app+'/AppScope/resources/base/media/icon.svg',res/(app.lower()+'.svg'))
    target=Path(app+'/entry/src/main/resources/base/media')
    shutil.copyfile('sky.png',target/'sky.png')
    shutil.copyfile('brand.png',target/'mark.png')
