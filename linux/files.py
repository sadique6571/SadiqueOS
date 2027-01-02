#!/usr/bin/python3
"""Sadique Files. Browse local folders and open notes."""
from pathlib import Path
import subprocess, shutil, sys, mimetypes, datetime, time, os
from urllib.parse import quote, unquote
import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, Gdk, GdkPixbuf, Gio, GLib
import midnight as ui
ui.install()

def _alpha(name,fallback):
    fn=getattr(ui,name,None)
    try:return float(fn()) if callable(fn) else fallback
    except Exception:return fallback
OUTER=_alpha('glass_alpha',.55);INNER=0.0  # ek hi transparency: andar alag layer nahi
ENTRY=0.0;SIDE_A=0.0;HEAD_A=0.0
# Frosted, not slab (user 2026-12-26: peeche se kuch nazar nahi ata):
# midnight.py already owns the approved light levels (outer .40,
# inner .16, entry .22, sidebar .12, header .14); do not scale them
# down again here or the material drifts from the shell. Picom blur
# 14 shows the wallpaper streak softly through; text stays white
# with shadow, secondary text near-white.
def _glass(css):
    provider=Gtk.CssProvider();provider.load_from_data(css.encode())
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),provider,740)
home=Path.home()
win=Gtk.Window(title='Sadique Files',name='filesWindow')
rect=Gdk.Display.get_default().get_monitor(0).get_geometry()
def px(n):return ui.px(n,rect.width,rect.height)
def ref_px(n):return ui.ref_px(n,rect.width,rect.height)
def human(n):
    gb=n/10**9
    if gb>=1000:
        tb=gb/1000
        return f'{tb:.0f} TB' if tb>=10 else f'{tb:.1f} TB'
    return f'{gb:.0f} GB' if gb>=10 else f'{gb:.1f} GB'
