#!/usr/bin/python3
"""Sadique Files. Browse local folders and open notes."""
from pathlib import Path
import subprocess, shutil, sys, mimetypes
import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, Gdk, GdkPixbuf, Gio, GLib
import midnight as ui
ui.install()
home=Path.home()
win=Gtk.Window(title='Sadique Files')
rect=Gdk.Display.get_default().get_monitor(0).get_geometry()
def px(n):return ui.px(n,rect.width,rect.height)
def ref_px(n):return ui.ref_px(n,rect.width,rect.height)
def human(n):
    gb=n/10**9
    if gb>=1000:
        tb=gb/1000
        return f'{tb:.0f} TB' if tb>=10 else f'{tb:.1f} TB'
    return f'{gb:.0f} GB' if gb>=10 else f'{gb:.1f} GB'
ui.place(win,.776,.743,.404,header=68)
style=Gtk.CssProvider()
style.load_from_data(f"""
#shortcutTile {{padding:3px;border-color:transparent;background:transparent;font-size:{px(15)}px;}}\n#shortcutTile:hover {{background:#19437a;}}\n#filesview {{background:transparent;color:white;font-size:{px(14)}px;}}
#filesview:selected {{background:#066db0;border-radius:8px;}}
#path {{border-radius:10px;border:1px solid #425889;padding:7px 14px;background:rgba(6,10,36,.5);}}
#diskbar {{min-width:{px(324)}px;}}
#side button {{min-height:{px(34)}px;font-size:1.16em;}}
#side button#selected {{min-height:{px(30)}px;}}
#drive {{border-radius:{px(12)}px;padding:5px {px(26)}px;}}
#path {{padding-left:{px(17)}px;}}
#diskbar trough, #diskbar progress {{min-height:{px(13)}px;}}
#diskbar.violet progress {{background:linear-gradient(110deg,#634aff,#d02fff);}}
""".encode())
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),style,675)
header=Gtk.HeaderBar(show_close_button=True)
header.set_size_request(-1,px(52))
header.pack_start(ui.icon('logo',px(33)))
ui.title(header,'SadiqueOS    │    Files')
ui.window_controls(header,win)
outer=Gtk.Box(border_width=px(10),spacing=px(14))
win.add(outer)
ui.integrate_header(win,header)
side=Gtk.Box(name="side",orientation=Gtk.Orientation.VERTICAL,spacing=px(7),width_request=px(184))
main=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
outer.add(side)
outer.pack_start(main,True,True,0)
pathbar=Gtk.Label(xalign=0,name='path',ellipsize=1)
nav=Gtk.Box(spacing=px(9),margin_top=px(4))
main.add(nav)
past=[]
future=[]
def step(source,reverse):
    if source:
        next_path=source.pop()
        reverse.append(current)
        visit(next_path,True)
back=Gtk.Button(label='←')
back.connect('clicked',lambda _:step(past,future))
nav.add(back)
forward=Gtk.Button(label='→')
forward.connect('clicked',lambda _:step(future,past))
nav.add(forward)
up=Gtk.Button(label='↑')
up.connect('clicked',lambda _:visit(current.parent))
nav.add(up)
nav.pack_start(pathbar,True,True,0)
search=Gtk.SearchEntry(placeholder_text='Search in This PC')
search.connect('search-changed',lambda _:visit(current))
search.set_size_request(px(230),-1)
nav.add(search)
drive=Gtk.Box(name='drive',spacing=px(25),valign=Gtk.Align.START)
drive.add(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale('/usr/local/share/sadique/drive.svg',ref_px(128),ref_px(62),True)))
details=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(4),valign=Gtk.Align.CENTER)
volume=Gtk.Label(xalign=0,ellipsize=2)
details.add(volume)
used=Gtk.ProgressBar()
used.set_valign(Gtk.Align.CENTER)
used.set_name('diskbar')
space=Gtk.Label(xalign=0,name='tag')
details.add(space)
drive.pack_start(details,True,True,0)
drive.pack_end(used,False,True,0)
heading=Gtk.Label(label='Folders',xalign=0,margin=px(8),name='heading')
heading.set_margin_top(px(17))
main.add(heading)
model=Gtk.ListStore(GdkPixbuf.Pixbuf,str,str)
icons=Gtk.IconView.new_with_model(model)
icons.set_pixbuf_column(0)
icons.set_text_column(1)
icons.set_name('filesview')
icons.set_item_width(px(94))
icons.set_column_spacing(px(9))
icons.set_item_padding(px(4))
icons.set_columns(-1)
icons.set_row_spacing(px(8))
scroll=Gtk.ScrolledWindow()
scroll.add(icons)
scroll.set_no_show_all(True)
icons.show()
main.pack_start(scroll,True,True,0)
tiles=Gtk.Grid(column_homogeneous=True,column_spacing=px(6),row_spacing=px(4))
tiles.set_no_show_all(True)
main.add(tiles)
listing=False
def render_home():
    # Give the six home shortcuts equal width, even with font scaling.
    show=current==home and not listing and not search.get_text() and len(model)<=6
    for child in tiles.get_children():child.destroy()
    tiles.set_visible(show)
    scroll.set_visible(not show)
    if not show:return
    for i,row in enumerate(model):
        item=Gtk.Button(name='shortcutTile',tooltip_text=row[1])
        column=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(2))
        column.add(Gtk.Image.new_from_pixbuf(row[0]))
        column.add(Gtk.Label(label=row[1],ellipsize=3,max_width_chars=12))
        item.add(column)
        item.connect('clicked',lambda _,j=i:activate(None,j))
        tiles.attach(item,i,0,1,1)
        item.show_all()
    tiles.show()
