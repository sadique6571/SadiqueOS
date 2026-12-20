@Entry
@Component
struct Browser {
  private engine: webview.WebviewController = new webview.WebviewController()
  @State address: string = ''
  @State origin: string = ''
  @State title: string = 'New page'
  @State progress: number = 100
  @State home: boolean = true
  @State error: string = ''

  navigate(): void {
    const input = this.address.trim()
    if (!input) return
    if (/^[a-z][a-z0-9+.-]*:/i.test(input) && !/^https:\/\//i.test(input)) {
      this.error = 'Only HTTPS addresses are supported'
      return
    }
    const target = /^https:\/\//i.test(input) ? input :
      (/^[^\s/]+\.[^\s/]+(\/\S*)?$/.test(input) ? 'https://' + input :
      'https://www.google.com/search?q=' + encodeURIComponent(input))
    this.error = ''
    this.home = false
    this.address = target
    this.engine.loadUrl(target)
  }

  @State wide:boolean=false
  private ctx:common.UIAbilityContext=getContext(this) as common.UIAbilityContext
  async minimizeApp():Promise<void>{
    try{await (await win.getLastWindow(this.ctx)).minimize()}
    catch(e){try{await this.ctx.moveAbilityToBackground()}catch(err){this.error='Minimize unavailable'}}
  }
  async resizeApp():Promise<void>{
    try{
      const w=await win.getLastWindow(this.ctx)
      if(w.getWindowStatus()===win.WindowStatusType.FLOATING)await w.maximize()
      else if(this.wide)await w.recover()
    }catch(e){}
    this.wide=!this.wide
  }
  build() {
    Stack(){
      Image($r('app.media.sky')).width('100%').height('100%').objectFit(ImageFit.Cover)

    Column({ space: 10 }) {
      Row({ space: 12 }) {
        Image($r('app.media.mark')).width(34).height(34)
        Text('Sadique Browser').fontSize(20).fontWeight(FontWeight.Bold).fontColor(ink)
        Text(this.home ? 'Start' : this.title).layoutWeight(1).maxLines(1).fontColor(cyan)
        if(!this.home){glassKey('Home', () => { this.home = true; this.address = ''; this.error = '' })}
        frameButtons(this.wide,()=>{this.minimizeApp()},()=>{this.resizeApp()},()=>{this.ctx.terminateSelf()})
      }.width('100%')
      if(!this.home){Row({ space: 8 }) {
        glassKey('‹', () => { if (!this.home && this.engine.accessBackward()) this.engine.backward() })
        glassKey('›', () => { if (!this.home && this.engine.accessForward()) this.engine.forward() })
        glassKey(this.home ? 'Clear' : this.progress < 100 ? 'Stop' : 'Reload', () => {
          if (this.home) { this.address = ''; this.error = '' }
          else if (this.progress < 100) this.engine.stop()
          else this.engine.refresh()
        })
        TextInput({ text: this.address, placeholder: 'Search or enter an HTTPS address' })
          .backgroundColor(panel).fontColor(ink).placeholderColor('#B8BEDF')
          .border({ width: 1, color: edge }).borderRadius(12).layoutWeight(1)
          .onChange((value: string) => { this.address = value }).onSubmit(() => this.navigate())
        glassKey('Go', () => this.navigate(), true)
      }.width('100%')
      }
      if (!this.home && this.progress < 100) {
        Progress({ value: this.progress, total: 100 }).color(cyan).width('100%')
      }
      if (this.error) {
        Text(this.error).fontColor('#FFD7CE')
      }
      if (this.home) {
        Column({ space: 22 }) {
          Image($r('app.media.mark')).width(94).height(94)
          Row({space:10}){
            TextInput({text:this.address,placeholder:'Search or enter an HTTPS address'}).layoutWeight(1)
              .fontColor(ink).placeholderColor('#D2DEFF').backgroundColor(Color.Transparent)
              .onChange((v:string)=>{this.address=v}).onSubmit(()=>this.navigate())
            glassKey('Go',()=>this.navigate(),true)
          }.width('64%').backgroundColor('#8809133C').padding(9).borderRadius(22).border({width:1,color:edge})
          Row({ space: 16 }) {
            ForEach(['www.wikipedia.org', 'github.com', 'www.google.com'], (site: string) => {
              glassKey(site, () => { this.address = site; this.navigate() })
            })
          }
        }.width('100%').layoutWeight(1).justifyContent(FlexAlign.Center)
        .borderRadius(18).backgroundColor('#330D2349').border({ width: 1, color: edge })
      }
      Web({ src: $rawfile('start.html'), controller: this.engine })
        .visibility(this.home ? Visibility.None : Visibility.Visible)
        .layoutWeight(1).width('100%').borderRadius(16).clip(true)
        .javaScriptAccess(true).fileAccess(false).domStorageAccess(true)
        .onPageBegin((event) => {
          if (event && !this.home) {
            this.origin = event.url.startsWith('resource:') ? 'Start page' : event.url
            this.address = this.origin === 'Start page' ? '' : event.url
            this.error = ''
          }
        })
        .onPageEnd((event) => {
          if (!this.home && event && event.url.startsWith('https://')) {
            this.origin = event.url
            this.address = event.url
          }
        })
        .onTitleReceive((event) => { if (event) this.title = event.title })
        .onProgressChange((event) => { if (event) this.progress = event.newProgress })
        .onErrorReceive((event) => {
          if (!this.home && event && event.request.isMainFrame()) this.error = 'Page unavailable. Check the address and network.'
        })
        .onLoadIntercept((event) => {
          if (!event || !event.data.isMainFrame()) return false
          const url = event.data.getRequestUrl()
          return !(url.startsWith('https://') || url.startsWith('resource://RAWFILE/start.html'))
        })
    }.width(this.wide?'100%':'92%').height(this.wide?'100%':'90%').padding(17)
      .linearGradient({angle:145,colors:[['#DB0C1948',0],['#98402483',0.58],['#B3093058',1]]})
      .backdropBlur(30).borderRadius(this.wide?0:26).border({width:1,color:edge}).clip(true)
    }.width('100%').height('100%').backgroundColor('#081330')
  }
}
