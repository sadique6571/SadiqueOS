#!/usr/bin/python3
"""Local Photos and PDF viewer with shared Midnight Indigo window controls."""
from pathlib import Path
import math,sys,gi
gi.require_version('Gtk','3.0')
gi.require_version('Poppler','0.18')
from gi.repository import Gtk,Gdk,GdkPixbuf,Poppler,GLib
import midnight as ui
ui.install()
win=Gtk.Window(title='SadiqueOS Viewer')
bounds=Gdk.Display.get_default().get_monitor(0).get_geometry()
def px(n):return ui.px(n,bounds.width,bounds.height)
def ref_px(n):return ui.ref_px(n,bounds.width,bounds.height)
ui.place(win,.78,.78,header=68)
ui.round_edges(win)
header=Gtk.HeaderBar(title='Photos',show_close_button=True)
ui.window_controls(header,win)
frame=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(10),border_width=px(12))
win.add(frame)
ui.integrate_header(win,header)
scroll=Gtk.ScrolledWindow()
frame.pack_start(scroll,True,True,0)
canvas=Gtk.DrawingArea()
scroll.add(canvas)
bar=Gtk.Box(name='viewerBar',spacing=px(9))
frame.add(bar)
position=Gtk.Label(xalign=.5)
files=[]
photo=book=page=None
index=0
factor=1
rotation=0
w=h=1
scale=1
extensions={'.png','.jpg','.jpeg','.bmp','.webp','.tiff','.tif'}
def layout(*_):
    global scale
    rw,rh=(h,w) if rotation%2 else (w,h)
    fit=min((scroll.get_allocated_width()-10)/rw,(scroll.get_allocated_height()-10)/rh)
    scale=max(.001,min(20,max(.001,fit)*factor))
    canvas.set_size_request(max(1,round(rw*scale)),max(1,round(rh*scale)))
    count=book.get_n_pages() if book else len(files)
    position.set_text(f'{index+1} / {count}      •      {round(factor*100)}%' if count else 'Open a picture or PDF document')
    prev.set_sensitive(index>0)
    nxt.set_sensitive(index+1<count)
    canvas.queue_draw()
def render(widget,cr):
    cr.set_source_rgb(.018,.027,.083)
    cr.paint()
    if not page and not photo:
        cr.translate(widget.get_allocated_width()/2,widget.get_allocated_height()/2)
        cr.set_source_rgba(1,1,1,.92);cr.select_font_face('Lato',0,1);cr.set_font_size(30)
        text='Open a picture or PDF document';ext=cr.text_extents(text)
        cr.move_to(-ext.width/2,-8);cr.show_text(text)
        cr.set_source_rgba(.72,.84,1,.9);cr.select_font_face('Lato',0,0);cr.set_font_size(18)
        text='Open button se file choose karein';ext=cr.text_extents(text)
        cr.move_to(-ext.width/2,28);cr.show_text(text)
        return
    cr.translate(widget.get_allocated_width()/2,widget.get_allocated_height()/2)
    cr.rotate(rotation*math.pi/2)
    cr.scale(scale,scale)
    cr.translate(-w/2,-h/2)
    if page:
        cr.set_source_rgb(1,1,1)
        cr.rectangle(0,0,w,h)
        cr.fill()
        page.render(cr)
    elif photo:
        Gdk.cairo_set_source_pixbuf(cr,photo,0,0)
        cr.paint()
def show(i):
    global index,page,photo,w,h,factor,rotation
    if not 0<=i<(book.get_n_pages() if book else len(files)):return
    if book:
        page=book.get_page(i)
        w,h=page.get_size()
        photo=None
    else:
        photo=GdkPixbuf.Pixbuf.new_from_file(str(files[i])).apply_embedded_orientation()
        w,h=photo.get_width(),photo.get_height()
        page=None
    index=i
    rotation=0
    factor=1
    header.set_title('PDF Reader' if book else 'Photos')
    header.set_subtitle(files[0 if book else i].name)
    layout()
def report(e):
    d=Gtk.MessageDialog(transient_for=win,modal=True,text='Could not open this file.',buttons=Gtk.ButtonsType.CLOSE)
    d.format_secondary_text(str(e))
    d.run()
    d.destroy()