scroll.set_no_show_all(True)
main.add(Gtk.Label(label='Devices and drives',xalign=0,margin=px(8),margin_top=px(18),name='heading'))
main.add(drive)
mounts=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(5))
main.add(mounts)
def volumes():
    for item in mounts.get_children():item.destroy()
    for m in Gio.VolumeMonitor.get().get_mounts():
        path=m.get_root().get_path()
        if not path or not path.startswith(('/media/','/mnt/','/run/media/')):continue
        try:stats=shutil.disk_usage(path)
        except OSError:continue
        btn=Gtk.Button()
        bar=Gtk.Box(spacing=px(12))
        bar.add(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale('/usr/local/share/sadique/drive.svg',ref_px(128),ref_px(62),True)))
        labels=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(4),valign=Gtk.Align.CENTER)
        labels.add(Gtk.Label(label=m.get_name(),xalign=0,ellipsize=3))
        labels.add(Gtk.Label(label=f'{human(stats.free)} free of {human(stats.total)}',xalign=0,name='tag'))
        bar.pack_start(labels,True,True,0)
        meter=Gtk.ProgressBar(name='diskbar',fraction=stats.used/max(1,stats.total),valign=Gtk.Align.CENTER,tooltip_text=f'{stats.used/max(1,stats.total):.0%} used')
        if len(mounts.get_children())%2==0:meter.get_style_context().add_class('violet')
        bar.pack_end(meter,False,True,0)
        btn.add(bar)
        btn.connect('clicked',lambda _,v=path:visit(Path(v)))
        mounts.add(btn)
    mounts.show_all()
monitor=Gio.VolumeMonitor.get()
for event in ['mount-added','mount-removed']:monitor.connect(event,lambda *_:volumes())
volumes()
folder=GdkPixbuf.Pixbuf.new_from_file_at_scale('/usr/local/share/sadique/folder.svg',px(80),px(80),True)
fileicon=Gtk.IconTheme.get_default().load_icon('text-x-generic',48,0)
current=home
def show_error(message):
    dlg=Gtk.MessageDialog(transient_for=win,modal=True,text=str(message),buttons=Gtk.ButtonsType.CLOSE)
    dlg.run()
    dlg.destroy()
def visit(p,history=False):
    global current
    if p!=current and search.get_text():
        search.set_text('')
    try:
        entries=sorted((v for v in p.iterdir() if not v.name.startswith('.') and search.get_text().casefold() in v.name.casefold()),key=lambda f:(not f.is_dir(),f.name.casefold()))
    except OSError as exc:
        show_error(exc)
        return
    if not history and p!=current:
        past.append(current)
        future.clear()
    back.set_sensitive(bool(past))
    forward.set_sensitive(bool(future))
    heading.set_text('Folders' if p==home else p.name or 'File system')
    for child in side.get_children():
        child.set_name('selected' if getattr(child,'location',None)==p else 'shortcut')
    volume.set_text('System   ( / )' if p==home else str(p))
    stats=shutil.disk_usage('/' if p==home else p)
    used.set_fraction(stats.used/max(1,stats.total))
    used.set_tooltip_text(f'{stats.used/max(1,stats.total):.0%} used')
    space.set_text(f'{human(stats.free)} free of {human(stats.total)}')
    if p==home:
        pinned=['Documents','Downloads','Pictures','Music','Videos','Games']
        entries.sort(key=lambda v:pinned.index(v.name) if v.name in pinned else 999)
    if descending:entries.reverse()
    search.set_placeholder_text('Search in This PC' if p==home else 'Search in '+p.name)
    model.clear()
    for v in entries:
        art={'Pictures':'images','Videos':'movies','Documents':'documents','Music':'audio','Downloads':'downloads','Games':'games','Projects':'projects'}.get(v.name)
        picture=ui.icon(art,px(84)).get_pixbuf() if v.is_dir() and art else folder if v.is_dir() else fileicon
        model.append([picture,v.name,str(v)])
    current=p
    render_home()
    pathbar.set_text('▣    This PC    ›' if p==home else str(p)+'    ›    '+str(len(entries))+' items')
