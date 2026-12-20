  private reader:webview.WebviewController=new webview.WebviewController()
  @State reading:boolean=false
  @State pdfName:string=''
  @State readerStatus:string=''
  private pdfData:string=''
  async guide():Promise<void>{
    this.appsOpen=false
    try{
      const raw=await this.ctx.resourceManager.getRawFileContent('guide.pdf')
      this.pdfData=new util.Base64Helper().encodeToStringSync(raw)
      this.pdfName='SadiqueOS desktop guide'
      this.readerStatus='Opening…'
      this.reading=true
    }catch(e){this.message='Guide unavailable'}
  }
  pdfOpen(path:string):void {
    if(fs.statSync(path).size>12582912){this.message='PDF limit is 12 MiB';return}
    const file=fs.openSync(path,fs.OpenMode.READ_ONLY)
    try {
      const raw=new ArrayBuffer(fs.statSync(file.fd).size)
      if(fs.readSync(file.fd,raw)!==raw.byteLength)throw new Error('Read failed')
      this.pdfData=new util.Base64Helper().encodeToStringSync(new Uint8Array(raw))
      this.pdfName=file.name
      this.readerStatus='Opening…'
      this.reading=true
    }finally{fs.closeSync(file)}
  }
  async deliverPDF():Promise<void>{
    try {
      for(let i=0;i<this.pdfData.length && this.reading;i+=65536){
        await this.reader.runJavaScript("window.data+='"+this.pdfData.slice(i,i+65536)+"'; void 0")
      }
      if(this.reading){await this.reader.runJavaScript('window.showPDF();void 0');this.readerStatus=''}
    }catch(e){this.readerStatus='PDF engine unavailable'}
    this.pdfData=''
  }
  @Builder
  pdfView(){
    Column(){
      Row({space:12}){
        Text('PDF   /   '+this.pdfName).layoutWeight(1).fontColor(ink).maxLines(1)
        Text(this.readerStatus).fontColor(cyan)
        if(this.paneWide){frameButtons(true,()=>{this.hidePane()},()=>{this.paneWide=!this.paneWide},()=>{this.reading=false;this.pdfData=''})}
        else{frameButtons(false,()=>{this.hidePane()},()=>{this.paneWide=!this.paneWide},()=>{this.reading=false;this.pdfData=''})}
      }.width('100%').padding(12)
      Web({src:$rawfile('reader.html'),controller:this.reader}).width('100%').layoutWeight(1)
        .fileAccess(false).javaScriptAccess(true).domStorageAccess(false)
        .onPageEnd(()=>{if(this.pdfData)this.deliverPDF()})
    }.width(this.paneWide?'100%':'94%').height(this.paneWide?'100%':'92%').margin({bottom:this.paneWide?0:22}).backgroundColor('#FA101941').borderRadius(this.paneWide?0:24).clip(true).visibility(this.hiddenPane?Visibility.None:Visibility.Visible)
  }
