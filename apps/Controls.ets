  @State network: string = 'Checking'
  @State wifiState: string = 'Settings'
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
  @Builder
  tileButton(title:string,subtitle:string,active:boolean,action:()=>void) {
    Button({type:ButtonType.Normal}){
      Column({space:3}){
        Text(title).width('100%').fontSize(16).fontWeight(FontWeight.Medium).fontColor(ink)
        Text(title==='Stay awake'?(this.keepOn?'On':'Off'):title==='Dim desktop'?(this.dark?'On':'Off'):title.startsWith('Sound')?this.soundLevel:title.startsWith('Wi-Fi')?this.wifiState:subtitle).fontSize(13).fontColor(active?cyan:'#CED6F9').width('100%')
      }.padding({left:12})
    }.layoutWeight(1).height(60).borderRadius(16).backgroundColor((title==='Stay awake'?this.keepOn:title==='Dim desktop'?this.dark:title==='Brightness'?this.autoLight:active)?'#773C47D8':'#55162B62')
       .border({width:1,color:active?'#9046E8FF':edge}).onClick(action)
  }
  @Builder
  centerPanel(){
    Column({space:10}){
      Row(){
        Text('Control Center').fontSize(21).fontWeight(FontWeight.Bold).fontColor(ink).layoutWeight(1)
        glassKey('×',()=>{this.controls=false})
      }.width('100%')
      Text(this.network+'   ·   '+this.scaleLabel).fontColor(cyan).fontSize(13).width('100%')
      Row({space:8}){
        this.tileButton('Wi-Fi  ›',this.wifiState,this.wifiState==='On',()=>{this.settings('wifi_entry')})
        this.tileButton('Bluetooth  ›','Settings',false,()=>{this.settings('bluetooth_entry')})
      }.width('100%')
      Row({space:8}){
        this.tileButton('Sound  ›',this.soundLevel,false,()=>{this.settings('volume_settings')})
        this.tileButton('Stay awake',this.keepOn?'On':'Off',this.keepOn,()=>{this.awake()})
      }.width('100%')
      Row(){
        Text('Window brightness').fontColor(ink).fontSize(15).layoutWeight(1)
        Text(this.autoLight?'System':this.bright+'%').fontColor(cyan).fontSize(14)
      }.width('100%')
      Slider({value:this.bright,min:10,max:100}).selectedColor(cyan).blockColor(ink).width('100%')
        .onChange((value:number,mode:SliderChangeMode)=>{if(mode===SliderChangeMode.End)this.light(value)})
      Row({space:8}){
        this.tileButton('Dim desktop',this.dark?'On':'Off',this.dark,()=>{this.dark=!this.dark})
        this.tileButton('Brightness','Use system',this.autoLight,()=>{this.light(-1)})
      }.width('100%')
      Row({space:10}){
        glassKey('Settings',()=>{this.settings('')})
        glassKey('Refresh',()=>{this.updateControls()})
      }.width('100%').justifyContent(FlexAlign.Center)
    }.position({x:'70%',y:'22%'}).width('28%').padding(16).borderRadius(24).backgroundColor('#DA151546')
      .backdropBlur(38).border({width:1,color:'#8273C7FF'})
  }