ui.place(win,.776,.743,.432,header=68)
MOTION_CSS=(
    '#filesview:selected, #listview:selected {transition:background-image 160ms ease-out;}'
    '#filesWindow button, #side button, #navbtn, #path, #filesWindow entry {transition:background-image 170ms ease-out,border-color 170ms ease-out,box-shadow 170ms ease-out;}'
) if ui.options.get('motion',True) else ''
style=Gtk.CssProvider()
style.load_from_data(f"""
#filesWindow {{border:2px solid rgba(170,248,255,.30);border-radius:{ref_px(24)}px;box-shadow:inset 0 2px 0 rgba(240,255,255,.28),inset 0 -2px 0 rgba(200,250,255,.22),inset 2px 0 0 rgba(220,255,255,.22),inset -2px 0 0 rgba(220,255,255,.22),inset 6px 6px 6px rgba(0,235,255,.12),inset -6px 6px 6px rgba(0,235,255,.12),inset 6px -6px 6px rgba(0,235,255,.11),inset -6px -6px 6px rgba(0,235,255,.11),0 0 12px rgba(0,225,255,.15),0 0 4px rgba(190,250,255,.19);}}
#filesWindow headerbar {{box-shadow:inset 0 2px 0 rgba(240,255,255,.30),inset 0 10px 18px rgba(120,210,255,.14),inset 0 -10px 18px rgba(0,5,35,.42);}}
#filesWindow headerbar button.titlebutton {{padding:0;background:linear-gradient(160deg,rgba(86,138,215,.72),rgba(30,56,125,.80) 48%,rgba(13,26,72,.90));border:1px solid rgba(155,222,255,.62);box-shadow:inset 0 2px 0 rgba(230,250,255,.62),inset 0 10px 16px rgba(140,210,255,.20),inset 0 -10px 16px rgba(0,5,35,.58),0 6px 16px rgba(0,0,0,.48),0 0 12px rgba(0,190,255,.18);}}
#filesWindow headerbar button.titlebutton image {{margin:0;padding:0;}}
#shortcutTile {{padding:{px(4)}px;border:1px solid transparent;border-radius:{px(14)}px;box-shadow:none;background:transparent;font-size:{px(15)}px;}}
#shortcutTile:hover {{background:linear-gradient(160deg,rgba(86,138,215,.42),rgba(20,45,110,.48));border-color:rgba(155,222,255,.55);box-shadow:inset 0 2px 0 rgba(230,250,255,.48),inset 0 -10px 16px rgba(0,5,35,.48),0 7px 18px rgba(0,0,0,.42),0 0 14px rgba(0,190,255,.18);}}
#shortcutTile label, #shortcutTile image {{margin:0;padding:0;}}
#navbtn {{padding:0;border-radius:{ref_px(14)}px;background:linear-gradient(160deg,rgba(86,138,215,.68),rgba(30,56,125,.78) 48%,rgba(13,26,72,.88));border:1px solid rgba(155,222,255,.58);box-shadow:inset 0 2px 0 rgba(230,250,255,.58),inset 0 10px 16px rgba(140,210,255,.18),inset 0 -10px 16px rgba(0,5,35,.56),0 6px 16px rgba(0,0,0,.46),0 0 12px rgba(0,190,255,.16);}}
#navbtn:hover {{background:linear-gradient(160deg,rgba(110,165,240,.78),rgba(40,75,160,.82) 48%,rgba(17,35,92,.90));border-color:rgba(190,242,255,.82);}}
#navbtn:disabled {{background:linear-gradient(160deg,rgba(70,96,150,.48),rgba(24,38,84,.62));color:#aebfe2;box-shadow:inset 0 1px 0 rgba(210,240,255,.34),inset 0 -8px 14px rgba(0,5,35,.48);}}
#navbtn label, #navbtn image {{margin:0;padding:0;}}
#filesview {{background:transparent;color:white;font-size:{px(14)}px;}}
#filesview:selected {{background:rgba(6,109,176,.55);border-radius:8px;}}
#path {{border-radius:{ref_px(14)}px;border:1px solid rgba(155,222,255,.48);padding:0 {px(14)}px;background:linear-gradient(160deg,rgba(52,88,160,.48),rgba(8,18,58,.66) 52%,rgba(10,24,72,.78));box-shadow:inset 0 2px 0 rgba(230,250,255,.42),inset 0 10px 18px rgba(120,200,255,.12),inset 0 -10px 18px rgba(0,5,35,.52),0 6px 16px rgba(0,0,0,.40);font-size:{px(16)}px;}}
#filesWindow entry placeholder {{color:#d7e6ff;opacity:1;}}
#filesWindow entry {{border-radius:{ref_px(14)}px;background:linear-gradient(160deg,rgba(52,88,160,.52),rgba(8,18,58,.68) 52%,rgba(10,24,72,.80));border:1px solid rgba(155,222,255,.50);box-shadow:inset 0 2px 0 rgba(230,250,255,.44),inset 0 10px 18px rgba(120,200,255,.13),inset 0 -10px 18px rgba(0,5,35,.54),0 6px 16px rgba(0,0,0,.42);padding:0 {px(12)}px;}}
#diskbar {{min-width:{px(324)}px;}}
#diskbar trough {{background:linear-gradient(180deg,rgba(4,12,45,.85),rgba(45,80,150,.72));border:1px solid rgba(140,215,255,.38);box-shadow:inset 0 3px 7px rgba(0,0,0,.62),inset 0 -1px 0 rgba(200,242,255,.40);}}
#diskbar progress {{background:linear-gradient(180deg,#7ff2ff,#00b7f2 52%,#0066e8);box-shadow:inset 0 2px 0 rgba(255,255,255,.72),inset 0 -3px 6px rgba(0,40,140,.52),0 0 10px rgba(0,205,255,.38);}}
#side {{padding:{px(10)}px;border:1px solid rgba(120,205,255,.34);border-radius:{ref_px(20)}px;background:linear-gradient(160deg,rgba(30,62,132,.46),rgba(6,14,48,.58) 55%,rgba(16,30,86,.52));box-shadow:inset 0 2px 0 rgba(230,250,255,.38),inset 0 14px 24px rgba(120,200,255,.10),inset 0 -14px 24px rgba(0,5,35,.52),inset 2px 0 0 rgba(200,240,255,.16),inset -2px 0 0 rgba(0,5,35,.32),0 8px 20px rgba(0,0,0,.42),0 0 12px rgba(0,190,255,.12);}}
#side button {{min-height:{ref_px(54)}px;padding:0 {px(12)}px;border-radius:{ref_px(14)}px;font-size:{px(17)}px;}}
#side button:hover {{background:linear-gradient(160deg,rgba(86,138,215,.58),rgba(30,56,125,.68));border:1px solid rgba(155,222,255,.48);box-shadow:inset 0 2px 0 rgba(230,250,255,.50),inset 0 -10px 16px rgba(0,5,35,.50),0 6px 16px rgba(0,0,0,.42);}}
#side button#selected {{min-height:{ref_px(54)}px;background:linear-gradient(160deg,#35c4ff,#0098ff 44%,#0a72e8);border:1px solid rgba(200,250,255,.82);box-shadow:inset 0 2px 0 rgba(240,254,255,.82),inset 0 12px 20px rgba(170,240,255,.34),inset 0 -12px 20px rgba(0,20,120,.50),0 8px 20px rgba(0,0,0,.44),0 0 18px rgba(0,190,255,.42);}}
#side button image {{margin:0 {px(12)}px 0 0;padding:0;}}
#drive {{border-radius:{ref_px(16)}px;padding:{px(6)}px {px(22)}px;background:linear-gradient(160deg,rgba(62,102,178,.50),rgba(16,34,92,.66) 50%,rgba(10,24,72,.78));border:1px solid rgba(155,222,255,.48);box-shadow:inset 0 2px 0 rgba(230,250,255,.48),inset 0 12px 20px rgba(140,210,255,.15),inset 0 -12px 20px rgba(0,5,35,.55),0 7px 18px rgba(0,0,0,.44),0 0 12px rgba(0,190,255,.14);}}
#diskbar trough, #diskbar progress {{min-height:{px(13)}px;}}
#diskbar.violet progress {{background:linear-gradient(180deg,#d98cff,#8b3dff 52%,#5b21d6);}}

#filesview, #listview {{background:transparent;color:white;}}
#listview:selected {{background:rgba(6,109,176,.55);}}
{MOTION_CSS}
""".encode())
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),style,675)
# Glass family override (740 > midnight 730): outer/header/sidebar/inner/
# search alphas from the midnight API; sidebar flush with only a right
# divider and the outer bottom-left corner, no inset double frame.
_glass(f'''
#filesWindow {{background-image:{ui.outer_surface()};border:1px solid rgba(69,200,242,{ui.TOKENS['glass_border_alpha']});border-radius:{ref_px(24)}px;box-shadow:inset 0 1px 0 rgba(190,240,255,{ui.TOKENS['glass_highlight_alpha']}),0 0 12px rgba(0,174,255,{ui.TOKENS['glass_glow_alpha']});}}
#filesWindow headerbar {{background-image:{ui.header_surface()};border:0;border-bottom:1px solid rgba(69,200,242,.14);border-radius:{ref_px(24)}px {ref_px(24)}px 0 0;box-shadow:inset 0 1px 0 rgba(190,240,255,{ui.TOKENS['glass_highlight_alpha']});}}
#filesWindow label {{text-shadow:0 1px 3px rgba(0,4,24,.55);}}
#side {{background-image:{ui.sidebar_surface()};border:0;border-right:1px solid rgba(120,200,255,.20);border-radius:0 0 0 {ref_px(24)}px;box-shadow:none;padding:{px(14)}px {px(12)}px;}}
#side button {{background:transparent;background-image:none;border:1px solid transparent;box-shadow:none;}}
#side button:hover {{background-image:{ui.inner_surface()};border-color:rgba(155,222,255,.35);box-shadow:none;}}
#side button#selected {{background-image:linear-gradient(160deg,#35c4ff,#0098ff 44%,#0a72e8);border-color:rgba(200,250,255,.82);color:white;}}
#drive {{background-image:{ui.inner_surface()};border:1px solid rgba(140,205,255,.20);box-shadow:inset 0 1px 0 rgba(190,240,255,{ui.TOKENS['glass_highlight_alpha']});}}
#path,#filesWindow entry {{background-image:{ui.entry_surface()};border:1px solid rgba(92,140,205,{ui.TOKENS['glass_border_alpha']});box-shadow:inset 0 1px 0 rgba(190,240,255,{ui.TOKENS['glass_highlight_alpha']});}}
#navbtn,#filesWindow headerbar button.titlebutton {{background-image:{ui.inner_surface()};border:1px solid rgba(140,205,255,.24);box-shadow:inset 0 1px 0 rgba(190,240,255,{ui.TOKENS['glass_highlight_alpha']});}}
#navbtn:hover {{background-image:{ui.entry_surface()};}}
#shortcutTile:hover {{background-image:{ui.inner_surface()};}}
#muted,.dim-label,label:disabled {{color:#e6f0ff;}}
#filesWindow.maximized,#filesWindow.fullscreen {{background-color:{ui.maximized_surface()};border:0;border-radius:0;box-shadow:none;}}
#filesWindow.maximized headerbar,#filesWindow.fullscreen headerbar,#filesWindow.maximized #side,#filesWindow.fullscreen #side {{border-radius:0;}}
''')
header=Gtk.HeaderBar(show_close_button=True)
header.set_size_request(-1,px(52))
header.pack_start(ui.icon('logo',px(33)))
ui.title(header,'SadiqueOS    │    Files')
ui.window_controls(header,win)
outer=Gtk.Box(border_width=0,spacing=0)
win.add(outer)
ui.integrate_header(win,header)
side=Gtk.Box(name="side",orientation=Gtk.Orientation.VERTICAL,spacing=px(8),width_request=ref_px(252))
main=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,margin_start=px(16),margin_end=px(12),margin_top=px(12),margin_bottom=px(12))
outer.add(side)
outer.pack_start(main,True,True,0)
pathbar=Gtk.Box(name='path',spacing=px(12),valign=Gtk.Align.CENTER)
path_icon=ui.symbol('computer',ref_px(28));path_icon.set_valign(Gtk.Align.CENTER);pathbar.add(path_icon)
path_text=Gtk.Label(xalign=0,ellipsize=1,valign=Gtk.Align.CENTER);pathbar.add(path_text)
pathbar.set_size_request(-1,ref_px(54))
nav=Gtk.Box(spacing=px(9),margin_top=px(4))
main.add(nav)
past=[]
future=[]
def step(source,reverse):
    if source:
        next_path=source.pop()
        reverse.append(current)
        visit(next_path,True)
