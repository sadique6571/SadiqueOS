#!/usr/bin/python3
"""Sadique Files. Browse local folders and open notes."""
from pathlib import Path
import subprocess, shutil
import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, Gdk, GdkPixbuf, Gio, GLib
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
win.set_default_size(px(830),px(570))
win.move(px(51),px(22))
style=Gtk.CssProvider()
style.load_from_data(f"""
window {{background:linear-gradient(135deg,#252065,#101735); font: {px(16)}px Lato;}}
headerbar {{background:transparent; padding:12px;}}
button {{padding:9px 15px;}}
#drive {{background:#202e5b; border:1px solid #445c94; border-radius:16px; padding:18px;}}
iconview {{background:transparent;font-size:{px(14)}px;}}
progressbar progress {{background:#64eaff;}}
""".encode())
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),style,610)
header=Gtk.HeaderBar(title='Files',show_close_button=True)
header.set_decoration_layout(':minimize,maximize,close')
win.set_titlebar(header)
outer=Gtk.Box(border_width=12,spacing=12)
win.add(outer)
side=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=7,width_request=px(170))
main=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
outer.add(side)
outer.pack_start(main,True,True,0)
pathbar=Gtk.Label(xalign=0,name='path',ellipsize=1)
nav=Gtk.Box(spacing=8)
main.add(nav)
up=Gtk.Button(label='↑')
up.connect('clicked',lambda _:visit(current.parent))
nav.add(up)
nav.pack_start(pathbar,True,True,0)
search=Gtk.SearchEntry(placeholder_text='Search this folder')
search.connect('search-changed',lambda _:visit(current))
nav.add(search)
drive=Gtk.Box(name='drive',spacing=16)
drive.add(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale('/usr/local/share/sadique/drive.svg',px(54),px(54),True)))
details=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8)
details.add(Gtk.Label(label='SadiqueOS    /    User data',xalign=0))
used=Gtk.ProgressBar()
details.add(used)
space=Gtk.Label(xalign=0)
details.add(space)
drive.pack_start(details,True,True,0)
main.add(drive)
model=Gtk.ListStore(GdkPixbuf.Pixbuf,str,str)
icons=Gtk.IconView.new_with_model(model)
icons.set_pixbuf_column(0)
icons.set_text_column(1)
icons.set_item_width(px(128))
icons.set_row_spacing(px(22))
scroll=Gtk.ScrolledWindow()
scroll.add(icons)
main.pack_start(scroll,True,True,0)
folder=GdkPixbuf.Pixbuf.new_from_file_at_scale('/usr/local/share/sadique/folder.svg',px(54),px(54),True)
fileicon=Gtk.IconTheme.get_default().load_icon('text-x-generic',48,0)
current=home
def show_error(message):
    dlg=Gtk.MessageDialog(transient_for=win,modal=True,text=str(message),buttons=Gtk.ButtonsType.CLOSE)
    dlg.run()
    dlg.destroy()
def visit(p):
    global current
    try:
        entries=sorted((v for v in p.iterdir() if not v.name.startswith('.') and search.get_text().casefold() in v.name.casefold()),key=lambda f:(not f.is_dir(),f.name.casefold()))
    except OSError as exc:
        show_error(exc)
        return
    stats=shutil.disk_usage(p)
    used.set_fraction(stats.used/max(1,stats.total))
    space.set_text(f'{stats.free/2**30:.2f} GiB free of {stats.total/2**30:.2f} GiB')
    if descending: entries.reverse()
    model.clear()
    for v in entries:
        model.append([folder if v.is_dir() else fileicon,v.name,str(v)])
    current=p
    pathbar.set_text(('Home' if p==home else p.name or '/')+'     /     '+str(len(entries))+' items')
def activate(_,index):
    p=Path(model[index][2])
    try:
        if p.is_dir():
            visit(p)
        elif p.suffix.lower() in ['.docx','.xlsx']:
            subprocess.Popen(['sadique-office','writer' if p.suffix.lower()=='.docx' else 'sheets',str(p)])
        elif p.suffix.lower() in ['.mp4','.webm','.mkv']:
            subprocess.Popen(['sadique-video',str(p)])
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
    icons.set_columns(1 if listing else -1)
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
        button.connect('clicked',lambda _,v=p:visit(v))
        side.add(button)
icons.connect('item-activated',activate)
win.connect('destroy',Gtk.main_quit)
visit(home)
win.show_all()
Gtk.main()
