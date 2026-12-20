"""SadiqueOS changes to the GPL-3.0-or-later Oniro Store client, 2026-12-20."""
import json,sys,shutil,subprocess as sp
from pathlib import Path
root=Path(sys.argv[1]).resolve()
main=root/'entry/src/main'
res=main/'resources'
palette=dict(start_window_background='091334',brand='66DBFF',on_brand='061735',
             brand_soft='AA374E98',on_brand_soft='A9EFFF',magenta='A88BFF',cyan='6EEFFF',
             hero_start='A52E4C9B',hero_end='96582CCA',on_hero='FFFFFF',on_hero_secondary='DCEBFF',
             bg='E10E1740',surface='CF1E2B5D',surface_variant='C536427D',skeleton='344884',
             text_primary='F6FAFF',text_secondary='CEDAFE',text_tertiary='B8CAFC',divider='547AAEFF',
             success='75F4C6',success_soft='274F63',danger='FFA4BA',danger_soft='69335B',
             warning='FFD885',tab_bar='E00A143D',tab_inactive='BCD0FF',scrim='A0050A1D')
for path in res.glob('*/element/color.json'):
    colors=json.loads(path.read_text())
    for item in colors['color']:item['value']='#'+palette[item['name']]
    path.write_text(json.dumps(colors,indent=2))
def change(path,a,b):
    data=path.read_text()
    if a not in data:raise ValueError((path,a))
    path.write_text(data.replace(a,b))
change(root/'AppScope/app.json5','org.oniroproject.oniro_appstore','org.sadique.store')
for base in (root/'AppScope/resources',res):
    for p in base.glob('*/element/string.json'):
        if 'Oniro App Store' in p.read_text():change(p,'Oniro App Store','Sadique Store')
source=Path('harmony/visual/art.cpp').read_text().split('int main(')[0]
Path('store-art.cpp').write_text(source+'int main(){Canvas pc;sky(pc);pc.save("silk.png");Canvas logo(192,192);brand(96,96,1.94);logo.save("mark.png");}')
sp.run(['g++','-O2','store-art.cpp','-l:libcairo.so.2','-o','store-art'],check=True)
sp.run(['./store-art'],check=True)
for item in ('silk.png','mark.png'):shutil.copyfile(item,res/'base/media'/item)
ets=main/'ets'
hero=ets/'pages/tabs/DiscoverTab.ets'
change(hero,'app.media.store_icon','app.media.mark')
change(hero,'#66FF27B7','#664883FF')
change(hero,'#00FF27B7','#004883FF')
change(hero,".backgroundColor($r('app.color.bg'))",".backgroundColor(Color.Transparent)")
page=ets/'pages/Index.ets'
change(page,'    Navigation(navStack) {',"""    Stack() {
      Image($r('app.media.silk')).width('100%').height('100%').objectFit(ImageFit.Cover)
      Navigation(navStack) {""")
change(page,"    .backgroundColor($r('app.color.bg'))","""    .width('94%').height('92%').borderRadius(26).clip(true)
    .backgroundColor('#A108163F').backdropBlur(25).border({width:1,color:'#8098CAFF'})
    }.width('100%').height('100%').backgroundColor('#091334')""")
change(ets/'utils/WindowStageUtil.ts','    win.setWindowSystemBarProperties(props)',"""    win.setWindowLayoutFullScreen(true).then(() => win.setWindowSystemBarEnable([])).catch(() => {});
    win.setWindowSystemBarProperties(props)""")
(root/'SADIQUE-CHANGES.md').write_text('SadiqueOS, 20 December 2026. Modified identity, artwork, colours, window and discovery layout. Based on Eclipse Oniro F-OH. See LICENSE and store/build.sh for build instructions. This is an unofficial test build.\n')
