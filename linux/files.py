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
css=Gtk.CssProvider()
css.load_from_data(b"""
window {background:#101735; color:#e8efff;}
headerbar {background:linear-gradient(120deg,#192452,#342576); color:#70e7ff;}
button {background:#1b2850; color:white; border:1px solid #314577; border-radius:9px; box-shadow:none; padding:9px;}
button:hover {background:#393380;}
iconview {background:#151e45; color:#edf4ff;}
iconview:selected {background:#5035ae;}
#path {color:#77e9ff; padding:12px;}
""")
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,600)
win=Gtk.Window(title='Sadique Files')
rect=Gdk.Display.get_default().get_monitor(0).get_geometry()
def px(n):return round(n*min(1.5,rect.width/1280,rect.height/720))
win.set_default_size(px(955),px(469))
win.set_position(Gtk.WindowPosition.CENTER)
style=Gtk.CssProvider()
style.load_from_data(f"""
window {{background:linear-gradient(135deg,#252065,#101735); font: {px(16)}px Lato;}}
headerbar {{background:linear-gradient(120deg,#25205b,#141e43); padding:9px; border-bottom:none;}}
headerbar .title {{color:white;font-weight:bold;}}
headerbar button.titlebutton {{background:transparent;border:none;}}
#side {{background:linear-gradient(#151638,#111a35);border-radius:18px; padding:12px;}}
#side button {{background:transparent; border:0; padding:10px;}}
#side button:hover {{background:#353078;}}
#side button#selected {{background:linear-gradient(120deg,#3735b5,#5d29b5); border:1px solid #766aea;}}
entry {{background:#111a40;color:#e9f0ff;border-radius:14px;border:1px solid #43558b; padding:10px;}}
progressbar trough, progressbar progress {{min-height:10px; border:none; border-radius:10px;}}
progressbar trough {{background:#334276;}}
button {{padding:9px 15px;}}
#drive {{background:#202e5b; border:1px solid #445c94; border-radius:16px; padding:18px;}}
iconview {{background:transparent;font-size:{px(14)}px;}}
progressbar progress {{background:#64eaff;}}
""".encode())
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),style,610)
header=Gtk.HeaderBar(show_close_button=True)
header.pack_start(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale('/usr/local/share/sadique/folder.svg',px(34),px(34),True)))
header.pack_start(Gtk.Label(label='Files'))
header.set_decoration_layout(':minimize,maximize,close')
win.set_titlebar(header)
outer=Gtk.Box(border_width=px(16),spacing=px(14))
win.add(outer)
side=Gtk.Box(name="side",orientation=Gtk.Orientation.VERTICAL,spacing=7,width_request=px(170))
main=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
outer.add(side)
outer.pack_start(main,True,True,0)
pathbar=Gtk.Label(xalign=0,name='path',ellipsize=1)
nav=Gtk.Box(spacing=8)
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
search=Gtk.SearchEntry(placeholder_text='Search this folder')
search.connect('search-changed',lambda _:visit(current))
search.set_size_request(px(295),-1)
nav.add(search)
drive=Gtk.Box(name='drive',spacing=16)
drive.add(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale('/usr/local/share/sadique/drive.svg',px(54),px(54),True)))
details=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8)
volume=Gtk.Label(xalign=0)
details.add(volume)
used=Gtk.ProgressBar()
details.add(used)
space=Gtk.Label(xalign=0)
details.add(space)
drive.pack_start(details,True,True,0)
heading=Gtk.Label(label='Folders',xalign=0,margin=8,name='heading')
main.add(heading)
model=Gtk.ListStore(GdkPixbuf.Pixbuf,str,str)
icons=Gtk.IconView.new_with_model(model)
icons.set_pixbuf_column(0)
icons.set_text_column(1)
icons.set_item_width(px(78))
icons.set_column_spacing(px(5))
icons.set_item_padding(px(4))
icons.set_columns(-1)
icons.set_row_spacing(px(8))
scroll=Gtk.ScrolledWindow()
scroll.add(icons)
main.pack_start(scroll,True,True,0)
main.add(Gtk.Label(label='Devices and drives',xalign=0,margin=8,name='heading'))
main.add(drive)
mounts=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5)
main.add(mounts)
def volumes():
    for item in mounts.get_children():item.destroy()
    for m in Gio.VolumeMonitor.get().get_mounts():
        path=m.get_root().get_path()
        if not path or not path.startswith(('/media/','/mnt/','/run/media/')):continue
        try:stats=shutil.disk_usage(path)
        except OSError:continue
        btn=Gtk.Button()
        bar=Gtk.Box(spacing=12)
        bar.add(ui.icon('drive',px(32)))
        bar.add(Gtk.Label(label=m.get_name()+'    '+f'{stats.free/2**30:.1f} GiB free'))
        bar.pack_end(Gtk.ProgressBar(fraction=stats.used/max(1,stats.total),valign=Gtk.Align.CENTER),True,True,0)
        btn.add(bar)
        btn.connect('clicked',lambda _,v=path:visit(Path(v)))
        mounts.add(btn)
    mounts.show_all()
