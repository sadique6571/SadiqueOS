  @State welcoming: boolean = true

  // This page runs inside the unlocked user session. Keyguard owns credentials.
  @Builder
  welcome() {
    Stack() {
      Image($r('app.media.sky')).width('100%').height('100%').objectFit(ImageFit.Cover)
      Column({space:10}) {
        Image($r('app.media.mark')).width(78).height(78).objectFit(ImageFit.Contain)
          .padding(12).backgroundColor('#492F72DC').borderRadius(39).border({width:1,color:'#8573ECFF'})
        Text('SadiqueOS').fontColor(ink).fontSize(27).fontWeight(FontWeight.Medium)
        Text(this.clock).fontSize(52).fontWeight(FontWeight.Lighter).fontColor(ink)
        Text(this.today).fontSize(16).fontColor('#D6E6FF')
        Button('Enter desktop',{type:ButtonType.Normal})
          .width(246).height(48).borderRadius(16).fontColor(Color.White).fontSize(18)
          .linearGradient({angle:112,colors:[['#047BA9',0],['#4547DD',0.55],['#792DD7',1]]})
          .border({width:1,radius:16,color:'#977AD9FF'}).defaultFocus(true)
          .margin({top:18}).onClick(()=>{this.welcoming=false})
      }.padding(36).width(380).backgroundColor('#8C101B4D').backdropBlur(36)
        .borderRadius(34).border({width:1,color:'#8692CBFF'})
        .shadow({radius:36,color:'#70070931',offsetY:14})
    }.width('100%').height('100%')
  }
