@Entry
@Component
struct Browser {
  private engine: webview.WebviewController = new webview.WebviewController()
  @State address: string = ''
  @State origin: string = ''
  @State title: string = 'New page'
  @State progress: number = 0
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
    this.engine.loadUrl(target)
  }

  build() {
    Column({ space: 10 }) {
      Row({ space: 12 }) {
        Text('Sadique Browser').fontSize(20).fontWeight(FontWeight.Bold).fontColor(ink)
        Text(this.title).layoutWeight(1).maxLines(1).fontColor(cyan)
        glassKey('Home', () => { this.address = 'https://www.wikipedia.org'; this.navigate() })
      }.width('100%')
      Row({ space: 8 }) {
        glassKey('‹', () => { if (this.engine.accessBackward()) this.engine.backward() })
        glassKey('›', () => { if (this.engine.accessForward()) this.engine.forward() })
        glassKey(this.progress < 100 ? 'Stop' : 'Reload', () => {
          if (this.progress < 100) this.engine.stop() 
          else this.engine.refresh()
        })
        TextInput({ text: this.address, placeholder: 'Search or enter an HTTPS address' })
          .backgroundColor(panel).fontColor(ink).placeholderColor('#B8BEDF')
          .border({ width: 1, color: edge }).borderRadius(12).layoutWeight(1)
          .onChange((value: string) => { this.address = value }).onSubmit(() => this.navigate())
        glassKey('Go', () => this.navigate(), true)
      }.width('100%')
      Text(this.origin).fontSize(13).fontColor(ink).maxLines(1).width('100%')
      if (this.progress < 100) {
        Progress({ value: this.progress, total: 100 }).color(cyan).width('100%')
      }
      if (this.error) {
        Text(this.error).fontColor('#FFD7CE')
      }
      Web({ src: $rawfile('start.html'), controller: this.engine })
        .layoutWeight(1).width('100%').borderRadius(16).clip(true)
        .javaScriptAccess(true).fileAccess(false).domStorageAccess(true)
        .onPageBegin((event) => {
          if (event) {
            this.origin = event.url.startsWith('resource:') ? 'Start page' : event.url
            this.address = this.origin === 'Start page' ? '' : event.url
            this.error = ''
          }
        })
        .onPageEnd((event) => {
          if (event && event.url.startsWith('https://')) {
            this.origin = event.url
            this.address = event.url
          }
        })
        .onTitleReceive((event) => { if (event) this.title = event.title })
        .onProgressChange((event) => { if (event) this.progress = event.newProgress })
        .onErrorReceive((event) => {
          if (event && event.request.isMainFrame()) this.error = 'Page unavailable. Check the address and network.'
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
