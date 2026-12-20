@Entry
@Component
struct Player {
  private controller: VideoController = new VideoController()
  private handle: fs.File | undefined = undefined
  @State source: string = ''
  @State full: boolean = false
  @State name: string = 'Sadique Video'
  @State playing: boolean = false
  @State muted: boolean = false
  @State elapsed: number = 0
  @State length: number = 0
  @State message: string = ''
  @State repeat: boolean = false
  @State seeking: boolean = false

  async choose(): Promise<void> {
    try {
      const options = new picker.DocumentSelectOptions()
      options.maxSelectNumber = 1
      const files = await new picker.DocumentViewPicker().select(options)
      if (!files.length) return
      const next = await fs.open(files[0], fs.OpenMode.READ_ONLY)
      const old = this.handle
      this.handle = next
      this.name = next.name
      this.elapsed = 0
      this.length = 0
      this.playing = false
      this.message = ''
      this.source = 'fd://' + next.fd
      if (old) fs.closeSync(old)
    } catch (err) {
      this.message = 'No playable file selected'
    }
  }

  aboutToDisappear(): void {
    if (this.handle) {
      fs.closeSync(this.handle)
      this.handle = undefined
    }
  }

  clock(seconds: number): string {
    return Math.floor(seconds / 60).toString() + ':' + (Math.floor(seconds) % 60).toString().padStart(2, '0')
  }

  jump(delta: number): void {
    this.controller.setCurrentTime(Math.max(0, Math.min(this.length, this.elapsed + delta)), SeekMode.Accurate)
  }

  @State wide:boolean=false
  private ctx:common.UIAbilityContext=getContext(this) as common.UIAbilityContext
  async minimizeApp():Promise<void>{
    try{await (await win.getLastWindow(this.ctx)).minimize()}
    catch(e){try{await this.ctx.moveAbilityToBackground()}catch(err){this.message='Minimize unavailable'}}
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

    Column({ space: 12 }) {
      Row({ space: 12 }) {
        Image($r('app.media.mark')).width(34).height(34)
        Text(this.name).fontSize(19).fontWeight(FontWeight.Bold).fontColor(ink)
          .maxLines(1).textOverflow({ overflow: TextOverflow.Ellipsis }).layoutWeight(1)
        glassKey('Open video', () => { this.choose() }, true)
        if(this.repeat){glassKey('Repeat on',()=>{this.repeat=false},true)}
        else{glassKey('Repeat',()=>{this.repeat=true})}
        if(this.wide){frameButtons(true,()=>{this.minimizeApp()},()=>{this.resizeApp()},()=>{this.ctx.terminateSelf()})}
        else{frameButtons(false,()=>{this.minimizeApp()},()=>{this.resizeApp()},()=>{this.ctx.terminateSelf()})}
      }.width('100%')
      Stack() {
        if (this.source) {
          Video({ src: this.source === 'sample' ? $rawfile('demo.mp4') : this.source, controller: this.controller })
            .width('100%').height('100%').controls(this.full)
            .onFullscreenChange((event) => { if (event) this.full = event.fullscreen }).autoPlay(true)
            .muted(this.muted).loop(this.repeat).objectFit(ImageFit.Contain)
            .onPrepared((event) => { if (event) this.length = event.duration })
            .onUpdate((event) => { if (event && !this.seeking) this.elapsed = event.time })
            .onStart(() => { this.playing = true })
            .onPause(() => { this.playing = false })
            .onFinish(() => { this.playing = false; this.elapsed = this.length })
            .onError(() => { this.playing = false; this.message = 'Cannot play this file. Try another format.' })
        } else {
          Column({ space: 20 }) {
            Text('Sadique Video').fontSize(38).fontWeight(FontWeight.Bold).fontColor(ink)
            glassKey('▶   Play sample', () => {
              this.message = ''
              this.name = 'Sadique Video  /  Aurora.mp4'
              this.source = 'sample'
            }, true)
            Text('Or choose Open video to play a local file').fontColor(ink).fontSize(22)
          }
        }
      }.layoutWeight(1).width('100%').backgroundColor(this.source ? '#000000' : panel)
      .borderRadius(18).border({ width: 1, color: edge }).clip(true)
      if (this.message) {
        Text(this.message).fontColor('#FFD7CE')
      }
      if (this.source) {
        Row() {
          Text(this.clock(this.elapsed)).fontColor(ink)
          Slider({ value: this.elapsed, min: 0, max: Math.max(1, this.length), step: 0.1 })
            .selectedColor(cyan).blockColor(ink).layoutWeight(1)
            .onChange((v: number, mode: SliderChangeMode) => {
              this.elapsed = v
              this.seeking = mode === SliderChangeMode.Begin || mode === SliderChangeMode.Moving
              if (!this.seeking) this.controller.setCurrentTime(v, SeekMode.Accurate)
            })
          Text(this.clock(this.length)).fontColor(ink)
        }.width('100%')
        Row({ space: 9 }) {
          glassKey('-10s', () => this.jump(-10))
          if(this.playing){glassKey('Pause',()=>{this.controller.pause()},true)}
          else{glassKey('Play',()=>{
              if (this.elapsed >= this.length) this.controller.setCurrentTime(0)
              this.controller.start()
          },true)}
          glassKey('+10s', () => this.jump(10))
          if(this.muted){glassKey('Unmute', () => { this.muted = !this.muted })}
          else{glassKey('Mute', () => { this.muted = !this.muted })}
          glassKey('Full screen', (): void => { this.controller.requestFullscreen(true) })
        }.padding(9).backgroundColor(panel).borderRadius(18)
      }
    }.width(this.wide?'100%':'92%').height(this.wide?'100%':'90%').padding(17)
      .linearGradient({angle:145,colors:[['#DB0C1948',0],['#98402483',0.58],['#B3093058',1]]})
      .backdropBlur(30).borderRadius(this.wide?0:26).border({width:1,color:edge}).clip(true)
    }.width('100%').height('100%').backgroundColor('#081330')
  }
}
