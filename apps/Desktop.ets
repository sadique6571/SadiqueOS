import common from '@ohos.app.ability.common'
import statvfs from '@ohos.file.statvfs'
import win from '@ohos.window'

@Entry
@Component
struct SadiqueDesktop {
  private ctx: common.UIAbilityContext = getContext(this) as common.UIAbilityContext
  private timer: number = -1
  private categories: string[] = ['Documents','Pictures','Downloads','Music','Videos','Projects']
  @State clock: string = ''
  @State today: string = ''
  @State folder: string = ''
  @State files: string[] = []
  @State dirs: string[] = []
  @State free: number = 0
  @State total: number = 0
  @State explorer: boolean = false
  @State controls: boolean = false
  @State appsOpen: boolean = false
  @State bright: number = 80
  @State photo: string = ''
  @State message: string = ''
  @State query: string = ''

  tick(): void {
    const now = new Date(Date.now()+18000000)
    this.clock = ('0'+now.getUTCHours()).slice(-2)+':'+('0'+now.getUTCMinutes()).slice(-2)
    this.today = ['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'][now.getUTCDay()] +
      '  ·  '+now.getUTCDate()+' '+['January','February','March','April','May','June','July','August','September','October','November','December'][now.getUTCMonth()]
  }
  aboutToAppear(): void {
    this.tick()
    this.timer = setInterval(() => this.tick(), 10000)
    try {
      for (let i=0;i<this.categories.length;i++) {
        const path = this.ctx.filesDir+'/'+this.categories[i]
        if (!fs.accessSync(path)) fs.mkdirSync(path)
      }
    } catch (e) { this.message='Could not prepare local folders' }
    this.refresh('')
  }
  aboutToDisappear(): void { clearInterval(this.timer) }
  refresh(dir: string): void {
    this.query=''
    try {
      const path=this.ctx.filesDir+'/'+dir
      const list=fs.listFileSync(path).sort()
      this.dirs=list.filter((name:string)=>fs.statSync(path+'/'+name).isDirectory())
      this.folder=dir
      this.files=list
      this.total=statvfs.getTotalSizeSync(this.ctx.filesDir)
      this.free=statvfs.getFreeSizeSync(this.ctx.filesDir)
    } catch (e) { this.message='Storage information unavailable' }
  }
  add(): void {
    try {
      const path=this.ctx.filesDir+'/'+this.folder
      let n=1
      while (fs.accessSync(path+'/Folder '+n)) n++
      fs.mkdirSync(path+'/Folder '+n)
      this.refresh(this.folder)
    } catch (e) { this.message='Could not create folder' }
  }
  async pick(): Promise<void> {
    try {
      const options=new picker.DocumentSelectOptions()
      options.maxSelectNumber=1
      const result=await new picker.DocumentViewPicker().select(options)
      if (!result.length) return
      const src=await fs.open(result[0],fs.OpenMode.READ_ONLY)
      try {
        const name=src.name
        if (!name || name.includes('/') || name==='.' || name==='..') return
        const target=this.ctx.filesDir+'/'+this.folder+'/'+name
        if (fs.accessSync(target)) { this.message='This name already exists'; return }
        await fs.copyFile(src.fd,target)
        this.refresh(this.folder)
      } finally { fs.closeSync(src) }
    } catch (e) { this.message='File import cancelled or unavailable' }
  }
  open(name: string): void {
    const dir=this.folder ? this.folder+'/'+name : name
    const path=this.ctx.filesDir+'/'+dir
    try {
      const info=fs.statSync(path)
      if (info.isDirectory()) this.refresh(dir)
      else if (/\.(png|jpe?g|webp)$/i.test(name)) this.photo='file://'+path
      else this.message=name+'   ·   '+Math.ceil(info.size/1024)+' KB'
    } catch(e) { this.message='File unavailable' }
  }
  async launch(name: string): Promise<void> {
    this.appsOpen=false
    try { await this.ctx.startAbility({bundleName:'org.sadique.'+name,abilityName:'EntryAbility'}) }
    catch (e) { this.message='Unable to open '+name }
  }
  async adjust(value: number): Promise<void> {
    try {
      const w=await win.getLastWindow(this.ctx)
      await w.setWindowBrightness(value/100)
      this.bright=value
    } catch (e) { this.message='Window brightness unavailable' }
  }
  @Builder
  icon(src: Resource, text: string, action: () => void) {
    Button({type:ButtonType.Normal}) {
      Image(src).height(46).width(46).objectFit(ImageFit.Contain)
    }.width(58).height(58).padding(5).backgroundColor('#162B6CA8').borderRadius(17)
    .accessibilityText(text).onClick(action)
  }
  @Builder
  drive() {
    Row({space:18}) {
      Image($r('app.media.drive')).width(60).height(60)
      Column({space:9}) {
        Text('SadiqueOS   /   User data').fontSize(18).fontColor(ink).width('100%')
        Progress({value:this.total>0 ? (this.total-this.free)*100/this.total : 0,total:100,type:ProgressType.Linear})
          .width('100%').color(cyan).backgroundColor('#59485BAD').style({strokeWidth:8})
        Text(this.total>0 ? (this.free/1073741824).toFixed(2)+' GiB free of '+(this.total/1073741824).toFixed(2)+' GiB' : 'Storage not available')
          .fontColor(ink).fontSize(14).width('100%')
      }.layoutWeight(1)
    }.padding(15).width('100%').backgroundColor(tile).borderRadius(16).border({width:1,color:edge})
  }
  @Builder
  filesWindow() {
    Column({space:12}) {
      Row({space:12}) {
        Image($r('app.media.folder')).width(35).height(35)
        Text('Files').fontSize(22).fontWeight(FontWeight.Bold).fontColor(ink).layoutWeight(1)
        glassKey('Import',()=>{this.pick()})
        glassKey('New folder',()=>{this.add()})
        glassKey('×',()=>{this.explorer=false})
      }.width('100%')
      Row({space:10}) {
        glassKey('‹',()=>{this.refresh(this.folder.split('/').slice(0,-1).join('/'))})
        Text('Home   /   '+this.folder).layoutWeight(1).maxLines(1).fontColor(cyan)
        TextInput({placeholder:'Search this folder',text:this.query}).width('38%').height(38)
          .backgroundColor(panel).placeholderColor('#B4BDE9').fontColor(ink).onChange((v:string)=>{this.query=v})
      }.width('100%')
      Row({space:18}) {
        Column({space:9}) {
          glassKey('Home',()=>{this.refresh('')},this.folder==='')
          ForEach(this.categories,(name:string)=>{
            Text(name).fontSize(16).fontColor(this.folder===name ? cyan : ink).width('100%').padding(7)
              .onClick(()=>{this.refresh(name)})
          })
        }.width('22%').height('100%').padding(8).borderRadius(14).backgroundColor('#550D153D')
        Scroll() {
          Column({space:18}) {
            if (this.folder==='') { this.drive() }
            Text(this.files.length+' items').fontSize(16).fontColor(ink).width('100%')
            Flex({wrap:FlexWrap.Wrap}) {
              ForEach(this.files,(name:string)=>{
                if (name.toLowerCase().includes(this.query.toLowerCase())) {
                  Column({space:7}) {
                    Image(this.dirs.includes(name) ? $r('app.media.folder') : $r('app.media.page')).width(52).height(52)
                    Text(name).fontColor(ink).fontSize(14).maxLines(2).textAlign(TextAlign.Center)
                  }.width('33%').height(104).onClick(()=>{this.open(name)})
                }
              },(name:string)=>this.folder+'/'+name)
            }.width('100%')
          }.width('100%')
        }.layoutWeight(1).height('100%').align(Alignment.Top)
      }.layoutWeight(1).width('100%')
    }.width('65%').height('78%').padding(20).backgroundColor('#DC101A4C').backdropBlur(30)
     .borderRadius(26).border({width:1,color:'#8377CFFF'}).position({x:'4%',y:'4%'})
  }
  build() {
    Stack({alignContent:Alignment.Bottom}) {
      Image($r('app.media.sky')).width('100%').height('100%').objectFit(ImageFit.Cover)
      Column({space:4}) {
        Text(this.clock).fontSize(76).fontWeight(FontWeight.Light).fontColor(ink)
        Text(this.today).fontSize(19).fontColor(ink)
        Text('Pakistan   ·   PKT').fontSize(14).fontColor(cyan).margin({top:10})
      }.position({x:'71%',y:'6%'}).width('26%')
      if (this.explorer) { this.filesWindow() }
      if (this.controls) {
        Column({space:17}) {
          Text('Control Center').fontSize(22).fontColor(ink).width('100%')
          Text('Window brightness').fontColor(cyan).width('100%')
          Slider({value:this.bright,min:10,max:100}).selectedColor(cyan).width('100%')
            .onChange((value:number,mode:SliderChangeMode)=>{if (mode===SliderChangeMode.End) this.adjust(value)})
          glassKey('Open files',()=>{this.explorer=true;this.refresh('')})
          glassKey('Close',()=>{this.controls=false})
        }.position({x:'71%',y:'38%'}).width('26%').padding(20).borderRadius(24).backgroundColor('#BC201653')
          .backdropBlur(36).border({width:1,color:edge})
      }
      if (this.appsOpen) {
        Row({space:14}) {
          glassKey('Files',()=>{this.explorer=true;this.appsOpen=false;this.refresh('')})
          glassKey('Browser',()=>{this.launch('browser')})
          glassKey('Video',()=>{this.launch('video')})
        }.padding(18).margin({bottom:115}).borderRadius(20).backgroundColor(panel)
      }
      Row({space:14}) {
        this.icon($r('app.media.mark'),'Applications',()=>{this.appsOpen=!this.appsOpen})
        this.icon($r('app.media.folder'),'Files',()=>{this.explorer=!this.explorer;this.refresh('')})
        this.icon($r('app.media.browser'),'Browser',()=>{this.launch('browser')})
        this.icon($r('app.media.video'),'Video',()=>{this.launch('video')})
        this.icon($r('app.media.switches'),'Control Center',()=>{this.controls=!this.controls})
        Text(this.clock).fontSize(17).fontColor(ink).margin({right:10})
      }.padding(10).borderRadius(28).backgroundColor('#BA0A1547').backdropBlur(28)
        .border({width:1,color:'#7C75C4FF'}).margin({bottom:14})
      if(this.message){
        Text(this.message+'   ×').fontColor(ink).padding(16).backgroundColor('#FF233771')
          .borderRadius(15).margin({bottom:108}).onClick(()=>{this.message=''})
      }
      if(this.photo){
        Stack({alignContent:Alignment.TopEnd}){
          Image(this.photo).width('100%').height('100%').objectFit(ImageFit.Contain)
          glassKey('Close',()=>{this.photo=''})
        }.width('100%').height('100%').backgroundColor('#FA080D24')
      }
    }.width('100%').height('100%').backgroundColor('#091231')
  }
}
