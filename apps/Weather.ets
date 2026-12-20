  @State forecast: WeatherReport | undefined = undefined
  @State observation:number=Date.now()
  @State weatherStatus: string = 'Updating…'
  private weatherTimer: number = -1
  private retryTimer:number=-1
  private failures:number=0
  private fetching: boolean = false
  private hours: number[] = [1,2,3,4,5,6]

  async updateWeather(): Promise<void> {
    if(this.fetching)return
    clearTimeout(this.retryTimer)
    this.fetching=true
    this.weatherStatus='Updating…'
    const client=http.createHttp()
    try{
      const response=await client.request('https://api.open-meteo.com/v1/forecast?latitude=30.81&longitude=73.45&current=temperature_2m,weather_code,is_day&hourly=temperature_2m,weather_code,is_day&forecast_days=2&timezone=Asia%2FKarachi',{
        method:http.RequestMethod.GET,connectTimeout:8000,readTimeout:10000,usingCache:false
      })
      if(response.responseCode!==200)throw new Error('Unavailable')
      const data=JSON.parse(response.result as string) as WeatherReport
      const end=Number(data.current.time.slice(11,13))+6
      if(!Number.isFinite(end)||!Number.isFinite(data.current.temperature_2m)||data.hourly.time.length<=end||
        data.hourly.temperature_2m.length<=end||data.hourly.weather_code.length<=end||data.hourly.is_day.length<=end)throw new Error('Incomplete')
      this.failures=0
      this.observation=Date.now()
      this.forecast=data
      this.weatherStatus='Open-Meteo  ·  '+data.current.time.slice(11,16)
    }catch(e){
      this.weatherStatus=this.forecast?'Previous forecast  ·  Retry':'Weather unavailable  ·  Retry'
      if(this.failures<3){
        this.retryTimer=setTimeout(()=>{this.updateWeather()},15000*Math.pow(3,this.failures))
        this.failures++
      }
    }
    finally{client.destroy();this.fetching=false}
  }

  weatherIcon(code:number,day:number):Resource {
    if(code>=95)return $r('app.media.wx_storm')
    if((code>=71&&code<=77)||code===85||code===86)return $r('app.media.wx_snow')
    if(code>=51)return $r('app.media.wx_rain')
    if(code>=45)return $r('app.media.wx_mist')
    if(code>=3)return $r('app.media.wx_overcast')
    return day?$r('app.media.nasa_sun'):lunarSample(this.observation)
  }

  slot(offset:number):number{return this.forecast?Number(this.forecast.current.time.slice(11,13))+offset:0}
  hourText(offset:number):string {
    const h=this.slot(offset)%24
    return (h%12||12)+(h<12?' AM':' PM')
  }
  @Builder
  weatherPanel(){
    Column({space:3}){
      Row(){
        Column(){
          Text(this.clock).fontSize(59).fontWeight(FontWeight.Lighter).fontColor(ink)
          Text(this.today).fontSize(15).fontColor(ink)
          Row({space:6}){
            Image($r('app.media.line_pin')).width(15).height(15)
            Text('Okara').fontSize(16).fontColor(ink)
            if(this.forecast){Text(Math.round(this.forecast.current.temperature_2m)+'°C').fontSize(29).fontColor(ink).margin({left:8})}
          }.margin({top:7})
        }.layoutWeight(1)
        if(this.forecast){
          LiveSky({code:this.forecast.current.weather_code,day:this.forecast.current.is_day,timestamp:this.observation})
        }
      }.width('100%')
      if(this.forecast){
        Row(){
          ForEach(this.hours,(i:number)=>{
            Column(){
              Text(this.hourText(i)).fontColor(ink).fontSize(12)
              Stack(){
                if(this.forecast!.hourly.weather_code[this.slot(i)]<3){
                  Stack(){
                    Image(this.weatherIcon(0,this.forecast!.hourly.is_day[this.slot(i)])).width(29).height(29)
                  }.width(23).height(23).borderRadius(12).clip(true)
                }
                if(this.forecast!.hourly.weather_code[this.slot(i)]>0){
                  Image(this.weatherIcon(Math.max(3,this.forecast!.hourly.weather_code[this.slot(i)]),0))
                    .width(40).height(30).objectFit(ImageFit.Contain).translate({y:4})
                }
              }.width(43).height(34)
              Text(Math.round(this.forecast!.hourly.temperature_2m[this.slot(i)])+'°').fontSize(14).fontColor(ink)
            }.layoutWeight(1)
          },(i:number)=>this.forecast!.current.time+'-'+i)
        }.width('100%')
      }
      Text(this.weatherStatus).fontSize(12).fontColor('#C7DEFF').padding(4)
    }.width('27%').position({x:'71%',y:'2%'}).onClick(()=>{this.updateWeather()})
  }