def activate(_,index):
    p=Path(model[index][2])
    if p.is_file():Gtk.RecentManager.get_default().add_item(p.absolute().as_uri())
    try:
        if p.is_dir():
            visit(p)
        elif p.suffix.lower() in ['.docx','.xlsx']:
            subprocess.Popen(['sadique-office','writer' if p.suffix.lower()=='.docx' else 'sheets',str(p)])
        elif (mimetypes.guess_type(p.name)[0] or '').startswith(('audio/','video/')) or p.suffix.lower() in ('.mkv','.m4a','.opus','.flac','.mov','.ts'):
            subprocess.Popen(['sadique-player',str(p)])
        elif p.suffix.lower() in ['.jpg','.png','.webp','.jpeg','.bmp']:
            subprocess.Popen(['sadique-viewer',str(p)])
        elif p.suffix.lower()=='.pdf':
            subprocess.Popen(['sadique-viewer',str(p)])
        elif p.suffix.lower() in ['.txt','.md','.log','.csv']:
            subprocess.Popen(['sadique-notepad',str(p)])
        else:
            Gio.AppInfo.launch_default_for_uri(p.as_uri(),None)
    except (GLib.Error,OSError) as exc:
        show_error(exc)
def new_folder(_):
    dlg=Gtk.Dialog(title='New folder',transient_for=win,modal=True)
    dlg.add_buttons('Cancel',0,'Create',1)
    entry=Gtk.Entry(placeholder_text='Folder name',margin=px(16))
    dlg.get_content_area().add(entry)
    dlg.show_all()
    result=dlg.run()
    name=entry.get_text().strip()
    dlg.destroy()
    if result==1 and name and name not in ('.','..') and '/' not in name:
        try:
            (current/name).mkdir()
            visit(current)
        except OSError as exc:
            show_error(exc)
descending=False
def sort(btn):
    global descending
    descending=not descending
    btn.set_label('Z–A' if descending else 'A–Z')
    visit(current)
def toggle(btn):
    global listing
    listing=btn.get_label()=='List'
    icons.set_columns(1 if listing else -1)
    icons.set_item_orientation(Gtk.Orientation.HORIZONTAL if listing else Gtk.Orientation.VERTICAL)
    btn.set_label('Grid' if listing else 'List')
    render_home()
def import_file(_):
    dlg=Gtk.FileChooserDialog(title='Import file',transient_for=win,action=Gtk.FileChooserAction.OPEN)
    dlg.add_buttons('Cancel',0,'Import',1)
    if dlg.run()==1:
        src=Path(dlg.get_filename())
        try:
            with src.open('rb') as a,(current/src.name).open('xb') as b:
                shutil.copyfileobj(a,b)
            visit(current)
        except OSError as exc:show_error(exc)
    dlg.destroy()
extra=Gtk.MenuButton(tooltip_text='File actions')
extra.add(ui.symbol('open-menu'))
popover=Gtk.Popover.new(extra)
actions=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(4),border_width=px(8))
popover.add(actions)
for title,action in [('List',toggle),('A–Z',sort),('Import',import_file),('New folder',new_folder),('New sheet',lambda _:subprocess.Popen(['sadique-office','sheets'])),('New document',lambda _:subprocess.Popen(['sadique-office','writer']))]:
    btn=Gtk.Button(label=title)
    btn.connect('clicked',lambda b,f=action:(popover.popdown(),f(b)))
    actions.add(btn)
actions.show_all()
extra.set_popover(popover)
nav.pack_end(extra,False,False,0)
def shortcut(name,art,fn,path=None):
    button=Gtk.Button(label=name)
    button.set_image(ui.symbol(art,px(19)))
    button.set_always_show_image(True)
    button.set_alignment(0,.5)
    button.location=path
    button.connect('clicked',lambda _:fn())
    side.add(button)
def recent():
    tiles.hide()
    scroll.show()
    model.clear()
    for item in Gtk.RecentManager.get_default().get_items():
        if item.is_local() and item.exists():
            model.append([fileicon,item.get_display_name(),item.get_uri_display()])
    heading.set_text('Recent files')
    pathbar.set_text('Recent   ›   '+str(len(model))+' files')
    for child in side.get_children():child.set_name('selected' if child.get_label()=='Recent' else 'shortcut')
shortcut('Home','user-home',lambda:visit(home))
shortcut('Recent','document-open-recent',recent)
for path,art in [(home/'Documents','folder-documents'),(home/'Downloads','folder-download'),(home/'Pictures','folder-pictures'),(home/'.local/share/Trash/files','user-trash')]:
    if path.is_dir():shortcut('Trash' if path.name=='files' else path.name,art,lambda v=path:visit(v),path)
shortcut('This PC','computer',lambda:visit(home),home)
icons.connect('item-activated',activate)
win.connect('destroy',Gtk.main_quit)
ui.round_edges(win,px(18))
if len(sys.argv)>1 and Path(sys.argv[1]).is_file():
    path=Path(sys.argv[1]).resolve()
    model.append([fileicon,path.name,str(path)])
    activate(None,0)
    sys.exit()
visit(Path(sys.argv[1]) if len(sys.argv)>1 and Path(sys.argv[1]).is_dir() else home)
win.show_all()
Gtk.main()
