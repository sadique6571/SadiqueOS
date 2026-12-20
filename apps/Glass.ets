import common from '@ohos.app.ability.common'
import statvfs from '@ohos.file.statvfs'
import win from '@ohos.window'
import webview from '@ohos.web.webview'
import picker from '@ohos.file.picker'
import fs from '@ohos.file.fs'

const ink: string = '#F5FAFF'
const cyan: string = '#5CE7FF'
const panel: string = '#AD121B46'
const edge: string = '#565FACFF'
const tile: string = '#303F69B8'
const accent: string = '#6647E6'

@Builder
function frameKey(icon:Resource, label:string, action:()=>void, raised:boolean=false) {
  Button({type:ButtonType.Normal}){
    Image(icon).width(19).height(19)
  }.width(40).height(36).padding(0).borderRadius(11).hoverEffect(HoverEffect.Highlight)
    .backgroundColor(raised?'#294F71B4':Color.Transparent).border({width:raised?1:0,radius:11,color:edge})
    .stateEffect(true).accessibilityText(label).onClick(action)
}

@Builder
function glassKey(label: string, action: () => void, selected: boolean = false) {
  if(label==='‹'){frameKey($r('app.media.line_back'),'Back',action,true)}
  else if(label==='›'){frameKey($r('app.media.line_forward'),'Forward',action,true)}
  else if(label==='×'){frameKey($r('app.media.line_close'),'Close',action)}
  else if(label==='Reload'){frameKey($r('app.media.line_reload'),'Reload',action,true)}
  else{
    Button(label, {type:ButtonType.Normal}).height(36).fontSize(15).fontColor(ink)
      .borderRadius(11).backgroundColor(Color.Transparent)
      .linearGradient({angle:110,colors:[[selected?'#9B3347EA':'#365779A9',0],[selected?'#B1801EDC':'#213D468B',1]]})
      .border({width:1,radius:11,color:selected?'#A3A17CFF':'#436685BC'}).hoverEffect(HoverEffect.Highlight).onClick(action)
  }
}

@Builder
function frameButtons(wide:boolean, hide:()=>void, resize:()=>void, end:()=>void){
  Row({space:2}){
    frameKey($r('app.media.line_minimize'),'Minimize',hide)
    if(wide){frameKey($r('app.media.line_restore'),'Restore',resize)}
    else{frameKey($r('app.media.line_maximize'),'Maximize',resize)}
    frameKey($r('app.media.line_close'),'Close',end)
  }
}
