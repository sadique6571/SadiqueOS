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
#suite headerbar {padding:4px 16px;background:linear-gradient(116deg,#102851,#070e30,#132758);border-bottom:0;}
#suite #tabs button, #suite #ribbon button, #suite #foot button, #suite #formula button {
  padding:3px 9px; min-width:16px; min-height:20px; background:transparent; border:1px solid transparent; font-size:.91em;}
#suite #tabs button {padding:4px 17px;}
#suite #foot #selected, #suite #tabs #selected, #suite #tabs button:hover, #suite #ribbon button:hover, #suite #foot button:hover, #suite #formula button:hover {
  background:linear-gradient(125deg,#094773,#08375b); border-color:#2eedfc; box-shadow:inset 0 0 9px #0787bb; border-radius:9px;}
#ribbon {padding:6px 12px; border-radius:12px; border:1px solid #3a5685; background:linear-gradient(120deg,rgba(27,53,98,.85),rgba(7,17,48,.82),rgba(20,38,83,.9));}
#suite #ribbon #style {background:rgba(10,22,56,.65);border:1px solid #456299;padding:6px 13px;}
#suite #ribbon #style:focus {border-color:#24eaff;}
#suite separator {background:#435887; margin:3px 6px;}
#suite #formula entry, #suite #formula #cell, #suite #ribbon combobox button {padding:4px 10px;border-radius:8px;border:1px solid #3f6394;background:#14284c;color:white;}
#suite #foot {padding:0 12px;font-size:.85em;}
#suite textview text {background:white;color:#0b1b40;font:20px 'Liberation Serif';caret-color:#4020bd;}
#suite textview text selection {background:#6848cf; color:white;}
#suite treeview.view {background:white;color:#131d44;border-color:#ccd3e8;}
#suite treeview header button {background:#eef1fc;color:#1a2450;padding:5px;border:1px solid #d2d8eb;border-radius:0;}
#suite #plot {background:white;}
""")
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,675)
win=Gtk.Window(title='Sadique '+kind)
bounds=Gdk.Display.get_default().get_monitor(0).get_geometry()
win.set_default_size(min(1540,bounds.width-80),min(812,bounds.height-175))
ui.round_edges(win)
win.set_name('suite')
def px(n):return round(n*min(1.5,bounds.width/1280,bounds.height/720))
ui.place(win,.91,.765 if sheet else .825,.387 if sheet else .414)
header=Gtk.HeaderBar(title='Sadique '+kind,show_close_button=True)
header.set_decoration_layout(':minimize,maximize,close')
win.set_titlebar(header)
header.pack_start(ui.icon('logo',px(29)))
ui.title(header,'Sheets' if sheet else 'SadiqueOS Writer')
header.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
header.pack_start(ui.icon('dock_'+kind.lower(),px(24)))
filename=Gtk.Label(xalign=0,ellipsize=Pango.EllipsizeMode.MIDDLE,max_width_chars=38)
header.pack_start(filename)
area=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(5),border_width=px(7))
win.add(area)
tabbar=Gtk.Box(name='tabs',spacing=px(3))
area.add(tabbar)
ribbon=Gtk.Stack(name='ribbon')
area.add(ribbon)
groups={}
selectors={}
def activate_tab(name):
    ribbon.set_visible_child_name(name)
    for k,b in selectors.items():b.set_name('selected' if name==k else 'tab')
for name in (['File','Home','Insert','Formulas','Data','View'] if sheet else ['File','Home','Insert','Layout','Review','View']):
    group=Gtk.Box(spacing=px(6),valign=Gtk.Align.CENTER)
    groups[name]=group
    ribbon.add_named(group,name)
    selector=Gtk.Button(label=name)
    selector.connect('clicked',lambda _,n=name:activate_tab(n))
    selectors[name]=selector
    tabbar.add(selector)
header.set_size_request(-1,px(54 if sheet else 43))
tabbar.set_size_request(-1,px(37 if sheet else 30))
ribbon.set_size_request(-1,px(46 if sheet else 74))
tools=groups['File']
home=groups['Home']
scroll=Gtk.ScrolledWindow()
area.pack_start(scroll,True,True,0)
foot=Gtk.Box(name='foot',spacing=px(10))
status=Gtk.Label(xalign=0,ellipsize=Pango.EllipsizeMode.END)
foot.pack_start(status,True,True,0)
area.add(foot)
def divider(parent):
    parent.add(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
dirty=False
def changed(*_):
    global dirty
    dirty=True
    status.set_text('Unsaved changes')
def button(label,fn,parent=None,icon=None):
    b=Gtk.Button(label=label)
    if icon:
        b.set_image(ui.symbol(icon,px(17)))
        b.set_always_show_image(True)
    b.connect('clicked',fn)
    (tools if parent is None else parent).add(b)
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
        filename.set_text(Path(path).name)
        status.set_text('Saved   ·   '+path)
    except Exception as exc:dialog(str(exc))
def load(path):
    global dirty
    if not path:return
    try:
        read(path)
        filename.set_text(Path(path).name)
        dirty=False
        status.set_text('Preview import   ·   Save a copy to preserve unsupported features in the original.')
    except Exception as exc:dialog(str(exc))
button('Open',lambda _:load(choose(False)) if not dirty or dialog('Discard changes?',Gtk.ButtonsType.YES_NO)==Gtk.ResponseType.YES else None)
button('Save as',save).set_name('save')
def shortcut(_,event):
    if not event.state & Gdk.ModifierType.CONTROL_MASK:return False
    key=Gdk.keyval_name(event.keyval).lower()
    if key not in ('s','o'):return False
    tools.get_children()[int(key=='s')].clicked()
    return True
win.connect('key-press-event',shortcut)
if not sheet:
    from docx import Document
    text=Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR,left_margin=px(68),right_margin=px(64),top_margin=px(16),bottom_margin=48)
    ruler=Gtk.DrawingArea()
    ruler.set_size_request(-1,px(16))
    def draw_ruler(widget,cr):
        width=widget.get_allocated_width()
        cr.set_source_rgba(.8,.88,1,.9)
        cr.set_font_size(px(9))
        for i in range(161):
            x=px(6)+(width-px(12))*i/160
            cr.rectangle(x,px(12 if i%5 else 9),1,px(3 if i%5 else 6))
            if i%10==0 and i<160:
                cr.move_to(x+3,px(9))
                cr.show_text(str(i//10))
        cr.fill()
    ruler.connect('draw',draw_ruler)
    area.add(ruler)
    area.reorder_child(ruler,2)
    ruler.set_margin_start(round(bounds.width*.079))
    ruler.set_margin_end(ruler.get_margin_start())
    scroll.add(text)
    scroll.set_margin_start(max(8,round(bounds.width*.079)))
    scroll.set_margin_end(scroll.get_margin_start())
    text.set_pixels_below_lines(px(5))
    filename.set_text('Untitled document   ·   DOCX')
    buf=text.get_buffer()
    tags={'bold':buf.create_tag('bold',weight=Pango.Weight.BOLD),'italic':buf.create_tag('italic',style=Pango.Style.ITALIC),'underline':buf.create_tag('underline',underline=Pango.Underline.SINGLE)}
    def style(_,tag):
        sel=buf.get_selection_bounds()
        if not sel:
            status.set_text('Select text to format it.')
            return
        (buf.remove_tag if sel[0].has_tag(tag) else buf.apply_tag)(tag,*sel)
        changed()
    paste=button('Paste',lambda _:text.emit('paste-clipboard'),home,'edit-paste')
    paste.set_image_position(Gtk.PositionType.TOP)
    def pair():
        col=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(3))
        home.add(col)
        return col
    clipboard=pair()
    for op in ['Cut','Copy']:
        button(op,lambda _,k=op:text.emit(k.lower()+'-clipboard'),clipboard,'edit-'+op.lower())
    divider(home)
    fontbox=pair()
    formats=Gtk.Box(spacing=4)
    fontbox.add(formats)
    emphasis=Gtk.Box(spacing=3)
    fontbox.add(emphasis)
    for key,tag in tags.items():
        button(key[0].upper(),lambda b,t=tag:style(b,t),emphasis).set_tooltip_text(key.title())
    def clear(_):
        sel=buf.get_selection_bounds()
        if sel:buf.remove_all_tags(*sel);changed()
    button('Clear',clear,emphasis)
    for title,layout in [('English','us'),('Urdu','pk')]:
        def keyboard(_,lang=layout):
            import subprocess
            subprocess.Popen(['setxkbmap','-layout',lang])
            text.set_direction(Gtk.TextDirection.RTL if lang=='pk' else Gtk.TextDirection.LTR)
            text.grab_focus()
        button(title,keyboard,groups['Review'])
    def zoom(delta):
        global points
        points=max(12,min(40,points+delta))
        css_zoom.load_from_data(f'#suite textview text {{font-size:{round(points*bounds.height/960)}px;}}'.encode())
        zoom_label.set_text(f'{points*5}%')
        zoom_scale.set_value(points*5)
    css_zoom=Gtk.CssProvider()
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css_zoom,680)
    points=20
    button('−',lambda _:zoom(-2),foot)
    zoom_scale=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,60,200,10)
    zoom_scale.set_size_request(px(110),-1)
    zoom_scale.set_value(100)
    zoom_scale.set_draw_value(False)
    zoom_scale.connect('value-changed',lambda w:zoom(round(w.get_value()/5)-points))
    foot.add(zoom_scale)
    button('+',lambda _:zoom(2),foot)
    zoom_label=Gtk.Label(label='100%')
    foot.add(zoom_label)
    zoom(0)
    button('Actual size',lambda _:zoom(20-points),groups['View'])
    button('Toggle ruler',lambda _:ruler.set_visible(not ruler.get_visible()),groups['View'])
    button('Word count',lambda _:status.set_text(str(len(buf.get_text(*buf.get_bounds(),True).split()))+' words'),groups['Review'])
    import io
    from docx.shared import Inches
    from docx.oxml.ns import qn
    import math
    images={}
    styles={
        'Title':buf.create_tag('Title',weight=Pango.Weight.BOLD,scale=3.40,family='Liberation Serif',pixels_below_lines=10,justification=Gtk.Justification.CENTER),
        'Subtitle':buf.create_tag('Subtitle',style=Pango.Style.ITALIC,family='Liberation Serif',scale=1.29,pixels_below_lines=15,justification=Gtk.Justification.CENTER),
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
            maxw=max(230,round(bounds.width*.635))
            scale=min(maxw/w,round(bounds.height*.42)/h,1.02)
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
    button('Picture',choose_image,groups['Insert'],'insert-image')
    divider(home)
    paragraph=pair()
    alignbar=Gtk.Box(spacing=3)
    paragraph.add(alignbar)
    button('Picture',choose_image,paragraph,'insert-image')
    divider(home)
    def prefix_lines(marker):
        selection=buf.get_selection_bounds()
        a,b=selection or (buf.get_iter_at_mark(buf.get_insert()),)*2
        first,last=a.get_line(),b.get_line()
        if last>first and b.starts_line():last-=1
        buf.begin_user_action()
        for n in range(last,first-1,-1):
            buf.insert(buf.get_iter_at_line(n),marker if marker else str(n-first+1)+'. ')
        buf.end_user_action()
    lists=pair()
    top=Gtk.Box(spacing=px(4))
    lists.add(top)
    button('•  List',lambda _:prefix_lines('• '),top)
    button('1.  List',lambda _:prefix_lines(''),top)
    lower=Gtk.Box(spacing=px(4))
    lists.add(lower)
    button('A+',lambda _:zoom(2),lower).set_tooltip_text('Zoom in')
    button('A−',lambda _:zoom(-2),lower).set_tooltip_text('Zoom out')
    divider(home)
    space=Gtk.Box()
    home.pack_start(space,True,True,0)
    for name in ['Normal','Heading 1','Title','Subtitle']:
        b=button('AaBbCc\n'+name,lambda _,k=name:format_paragraph(k),home)
        b.set_name('style')
        b.set_size_request(px(79),px(60))
    for i in range(4):
        tool=Gtk.Button(tooltip_text=['Left','Center','Right','Justify'][i])
        tool.add(ui.symbol('format-justify-'+['left','center','right','fill'][i],px(15)))
        tool.connect('clicked',lambda b,v=i:align(b,v))
        groups['Layout'].add(tool)
    for spacing in (0,5,10,15):
        button('Spacing '+str(spacing),lambda _,v=spacing:text.set_pixels_below_lines(v),groups['Layout'])
    fonts=['Lato','Liberation Serif','Liberation Sans','Liberation Mono','DejaVu Sans']
    sizes=[10,11,12,14,16,18,20,24,28,32,40]
    family_tags={family:buf.create_tag('font-'+family,family=family) for family in fonts}
    size_tags={pt:buf.create_tag('pt-'+str(pt),size_points=float(pt)) for pt in sizes}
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
        alignbar.add(tool)
    count=Gtk.Label(name='tag')
    foot.pack_start(count,False,False,0)
    foot.reorder_child(count,0)
    stats_pending=False
    def update_stats():
        global stats_pending
        count.set_text(str(len(buf.get_text(*buf.get_bounds(),True).split()))+' words')
        stats_pending=False
        return False
    def text_stats(*_):
        global stats_pending
        if not stats_pending:
            stats_pending=True
            GLib.idle_add(update_stats)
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
    address=Gtk.Entry(text='A1',width_chars=5,max_length=4)
    grid.set_fixed_height_mode(False)
    formula=Gtk.Box(spacing=px(6),name='formula')
    address.set_name('cell')
    address.set_size_request(px(86),-1)
    formula.set_size_request(-1,px(34))
    formula.add(address)
    button('×',lambda _:cursor(grid),formula)
    button('✓',lambda _:field.emit('activate'),formula)
    formula.add(Gtk.Label(label='ƒx'))
    formula.pack_start(field,True,True,0)
    area.add(formula)
    area.reorder_child(formula,2)
    filename.set_text('Untitled workbook   ·   XLSX')
    formatbar=home
    clipboard=Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
    def paste_cell(*_):
        def receive(_,value,pos):
            if value is not None:edit(*pos,value)
        clipboard.request_text(receive,tuple(selected))
    def copy_cell(cut):
        value=cells.cell(*selected).value
        clipboard.set_text('' if value is None else str(value),-1)
        if cut:edit(*selected,'')
    button('Paste',paste_cell,home,'edit-paste')
    for op in ['Cut','Copy']:
        button('',lambda _,k=op:copy_cell(k=='Cut'),home,'edit-'+op.lower()).set_tooltip_text(op)
    divider(home)
    def set_font(widget,prop):
        from copy import copy
        cell=cells.cell(*selected)
        f=copy(cell.font)
        val=widget.get_active_text()
        setattr(f,prop,float(val) if prop=='sz' else val)
        cell.font=f
        grid.queue_draw()
        changed()
    for prop,options in [('name',['Lato','Liberation Sans','Liberation Serif','DejaVu Sans']),('sz',['11','12','14','16','18','20','24'])]:
        combo=Gtk.ComboBoxText()
        for item in options:combo.append_text(item)
        combo.set_active(0)
        combo.connect('changed',set_font,prop)
        home.add(combo)
    def change_format(_,attr):
        from copy import copy
        cell=cells.cell(*selected)
        font=copy(cell.font)
        if attr=='underline':font.underline=None if font.underline else 'single'
        else:setattr(font,attr,not bool(getattr(font,attr)))
        cell.font=font
        grid.queue_draw()
        changed()
    for text,attr in [('B','bold'),('I','italic'),('U','underline'),('S','strike')]:
        tool=Gtk.Button(label=text)
        tool.connect('clicked',change_format,attr)
        formatbar.add(tool)
    divider(home)
    def align_cell(_,code):
        from copy import copy
        cell=cells.cell(*selected)
        a=copy(cell.alignment)
        a.horizontal=code
        cell.alignment=a
        grid.queue_draw()
        changed()
    for side in ['left','center','right']:
        button('',lambda _,k=side:align_cell(_,k),home,'format-justify-'+side).set_tooltip_text(side)
    divider(home)
    def number(_,style):
        cells.cell(*selected).number_format=style
        refresh()
        changed()
    for text,style in [('General','General'),(',','#,##0'),('.00','0.00'),('%','0%')]:
        tool=Gtk.Button(label=text)
        tool.connect('clicked',number,style)
        formatbar.add(tool)
    button('General',lambda b:number(b,'General'),groups['Data'])
    button('Thousands',lambda b:number(b,'#,##0'),groups['Data'])
    button('Percent',lambda b:number(b,'0%'),groups['Data'])
    graph_area=Gtk.DrawingArea()
    graph_area.set_no_show_all(True)
    graph_area.set_size_request(round(bounds.width*.47),px(264))
    graph_area.set_valign(Gtk.Align.CENTER)
    graph_area.set_margin_end(px(20))
    split=Gtk.Box(spacing=5)
    split.set_name('plot')
    area.remove(scroll)
    split.pack_start(scroll,True,True,0)
    split.add(graph_area)
    area.pack_start(split,True,True,0)
    area.reorder_child(foot,-1)
    def heading_row():
        # A title above a table occupies A1 alone, followed by text headings.
        return 2 if (isinstance(cells['A1'].value,str) and cells['B1'].value is None and
                     isinstance(cells['A2'].value,str) and isinstance(cells['B2'].value,str)) else 1
    def extent():
        populated=[cell for row in cells.iter_rows(min_row=1,max_row=100,max_col=16) for cell in row if cell.value is not None]
        return max((c.row for c in populated),default=0),max((c.column for c in populated),default=0)
    def draw(widget,context):
        width=widget.get_allocated_width()
        height=widget.get_allocated_height()
        context.set_source_rgb(1,1,1)
        context.paint()
        context.set_source_rgb(.81,.84,.92)
        context.set_line_width(1.5)
        context.rectangle(1,1,width-2,height-2)
        context.stroke()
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
        first=heading_row()
        rows=list(range(first+1,last+1))
        if not rows:return
        values=[[calc(r,c) for c in range(2,cols+1)] for r in rows]
        low=min(0,min(min(row) for row in values))
        high=max(0,max(max(row) for row in values))
        if high>0:
            quantum=10**math.floor(math.log10(high))/2
            high=math.ceil(high/quantum)*quantum
        span=high-low or 1
        caption(width/2,36,cells.title+' by '+str(cells.cell(first,1).value or 'category'),21)
        start=76
        bottom=height-75
        step=(width-start-15)/len(rows)
        def y(v):return bottom-(bottom-65)*(v-low)/span
        ticks=9 if height>290 else 5
        for tick in range(ticks+1):
            value=low+span*tick/ticks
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
                caption(start+step*(i+.5),bottom+24,str(cells.cell(i+first+1,1).value or i+1)[:11])
        for j in range(min(cols-1,6)):
            left=(width-80*min(cols-1,6))/2+j*80
            context.set_source_rgb(*colors[j%len(colors)])
            context.rectangle(left,height-31,12,12)
            context.fill()
            caption(left+41,height-20,str(cells.cell(first,j+2).value or '')[:7],12)
    graph_area.connect('draw',draw)
    def chart(_):
        from openpyxl.chart import BarChart, Reference
        last,cols=extent()
        first=heading_row()
        if last<=first or cols<2:
            dialog('Use column A for labels and row 1 for headings.')
            return
        graph=BarChart()
        graph.type='col'
        graph.title=cells.title+' by '+str(cells.cell(first,1).value or 'category')
        graph.add_data(Reference(cells,min_col=2,max_col=cols,min_row=first,max_row=last),titles_from_data=True)
        graph.set_categories(Reference(cells,min_col=1,min_row=first+1,max_row=last))
        cells.add_chart(graph,get_column_letter(cols+2)+'2')
        changed()
        graph_area.show()
        graph_area.queue_draw()
        status.set_text('Chart added to '+cells.title+'.')
    button('Add chart',chart,groups['Insert'],'view-grid')
    home.pack_start(Gtk.Box(),True,True,0)
    button('Chart',chart,home,'view-grid')
    button('Plot',lambda _:graph_area.set_visible(not graph_area.get_visible()),groups['View'])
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
        groups['Formulas'].add(btn)
    tabs=Gtk.ComboBoxText()
    def switch(tab):
        global cells
        if tab.get_active_id():
            cells=book[tab.get_active_id()]
            refresh()
            graph_area.set_visible(bool(cells._charts))
            graph_area.queue_draw()
            for b in sheet_buttons.get_children():
                b.set_name('selected' if b.get_label()==cells.title else 'tab')
            go_to(1,1)
            status.set_text(cells.title)
    tabs.connect('changed',switch)
    sheet_buttons=Gtk.Box(spacing=px(5))
    def sync_tabs():
        for b in sheet_buttons.get_children():b.destroy()
        for name in book.sheetnames[:3]:
            b=button(name,lambda _,n=name:tabs.set_active_id(n),sheet_buttons)
            b.set_name('selected' if name==cells.title else 'tab')
        sheet_buttons.show_all()
        tabs.remove_all()
        for title in book.sheetnames:tabs.append(title,title)
        tabs.set_active_id(cells.title)
    def new_sheet(_):
        global cells
        cells=book.create_sheet()
        sync_tabs()
        changed()
    new=Gtk.Button(label='+',tooltip_text='New sheet')
    new.connect('clicked',new_sheet)
    foot.add(new)
    foot.add(tabs)
    foot.reorder_child(new,0)
    foot.reorder_child(tabs,0)
    foot.add(sheet_buttons)
    foot.reorder_child(sheet_buttons,0)
    foot.remove(tabs)
    groups['View'].add(tabs)
    button('New sheet',new_sheet,groups['Insert'])
    sheet_zoom=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,70,160,10)
    sheet_zoom.set_value(100)
    sheet_zoom.set_draw_value(False)
    sheet_zoom.set_size_request(px(118),-1)
    scale_label=Gtk.Label(label='100%')
    def rescale(widget):
        scale_label.set_text(str(round(widget.get_value()))+'%')
        for col in grid.get_columns():col.queue_resize()
        grid.queue_draw()
    sheet_zoom.connect('value-changed',rescale)
    button('−',lambda _:sheet_zoom.set_value(sheet_zoom.get_value()-10),foot)
    foot.add(sheet_zoom)
    button('+',lambda _:sheet_zoom.set_value(sheet_zoom.get_value()+10),foot)
    foot.add(scale_label)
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
    table_header=1
    def refresh():
        global table_header
        table_header=heading_row()
        formulas.clear()
        for r in range(1,101):
            formulas.update((r,c) for c in range(1,17) if cells.cell(r,c).data_type=='f')
            row=[str(r)]+[formatted(cells.cell(r,c)) for c in range(1,17)]
            if len(model)<r:model.append(row)
            else:model[r-1]=row
    def edit(r,c,v):
        global table_header
        try:n=float(v)
        except ValueError:n=v or None
        cell=cells.cell(r,c)
        cell.value=n
        if r<=2 and c<=2:table_header=heading_row()
        formulas.discard((r,c))
        if cell.data_type=='f':formulas.add((r,c))
        for row,col in formulas | {(r,c)}:
            model[row-1][col]=formatted(cells.cell(row,col))
        changed()
        graph_area.queue_draw()
        field.set_text(v)
    for c in range(17):
        renderer=Gtk.CellRendererText(editable=bool(c),ypad=px(5),xpad=px(8))
        renderer.connect('edited',lambda _,p,v,j=c:edit(int(p)+1,j,v))
        col=Gtk.TreeViewColumn(get_column_letter(c) if c else '',renderer,text=c)
        col.set_min_width(round(bounds.width*.075) if c else px(40))
        col.set_resizable(True)
        col.set_alignment(.5)
        def paint(column,cell,rows,it,idx):
            n=rows.get_path(it).get_indices()[0]
            header=n+1==table_header and bool(rows[it][idx]) and idx!=0
            focus=idx and selected==[n+1,idx]
            cell.set_property('cell-background','#c5f2ff' if focus else '#24217b' if header else '#eaeaf9' if (n%2==0 and rows[it][idx]) or not idx else 'white')
            cell.set_property('foreground','white' if header and not focus else '#172149')
            font=cells.cell(n+1,idx).font if idx else None
            alignment=cells.cell(n+1,idx).alignment.horizontal if idx else 'center'
            cell.set_property('xalign',{'center':.5,'right':1.0}.get(alignment,0.0))
            cell.set_property('family',font.name if font and font.name else 'Lato')
            cell.set_property('size-points',float(font.sz if font and font.sz else 11)*px(100)/100*sheet_zoom.get_value()/100)
            cell.set_property('underline',Pango.Underline.SINGLE if font and font.underline else Pango.Underline.NONE)
            cell.set_property('strikethrough',bool(font and font.strike))
            cell.set_property('weight',700 if header or font and font.bold else 400)
            cell.set_property('style',Pango.Style.ITALIC if font and font.italic else Pango.Style.NORMAL)
        col.set_cell_data_func(renderer,paint,c)
        grid.append_column(col)
    def display_cell(row,column):
        selected[:]=[row,max(1,column)]
        grid.queue_draw()
        cell=cells.cell(*selected)
        address.set_text(cell.coordinate)
        field.set_text('' if cell.value is None else str(cell.value))
        status.set_text(cell.coordinate+'    ·    '+cells.title)
    def cursor(_):
        p,col=grid.get_cursor()
        if p is not None and col is not None:
            display_cell(p.get_indices()[0]+1,grid.get_columns().index(col))
    def go_to(row,column):
        grid.set_cursor(Gtk.TreePath.new_from_indices([row-1]),grid.get_columns()[column],False)
        display_cell(row,column)
    def jump(entry):
        match=re.fullmatch(r'([A-P])([1-9][0-9]?|100)',entry.get_text().strip().upper())
        if not match:
            entry.set_text(cells.cell(*selected).coordinate)
            status.set_text('Enter a cell from A1 to P100.')
            return
        grid.grab_focus()
        go_to(int(match[2]),ord(match[1])-64)
    address.connect('activate',jump)
    # GTK can emit cursor-changed after setting the row but before setting
    # the focus column. Read the final pair once the event has finished.
    pending_cursor=0
    def settle_cursor():
        global pending_cursor
        pending_cursor=0
        cursor(grid)
        return False
    def schedule_cursor(*_):
        global pending_cursor
        if not pending_cursor:
            pending_cursor=GLib.idle_add(settle_cursor,priority=GLib.PRIORITY_HIGH_IDLE)
    grid.connect('cursor-changed',schedule_cursor)
    field.connect('activate',lambda _:edit(*selected,field.get_text()))
    def export(path):
        book.active=book.sheetnames.index(cells.title)
        book.save(path)
    def read(path):
        global book,cells
        book=load_workbook(path)
        cells=book.active
        sync_tabs()
    sync_tabs()
    status.set_text('A1   ·   A1:P100')
win.connect('delete-event',lambda *_:dirty and dialog('Discard unsaved changes?',Gtk.ButtonsType.YES_NO)!=Gtk.ResponseType.YES)
win.connect('destroy',Gtk.main_quit)
win.show_all()
activate_tab('Home')
if len(sys.argv)>2:load(sys.argv[2])
Gtk.main()
