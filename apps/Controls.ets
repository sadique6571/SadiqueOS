  @State network: string = 'Checking'
  @State wifiState: string = 'Settings'
  @State volume:number=0
  @State soundLevel: string = 'Settings'
  @State keepOn: boolean = false
  @State autoLight: boolean = true
  @State dark: boolean = false
  @State scaleLabel: string = ''
  @State power: string = ''
  @State expanded: boolean = false

  async updateControls(): Promise<void> {
    try { this.network=net.hasDefaultNetSync() ? 'Network connected':'No active network' }
    catch(e){this.network='Network settings'}
    try { this.wifiState=wifi.isWifiActive()?'On':'Off' } catch(e){this.wifiState='Settings'}
    try {
      const group=audio.getAudioManager().getVolumeManager().getVolumeGroupManagerSync(audio.DEFAULT_VOLUME_GROUP_ID)
      const level=group.getVolumeSync(audio.AudioVolumeType.MEDIA)
      const max=group.getMaxVolumeSync(audio.AudioVolumeType.MEDIA)
      this.volume=max>0?Math.round(level*100/max):0
      this.soundLevel=max>0 && level>=0 ? Math.round(level*100/max)+'%':'Settings'
    }catch(e){this.soundLevel='Settings'}
    try {
      const w=await win.getLastWindow(this.ctx)
      const props=w.getWindowProperties()
      this.keepOn=props.isKeepScreenOn
      this.autoLight=props.brightness<0
      if(!this.autoLight)this.bright=Math.round(props.brightness*100)
      this.scaleLabel=props.windowRect.width+' × '+props.windowRect.height
    }catch(e){this.scaleLabel=''}
  }
  async settings(route:string):Promise<void>{
    try{
      await this.ctx.startAbility({bundleName:'com.ohos.settings',abilityName:'com.ohos.settings.MainAbility',uri:route})
    }catch(e){this.message='Settings unavailable on this device'}
  }
  async light(value:number):Promise<void>{
    try{
      const w=await win.getLastWindow(this.ctx)
      await w.setWindowBrightness(value<0?-1:value/100)
      this.autoLight=value<0
      if(value>=0)this.bright=value
    }catch(e){this.message='Window brightness unavailable'}
  }
  async awake():Promise<void>{
    try{
      const w=await win.getLastWindow(this.ctx)
      await w.setWindowKeepScreenOn(!this.keepOn)
      this.keepOn=w.getWindowProperties().isKeepScreenOn
    }catch(e){this.message='Cannot change screen timeout'}
  }
  async changeVolume(value:number):Promise<void>{
    try{
      const media=audio.AudioVolumeType.MEDIA
      const manager=audio.getAudioManager()
      const group=manager.getVolumeManager().getVolumeGroupManagerSync(audio.DEFAULT_VOLUME_GROUP_ID)
      const max=group.getMaxVolumeSync(media)
      if(max<=0)throw new Error('Audio unavailable')
      const level=Math.round(value*max/100)
      if(group.getVolumeSync(media)!==level)await manager.setVolume(media,level)
      if(group.getVolumeSync(media)!==level)throw new Error('Rejected')
    }catch(e){
      this.message='Media volume unavailable here. Open Sound settings.'
    }
    await this.updateControls()
  }

  @Builder
  radioTile(wireless:boolean){
    Button({type:ButtonType.Normal}){
      Row({space:7}){
        Image(wireless?$r('app.media.line_wifi'):$r('app.media.line_bluetooth')).width(36).height(36)
          .padding(7).borderRadius(18).backgroundColor(wireless?'#00A8BC':'#7939E9')
        Column({space:3}){
          Text(wireless?'Wi-Fi':'Bluetooth').fontColor(ink).fontSize(14)
          Text(wireless?this.wifiState:'Settings').fontColor('#C6E4FF').fontSize(12)
        }.alignItems(HorizontalAlign.Start).layoutWeight(1)
        Image($r('app.media.line_forward')).width(13).height(13)
      }.padding(8).width('100%')
    }.layoutWeight(1).height(58).padding(0).borderRadius(15).backgroundColor('#32253D92')
      .border({width:1,radius:15,color:edge}).onClick(()=>{this.settings(wireless?'wifi_entry':'bluetooth_entry')})
  }

  @Builder
  centerPanel(){
    Column({space:8}){
      Row(){
        Text('Control Center').fontSize(20).fontWeight(FontWeight.Medium).fontColor(ink).layoutWeight(1)
        frameKey($r('app.media.line_reload'),'Refresh',()=>{this.updateControls();this.updateWeather()})
        frameKey($r('app.media.line_gear'),'Settings',()=>{this.settings('')})
        glassKey('×',()=>{this.controls=false})
      }.width('100%')
      Row({space:9}){this.radioTile(true);this.radioTile(false)}.width('100%')
      Row({space:7}){
        frameKey($r('app.media.line_sunlight'),'System brightness',()=>{this.light(-1)})
        Slider({value:this.bright,min:10,max:100}).layoutWeight(1).selectedColor('#00E5FF')
          .blockSize({width:20,height:20}).trackThickness(8).trackColor('#485E73BE').blockColor(ink).accessibilityText('Window brightness')
          .onChange((v:number,m:SliderChangeMode)=>{this.bright=v;this.autoLight=false;if(m===SliderChangeMode.End||m===SliderChangeMode.Click)this.light(v)})
        Text(this.autoLight?'Auto':this.bright+'%').fontColor(ink).fontSize(14).width(40)
      }.width('100%')
      Row({space:7}){
        frameKey($r('app.media.line_volume'),'Sound settings',()=>{this.settings('volume_settings')})
        Slider({value:this.volume,min:0,max:100}).layoutWeight(1).selectedColor('#AA78FF')
          .blockSize({width:20,height:20}).trackThickness(8).trackColor('#485E73BE').blockColor(ink).accessibilityText('Media volume')
          .onChange((v:number,m:SliderChangeMode)=>{this.volume=v;this.soundLevel=Math.round(v)+'%';if(m===SliderChangeMode.End||m===SliderChangeMode.Click)this.changeVolume(v)})
        Text(this.soundLevel).fontColor(ink).fontSize(14).width(40)
      }.width('100%')
      Row({space:9}){
        glassKey('Stay awake',()=>{this.awake()},this.keepOn)
        glassKey('Dim desktop',()=>{this.dark=!this.dark},this.dark)
      }.width('100%').justifyContent(FlexAlign.Center)
      Text(this.network+'  ·  '+this.scaleLabel).fontSize(12).fontColor('#BCD7FF')
    }.position({x:'71%',y:'38%'}).width('27%').padding(14).borderRadius(23)
      .backgroundColor('#A1111540').backdropBlur(34).border({width:1,color:'#9E92BDFF'})
      .shadow({radius:16,color:'#764773FF'})
  }
