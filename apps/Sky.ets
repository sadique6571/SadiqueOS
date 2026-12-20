// NASA SVS northern hemisphere hourly frames, with offline phase samples.
function lunarSample(time:number):Resource {
  const phases:Resource[] = [$r('app.media.nasa_moon0'),$r('app.media.nasa_moon1'),$r('app.media.nasa_moon2'),
    $r('app.media.nasa_moon3'),$r('app.media.nasa_moon4'),$r('app.media.nasa_moon5'),$r('app.media.nasa_moon6'),$r('app.media.nasa_moon7')]
  const cycles=(time-Date.UTC(2026,0,3,11))/(29.53059*86400000)
  return phases[((Math.round(cycles*8)%8)+8)%8]
}

@Component
struct LiveSky {
  @Prop code:number
  @Prop day:number
  @Prop timestamp:number
  @State moving:boolean=false

  body():string|Resource {
    if(this.day)return 'https://sdo.gsfc.nasa.gov/assets/img/latest/latest_512_0171.jpg'
    const frame=1+Math.floor((this.timestamp-Date.UTC(2026,0,1))/3600000)
    if(frame<1||frame>8760)return lunarSample(this.timestamp)
    return 'https://svs.gsfc.nasa.gov/vis/a000000/a005500/a005587/frames/730x730_1x1_30p/moon.'+('0000'+frame).slice(-4)+'.jpg'
  }

  snow():boolean {return (this.code>=71&&this.code<=77)||this.code===85||this.code===86}

  build(){
    Stack(){
      if(this.code<=3){
        Stack(){
          Image(this.body()).alt(this.day?$r('app.media.nasa_sun'):lunarSample(this.timestamp))
            .width(this.day?104:94).height(this.day?104:94).objectFit(ImageFit.Cover)
        }.width(83).height(83).borderRadius(42).clip(true)
          .shadow({radius:this.moving?25:16,color:this.day?'#D9FFA52C':'#90678FFF'})
          .translate({x:this.code===0?0:-13,y:this.moving?-7:-3})
          .animation({duration:4800,curve:Curve.EaseInOut,iterations:-1,playMode:PlayMode.Alternate})
      }
      if(this.code>=51){
        Image(this.snow()?$r('app.media.flakes'):$r('app.media.drops')).width(110).height(32)
          .translate({x:this.moving?-4:3,y:this.moving?48:24})
          .animation({duration:this.snow()?2100:850,curve:Curve.Linear,iterations:-1})
      }
      if(this.code!==0){
        Image(this.code===45||this.code===48?$r('app.media.wx_mist'):$r('app.media.wx_overcast'))
          .width(this.code<=2?109:136).height(94).objectFit(ImageFit.Contain)
          .translate({x:this.moving?9:-7,y:this.code<=2?16:-5})
          .animation({duration:6200,curve:Curve.EaseInOut,iterations:-1,playMode:PlayMode.Alternate})
      }
      if(this.code>=95){
        Image($r('app.media.bolt')).width(110).height(36).translate({y:31}).opacity(this.moving?1:0.4)
          .animation({duration:1400,curve:Curve.EaseInOut,iterations:-1,playMode:PlayMode.Alternate})
      }
    }.width('43%').height(122).clip(true).onAppear(()=>{this.moving=true})
  }
}
