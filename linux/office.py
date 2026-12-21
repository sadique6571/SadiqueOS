#!/usr/bin/python3
"""Sadique Writer and Sheets, early editable OOXML workspace."""
import gi, sys, re, statistics, tempfile, os
from pathlib import Path
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, Gdk, Pango, GdkPixbuf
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
win.set_position(Gtk.WindowPosition.CENTER)
header=Gtk.HeaderBar(title='Sadique '+kind,show_close_button=True)
header.set_decoration_layout(':minimize,maximize,close')
win.set_titlebar(header)
header.pack_start(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale('/usr/local/share/sadique/dock_'+kind.lower()+'.svg',38,38,True)))
area=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12,border_width=16)
win.add(area)
tools=Gtk.Box(spacing=6,name="bar")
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
    text=Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR,left_margin=62,right_margin=62,top_margin=48,bottom_margin=48)
    scroll.add(text)
    scroll.set_margin_start(max(8,(min(1540,bounds.width-80)-1220)//2))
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
    for key,tag in tags.items():button(key.title(),lambda b,t=tag:style(b,t))
    def clear(_):
        sel=buf.get_selection_bounds()
        if sel:buf.remove_all_tags(*sel);changed()
    button('Clear format',clear)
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
    def export(path):
        doc=Document()
        for i in range(buf.get_line_count()):
            a=buf.get_iter_at_line(i)
            p=doc.add_paragraph()
            while not a.ends_line() and not a.is_end():
                b=a.copy()
                b.forward_to_tag_toggle(None)
                if b.get_line()!=i:b=buf.get_iter_at_line(i);b.forward_to_line_end()
                run=p.add_run(buf.get_text(a,b,True))
                for key,tag in tags.items():setattr(run,key,a.has_tag(tag))
                a=b
        doc.save(path)
    def read(path):
        doc=Document(path)
        buf.set_text('')
        for i,p in enumerate(doc.paragraphs):
            if i:buf.insert(buf.get_end_iter(),'\n')
            for r in p.runs:
                buf.insert_with_tags(buf.get_end_iter(),r.text,*[t for k,t in tags.items() if getattr(r,k)])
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
    tools.add(address)
    tools.pack_start(field,True,True,0)
    header.set_subtitle('Untitled workbook   ·   XLSX')
    ribbon=Gtk.Box(spacing=8)
    area.add(ribbon)
    area.reorder_child(ribbon,0)
    def chart(_):
        from openpyxl.chart import BarChart, Reference
        if cells.max_row<2 or cells.max_column<2:
            dialog('Use column A for labels and row 1 for headings.')
            return
        last=min(100,cells.max_row)
        cols=min(16,cells.max_column)
        graph=BarChart()
        graph.type='col'
        graph.add_data(Reference(cells,min_col=2,max_col=cols,min_row=1,max_row=last),titles_from_data=True)
        graph.set_categories(Reference(cells,min_col=1,min_row=2,max_row=last))
        cells.add_chart(graph,get_column_letter(cols+2)+'2')
        changed()
        status.set_text('Chart added to workbook. Save a copy to view in an external reader.')
    button('Add chart',chart)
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
    def refresh():
        formulas.clear()
        for r in range(1,101):
            formulas.update((r,c) for c in range(1,17) if cells.cell(r,c).data_type=='f')
            row=[str(r)]+[display(cells.cell(r,c).value) for c in range(1,17)]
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
            model[row-1][col]=display(cells.cell(row,col).value)
        changed()
        field.set_text(v)
    for c in range(17):
        renderer=Gtk.CellRendererText(editable=bool(c),ypad=9,xpad=10)
        renderer.connect('edited',lambda _,p,v,j=c:edit(int(p)+1,j,v))
        col=Gtk.TreeViewColumn(get_column_letter(c) if c else '',renderer,text=c)
        col.set_min_width(142 if c else 50)
        col.set_resizable(True)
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
