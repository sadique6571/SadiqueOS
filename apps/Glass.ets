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
function glassKey(label: string, action: () => void, selected: boolean = false) {
  Button(label, { type: ButtonType.Normal })
    .height(36).fontSize(15).fontColor(selected ? ink : cyan)
    .borderRadius(11).backgroundColor(selected ? accent : tile)
    .border({ width: 1, color: edge }).onClick(action)
}

@Builder
function frameKey(symbol:string, label:string, action:()=>void) {
  Button(symbol,{type:ButtonType.Normal}).width(40).height(36).padding(0)
    .fontSize(21).fontColor(ink).borderRadius(12).hoverEffect(HoverEffect.Highlight)
    .backgroundColor(label==='Close'?'#AAAD365D':'#50486CA9')
    .border({width:1,color:edge}).accessibilityText(label).onClick(action)
}

@Builder
function frameButtons(wide:boolean, hide:()=>void, resize:()=>void, end:()=>void){
  Row({space:6}){
    frameKey('−','Minimize',hide)
    if(wide){frameKey('❐','Restore',resize)}else{frameKey('□','Maximize',resize)}
    frameKey('×','Close',end)
  }
}
