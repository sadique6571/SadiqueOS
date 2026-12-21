#!/usr/bin/python3
"""Sadique Writer and Sheets, early editable OOXML workspace."""
import math, gi, sys, re, statistics, tempfile, os
from pathlib import Path
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, Gdk, Pango, GdkPixbuf, GLib
import midnight as ui
ui.install()
sheet=sys.argv[1]=='sheets'
kind='Sheets' if sheet else 'Writer'
ext='.xlsx' if sheet else '.docx'
css=Gtk.CssProvider()
css.load_from_data(b"""
window, headerbar {background:#101936; color:#70efff; font:18px Lato;}
headerbar {background:linear-gradient(120deg,#19254f,#332064); padding:12px;}
button,entry {border:1px solid #364573; background:#1a2a52; color:white; border-radius:8px; padding:8px 14px; box-shadow:none;}
button:hover, #save {background:linear-gradient(110deg,#374ddb,#7232cb);}
textview text {background:#f4f6ff; color:#152346; font:21px Lato; caret-color:#4020bd;}
textview text selection {background:#6848cf; color:white;}
treeview.view {background:#162852; color:#eef4ff; border-color:#0e1631; font:17px Lato;}
treeview.view:selected {background:#5943cf;}
""")
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,600)
win=Gtk.Window(title='Sadique '+kind)
bounds=Gdk.Display.get_default().get_monitor(0).get_geometry()
win.set_default_size(min(1540,bounds.width-80),min(812,bounds.height-175))
ui.round_edges(win)
ui.place(win,.91,.79 if sheet else .82,.415 if sheet else .43)
header=Gtk.HeaderBar(title='Sadique '+kind,show_close_button=True)
header.set_decoration_layout(':minimize,maximize,close')
win.set_titlebar(header)
header.pack_start(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale('/usr/local/share/sadique/dock_'+kind.lower()+'.svg',38,38,True)))
area=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12,border_width=16)
win.add(area)
tools=Gtk.Box(spacing=6,name="bar")
tools.set_name('office')
area.add(tools)
scroll=Gtk.ScrolledWindow()
area.pack_start(scroll,True,True,0)
status=Gtk.Label(xalign=0)
area.add(status)
dirty=False
def changed(*_):
    global dirty
    dirty=True
    status.set_text('Unsaved changes')
def button(label,fn):
    b=Gtk.Button(label=label)
    b.connect('clicked',fn)
    tools.add(b)
    return b
def dialog(text,buttons=Gtk.ButtonsType.OK):
    d=Gtk.MessageDialog(transient_for=win,modal=True,text=text,buttons=buttons)
    result=d.run()
    d.destroy()
    return result
def choose(save):
    d=Gtk.FileChooserDialog(title='Save a copy' if save else 'Open',transient_for=win,action=Gtk.FileChooserAction.SAVE if save else Gtk.FileChooserAction.OPEN)
    d.add_buttons('Cancel',0,'Save' if save else 'Open',1)
    if save:d.set_current_name(kind+ext)
    path=d.get_filename() if d.run()==1 else None
    d.destroy()
    return path
def save(*_):
    global dirty
    path=choose(True)
    if not path:return
    if not path.lower().endswith(ext):path+=ext
    if Path(path).exists() and dialog('Replace '+path+'?',Gtk.ButtonsType.YES_NO)!=Gtk.ResponseType.YES:return
    try:
        with tempfile.NamedTemporaryFile(dir=Path(path).parent,delete=False) as tmp:
            name=tmp.name
        export(name)
        os.replace(name,path)
        Gtk.RecentManager.get_default().add_item(Path(path).resolve().as_uri())
        dirty=False
        header.set_subtitle(Path(path).name)
        status.set_text('Saved   ·   '+path)
    except Exception as exc:dialog(str(exc))
def load(path):
    global dirty
    if not path:return
    try:
        read(path)
        header.set_subtitle(Path(path).name)
        dirty=False
        status.set_text('Preview import   ·   Save a copy to preserve unsupported features in the original.')
    except Exception as exc:dialog(str(exc))