back=Gtk.Button(name='navbtn',valign=Gtk.Align.CENTER,tooltip_text='Back');back.add(ui.icon('back',ref_px(28)))
back.set_size_request(ref_px(54),ref_px(54))
back.connect('clicked',lambda _:step(past,future))
nav.add(back)
forward=Gtk.Button(name='navbtn',valign=Gtk.Align.CENTER,tooltip_text='Forward');forward.add(ui.icon('forward',ref_px(28)))
forward.set_size_request(ref_px(54),ref_px(54))
forward.connect('clicked',lambda _:step(future,past))
nav.add(forward)
up=Gtk.Button(label='↑',name='navbtn')
up.connect('clicked',lambda _:visit(current.parent))
nav.pack_start(pathbar,True,True,0)
search=Gtk.SearchEntry(placeholder_text='Search in This PC')
_syncing_search=False
def search_changed(_entry):
    if _syncing_search:return
    visit(current)
search.connect('search-changed',search_changed)
search.set_size_request(px(230),ref_px(54))
nav.add(search)
drive=Gtk.Box(name='drive',spacing=px(25),valign=Gtk.Align.START)
drive_icon=ui.drive_image(ref_px(132));drive_icon.set_valign(Gtk.Align.CENTER);drive.add(drive_icon)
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
# columns: icon, name, full path, size, modified, type.  Indexes 0..2 keep
# the original icon/name/path contract used elsewhere and by CI.
model=Gtk.ListStore(GdkPixbuf.Pixbuf,str,str,str,str,str)
icons=Gtk.IconView.new_with_model(model)
icons.set_pixbuf_column(0)
icons.set_text_column(1)
icons.set_name('filesview')
icons.set_item_width(px(94))
icons.set_column_spacing(px(9))
icons.set_item_padding(px(4))
icons.set_columns(-1)
icons.set_selection_mode(Gtk.SelectionMode.MULTIPLE)
icons.set_row_spacing(px(8))
scroll=Gtk.ScrolledWindow()
scroll.add(icons)
scroll.set_no_show_all(True)
icons.show()
main.pack_start(scroll,True,True,0)
list_view=Gtk.TreeView(model=model,name='listview')
list_view.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
list_view.set_rubber_banding(True)
for title,col,kind in [('Name',1,'pix'),('Size',3,'txt'),('Modified',4,'txt'),('Type',5,'txt')]:
    if kind=='pix':
        renderer=Gtk.CellRendererPixbuf();renderer.set_property('stock-size',Gtk.IconSize.DND)
        column=Gtk.TreeViewColumn(title)
        column.pack_start(renderer,False);column.add_attribute(renderer,'pixbuf',0)
        text=Gtk.CellRendererText();text.set_property('ellipsize',3)
        column.pack_start(text,True);column.add_attribute(text,'text',col)
    else:
        renderer=Gtk.CellRendererText();renderer.set_property('ellipsize',3)
        column=Gtk.TreeViewColumn(title,renderer,text=col)
    column.set_resizable(True)
    list_view.append_column(column)
