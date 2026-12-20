  @State editor: string = ''
  @State bodyText: string = ''
  @State cells: string[][] = []
  @State activeCell: number = 0
  @State dirty: boolean = false
  @State discard: boolean = false
  @State docSize: number = 19
  @State alignRight: boolean = false
  @State saveInfo: string = ''
  @State sheet: boolean = false
  @State playerPath: string = ''
  private mediaFile: fs.File | undefined = undefined

  playFile(path:string):void {
    this.stopFile()
    const handle=fs.openSync(path,fs.OpenMode.READ_ONLY)
    this.mediaFile=handle
    this.playerPath='fd://'+handle.fd
  }
  stopFile():void {
    this.playerPath=''
    if(this.mediaFile){fs.closeSync(this.mediaFile);this.mediaFile=undefined}
  }
  newDoc(grid:boolean):void {
    this.appsOpen=false
    this.explorer=true
    if(!this.folder || this.folder===this.bin)this.refresh('Documents')
    let index=1
    const kind=grid?'Sheet ':'Document '
    const ext=grid?'.csv':'.txt'
    while(fs.accessSync(this.local(kind+index+ext)))index++
    this.editor=kind+index+ext
    this.sheet=grid
    this.cells=grid?parseSheet(''):[]
    this.activeCell=0
    this.bodyText=''
    this.dirty=true
    this.discard=false
    this.saveInfo=''
  }
  editFile(name:string):void {
    const path=this.local(name)
    if(fs.statSync(path).size>1024*1024){this.message='Editor limit is 1 MiB';return}
    try{
      const txt=fs.readTextSync(path)
      const csv=/\.csv$/i.test(name)
      this.cells=csv?parseSheet(txt):[]
      this.activeCell=0
      this.bodyText=txt
      this.editor=name
      this.sheet=csv
      this.dirty=false
      this.discard=false
      this.saveInfo=''
    }catch(e){this.message='Cannot read file or sheet exceeds 200 rows or 26 columns'}
  }
  saveDoc():void {
    const temp=this.ctx.filesDir+'/.edit-'+Date.now()
    let stage='Open'
    try{
      const text=this.sheet?formatSheet(this.cells):this.bodyText
      if(text.length>1048576){this.saveInfo='File exceeds 1 MiB';return}
      const out=fs.openSync(temp,fs.OpenMode.CREATE|fs.OpenMode.WRITE_ONLY)
      try{
        stage='Write'
        if(text.length){
          const count=fs.writeSync(out.fd,text)
          if(count>1048576){this.saveInfo='File exceeds 1 MiB';return}
          if(count<text.length || fs.readTextSync(temp)!==text)throw new Error('Incomplete write')
        }
        stage='Sync'
        fs.fsyncSync(out.fd)
      } finally {fs.closeSync(out)}
      stage='Rename'
      fs.renameSync(temp,this.local(this.editor))
      this.saveInfo='Saved'
      this.discard=false
      this.dirty=false
      this.refresh(this.folder)
    }catch(e){
      this.saveInfo=stage+' failed'
    }finally{
      try{if(fs.accessSync(temp))fs.unlinkSync(temp)}catch(err){}
    }
  }
  changeCell(value:string):void{
    const row=Math.floor(this.activeCell/26)
    const col=this.activeCell%26
    this.cells[row][col]=value
    this.cells=this.cells.slice()
    this.dirty=true
    this.saveInfo=''
  }
  @Builder
  sheetView(){
    Row({space:8}){
      Text(String.fromCharCode(65+this.activeCell%26)+(Math.floor(this.activeCell/26)+1)).fontColor(cyan).width(52)
      TextInput({text:this.cells[Math.floor(this.activeCell/26)][this.activeCell%26],placeholder:'Enter a value'})
        .layoutWeight(1).backgroundColor(tile).fontColor(ink).placeholderColor('#BFCBE3').onChange((s:string)=>{this.changeCell(s)})
      glassKey('+ Row',()=>{if(this.cells.length<200){this.cells.push(Array<string>(this.cells[0].length).fill(''));this.dirty=true}})
      glassKey('+ Column',()=>{if(this.cells[0].length<26){this.cells=this.cells.map((row:string[])=>row.concat(['']));this.dirty=true}})
    }.width('100%')
    Scroll(){
      Scroll(){
        Column({space:2}){
          Row({space:2}){
            Text('').width(44)
            ForEach(this.cells[0],(v:string,i:number)=>{
              Text(String.fromCharCode(65+i)).width(134).height(32).textAlign(TextAlign.Center).fontColor(cyan)
            },(v:string,i:number)=>'col'+i)
          }
          ForEach(this.cells,(row:string[],r:number)=>{
            Row({space:2}){
              Text(''+(r+1)).width(44).fontColor(cyan).textAlign(TextAlign.Center)
              ForEach(row,(v:string,c:number)=>{
                Text(v).width(134).height(36).padding(6).maxLines(1).fontColor(ink)
                 .backgroundColor(this.activeCell===r*26+c?accent:'#302961AD')
                 .onClick(()=>{this.activeCell=r*26+c})
              },(v:string,c:number)=>r+'-'+c+'-'+v)
            }
          },(row:string[],r:number)=>r+'-'+JSON.stringify(row))
        }
      }.scrollable(ScrollDirection.Vertical).height('100%')
    }.scrollable(ScrollDirection.Horizontal).layoutWeight(1).width('100%').align(Alignment.TopStart)
  }
  @Builder
  office(){
    Column({space:12}){
      Row({space:14}){
        Text(this.sheet?'Sheets':'Writer').fontColor(cyan).fontSize(23).fontWeight(FontWeight.Bold)
        Text(this.editor+(this.dirty?'  •':'')).fontColor(ink).fontSize(17).layoutWeight(1).maxLines(1)
        Text(this.saveInfo).fontColor(cyan)
        glassKey('Save',()=>{this.saveDoc()},true)
        if(this.paneWide){frameButtons(true,()=>{this.hidePane()},()=>{this.paneWide=!this.paneWide},()=>{if(this.dirty)this.discard=true;else this.editor=''})}
        else{frameButtons(false,()=>{this.hidePane()},()=>{this.paneWide=!this.paneWide},()=>{if(this.dirty)this.discard=true;else this.editor=''})}
      }.width('100%')
      if(this.discard){
        Row({space:15}){
          Text('Discard unsaved changes?').fontColor(ink)
          glassKey('Keep editing',()=>{this.discard=false})
          glassKey('Discard',()=>{this.editor='';this.discard=false})
        }
      }
      if(this.sheet){this.sheetView()}
      else{
        Row({space:12}){
          glassKey('A−',()=>{this.docSize=Math.max(14,this.docSize-2)})
          glassKey('A+',()=>{this.docSize=Math.min(42,this.docSize+2)})
          if(this.alignRight){glassKey('Align left',()=>{this.alignRight=!this.alignRight})}
          else{glassKey('Align right',()=>{this.alignRight=!this.alignRight})}
          Text(this.bodyText.length+' characters').fontColor(cyan).fontSize(15)
        }.width('100%')
        TextArea({text:this.bodyText,placeholder:'Start writing…'}).layoutWeight(1).width('100%')
          .padding(30).backgroundColor('#F5F7FF').fontColor('#101933').fontSize(this.docSize)
          .textAlign(this.alignRight?TextAlign.End:TextAlign.Start)
          .onChange((v:string)=>{this.bodyText=v;this.dirty=true;this.saveInfo=''})
      }
    }.padding(24).width(this.paneWide?'100%':'94%').height(this.paneWide?'100%':'92%').margin({bottom:this.paneWide?0:22}).backgroundColor('#FA101941').borderRadius(this.paneWide?0:24).clip(true).visibility(this.hiddenPane?Visibility.None:Visibility.Visible).border({width:1,color:edge})
  }