button('Open',lambda _:load(choose(False)) if not dirty or dialog('Discard changes?',Gtk.ButtonsType.YES_NO)==Gtk.ResponseType.YES else None)
button('Save as',save).set_name('save')
if not sheet:
    from docx import Document
    text=Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR,left_margin=62,right_margin=62,top_margin=18,bottom_margin=48)
    scroll.add(text)
    scroll.set_margin_start(max(8,round(bounds.width*.08)))
    scroll.set_margin_end(scroll.get_margin_start())
    text.set_pixels_below_lines(5)
    header.set_subtitle('Untitled document   ·   DOCX')
    buf=text.get_buffer()
    tags={'bold':buf.create_tag('bold',weight=Pango.Weight.BOLD),'italic':buf.create_tag('italic',style=Pango.Style.ITALIC),'underline':buf.create_tag('underline',underline=Pango.Underline.SINGLE)}
    def style(_,tag):
        sel=buf.get_selection_bounds()
        if not sel:
            status.set_text('Select text to format it.')
            return
        (buf.remove_tag if sel[0].has_tag(tag) else buf.apply_tag)(tag,*sel)
        changed()
    for key,tag in tags.items():
        button(key[0].upper(),lambda b,t=tag:style(b,t)).set_tooltip_text(key.title())
    def clear(_):
        sel=buf.get_selection_bounds()
        if sel:buf.remove_all_tags(*sel);changed()
    button('Clear',clear)
    for title,layout in [('English','us'),('Urdu','pk')]:
        def keyboard(_,lang=layout):
            import subprocess
            subprocess.Popen(['setxkbmap','-layout',lang])
            text.set_direction(Gtk.TextDirection.RTL if lang=='pk' else Gtk.TextDirection.LTR)
            text.grab_focus()
        button(title,keyboard)
    def zoom(delta):
        global points
        points=max(12,min(40,points+delta))
        css_zoom.load_from_data(f'textview text {{font-size:{points}px;}}'.encode())
        status.set_text(f'Zoom   {points*5}%')
    css_zoom=Gtk.CssProvider()
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css_zoom,680)
    points=20
    button('−',lambda _:zoom(-2))
    button('+',lambda _:zoom(2))
    import io
    from docx.shared import Inches
    from docx.oxml.ns import qn
    import math
    images={}
    styles={
        'Title':buf.create_tag('Title',weight=Pango.Weight.BOLD,scale=2.84,family='Liberation Serif',pixels_below_lines=10,justification=Gtk.Justification.CENTER),
        'Subtitle':buf.create_tag('Subtitle',style=Pango.Style.ITALIC,scale=1.21,pixels_below_lines=15,justification=Gtk.Justification.CENTER),
        'Heading 1':buf.create_tag('Heading 1',weight=Pango.Weight.BOLD,scale=1.45)}
    def format_paragraph(name):
        it=buf.get_iter_at_mark(buf.get_insert())
        a=buf.get_iter_at_line(it.get_line())
        b=a.copy()
        b.forward_to_line_end()
        for t in styles.values():buf.remove_tag(t,a,b)
        if name in styles:buf.apply_tag(styles[name],a,b)
        changed()
    def insert_image(data,at=None):
        decode=GdkPixbuf.PixbufLoader.new()
        def fit(loader,w,h):
            if w<=0 or h<=0:return
            maxw=max(230,min(round(bounds.width*.73)-180,1210))
            scale=min(maxw/w,round(bounds.height*.42)/h,1)
            loader.set_size(max(1,int(w*scale)),max(1,int(h*scale)))
        decode.connect('size-prepared',fit)
        decode.write(data)
        decode.close()
        photo=decode.get_pixbuf()
        if not photo:raise ValueError('Unsupported image format')
        images[photo]=data
        buf.insert_pixbuf(at if at is not None else buf.get_iter_at_mark(buf.get_insert()),photo)
    def choose_image(_):
        d=Gtk.FileChooserDialog(title='Insert picture',transient_for=win,action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel',0,'Insert',1)
        f=Gtk.FileFilter()
        f.set_name('JPEG and PNG')
        for fmt in ['image/jpeg','image/png']:f.add_mime_type(fmt)
        d.add_filter(f)
        path=d.get_filename() if d.run()==1 else None
        d.destroy()
        if path:
            try:insert_image(Path(path).read_bytes())
            except (OSError,ValueError,GLib.Error) as exc:dialog(str(exc))
    button('Picture',choose_image)
    ribbon=Gtk.Box(spacing=6)
    area.add(ribbon)
    area.reorder_child(ribbon,0)
    for name in ['Normal','Title','Subtitle','Heading 1']:
        b=Gtk.Button(label=name)
        b.connect('clicked',lambda _,k=name:format_paragraph(k))
        ribbon.add(b)
    for op,icon in [('cut','edit-cut'),('copy','edit-copy'),('paste','edit-paste')]:
        b=Gtk.Button(tooltip_text=op.title())
        b.add(ui.symbol(icon,19))
        b.connect('clicked',lambda _,x=op:text.emit(x+'-clipboard'))
        ribbon.pack_end(b,False,False,0)
    fonts=['Lato','Liberation Serif','Liberation Sans','Liberation Mono','DejaVu Sans']
    sizes=[10,11,12,14,16,18,20,24,28,32,40]
    family_tags={family:buf.create_tag('font-'+family,family=family) for family in fonts}
    size_tags={pt:buf.create_tag('pt-'+str(pt),size_points=float(pt)) for pt in sizes}
    formats=Gtk.Box(spacing=10)
    area.add(formats)
    area.reorder_child(formats,1)
    def apply_choice(widget,lookup):
        selected=buf.get_selection_bounds()
        if not selected:
            status.set_text('Select text before changing its font.')
            return
        for tag in lookup.values():buf.remove_tag(tag,*selected)
        buf.apply_tag(list(lookup.values())[widget.get_active()],*selected)
        changed()
    for lookup,initial in [(family_tags,0),(size_tags,3)]:
        combo=Gtk.ComboBoxText()
        for val in lookup:combo.append_text(str(val))
        combo.set_active(initial)
        combo.connect('changed',apply_choice,lookup)
        formats.add(combo)
    def align(_,code):
        a=buf.get_iter_at_mark(buf.get_insert())
        a.set_line_offset(0)
        end=a.copy()
        end.forward_to_line_end()
        for tag in justification.values():buf.remove_tag(tag,a,end)
        buf.apply_tag(justification[code],a,end)
        changed()
    justification={}
    for i,code in enumerate(['left','center','right','fill']):
        justification[i]=buf.create_tag('align-'+code,justification=getattr(Gtk.Justification,code.upper()))
        tool=Gtk.Button(tooltip_text=code.title())
        tool.add(ui.symbol('format-justify-'+code,20))
        tool.connect('clicked',align,i)
        formats.add(tool)
    count=Gtk.Label(name='tag')
    formats.pack_end(count,False,False,0)
    def text_stats(*_):
        count.set_text(f'{buf.get_char_count():,} characters')
    buf.connect('changed',text_stats)
    text_stats()
    def export(path):
        from docx.shared import Pt
        doc=Document()
        for i in range(buf.get_line_count()):
            a=buf.get_iter_at_line(i)
            p=doc.add_paragraph()
            for sty,tag in styles.items():
                if a.has_tag(tag):p.style=sty
            for i_align,tag in justification.items():
                if a.has_tag(tag):p.alignment=i_align
            while not a.ends_line() and not a.is_end():
                image=a.get_pixbuf()
                if image:
                    p.add_run().add_picture(io.BytesIO(images[image]),width=Inches(6.0))
                    a.forward_char()
                    continue
                b=a.copy()
                while not b.ends_line() and not b.is_end():
                    b.forward_char()
                    if b.toggles_tag(None) or b.get_pixbuf():break
                run=p.add_run(buf.get_text(a,b,True))
                for key,tag in tags.items():setattr(run,key,a.has_tag(tag))
                for font,tag in family_tags.items():
                    if a.has_tag(tag):run.font.name=font
                for pt,tag in size_tags.items():
                    if a.has_tag(tag):run.font.size=Pt(pt)
                a=b
        doc.save(path)
    def read(path):
        doc=Document(path)
        buf.set_text('')
        images.clear()
        for i,p in enumerate(doc.paragraphs):
            if i:buf.insert(buf.get_end_iter(),'\n')
            for r in p.runs:
                flags=[t for k,t in tags.items() if getattr(r,k)]
                if p.style and p.style.name in styles:flags.append(styles[p.style.name])
                if r.font.name in family_tags:flags.append(family_tags[r.font.name])
                if r.font.size and r.font.size.pt in size_tags:flags.append(size_tags[r.font.size.pt])
                if p.alignment is not None and int(p.alignment) in justification:flags.append(justification[int(p.alignment)])
                buf.insert_with_tags(buf.get_end_iter(),r.text,*flags)
                for node in r._r.xpath('.//a:blip'):
                    rel=node.get(qn('r:embed'))
                    if rel:insert_image(doc.part.related_parts[rel].blob,buf.get_end_iter())
        buf.place_cursor(buf.get_start_iter())
    buf.connect('changed',changed)
    text.grab_focus()
    status.set_text('Select text to format    ·    DOCX')
else:
    from openpyxl import Workbook,load_workbook
    from openpyxl.utils import get_column_letter
    book=Workbook()
    cells=book.active
    grid=Gtk.TreeView()
    scroll.add(grid)
    grid.set_grid_lines(Gtk.TreeViewGridLines.BOTH)
    model=Gtk.ListStore(*([str]*17))
    grid.set_model(model)
    field=Gtk.Entry(placeholder_text='Enter a value or =SUM(A1:A5)')
    address=Gtk.Label(label='A1   ƒx')
    grid.set_fixed_height_mode(False)
    tools.add(address)
    tools.pack_start(field,True,True,0)
    header.set_subtitle('Untitled workbook   ·   XLSX')
    ribbon=Gtk.Box(spacing=8)
    area.add(ribbon)
    area.reorder_child(ribbon,0)
    # Keep the plot and the saved Excel chart linked to the same range.
    formatbar=Gtk.Box(spacing=6)
    area.add(formatbar)
    area.reorder_child(formatbar,1)
    def change_format(_,attr):
        from copy import copy
        cell=cells.cell(*selected)
        font=copy(cell.font)
        setattr(font,attr,not bool(getattr(font,attr)))
        cell.font=font
        grid.queue_draw()
        changed()
    for text,attr in [('Bold','bold'),('Italic','italic')]:
        tool=Gtk.Button(label=text)
        tool.connect('clicked',change_format,attr)
        formatbar.add(tool)
    def number(_,style):
        cells.cell(*selected).number_format=style
        refresh()
        changed()
    for text,style in [('General','General'),('Thousands','#,##0'),('Decimal','0.00'),('Percent','0%')]:
        tool=Gtk.Button(label=text)
        tool.connect('clicked',number,style)
        formatbar.add(tool)
    legend=Gtk.Label(label='Format cells',name='tag')
    formatbar.pack_end(legend,False,False,0)
    graph_area=Gtk.DrawingArea()
    graph_area.set_no_show_all(True)
    graph_area.set_size_request(round(bounds.width*.415),200)
    split=Gtk.Box(spacing=5)
    area.remove(scroll)
    split.pack_start(scroll,True,True,0)
    split.add(graph_area)
    area.pack_start(split,True,True,0)
    area.reorder_child(status,-1)
    def extent():
        populated=[cell for row in cells.iter_rows(min_row=1,max_row=100,max_col=16) for cell in row if cell.value is not None]
        return max((c.row for c in populated),default=0),max((c.column for c in populated),default=0)
    def draw(widget,context):
        width=widget.get_allocated_width()
        height=widget.get_allocated_height()
        context.set_source_rgb(1,1,1)
        context.paint()
        last,cols=extent()
        if last<2 or cols<2:return
        context.select_font_face('Lato')
        def caption(x,y,text,size=14):
            context.set_source_rgb(.04,.08,.22)
            context.set_font_size(size)
            context.move_to(x-context.text_extents(text)[2]*.5,y)
            context.show_text(text)
        def calc(r,c):
            try:
                num=float(display(cells.cell(r,c).value))
                return num if math.isfinite(num) else 0
            except (ValueError,TypeError):return 0
        rows=list(range(2,last+1))
        values=[[calc(r,c) for c in range(2,cols+1)] for r in rows]
        low=min(0,min(min(row) for row in values))
        high=max(0,max(max(row) for row in values))
        span=high-low or 1
        caption(width/2,36,cells.title+' by '+str(cells.cell(1,1).value or 'category'),21)
        start=76
        bottom=height-75
        step=(width-start-15)/len(rows)
        def y(v):return bottom-(bottom-65)*(v-low)/span
        for tick in range(6):
            value=low+span*tick/5
            yy=y(value)
            caption(36,yy+4,f'{value:,.0f}',13)
            context.set_source_rgb(.87,.89,.95)
            context.rectangle(start,yy,width-start-12,1)
            context.fill()
        colors=[(0,.71,.8),(.19,.21,.86),(.49,.14,.95),(.9,.36,.62),(.3,.78,.38)]
        for i,row in enumerate(values):
            bar=step*.69/len(row)
            for j,value in enumerate(row):
                context.set_source_rgb(*colors[j%len(colors)])
                context.rectangle(start+step*(i+.15)+j*bar,y(value),bar*.94,y(0)-y(value))
                context.fill()
            if step>=32 or i%max(1,round(60/step))==0:
                caption(start+step*(i+.5),bottom+24,str(cells.cell(i+2,1).value or i+1)[:11])
        for j in range(min(cols-1,6)):
            left=(width-80*min(cols-1,6))/2+j*80
            context.set_source_rgb(*colors[j%len(colors)])
            context.rectangle(left,height-31,12,12)
            context.fill()
            caption(left+41,height-20,str(cells.cell(1,j+2).value or '')[:7],12)
    graph_area.connect('draw',draw)
    def chart(_):
        from openpyxl.chart import BarChart, Reference
        last,cols=extent()
        if last<2 or cols<2:
            dialog('Use column A for labels and row 1 for headings.')
            return
        graph=BarChart()
        graph.type='col'
        graph.title=cells.title+' by '+str(cells.cell(1,1).value or 'category')
        graph.add_data(Reference(cells,min_col=2,max_col=cols,min_row=1,max_row=last),titles_from_data=True)
        graph.set_categories(Reference(cells,min_col=1,min_row=2,max_row=last))
        cells.add_chart(graph,get_column_letter(cols+2)+'2')
        changed()
        graph_area.show()
        graph_area.queue_draw()
        status.set_text('Chart added to '+cells.title+'.')
    button('Add chart',chart)
    button('Plot',lambda _:graph_area.set_visible(not graph_area.get_visible()))
    selected=[1,1]
    def calculate(_,function):
        r,c=selected
        if r<=1:
            status.set_text('Choose an empty cell under the numbers.')
            return
        col=get_column_letter(c)
        field.set_text(f'={function}({col}1:{col}{r-1})')
        field.grab_focus()
    for name in ['SUM','AVERAGE','COUNT','MIN','MAX']:
        btn=Gtk.Button(label=name.title())
        btn.connect('clicked',calculate,name)
        ribbon.add(btn)
    tabs=Gtk.ComboBoxText()
    def switch(tab):
        global cells
        if tab.get_active_id():
            cells=book[tab.get_active_id()]
            refresh()
            graph_area.set_visible(bool(cells._charts))
            graph_area.queue_draw()
            field.set_text('')
            status.set_text(cells.title)
    tabs.connect('changed',switch)
    def sync_tabs():
        tabs.remove_all()
        for title in book.sheetnames:tabs.append(title,title)
        tabs.set_active_id(cells.title)
    def new_sheet(_):
        global cells
        cells=book.create_sheet()
        sync_tabs()
        changed()
    new=Gtk.Button(label='+ Sheet')
    new.connect('clicked',new_sheet)
    ribbon.pack_end(new,False,False,0)
    ribbon.pack_end(tabs,False,False,0)
    def display(value):
        if value is None:return ''
        m=re.fullmatch(r'=(SUM|AVERAGE|MIN|MAX|COUNT)\(([A-P][1-9][0-9]{0,2}):([A-P][1-9][0-9]{0,2})\)',str(value).upper())
        if not m:return str(value)
        values=[c.value for row in cells[m[2]+':'+m[3]] for c in row if isinstance(c.value,(int,float))]
        return str(dict(SUM=sum,AVERAGE=statistics.mean,MIN=min,MAX=max,COUNT=len)[m[1]](values)) if values else '0'
    formulas=set()
    def formatted(cell):
        text=display(cell.value)
        try:value=float(text)
        except (ValueError,TypeError):return text
        return {'#,##0':f'{value:,.0f}','0.00':f'{value:.2f}','0%':f'{value:.0%}'}.get(cell.number_format,text)
    def refresh():
        formulas.clear()
        for r in range(1,101):
            formulas.update((r,c) for c in range(1,17) if cells.cell(r,c).data_type=='f')
            row=[str(r)]+[formatted(cells.cell(r,c)) for c in range(1,17)]
            if len(model)<r:model.append(row)
            else:model[r-1]=row
    def edit(r,c,v):
        try:n=float(v)
        except ValueError:n=v or None
        cell=cells.cell(r,c)
        cell.value=n
        formulas.discard((r,c))
        if cell.data_type=='f':formulas.add((r,c))
        for row,col in formulas | {(r,c)}:
            model[row-1][col]=formatted(cells.cell(row,col))
        changed()
        graph_area.queue_draw()
        field.set_text(v)
    for c in range(17):
        renderer=Gtk.CellRendererText(editable=bool(c),ypad=9,xpad=10)
        renderer.connect('edited',lambda _,p,v,j=c:edit(int(p)+1,j,v))
        col=Gtk.TreeViewColumn(get_column_letter(c) if c else '',renderer,text=c)
        col.set_min_width(round(bounds.width*.079) if c else 50)
        col.set_resizable(True)
        def paint(column,cell,rows,it,idx):
            n=rows.get_path(it).get_indices()[0]
            header=n==0 and bool(rows[it][idx]) and idx!=0
            cell.set_property('cell-background','#24217b' if header else '#eaeaf9' if n%2==0 or not idx else 'white')
            cell.set_property('foreground','white' if header else '#172149')
            font=cells.cell(n+1,idx).font if idx else None
            cell.set_property('weight',700 if header or font and font.bold else 400)
            cell.set_property('style',Pango.Style.ITALIC if font and font.italic else Pango.Style.NORMAL)
        col.set_cell_data_func(renderer,paint,c)
        grid.append_column(col)
    def cursor(_):
        p,col=grid.get_cursor()
        if p is None or not col:return
        selected[:]=[p.get_indices()[0]+1,max(1,grid.get_columns().index(col))]
        cell=cells.cell(*selected)
        address.set_text(cell.coordinate+'   ƒx')
        field.set_text('' if cell.value is None else str(cell.value))
        status.set_text(cell.coordinate+'    ·    '+cells.title)
    grid.connect('cursor-changed',cursor)
    field.connect('activate',lambda _:edit(*selected,field.get_text()))
    def export(path):book.save(path)
    def read(path):
        global book,cells
        book=load_workbook(path)
        cells=book.active
        sync_tabs()
    sync_tabs()
    status.set_text('A1   ·   A1:P100   ·   SUM    AVERAGE    MIN    MAX    COUNT')
win.connect('delete-event',lambda *_:dirty and dialog('Discard unsaved changes?',Gtk.ButtonsType.YES_NO)!=Gtk.ResponseType.YES)
win.connect('destroy',Gtk.main_quit)
win.show_all()
if len(sys.argv)>2:load(sys.argv[2])
Gtk.main()