monitor=Gio.VolumeMonitor.get()
for event in ['mount-added','mount-removed']:monitor.connect(event,lambda *_:volumes())
volumes()
folder=GdkPixbuf.Pixbuf.new_from_file_at_scale('/usr/local/share/sadique/folder.svg',px(54),px(54),True)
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
    volume.set_text('SadiqueOS    ·    '+str(p))
    stats=shutil.disk_usage(p)
    used.set_fraction(stats.used/max(1,stats.total))
    space.set_text(f'{stats.free/2**30:.2f} GiB free of {stats.total/2**30:.2f} GiB')
    if descending: entries.reverse()
    model.clear()
    for v in entries:
        art={'Pictures':'images','Videos':'movies','Documents':'documents','Music':'audio','Downloads':'downloads','Projects':'projects'}.get(v.name)
        picture=ui.icon(art,px(54)).get_pixbuf() if v.is_dir() and art else folder if v.is_dir() else fileicon
        model.append([picture,v.name,str(v)])
    current=p
    pathbar.set_text(('Home' if p==home else p.name or '/')+'     /     '+str(len(entries))+' items')
def activate(_,index):
    p=Path(model[index][2])
    try:
        if p.is_dir():
            visit(p)
        elif p.suffix.lower() in ['.docx','.xlsx']:
            subprocess.Popen(['sadique-office','writer' if p.suffix.lower()=='.docx' else 'sheets',str(p)])
        elif (mimetypes.guess_type(p.name)[0] or '').startswith(('audio/','video/')) or p.suffix.lower() in ('.mkv','.m4a','.opus','.flac','.mov','.ts'):
            subprocess.Popen(['sadique-player',str(p)])
        elif p.suffix.lower() in ['.jpg','.png','.webp','.jpeg','.bmp']:
            subprocess.Popen(['feh','--scale-down',str(p)])
        elif p.suffix.lower()=='.pdf':
            subprocess.Popen(['mupdf',str(p)])
        elif p.suffix.lower() in ['.txt','.md','.log','.csv']:
            subprocess.Popen(['sadique-notepad',str(p)])
        else:
            Gio.AppInfo.launch_default_for_uri(p.as_uri(),None)
    except (GLib.Error,OSError) as exc:
        show_error(exc)
def new_folder(_):
    dlg=Gtk.Dialog(title='New folder',transient_for=win,modal=True)
    dlg.add_buttons('Cancel',0,'Create',1)
    entry=Gtk.Entry(placeholder_text='Folder name',margin=16)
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
    listing=btn.get_label()=='List'
    icons.set_columns(1 if listing else 4)
    icons.set_item_orientation(Gtk.Orientation.HORIZONTAL if listing else Gtk.Orientation.VERTICAL)
    btn.set_label('Grid' if listing else 'List')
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
footer=Gtk.Box(spacing=10,margin_top=12)
for name,mode in [('New sheet','sheets'),('New document','writer')]:
    btn=Gtk.Button(label=name)
    btn.connect('clicked',lambda _,m=mode:subprocess.Popen(['sadique-office',m]))
    footer.pack_end(btn,False,False,0)
main.add(footer)
for label,action in [('List',toggle),('A–Z',sort),('Import',import_file),('New folder',new_folder)]:
    btn=Gtk.Button(label=label)
    btn.connect('clicked',action)
    header.pack_start(btn)
for p in [home,home/'Documents',home/'Downloads',home/'Pictures',home/'Music',home/'Videos',home/'Projects',home/'.local/share/Trash/files']:
    if p.is_dir():
        button=Gtk.Button(label='Home' if p==home else ('Trash' if p.name=='files' else p.name))
        button.set_image(ui.icon({'Pictures':'images','Documents':'documents','Downloads':'downloads','Music':'audio','Videos':'movies','Projects':'projects'}.get(p.name,'folder'),px(21)))
        button.set_always_show_image(True)
        button.set_alignment(0,.5)
        button.location=p
        button.connect('clicked',lambda _,v=p:visit(v))
        side.add(button)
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