def read(path):
    global files,book
    path=Path(path).resolve()
    if path.suffix.casefold()=='.pdf':
        book=Poppler.Document.new_from_file(path.as_uri(),None)
        files=[path]
        show(0)
    else:
        files=sorted([p for p in path.parent.iterdir() if p.is_file() and (p.suffix.casefold() in extensions or p==path)],key=lambda p:p.name.casefold())
        book=None
        show(files.index(path))
    Gtk.RecentManager.get_default().add_item(path.as_uri())
def choose():
    d=Gtk.FileChooserDialog(title='Open a photo or PDF',transient_for=win,action=Gtk.FileChooserAction.OPEN)
    d.add_buttons('Cancel',0,'Open',1)
    f=Gtk.FileFilter()
    f.set_name('Pictures and PDF documents')
    f.add_mime_type('application/pdf')
    f.add_pixbuf_formats()
    d.add_filter(f)
    path=d.get_filename() if d.run()==1 else None
    d.destroy()
    if path:read(path)
def zoom(delta):
    global factor
    factor=min(5,max(.25,factor*delta)) if delta else 1
    layout()
def turn():
    global rotation
    rotation=(rotation+1)%4
    layout()
def safe(fn):
    try:fn()
    except (GLib.Error,OSError,ValueError) as e:report(e)
def action(title,fn,art=None):
    btn=Gtk.Button(tooltip_text=title,name='viewerBtn')
    btn.set_size_request(ref_px(46),ref_px(46))
    btn.set_halign(Gtk.Align.CENTER);btn.set_valign(Gtk.Align.CENTER)
    glyph=ui.symbol(art or 'document-open',ref_px(24))
    glyph.set_halign(Gtk.Align.CENTER);glyph.set_valign(Gtk.Align.CENTER)
    btn.add(glyph)
    btn.connect('clicked',lambda *_:safe(fn))
    return btn
header.pack_start(ui.icon('photos',35))
header.pack_start(action('Open',choose,'document-open'))
prev=action('Previous',lambda:show(index-1),'go-previous')
nxt=action('Next',lambda:show(index+1),'go-next')
bar.add(prev)
bar.add(nxt)
bar.pack_start(position,True,True,0)
bar.add(action('Zoom out',lambda:zoom(.8),'zoom-out'))
bar.add(action('Fit',lambda:zoom(0),'zoom-fit-best'))
bar.add(action('Zoom in',lambda:zoom(1.25),'zoom-in'))
bar.add(action('Rotate',turn,'object-rotate-right'))
bar.add(action('Full screen',lambda:win.fullscreen(),'view-fullscreen'))
def print_current():
    op=Gtk.PrintOperation();op.set_default_page_setup(ui.print_page_setup());op.set_print_settings(ui.print_settings());op.set_n_pages(book.get_n_pages() if book else 1)
    def draw(_op,ctx,page_no):
        cr=ctx.get_cairo_context();pw,ph=ctx.get_width(),ctx.get_height()
        if book:
            pg=book.get_page(page_no);gw,gh=pg.get_size();sc=min(pw/gw,ph/gh);cr.scale(sc,sc);pg.render(cr)
        elif photo:
            sc=min(pw/photo.get_width(),ph/photo.get_height());cr.scale(sc,sc);Gdk.cairo_set_source_pixbuf(cr,photo,0,0);cr.paint()
    op.connect('draw-page',draw);op.run(Gtk.PrintOperationAction.PRINT_DIALOG,win)
bar.add(action('Print',print_current,'document-print'))
def shortcut(_,e):
    keys={Gdk.KEY_Left:lambda:show(index-1),Gdk.KEY_Right:lambda:show(index+1),Gdk.KEY_Escape:win.unfullscreen,Gdk.KEY_plus:lambda:zoom(1.25),Gdk.KEY_minus:lambda:zoom(.8),Gdk.KEY_r:turn}
    if e.keyval in keys:
        safe(keys[e.keyval])
        return True
    return False
win.connect('key-press-event',shortcut)
canvas.connect('draw',render)
scroll.connect('size-allocate',layout)
win.connect('destroy',Gtk.main_quit)
win.show_all()
if len(sys.argv)>1:safe(lambda:read(sys.argv[1]))
else:layout()
Gtk.main()
