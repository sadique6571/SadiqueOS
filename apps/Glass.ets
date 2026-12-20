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
