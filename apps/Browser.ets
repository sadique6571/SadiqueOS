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

  build() {
    Column({ space: 10 }) {
      Row({ space: 12 }) {
        Text('Sadique Browser').fontSize(20).fontWeight(FontWeight.Bold).fontColor(ink)
        Text(this.home ? 'Start' : this.title).layoutWeight(1).maxLines(1).fontColor(cyan)
        glassKey('Home', () => { this.home = true; this.address = ''; this.error = '' })
      }.width('100%')
      Row({ space: 8 }) {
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
      Text(this.home ? '' : this.origin).fontSize(13).fontColor(ink).maxLines(1).width('100%')
      if (!this.home && this.progress < 100) {
        Progress({ value: this.progress, total: 100 }).color(cyan).width('100%')
      }
      if (this.error) {
        Text(this.error).fontColor('#FFD7CE')
      }
      if (this.home) {
        Column({ space: 22 }) {
          Text('Sadique Browser').fontSize(46).fontWeight(FontWeight.Bold).fontColor(ink)
          Text('Search or enter an HTTPS address above').fontSize(18).fontColor(cyan)
          Row({ space: 16 }) {
            ForEach(['www.wikipedia.org', 'github.com', 'www.google.com'], (site: string) => {
              glassKey(site, () => { this.address = site; this.navigate() })
            })
          }
        }.width('100%').layoutWeight(1).justifyContent(FlexAlign.Center)
        .borderRadius(18).backgroundColor(panel).border({ width: 1, color: edge })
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
    }.width('100%').height('100%').padding(14)
    .linearGradient({ angle: 130, colors: [['#081330', 0], ['#322070', 0.55], ['#074B68', 1]] })
  }
}