list_scroll=Gtk.ScrolledWindow()
list_scroll.add(list_view)
list_scroll.set_no_show_all(True)
list_view.show()
main.pack_start(list_scroll,True,True,0)
tiles=Gtk.Grid(column_homogeneous=True,column_spacing=px(6),row_spacing=px(4))
tiles.set_no_show_all(True)
main.add(tiles)
listing=False
sort_mode=['name']
def render_home():
    # Give the six home shortcuts equal width, even with font scaling.
    show=current==home and not listing and not search.get_text() and len(model)<=6
    for child in tiles.get_children():child.destroy()
    tiles.set_visible(show)
    scroll.set_visible(not show and not listing)
    list_scroll.set_visible(not show and listing)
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
list_scroll.set_no_show_all(True)
main.add(Gtk.Label(label='Devices and drives',xalign=0,margin=px(8),margin_top=px(18),name='heading'))
main.add(drive)
mounts=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(5))
# Drives zyada hon to scroll lazmi, neeche cut nahi honge.
_msc=Gtk.ScrolledWindow();_msc.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
_msc.set_overlay_scrolling(True);_msc.set_max_content_height(px(260))
_msc.set_propagate_natural_height(True);_msc.add(mounts);main.add(_msc)
def volumes():
    for item in mounts.get_children():item.destroy()
    for m in Gio.VolumeMonitor.get().get_mounts():
        path=m.get_root().get_path()
        if not path or not path.startswith(('/media/','/mnt/','/run/media/')):continue
        try:stats=shutil.disk_usage(path)
        except OSError:continue
        btn=Gtk.Button()
        bar=Gtk.Box(spacing=px(12))
        mount_icon=ui.drive_image(ref_px(132));mount_icon.set_valign(Gtk.Align.CENTER);bar.add(mount_icon)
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
folder=ui.centered_pix('folder',ref_px(112))
fileicon=Gtk.IconTheme.get_default().load_icon('text-x-generic',48,0)
current=home
trash_dir=home/'.local/share/Trash/files'
trash_info=home/'.local/share/Trash/info'
clipboard_state={'mode':None,'paths':[]}
undo_rename_stack=[]
def show_error(message):
    dlg=Gtk.MessageDialog(transient_for=win,modal=True,text=str(message),buttons=Gtk.ButtonsType.CLOSE)
    dlg.run()
    dlg.destroy()
def ask_confirm(title,message):
    dlg=Gtk.MessageDialog(transient_for=win,modal=True,text=title,
        secondary_text=message,buttons=Gtk.ButtonsType.OK_CANCEL)
    result=dlg.run();dlg.destroy()
    return result==Gtk.ResponseType.OK
def human_size(n):
    if n is None:return '—'
    units=['B','KB','MB','GB','TB']
    value=float(n);i=0
    while value>=1024 and i<len(units)-1:value/=1024;i+=1
    return (f'{value:.0f} {units[i]}' if i==0 or value>=10 else f'{value:.1f} {units[i]}')
def item_meta(v):
    try:
        st=v.stat()
        size='—' if v.is_dir() else human_size(st.st_size)
        modified=datetime.datetime.fromtimestamp(st.st_mtime).strftime('%Y-%m-%d %H:%M')
    except OSError:
        size='—';modified='—'
    if v.is_dir():kind='Folder'
    else:
        suffix=v.suffix.lower().lstrip('.')
        kind=(suffix.upper()+' file') if suffix else 'File'
    return size,modified,kind
