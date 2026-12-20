  @State chosen: string = ''
  @State draft: string = ''
  @State editName: boolean = false
  @State clipboard: string = ''
  @State cut: boolean = false
  @State busy: boolean = false
  @State reverse: boolean = false
  @State rows: boolean = false
  @State zoom: number = 1
  @State angle: number = 0
  @State pictureName: string = ''
  @State folderStatus: string = ''
  private bin: string = '.Trash'

  valid(name: string): boolean {
    return name.trim()===name && name.length>0 && name.length<=128 && name[0]!=='.' && !/[\/\\\x00-\x1f]/.test(name)
  }
  local(name: string): string {
    return this.ctx.filesDir+'/'+(this.folder ? this.folder+'/' : '')+name
  }
  private previousFolders:string[]=[]
  private nextFolders:string[]=[]
  visitFolder(back:boolean):void {
    const source=back?this.previousFolders:this.nextFolders
    const other=back?this.nextFolders:this.previousFolders
    while(source.length>0){
      const dir=source.pop()!
      if(!fs.accessSync(this.ctx.filesDir+'/'+dir))continue
      other.push(this.folder)
      this.refresh(dir,false)
      return
    }
    if(back&&this.folder)this.refresh(this.folder.split('/').slice(0,-1).join('/'))
  }
  refresh(dir: string,record:boolean=true): void {
    this.query=''
    this.chosen=''
    this.editName=false
    try {
      const path=this.ctx.filesDir+'/'+dir
      const list=fs.listFileSync(path).filter((n:string)=>!n.startsWith('.')).sort()
      this.dirs=list.filter((name:string)=>fs.statSync(path+'/'+name).isDirectory())
      if(record&&dir!==this.folder){
        this.previousFolders.push(this.folder)
        if(this.previousFolders.length>48)this.previousFolders.shift()
        this.nextFolders=[]
      }
      this.folder=dir
      this.files=this.reverse ? list.reverse() : list
      this.total=statvfs.getTotalSizeSync(this.ctx.filesDir)
      this.free=statvfs.getFreeSizeSync(this.ctx.filesDir)
    } catch (e) { this.message='Storage information unavailable' }
  }
  choose(name: string): void {
    this.chosen=name
    this.draft=name
    this.editName=false
    try {
      const stat=fs.statSync(this.local(name))
      this.folderStatus=stat.isDirectory() ? fs.listFileSync(this.local(name)).length+' items' :
        stat.size.toLocaleString()+' bytes'
    } catch(e) { this.folderStatus='Unavailable' }
  }
  add(): void {
    try {
      let n=1
      while (fs.accessSync(this.local('Folder '+n))) n++
      fs.mkdirSync(this.local('Folder '+n))
      this.refresh(this.folder)
    } catch (e) { this.message='Could not create folder' }
  }
  rename(): void {
    if(!this.valid(this.draft)) { this.message='Choose a valid name without slashes or a leading dot'; return }
    try {
      const dest=this.local(this.draft)
      if(fs.accessSync(dest)) { this.message='That name is already used'; return }
      fs.renameSync(this.local(this.chosen),dest)
      this.refresh(this.folder)
    } catch(e) { this.message='Rename failed' }
  }
  queue(move: boolean): void {
    this.clipboard=this.local(this.chosen)
    this.cut=move
    this.chosen=''
  }
  async paste(): Promise<void> {
    if (this.busy||!this.clipboard) return
    const from=this.clipboard
    const name=from.substring(from.lastIndexOf('/')+1)
    const target=this.local(name)
    this.busy=true
    try {
      if (target.startsWith(from+'/')||fs.accessSync(target)) {
        this.message='Choose another folder. Existing files are protected.'
        return
      }
      if (this.cut) fs.renameSync(from,target)
      else if (fs.statSync(from).isDirectory()) await fs.copyDir(from,this.ctx.filesDir+'/'+this.folder,0)
      else await fs.copyFile(from,target)
      this.clipboard=''
      this.refresh(this.folder)
    } catch(e) { this.message='Transfer failed. Check available space and the source.' }
    finally { this.busy=false }
  }
  trash(): void {
    const restore=this.folder===this.bin
    try {
      const dest=this.ctx.filesDir+'/'+(restore ? '' : this.bin+'/')+this.chosen
      if(fs.accessSync(dest)){this.message='Name already in use. Rename the item first.';return}
      fs.renameSync(this.local(this.chosen),dest)
      this.clipboard=''
      this.refresh(this.folder)
      this.message=restore?'Restored to Home':'Moved to Trash'
    } catch(e) { this.message='Could not move this item' }
  }
  async pick(): Promise<void> {
    if(this.busy)return
    this.busy=true
    const dir=this.folder
    try {
      const options=new picker.DocumentSelectOptions()
      options.maxSelectNumber=20
      const result=await new picker.DocumentViewPicker().select(options)
      let copied=0
      for(let i=0;i<result.length;i++){
        const src=await fs.open(result[i],fs.OpenMode.READ_ONLY)
        try {
          const name=src.name
          const target=this.ctx.filesDir+'/'+dir+'/'+name
          if(!this.valid(name)||fs.accessSync(target))continue
          await fs.copyFile(src.fd,target)
          copied++
        } finally { fs.closeSync(src) }
      }
      this.message=copied+' of '+result.length+' files imported'
    } catch (e) { this.message='File import cancelled or unavailable' }
    finally { this.busy=false;this.refresh(dir) }
  }
  async exportItem(): Promise<void> {
    const src=this.local(this.chosen)
    if (this.busy) return
    this.busy=true
    try {
      const opts=new picker.DocumentSaveOptions()
      opts.newFileNames=[this.chosen]
      const result=await new picker.DocumentViewPicker().save(opts)
      if (!result.length)return
      const dst=await fs.open(result[0],fs.OpenMode.WRITE_ONLY)
      try { await fs.copyFile(src,dst.fd) } finally { fs.closeSync(dst) }
      this.chosen=''
      this.message='Exported with the system picker'
    } catch(e) { this.message='Export cancelled or unavailable' }
    finally { this.busy=false }
  }
  open(name: string): void {
    this.chosen=''
    const dir=this.folder ? this.folder+'/'+name : name
    const path=this.local(name)
    try {
      const info=fs.statSync(path)
      if (info.isDirectory()) this.refresh(dir)
      else if (/\.(png|jpe?g|webp|bmp|gif)$/i.test(name)){
        this.photo='file://'+path;this.pictureName=name;this.zoom=1;this.angle=0
      } else if (/\.(txt|md|csv|log|json)$/i.test(name)) this.editFile(name)
      else if (/\.(mp4|webm|m4v|mp3|wav|ogg)$/i.test(name)) this.playFile(path)
      else if (/\.pdf$/i.test(name)) this.pdfOpen(path)
      else this.choose(name)
    } catch(e) { this.message='File unavailable' }
  }
  nextImage(delta:number):void {
    const images=this.files.filter((n:string)=>/\.(png|jpe?g|webp|bmp|gif)$/i.test(n))
    if(images.length) this.open(images[(images.indexOf(this.pictureName)+delta+images.length)%images.length])
  }
  @Builder
  itemMenu(){
    Column({space:14}){
      Row(){
        Text(this.chosen).fontSize(20).fontColor(ink).maxLines(1).layoutWeight(1)
        glassKey('×',()=>{this.chosen=''})
      }.width('100%')
      Text(this.folderStatus).fontColor(cyan).fontSize(15).width('100%')
      if(this.editName){
        TextInput({text:this.draft}).fontColor(ink).backgroundColor(panel).onChange((s:string)=>{this.draft=s}).onSubmit(()=>{this.rename()})
        glassKey('Save name',()=>{this.rename()},true)
      }else{
        Row({space:9}){
          glassKey('Open',()=>{this.open(this.chosen)},true)
          glassKey('Copy',()=>{this.queue(false)})
          if(this.folder!==''||!this.categories.includes(this.chosen)){
            glassKey('Move',()=>{this.queue(true)})
            glassKey('Rename',()=>{this.editName=true})
          }
        }
        Row({space:10}){
          if(!this.dirs.includes(this.chosen)){glassKey('Export',()=>{this.exportItem()})}
          if(this.folder!==''||!this.categories.includes(this.chosen)){
            glassKey(this.folder===this.bin?'Restore to Home':'Move to Trash',()=>{this.trash()})
          }
        }
      }
    }.width(452).padding(24).borderRadius(24).backgroundColor('#F21A2054').border({width:1,color:edge}).margin({bottom:'22%'})
  }
  @Builder
  filesWindow() {
    Column({space:10}) {
      Row({space:9}) {
        Image($r('app.media.folder')).width(35).height(35)
        Text('Files').fontSize(22).fontWeight(FontWeight.Bold).fontColor(ink).layoutWeight(1)
        if(this.rows){glassKey('Grid',()=>{this.rows=!this.rows})}
        else{glassKey('List',()=>{this.rows=!this.rows})}
        if(this.reverse){glassKey('Z–A',()=>{this.reverse=!this.reverse;this.refresh(this.folder)})}
        else{glassKey('A–Z',()=>{this.reverse=!this.reverse;this.refresh(this.folder)})}
        glassKey('Import',()=>{this.pick()})
        glassKey('New folder',()=>{this.add()})
        if(this.wide){frameButtons(true,()=>{this.explorer=false},()=>{this.wide=!this.wide;this.controls=false},()=>{this.explorer=false;this.chosen='';this.refresh('');this.wide=false})}
        else{frameButtons(false,()=>{this.explorer=false},()=>{this.wide=!this.wide;this.controls=false},()=>{this.explorer=false;this.chosen='';this.refresh('');this.wide=false})}
      }.width('100%')
      Row({space:10}) {
        glassKey('‹',()=>{this.visitFolder(true)})
        glassKey('›',()=>{this.visitFolder(false)})
        Text('Home   /   '+this.folder.replace('.Trash','Trash')).layoutWeight(1).maxLines(1).fontColor(cyan)
        TextInput({placeholder:'Search this folder',text:this.query}).width('38%').height(38)
          .backgroundColor('#44101B52').borderRadius(12).border({width:1,color:edge}).placeholderColor('#B4BDE9').fontColor(ink).onChange((v:string)=>{this.query=v})
      }.width('100%')
      Row({space:14}) {
        Scroll(){
          Column({space:7}) {
            glassKey('Home',()=>{this.refresh('')},this.folder==='')
            ForEach(this.categories,(name:string)=>{
              Text(name).fontSize(16).fontColor(this.folder===name ? cyan : ink).width('100%').padding(6)
                .onClick(()=>{this.refresh(name)})
            })
            glassKey('Trash',()=>{this.refresh(this.bin)},this.folder===this.bin)
          }.width('100%').padding(9)
        }.width('22%').height('100%').align(Alignment.Top).borderRadius(14).backgroundColor('#550D153D')
        Scroll() {
          Column({space:12}) {
            if (this.folder==='') { this.drive() }
            Text(this.files.filter((v:string)=>v.toLowerCase().includes(this.query.toLowerCase())).length+' items').fontSize(15).fontColor(ink).width('100%')
            Flex({wrap:FlexWrap.Wrap}) {
              ForEach(this.files,(name:string)=>{
                if (name.toLowerCase().includes(this.query.toLowerCase())) {
                  Row({space:6}){
                    if(this.rows){
                      Image(this.dirs.includes(name)?$r('app.media.folder'):$r('app.media.page')).width(32).height(32)
                      Text(name).fontColor(ink).fontSize(16).layoutWeight(1).maxLines(1).onClick(()=>{this.open(name)})
                    }else{
                      Column({space:6}){
                        Image(this.dirs.includes(name)?$r('app.media.folder'):$r('app.media.page')).width(52).height(52)
                        Text(name).fontColor(ink).fontSize(14).maxLines(2).textAlign(TextAlign.Center)
                      }.layoutWeight(1).onClick(()=>{this.open(name)})
                    }
                    Button('•••').width(30).height(32).padding(2).fontSize(12).backgroundColor(Color.Transparent).fontColor(cyan)
                      .accessibilityText('Actions for '+name).onClick(()=>{this.choose(name)})
                  }.width(this.rows?'100%':'25%').height(this.rows?50:103).padding(4)
                }
              },(name:string)=>this.folder+'/'+name)
            }.width('100%')
          }.width('100%')
        }.layoutWeight(1).height('100%').align(Alignment.Top)
      }.layoutWeight(1).width('100%')
      Row({space:8}){
        if(this.clipboard){
          Text((this.cut?'Move   ':'Copy   ')+this.clipboard.substring(this.clipboard.lastIndexOf('/')+1)).fontColor(ink).layoutWeight(1).maxLines(1)
          glassKey('Paste here',()=>{this.paste()},true)
          glassKey('Cancel',()=>{this.clipboard=''})
        }else{
          Text('Local files').fontColor(cyan).layoutWeight(1)
          glassKey('New document',()=>{this.newDoc(false)})
          glassKey('New sheet',()=>{this.newDoc(true)})
        }
      }.width('100%')
    }.width(this.wide?'93%':'65%').height('81%').padding(18).backgroundColor('#B5151B47').backdropBlur(30)
     .borderRadius(24).border({width:1,color:'#B277CFFF'}).shadow({radius:15,color:'#654B8CFF'}).position({x:'4%',y:'3%'})
  }
