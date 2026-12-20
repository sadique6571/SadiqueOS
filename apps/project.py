"""Create independent stage-model OpenHarmony projects from shared metadata."""
import json, pathlib, shutil
from pathlib import Path
def write(path,obj):
    f=root/path
    f.parent.mkdir(parents=True,exist_ok=True)
    f.write_text(obj if isinstance(obj,str) else json.dumps(obj,indent=2))
for app in ['Browser','Video','Desktop']:
    root=Path(app)
    bundle='org.sadique.'+app.lower()
    entry='entry/src/main/'
    res=entry+'resources/base/'
    write('AppScope/app.json5',{'app':dict(bundleName=bundle,vendor='SadiqueOS',versionCode=1,versionName='0.1.0',icon='$media:icon',label='$string:title')})
    write('build-profile.json5',{'app':dict(products=[dict(name='default',compileSdkVersion=12,compatibleSdkVersion=12,runtimeOS='OpenHarmony')],buildModeSet=[dict(name='debug'),dict(name='release')]),'modules':[dict(name='entry',srcPath='./entry',targets=[dict(name='default',applyToProducts=['default'])])]})
    write('entry/build-profile.json5',dict(apiType='stageMode',targets=[dict(name='default')]))
    write('hvigor/hvigor-config.json5',dict(modelVersion='5.0.0',dependencies={}))
    for d,task in [('', 'appTasks'),('entry/','hapTasks')]:
        write(d+'hvigorfile.ts',"import { "+task+" } from '@ohos/hvigor-ohos-plugin';\nexport default {system: "+task+", plugins: []};\n")
        write(d+'oh-package.json5',dict(modelVersion='5.0.0',name='entry' if d else app.lower(),version='1.0.0',dependencies={}))
    module=dict(name='entry',type='entry',mainElement='EntryAbility',deviceTypes=['default'],deliveryWithInstall=True,installationFree=False,pages='$profile:main_pages',abilities=[dict(name='EntryAbility',srcEntry='./ets/EntryAbility.ets',label='$string:title',icon='$media:icon',startWindowIcon='$media:icon',startWindowBackground='$color:navy',exported=True,skills=[dict(entities=['entity.system.home'],actions=['action.system.home'])])])
    if app=='Desktop':
        module['requestPermissions']=[dict(name='ohos.permission.'+perm) for perm in ('GET_NETWORK_INFO','GET_WIFI_INFO','INTERNET','ACCESS_NOTIFICATION_POLICY')]
    if app=='Browser': module['requestPermissions']=[dict(name='ohos.permission.INTERNET')]
    write(entry+'module.json5',dict(module=module))
    if app=="Browser": write(entry+"resources/rawfile/start.html",Path("start.html").read_text())
    write(res+'element/color.json',dict(color=[dict(name='navy',value='#081330')]))
    write(res+'profile/main_pages.json',dict(src=['pages/Index']))
    for r in ('AppScope/resources/base/',res):
        write(r+'element/string.json',dict(string=[dict(name='title',value='Sadique '+app)]))
        symbol='<path d="M38 28L84 55L38 82Z" fill="white"/>' if app=='Video' else '<circle cx="55" cy="55" r="37" stroke="white" stroke-width="5" fill="none"/><path d="M74 34L62 62L34 76L48 48Z" fill="white"/>'
        write(r+'media/icon.svg','<svg xmlns="http://www.w3.org/2000/svg" width="110" height="110" viewBox="0 0 110 110"><defs><linearGradient id="g" x2="1" y2="1"><stop stop-color="#12D5ED"/><stop offset="1" stop-color="#6924DA"/></linearGradient></defs><rect width="110" height="110" rx="27" fill="url(#g)"/>'+symbol+'</svg>')
    write(entry+'ets/EntryAbility.ets',"""import UIAbility from '@ohos.app.ability.UIAbility'
import window from '@ohos.window'
export default class EntryAbility extends UIAbility {
  onWindowStageCreate(stage: window.WindowStage): void {
    stage.loadContent('pages/Index')
  }
}
""")
    page=Path(app+'.ets').read_text()
    if app=='Desktop':
        parts=['Weather','Welcome','Files','Controls','Office','Reader']
        page=Path('Sky.ets').read_text()+'\n'+Path('Forecast.ets').read_text()+'\n'+Path('Csv.ets').read_text()+'\n'+page.replace('  // DESKTOP_COMPONENTS','\n'.join(Path(part+'.ets').read_text() for part in parts))
    write(entry+'ets/EntryAbility.ets',(root/(entry+'ets/EntryAbility.ets')).read_text().replace("    stage.loadContent", """    stage.getMainWindow().then((w: window.Window) => {
      w.setWindowLayoutFullScreen(true).then(() => w.setWindowSystemBarEnable([])).catch(() => {})
    }).catch(() => {})
    stage.loadContent"""))
    extra="import http from '@ohos.net.http'\nimport audio from '@ohos.multimedia.audio'\nimport wifi from '@ohos.wifiManager'\nimport net from '@ohos.net.connection'\nimport util from '@ohos.util'\n" if app=='Desktop' else ''
    write(entry+'ets/pages/Index.ets',extra+Path('Glass.ets').read_text()+'\n'+page)