def append_path(picture,v):
    size,modified,kind=item_meta(v)
    model.append([picture,v.name,str(v),size,modified,kind])
def current_selection():
    paths=[]
    try:
        if listing:
            paths=list(list_view.get_selection().get_selected_rows()[1])
        else:
            paths=list(icons.get_selected_items())
    except Exception:
        paths=[]
    result=[]
    for t in paths:
        if t.get_indices():
            row=model[t]
            result.append(Path(row[2]))
    return result
def unique_destination(directory,name):
    target=directory/name
    stem,ext=(target.stem,target.suffix) if target.is_file() or target.suffix else (name,'')
    n=1
    while target.exists():
        candidate=f'{stem} ({n}){ext}' if ext else f'{name} ({n})'
        target=directory/candidate;n+=1
    return target
def move_to_trash(path):
    trash_dir.mkdir(parents=True,exist_ok=True);trash_info.mkdir(parents=True,exist_ok=True)
    target=unique_destination(trash_dir,path.name)
    info=trash_info/(target.name+'.trashinfo')
    stamp=datetime.datetime.now().strftime('%Y-%m-%dT%H:%M:%S')
    info.write_text(f'[Trash Info]\nPath={quote(str(path),safe="/")}\nDeletionDate={stamp}\n')
    try:shutil.move(str(path),str(target))
    except OSError:
        info.unlink(missing_ok=True)
        raise
def restore_trash(path):
    info=trash_info/(path.name+'.trashinfo')
    if not info.exists():
        show_error('Trash metadata missing for '+path.name);return
    original=None
    for line in info.read_text(errors='replace').splitlines():
        if line.startswith('Path='):original=Path(unquote(line[5:]));break
    if original is None:
        show_error('Trash metadata invalid for '+path.name);return
    original.parent.mkdir(parents=True,exist_ok=True)
    target=unique_destination(original.parent,original.name)
    shutil.move(str(path),str(target))
    info.unlink(missing_ok=True)
def copy_selection(cut=False):
    paths=current_selection()
    if not paths:
        show_error('Select an item first.');return
    clipboard_state['mode']='cut' if cut else 'copy';clipboard_state['paths']=paths
def paste_here():
    if not clipboard_state['paths']:
        show_error('Clipboard is empty.');return
    cut=clipboard_state['mode']=='cut';errors=[]
    for source in list(clipboard_state['paths']):
        try:
            if not source.exists():continue
            if current==source.parent:
                target=unique_destination(current,source.name)
            else:
                target=current/source.name
                if target.exists():target=unique_destination(current,source.name)
            if source==target:continue
            if source.is_dir() and not source.is_symlink() and \
                    (current==source or source in current.parents):
                errors.append(source.name+': folder apne andar paste nahi ho sakta');continue
            if cut:shutil.move(str(source),str(target))
            elif source.is_dir():shutil.copytree(source,target)
            else:shutil.copy2(source,target)
        except (OSError,shutil.Error) as exc:errors.append(str(exc))
    if cut:clipboard_state['mode']=None;clipboard_state['paths']=[]
    if errors:show_error('\n'.join(errors))
    visit(current)
def empty_trash(*_):
    """Trash khaali karo (defect 13 essentials): saari items + un ki
    .trashinfo metadata permanant delete, confirm ke baad."""
    try:items=list(trash_dir.iterdir()) if trash_dir.is_dir() else []
    except OSError:items=[]
    if not items:show_error('Trash is already empty.');return
    if not ask_confirm('Empty Trash?','%d item(s) will be deleted permanently.'%len(items)):return
    for source in items:
        try:
            if source.is_dir() and not source.is_symlink():shutil.rmtree(source)
            else:source.unlink()
            (trash_info/(source.name+'.trashinfo')).unlink(missing_ok=True)
        except OSError as exc:show_error(exc)
    visit(current)
def delete_selected(permanent=None):
    paths=current_selection()
    if not paths:
        show_error('Select an item first.');return
    in_trash=current==trash_dir or str(current).startswith(str(trash_dir)+os.sep)
    if permanent is None:permanent=in_trash
    if permanent:
        if not ask_confirm('Delete permanently?',', '.join(p.name for p in paths[:6])):
            return
        for source in paths:
            try:
                if source.is_dir() and not source.is_symlink():shutil.rmtree(source)
                else:source.unlink()
                if source.parent==trash_dir:
                    (trash_info/(source.name+'.trashinfo')).unlink(missing_ok=True)
            except OSError as exc:show_error(exc)
    else:
        for source in paths:
            try:move_to_trash(source)
            except OSError as exc:show_error(exc)
    visit(current)
def restore_selected():
    for source in current_selection():
        try:restore_trash(source)
        except OSError as exc:show_error(exc)
    visit(current)
