function parseSheet(text:string):string[][]{
  const rows:string[][]=[]
  let row:string[]=[]
  let cell=''
  let quoted=false
  let width=8
  const clean=text.replace(/^\uFEFF/,'').replace(/\r\n?/g,'\n')
  for(let i=0;i<=clean.length;i++){
    const ch=i===clean.length?'\n':clean[i]
    if(ch==='"'){
      if(quoted && clean[i+1]==='"'){cell+='"';i++}
      else if(quoted||cell.length===0)quoted=!quoted
      else cell+=ch
    }else if(!quoted&&(ch===','||ch==='\n')){
      row.push(cell);cell=''
      if(row.length>26)throw new Error('Columns')
      if(ch==='\n'){
        if(i!==clean.length||i===0||clean[i-1]!=='\n')rows.push(row)
        width=Math.max(width,row.length)
        row=[]
        if(rows.length>200)throw new Error('Rows')
      }
    }else cell+=ch
  }
  if(quoted)throw new Error('Invalid CSV')
  while(rows.length<12)rows.push([])
  rows.forEach((r:string[])=>{while(r.length<width)r.push('')})
  return rows
}
function formatSheet(rows:string[][]):string{
  let end=rows.length
  while(end>1&&rows[end-1].every((v:string)=>v===''))end--
  return rows.slice(0,end).map((row:string[])=>row.map((cell:string)=>/[",\r\n]/.test(cell)?
    '"'+cell.replace(/"/g,'""')+'"':cell).join(',')).join('\r\n')
}
