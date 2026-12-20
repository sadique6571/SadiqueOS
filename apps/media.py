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

# Keep the same 20-pixel line icons in all three stage projects.
glyphs={
 'minimize':'M4 12H20','maximize':'M5 5H19V19H5Z',
 'restore':'M9 7V4H20V15H17 M4 9H15V20H4Z',
 'close':'M5 5L19 19M5 19L19 5',
 'back':'M4 12H20M11 5L4 12L11 19','forward':'M4 12H20M13 5L20 12L13 19',
 'reload':'M20 10A8 8 0 1 0 19 16M20 4V10H14',
 'volume':'M3 9H7L12 5V19L7 15H3Z M15 8Q20 12 15 16 M18 5Q26 12 18 19',
 'sunlight':'M12 7A5 5 0 1 0 12.01 7 M12 1V4M12 20V23M1 12H4M20 12H23M4 4L6 6M18 18L20 20M4 20L6 18M18 6L20 4',
 'wifi':'M2 8Q12 0 22 8M5 12Q12 6 19 12M8 16Q12 12 16 16M11 19H13',
 'bluetooth':'M6 6L17 17L11 22V2L17 7L6 18',
 'pin':'M12 22Q4 13 5 9A7 7 0 1 1 19 9Q19 14 12 22ZM12 6A3 3 0 1 0 12.01 6',
 'gear':'M12 8A4 4 0 1 0 12.01 8M10 2H14L15 5L18 4L21 8L19 11V13L21 16L18 20L15 19L14 22H10L9 19L6 20L3 16L5 13V11L3 8L6 4L9 5Z'}
for name,path in glyphs.items():
    for app in ('Desktop','Video','Browser'):
        icon=Path(app)/'entry/src/main/resources/base/media'/('line_'+name+'.svg')
        icon.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24"><path d="{path}" fill="none" stroke="white" stroke-width="1.65" stroke-linejoin="round" stroke-linecap="round"/></svg>')

# Layer a warm sun or cool crescent with shaded clouds and precipitation.
for name in ('clear','moon','partly','night','overcast','rain','snow','storm','mist'):
    layers=''
    if name in ('clear','partly'):
        layers+='<circle cx="65" cy="44" r="43" fill="url(#halo)"/><circle cx="65" cy="44" r="26" fill="url(#sun)"/>'
    if name in ('moon','night'):
        layers+='<path d="M73 14A30 30 0 1 0 94 59A34 34 0 0 1 73 14" fill="url(#moon)"/><path d="M89 15L91 23L98 25L91 27L89 34L87 27L80 25L87 23Z" fill="white"/>'
    if name not in ('clear','moon'):
        layers+='<path d="M34 77C10 76 11 48 31 47C38 21 72 21 80 44C94 35 112 48 110 60C132 62 129 82 106 82Z" fill="url(#cloud)"/><path d="M35 82C13 82 17 62 34 61C37 46 62 42 69 64C90 61 99 81 74 83Z" fill="url(#cloud)"/>'
    if name in ('rain','storm','snow','mist'):
        line={'snow':'M37 91h1M65 95h1M91 90h1','rain':'M42 86l-5 11M67 86l-5 11M92 86l-5 11','storm':'M72 71L58 87H69L61 98','mist':'M29 88H106M46 96H91'}[name]
        layers+=f'<path d="{line}" stroke="#BBEEFF" stroke-width="5" stroke-linecap="round" fill="none"/>'
    (res/('wx_'+name+'.svg')).write_text('''<svg xmlns="http://www.w3.org/2000/svg" width="140" height="102" viewBox="0 0 140 102"><defs>
    <radialGradient id="halo"><stop stop-color="#FFF987"/><stop offset="1" stop-color="#FF9224" stop-opacity="0"/></radialGradient>
    <linearGradient id="sun" x2="0" y2="1"><stop stop-color="#FFFEAB"/><stop offset="1" stop-color="#FF9600"/></linearGradient>
    <linearGradient id="moon" x2="0" y2="1"><stop stop-color="#FFFDE1"/><stop offset="1" stop-color="#98C7FF"/></linearGradient>
    <linearGradient id="cloud" x2="0" y2="1"><stop stop-color="#FFFFFF"/><stop offset=".48" stop-color="#D4E6FF"/><stop offset="1" stop-color="#667DAC"/></linearGradient>
    </defs>'''+layers+'</svg>')

# Dock documents and library shortcuts
for name,top,bottom,shape in [
 ('writer','54E7FF','2158F9','<path d="M29 32H79M29 47H79M29 62H79M29 77H62"/>'),
 ('sheets','54EFC7','049457','<rect x="26" y="28" width="56" height="52" rx="4"/><path d="M26 45H82M26 62H82M46 28V80M64 28V80"/>'),
 ('pictures','7AEDFF','782BF3','<circle cx="70" cy="33" r="8" fill="white"/><path fill="white" d="M17 78L45 40L66 65L76 53L93 78Z"/>'),
 ('pdf','FF8298','CE073C','<path d="M42 82C31 94 18 84 30 74C41 64 81 52 85 66C90 82 58 60 49 34C42 12 66 18 57 43C52 58 45 75 42 82Z"/>'),
 ('control','9FB6DB','3B4A7F','<path stroke-width="14" d="M54 19V29M54 79V89M19 54H29M79 54H89M29 29L36 36M72 72L79 79M29 79L36 72M72 36L79 29"/><circle cx="54" cy="54" r="24" stroke-width="13"/>')]:
    (res/('dock_'+name+'.svg')).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="108" height="108" viewBox="0 0 108 108"><defs><linearGradient id="g" x2="0.3" y2="1"><stop stop-color="#{top}"/><stop offset="1" stop-color="#{bottom}"/></linearGradient></defs><rect x="3" y="3" width="102" height="102" rx="26" fill="url(#g)" stroke="#C4DFFF" stroke-width="2"/><g stroke="white" stroke-linecap="round" stroke-linejoin="round" fill="none" stroke-width="5">{shape}</g></svg>')
