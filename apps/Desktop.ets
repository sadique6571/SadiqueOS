
@Entry
@Component
struct SadiqueDesktop {
  private ctx: common.UIAbilityContext = getContext(this) as common.UIAbilityContext
  @State wide:boolean=false
  @State paneWide:boolean=false
  @State hiddenPane:boolean=false
  hidePane():void{this.hiddenPane=true;this.explorer=false;this.appsOpen=false;this.controls=false}
  restorePane():void{this.explorer=true;this.hiddenPane=false}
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
    this.updateWeather()
    this.weatherTimer=setInterval(()=>this.updateWeather(),1800000)
    this.timer = setInterval(() => this.tick(), 10000)
    try {
      for (let i=0;i<this.categories.length;i++) {
        const path = this.ctx.filesDir+'/'+this.categories[i]
        if (!fs.accessSync(path)) fs.mkdirSync(path)
      }
    } catch (e) { this.message='Could not prepare local folders' }
    try {
      if(!fs.accessSync(this.ctx.filesDir+'/'+this.bin))fs.mkdirSync(this.ctx.filesDir+'/'+this.bin)
    }catch(e){this.message='Trash unavailable'}
    this.refresh('')
  }
  aboutToDisappear(): void { clearInterval(this.timer);clearInterval(this.weatherTimer);clearTimeout(this.retryTimer);this.stopFile() }
  async launch(name: string): Promise<void> {
    this.appsOpen=false
    try { await this.ctx.startAbility({bundleName:'org.sadique.'+name,abilityName:'EntryAbility'}) }
    catch (e) { this.message='Unable to open '+name }
  }
  @Builder
  icon(src: Resource, text: string, action: () => void) {
    Button({type:ButtonType.Normal}) {
      Image(src).height(46).width(46).objectFit(ImageFit.Contain)
    }.width(58).height(58).padding(5).hoverEffect(HoverEffect.Highlight).backgroundColor('#162B6CA8').borderRadius(17)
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
  // DESKTOP_COMPONENTS
  onBackPress():boolean {
    if(this.welcoming)return true
    if(this.hiddenPane){this.restorePane();return true}
    if(this.message){this.message='';return true}
    if(this.reading){this.reading=false;this.pdfData='';return true}
    if(this.playerPath){this.stopFile();return true}
    if(this.photo){this.photo='';return true}
    if(this.editor){if(this.dirty)this.discard=true;else this.editor='';return true}
    if(this.chosen){this.chosen='';return true}
    if(this.appsOpen){this.appsOpen=false;return true}
    if(this.controls){this.controls=false;return true}
    if(this.explorer){if(this.folder)this.refresh(this.folder.split('/').slice(0,-1).join('/'));else this.explorer=false;return true}
    return true
  }
  build() {
    Stack({alignContent:Alignment.Bottom}) {
      if(this.welcoming) {
        this.welcome()
      } else {
        Image($r('app.media.sky')).width('100%').height('100%').objectFit(ImageFit.Cover).opacity(this.dark?0.42:1)
        this.weatherPanel()
        if (this.explorer) { this.filesWindow() }
        if (this.controls) { this.centerPanel() }
        if (this.appsOpen) {
          Row({space:14}) {
            glassKey('Files',()=>{this.explorer=true;this.appsOpen=false;this.refresh('')})
            glassKey('Browser',()=>{this.launch('browser')})
            glassKey('Video',()=>{this.launch('video')})
            glassKey('Writer',()=>{this.newDoc(false)})
            glassKey('Sheets',()=>{this.newDoc(true)})
            glassKey('PDF guide',()=>{this.guide()})
            glassKey('App Store',()=>{this.launch('store')})
            glassKey('Settings',()=>{this.settings('')})
          }.padding(18).margin({bottom:115}).borderRadius(20).backgroundColor(panel)
        }
        Row({space:14}) {
          this.icon($r('app.media.mark'),'Applications',()=>{if(this.hiddenPane)this.restorePane();else{this.controls=false;this.appsOpen=!this.appsOpen}})
          this.icon($r('app.media.folder'),'Files',()=>{if(this.hiddenPane)this.restorePane();else{this.explorer=!this.explorer;this.refresh(this.folder)}})
          this.icon($r('app.media.dock_writer'),'Writer',()=>{if(this.hiddenPane)this.restorePane();else this.newDoc(false)})
          this.icon($r('app.media.dock_sheets'),'Sheets',()=>{if(this.hiddenPane)this.restorePane();else this.newDoc(true)})
          this.icon($r('app.media.dock_pdf'),'PDF guide',()=>{if(this.hiddenPane)this.restorePane();else this.guide()})
          this.icon($r('app.media.dock_pictures'),'Pictures',()=>{if(this.hiddenPane)this.restorePane();else{this.explorer=true;this.appsOpen=false;this.refresh('Pictures')}})
          this.icon($r('app.media.browser'),'Browser',()=>{this.launch('browser')})
          this.icon($r('app.media.video'),'Video',()=>{this.launch('video')})
          this.icon($r('app.media.dock_control'),'Control Center',()=>{this.appsOpen=false;this.controls=!this.controls;if(this.controls)this.wide=false;if(this.controls)this.updateControls()})
          Text(this.clock).fontSize(17).fontColor(ink).margin({right:10})
        }.padding(10).borderRadius(28).backgroundColor('#8D0A1547').backdropBlur(28)
          .border({width:1,color:'#7C75C4FF'}).shadow({radius:18,color:'#6831A7F7'}).margin({bottom:14})
        if(this.hiddenPane){
          Row(){glassKey('Restore   ·   '+(this.editor||this.photo&&this.pictureName||this.reading&&this.pdfName||'Player'),()=>{this.restorePane()},true)}.margin({bottom:110})
        }
        if(this.chosen){this.itemMenu()}
        if(this.editor){this.office()}
        if(this.photo){
          Stack({alignContent:Alignment.Bottom}){
            Image(this.photo).width('100%').height('100%').objectFit(ImageFit.Contain)
              .scale({x:this.zoom,y:this.zoom}).rotate({angle:this.angle})
            Row({space:10}){
              Text(this.pictureName).fontColor(ink).layoutWeight(1).maxLines(1)
              glassKey('‹',()=>{this.nextImage(-1)})
              glassKey('›',()=>{this.nextImage(1)})
              glassKey('−',()=>{this.zoom=Math.max(0.25,this.zoom-0.25)})
              glassKey('Fit',()=>{this.zoom=1;this.angle=0})
              glassKey('+',()=>{this.zoom=Math.min(5,this.zoom+0.25)})
              glassKey('Rotate',()=>{this.angle=(this.angle+90)%360})
              if(this.paneWide){frameButtons(true,()=>{this.hidePane()},()=>{this.paneWide=!this.paneWide},()=>{this.photo=''})}
              else{frameButtons(false,()=>{this.hidePane()},()=>{this.paneWide=!this.paneWide},()=>{this.photo=''})}
            }.padding(18).width('88%').borderRadius(24).backgroundColor(panel).margin({bottom:20})
          }.width(this.paneWide?'100%':'94%').height(this.paneWide?'100%':'92%').margin({bottom:this.paneWide?0:22}).backgroundColor('#FA101941').borderRadius(this.paneWide?0:24).clip(true).visibility(this.hiddenPane?Visibility.None:Visibility.Visible)
        }
        if(this.playerPath){
          Column(){
            if(this.paneWide){frameButtons(true,()=>{this.hidePane()},()=>{this.paneWide=!this.paneWide},()=>{this.stopFile()})}
            else{frameButtons(false,()=>{this.hidePane()},()=>{this.paneWide=!this.paneWide},()=>{this.stopFile()})}
            Video({src:this.playerPath}).controls(true).autoPlay(true).width('100%').layoutWeight(1)
              .onError(()=>{this.message='Media format unavailable'})
          }.padding(16).width(this.paneWide?'100%':'94%').height(this.paneWide?'100%':'92%').margin({bottom:this.paneWide?0:22}).backgroundColor('#FA101941').borderRadius(this.paneWide?0:24).clip(true).visibility(this.hiddenPane?Visibility.None:Visibility.Visible)
        }
        if(this.reading){this.pdfView()}
        if(this.busy){Text('Transferring files…').fontColor(ink).padding(18).backgroundColor(panel).margin({bottom:124})}
        if(this.message){
          Text(this.message+'   ×').fontColor(ink).padding(16).backgroundColor('#FF233771')
            .borderRadius(15).margin({bottom:108}).onClick(()=>{this.message=''})
        }
      }
    }.width('100%').height('100%').backgroundColor('#091231')
  }
}