def properties():
    paths=current_selection()
    if len(paths)!=1:
        show_error('Select one item to view properties.');return
    p=paths[0]
    try:st=p.stat()
    except OSError as exc:show_error(exc);return
    dlg=Gtk.Dialog(title='Properties',transient_for=win,modal=True)
    dlg.add_buttons('Close',0)
    box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(8),border_width=px(18))
    for title,value in [('Name',p.name),('Location',str(p.parent)),
                        ('Type','Folder' if p.is_dir() else (p.suffix.lower().lstrip('.') or 'file').upper()+' file'),
                        ('Size',human_size(st.st_size) if p.is_file() else '—'),
                        ('Modified',datetime.datetime.fromtimestamp(st.st_mtime).strftime('%Y-%m-%d %H:%M:%S')),
                        ('Permissions',oct(st.st_mode & 0o777)),('Full path',str(p))]:
        row=Gtk.Box(spacing=px(12))
        key=Gtk.Label(label=title,xalign=0,name='muted');key.set_size_request(px(110),-1)
        val=Gtk.Label(label=value,xalign=0,selectable=True,wrap=True,max_width_chars=42)
        row.pack_start(key,False,False,0);row.pack_start(val,True,True,0)
        box.add(row)
    dlg.get_content_area().add(box);dlg.show_all();dlg.run();dlg.destroy()
recent_mode=[False]
def visit(p,history=False):
    global current,_syncing_search
    recent_mode[0]=False
    if p!=current and search.get_text():
        _syncing_search=True
        search.set_text('')
        _syncing_search=False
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
    heading.set_text('Folders' if p==home else 'Trash' if p==trash_dir else p.name or 'File system')
    for child in side.get_children():
        child.set_name('selected' if getattr(child,'location',None)==p else 'shortcut')
    volume.set_text('System (/)' if p==home else 'Trash' if p==trash_dir else str(p))
    stats=shutil.disk_usage('/' if p==home else p)
    used.set_fraction(stats.used/max(1,stats.total))
    used.set_tooltip_text(f'{stats.used/max(1,stats.total):.0%} used')
    space.set_text(f'{human(stats.free)} free of {human(stats.total)}')
    if p==home:
        pinned=['Documents','Downloads','Pictures','Music','Videos','Games']
        entries.sort(key=lambda v:(0,pinned.index(v.name)) if v.name in pinned else (1,v.name.casefold()))
    if sort_mode[0]!='name':
        entries.sort(key=entry_sort_key,reverse=descending)
    elif descending:
        entries.reverse()
    search.set_placeholder_text('Search in This PC' if p==home else 'Search in '+('Trash' if p==trash_dir else p.name))
    model.clear()
    for v in entries:
        art={'Pictures':'files-pictures','Videos':'files-videos','Documents':'files-documents','Music':'files-music','Downloads':'files-downloads','Games':'files-games','Projects':'projects'}.get(v.name)
        picture=ui.centered_pix(art,ref_px(112)) if v.is_dir() and art else folder if v.is_dir() else fileicon
        append_path(picture,v)
    current=p
    render_home()
    path_text.set_text('This PC    ›' if p==home else 'Trash    ›    '+str(len(entries))+' items' if p==trash_dir else str(p)+'    ›    '+str(len(entries))+' items')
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
def sort_by(mode):
    global descending
    if sort_mode[0]==mode:descending=not descending
    else:sort_mode[0]=mode;descending=False
    visit(current)
def entry_sort_key(p):
    mode=sort_mode[0]
    if mode=='size':
        try:return p.stat().st_size
        except OSError:return 0
    if mode=='modified':
        try:return p.stat().st_mtime
        except OSError:return 0
    if mode=='type':
        _size,_modified,kind=item_meta(p)
        return (kind.casefold(),p.name.casefold())
    return p.name.casefold()
def refresh_sort():
    visit(current)
def toggle(btn):
    global listing
    listing=btn.get_label()=='List'
    icons.set_columns(1 if listing else -1)
    icons.set_item_orientation(Gtk.Orientation.HORIZONTAL if listing else Gtk.Orientation.VERTICAL)
    btn.set_label('Grid' if listing else 'List')
    render_home()
