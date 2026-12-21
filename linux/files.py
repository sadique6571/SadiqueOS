#!/usr/bin/python3
"""Sadique Files. Browse local folders and open notes."""
from pathlib import Path
import subprocess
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
win.set_default_size(830,540)
win.set_position(Gtk.WindowPosition.CENTER)
header=Gtk.HeaderBar(title='Files',show_close_button=True)
header.set_decoration_layout(':minimize,maximize,close')
win.set_titlebar(header)
outer=Gtk.Box(border_width=12,spacing=12)
win.add(outer)
side=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=7)
main=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
outer.add(side)
outer.pack_start(main,True,True,0)
pathbar=Gtk.Label(xalign=0,name='path',ellipsize=1)
main.add(pathbar)
model=Gtk.ListStore(GdkPixbuf.Pixbuf,str,str)
icons=Gtk.IconView.new_with_model(model)
icons.set_pixbuf_column(0)
icons.set_text_column(1)
icons.set_item_width(109)
scroll=Gtk.ScrolledWindow()
scroll.add(icons)
main.pack_start(scroll,True,True,0)
folder=GdkPixbuf.Pixbuf.new_from_file_at_scale('/usr/local/share/sadique/folder.svg',54,54,True)
fileicon=Gtk.IconTheme.get_default().load_icon('text-x-generic',48,0)
current=home
def show_error(message):
    dlg=Gtk.MessageDialog(transient_for=win,modal=True,text=str(message),buttons=Gtk.ButtonsType.CLOSE)
    dlg.run()
    dlg.destroy()
def visit(p):
    global current
    try:
        entries=sorted((v for v in p.iterdir() if not v.name.startswith('.')),key=lambda f:(not f.is_dir(),f.name.casefold()))
    except OSError as exc:
        show_error(exc)
        return
    model.clear()
    for v in entries:
        model.append([folder if v.is_dir() else fileicon,v.name,str(v)])
    current=p
    pathbar.set_text(str(p)+'     /     '+str(len(entries))+' items')
def activate(_,index):
    p=Path(model[index][2])
    try:
        if p.is_dir():
            visit(p)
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
for label,action in [('Up',lambda _:visit(current.parent)),('Refresh',lambda _:visit(current)),('New folder',new_folder)]:
    btn=Gtk.Button(label=label)
    btn.connect('clicked',action)
    header.pack_start(btn)
for p in [home,home/'Documents',home/'Downloads',home/'Pictures',home/'Music',home/'Videos',Path('/')]:
    if p.is_dir():
        button=Gtk.Button(label='Home' if p==home else (p.name or 'System'))
        button.connect('clicked',lambda _,v=p:visit(v))
        side.add(button)
icons.connect('item-activated',activate)
win.connect('destroy',Gtk.main_quit)
visit(home)
win.show_all()
Gtk.main()