def bulk_rename(_=None):
    selected=current_selection()
    if not selected:
        show_error('Select one or more files before renaming.')
        return
    dlg=Gtk.Dialog(title='Bulk rename',transient_for=win,modal=True)
    dlg.set_default_size(px(560),px(430))
    dlg.add_buttons('Cancel',0,'Rename',1)
    box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(8),border_width=px(16))
    pattern=Gtk.Entry(placeholder_text='Pattern, for example: Photo-{n}',text='File-{n}')
    box.add(Gtk.Label(label='Use {n} for sequence number',xalign=0,name='muted'))
    box.add(pattern)
    preview_store=Gtk.ListStore(str,str,str)
    preview=Gtk.TreeView(model=preview_store)
    for title,col in [('Current name',0),('New name',1),('Status',2)]:
        preview.append_column(Gtk.TreeViewColumn(title,Gtk.CellRendererText(),text=col))
    pscroll=Gtk.ScrolledWindow();pscroll.set_vexpand(True);pscroll.add(preview)
    box.add(pscroll)
    summary=Gtk.Label(label='',xalign=0,name='muted',wrap=True);box.add(summary)
    dlg.get_content_area().add(box)
    def update_preview(*_):
        preview_store.clear()
        text=pattern.get_text().strip()
        taken={str(p) for p in current.iterdir()} if current.exists() else set()
        planned=set();conflicts=0
        for number,source in enumerate(selected,1):
            suffix='' if source.is_dir() else source.suffix
            try:new_name=text.format(n=number)+suffix
            except Exception:new_name='(invalid pattern)'
            target=source.with_name(new_name)
            status='OK'
            if not text or '{n}' not in text:status='Pattern needs {n}'
            elif new_name.startswith('.') or '/' in new_name or new_name in ('.','..'):status='Invalid name'
            elif str(target) in taken and target!=source or str(target) in planned:status='Name conflict'
            if status!='OK':conflicts+=1
            else:planned.add(str(target))
            preview_store.append([source.name,new_name,status])
        summary.set_text(f'{len(selected)} item(s), {conflicts} conflict(s)')
    pattern.connect('changed',update_preview)
    update_preview()
    dlg.show_all()
    if dlg.run()!=1:
        dlg.destroy();return
    pattern_text=pattern.get_text().strip();dlg.destroy()
    if not pattern_text or '{n}' not in pattern_text:
        show_error('Pattern must contain {n}.')
        return
    renamed=[];skipped=[]
    for number,source in enumerate(selected,1):
        suffix='' if source.is_dir() else source.suffix
        try:new_name=pattern_text.format(n=number)+suffix
        except Exception:
            show_error('Pattern must contain {n}.');break
        if not new_name or '/' in new_name or new_name in ('.','..') or new_name.startswith('.'):
            skipped.append(source.name);continue
        target=source.with_name(new_name)
        if target.exists() and target!=source:
            skipped.append(source.name);continue
        try:
            old_path=source;source.rename(target);renamed.append((str(target),str(old_path)))
        except OSError as exc:
            show_error(exc);break
    if renamed:undo_rename_stack.append(renamed)
    if skipped:show_error('Skipped existing or invalid names: '+', '.join(skipped[:8]))
    visit(current)
def undo_bulk_rename(*_):
    if not undo_rename_stack:
        show_error('Nothing to undo.');return
    mapping=undo_rename_stack.pop()
    for old_new,old_old in reversed(mapping):
        new_path=Path(old_new);old_path=Path(old_old)
        try:
            if new_path.exists() and not old_path.exists():new_path.rename(old_path)
        except OSError as exc:show_error(exc)
    visit(current)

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
extra=Gtk.MenuButton(tooltip_text='File actions',name='navbtn')
extra.set_size_request(ref_px(54),ref_px(54))
extra.add(ui.symbol('open-menu'))
popover=Gtk.Popover.new(extra)
actions=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(4),border_width=px(8))
popover.add(actions)
for title,action in [('List',toggle),('A–Z',sort),('Import',import_file),
                     ('Cut',lambda _:copy_selection(True)),
                     ('Copy',lambda _:copy_selection(False)),
                     ('Paste',lambda _:paste_here()),
                     ('Delete',lambda _:delete_selected()),
                     ('Properties',lambda _:properties()),
                     ('Bulk rename',bulk_rename),
                     ('Undo rename',undo_bulk_rename),
                     ('New folder',new_folder),
                     ('New sheet',lambda _:subprocess.Popen(['sadique-office','sheets'])),
                     ('New document',lambda _:subprocess.Popen(['sadique-office','writer']))]:
    btn=Gtk.Button(label=title)
    btn.connect('clicked',lambda b,f=action:(popover.popdown(),f(b)))
    actions.add(btn)
sort_row=Gtk.Box(spacing=px(4))
for mode,label in [('name','Name'),('size','Size'),('modified','Modified'),('type','Type')]:
    sb=Gtk.Button(label=label)
    sb.connect('clicked',lambda b,m=mode:(popover.popdown(),sort_by(m)))
    sort_row.pack_start(sb,True,True,0)
actions.add(sort_row)
actions.show_all()
extra.set_popover(popover)
context_menu=Gtk.Menu()
def show_context_menu(event,widget=None):
    for child in context_menu.get_children():context_menu.remove(child)
    has_selection=bool(current_selection())
    in_trash=current==trash_dir or str(current).startswith(str(trash_dir)+os.sep)
    entries=[]
    if has_selection:
        entries.extend([('Open',lambda *_:activate_item_selection()),
                        ('Cut',lambda *_:copy_selection(True)),
                        ('Copy',lambda *_:copy_selection(False)),
                        ('Delete permanently' if in_trash else 'Move to Trash',lambda *_:delete_selected())])
        if in_trash:
            entries.append(('Restore',lambda *_:restore_selected()))
            entries.append(('Empty Trash',lambda *_:empty_trash()))
        entries.append(('Properties',lambda *_:properties()))
    entries.extend([('Paste',lambda *_:paste_here()),
                    ('New folder',lambda *_:new_folder(None)),
                    ('New document',lambda *_:subprocess.Popen(['sadique-office','writer'])),
                    ('New sheet',lambda *_:subprocess.Popen(['sadique-office','sheets'])),
                    ('Bulk rename',lambda *_:bulk_rename()),
                    ('Undo rename',lambda *_:undo_bulk_rename())])
    for label,fn in entries:
        item=Gtk.MenuItem(label=label)
        item.connect('activate',fn)
        if label in ('Paste',) and not clipboard_state['paths']:item.set_sensitive(False)
        if label in ('Cut','Copy','Delete','Properties') and not has_selection:item.set_sensitive(False)
        context_menu.append(item)
    context_menu.show_all()
    if event is not None:
        try:context_menu.popup_at_pointer(event)
        except Exception:context_menu.popup(None,None,None,None,event.button,event.time)
    else:context_menu.popup(None,None,None,None,0,Gtk.get_current_event_time())
def activate_item_selection():
    paths=current_selection()
    if not paths:return
    target=str(paths[0])
    for i,row in enumerate(model):
        if row[2]==target:activate(None,i);return
def _item_press(widget,event):
    if event.button!=3:return False
    try:
        if widget is icons:
            path=icons.get_path_at_pos(int(event.x),int(event.y))
            if path is not None:
                icons.unselect_all();icons.select_path(path)
            else:icons.unselect_all()
        elif widget is list_view:
            hit=list_view.get_path_at_pos(int(event.x),int(event.y))
            sel=list_view.get_selection()
            if hit:
                sel.unselect_all();sel.select_path(hit[0])
            else:sel.unselect_all()
    except Exception:pass
    try:context_menu.attach_to_widget(widget,None)
    except Exception:pass
    show_context_menu(event,widget)
    return True
icons.connect('button-press-event',_item_press)
list_view.connect('button-press-event',_item_press)
win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
def file_actions(widget,event):
    if event.button==3:
        show_context_menu(event,widget)
        return True
    return False
win.connect('button-press-event',file_actions)
def _key_press(widget,event):
    focus=win.get_focus()
    if isinstance(focus,(Gtk.Entry,Gtk.TextView)):return False
    key=Gdk.keyval_name(event.keyval or 0) or ''
    ctrl=bool(event.state & Gdk.ModifierType.CONTROL_MASK)
    if key in ('Delete','KP_Delete'):
        delete_selected();return True
    if ctrl and key.lower()=='c':copy_selection(False);return True
    if ctrl and key.lower()=='x':copy_selection(True);return True
    if ctrl and key.lower()=='v':paste_here();return True
    if key=='F2' and len(current_selection())==1:
        p=current_selection()[0]
        dlg=Gtk.Dialog(title='Rename',transient_for=win,modal=True)
        dlg.add_buttons('Cancel',0,'Rename',1)
        entry=Gtk.Entry(text=p.name,margin=px(16));entry.select_region(0,-1)
        dlg.get_content_area().add(entry);dlg.show_all()
        if dlg.run()==1:
            name=entry.get_text().strip()
            if name and '/' not in name and name not in ('.','..') and not name.startswith('.'):
                try:
                    target=p.with_name(name)
                    if not target.exists():p.rename(target)
                    else:show_error('A file with that name already exists.')
                except OSError as exc:show_error(exc)
        dlg.destroy();visit(current);return True
    if key=='F5':recent() if recent_mode[0] else visit(current);return True
    if ctrl and key.lower()=='h':show_context_menu(None,win);return True
    return False
win.connect('key-press-event',_key_press)
def shortcut(name,art,fn,path=None):
    button=Gtk.Button(label=name)
    button.set_image(ui.symbol(art,ref_px(30)))
    button.set_always_show_image(True)
    button.set_alignment(0,.5)
    button.location=path
    button.connect('clicked',lambda _:fn())
    side.add(button)
def recent():
    recent_mode[0]=True
    tiles.hide()
    scroll.set_visible(not listing)
    list_scroll.set_visible(listing)
    if listing:list_scroll.show()
    else:scroll.show()
    model.clear()
    for item in Gtk.RecentManager.get_default().get_items():
        if item.is_local() and item.exists():
            path=Path(Gio.File.new_for_uri(item.get_uri()).get_path())
            if path.exists():append_path(fileicon,path)
    heading.set_text('Recent files')
    path_text.set_text('Recent   ›   '+str(len(model))+' files')
    search.set_placeholder_text('Search in This PC')
    for child in side.get_children():child.set_name('selected' if child.get_label()=='Recent' else 'shortcut')
shortcut('Home','user-home',lambda:visit(home))
shortcut('Recent','document-open-recent',recent)
for path,art in [(home/'Documents','folder-documents'),(home/'Downloads','folder-download'),(home/'Pictures','folder-pictures'),(home/'Music','folder-music'),(home/'Videos','folder-videos'),(home/'Games','folder-games'),(home/'PDF','folder-documents')]:
    if path.is_dir():shortcut(path.name,art,lambda v=path:visit(v),path)
try:
    trash_dir.mkdir(parents=True,exist_ok=True);trash_info.mkdir(parents=True,exist_ok=True)
except OSError:pass
shortcut('Trash','user-trash',lambda:visit(trash_dir),trash_dir)
shortcut('This PC','computer',lambda:visit(home),home)
icons.connect('item-activated',activate)
list_view.connect('row-activated',lambda _tree,path,_col:activate(None,path.get_indices()[0]))
win.connect('destroy',Gtk.main_quit)
ui.round_edges(win,ref_px(24))
args=[a for a in sys.argv[1:] if a!='--trash']
if args and Path(args[0]).is_file():
    path=Path(args[0]).resolve()
    append_path(fileicon,path)
    activate(None,0)
    sys.exit()
if '--trash' in sys.argv[1:]:
    visit(trash_dir)
elif args and Path(args[0]).is_dir():
    visit(Path(args[0]))
else:
    visit(home)
win.show_all()
Gtk.main()
