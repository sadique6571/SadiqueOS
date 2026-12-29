#!/usr/bin/python3
"""Sadique Files. Browse local folders and open notes."""
from pathlib import Path
import subprocess, shutil, sys, mimetypes
import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, Gdk, GdkPixbuf, Gio, GLib
import midnight as ui
ui.install()

def _alpha(name,fallback):
    fn=getattr(ui,name,None)
    try:return float(fn()) if callable(fn) else fallback
    except Exception:return fallback
OUTER=_alpha('glass_alpha',.40);INNER=_alpha('inner_alpha',.16)
ENTRY=_alpha('entry_alpha',.22);SIDE_A=_alpha('sidebar_alpha',.12);HEAD_A=_alpha('header_alpha',.14)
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
#filesview:selected {{background:#066db0;border-radius:8px;}}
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
search.connect('search-changed',lambda _:visit(current))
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
model=Gtk.ListStore(GdkPixbuf.Pixbuf,str,str)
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
    volume.set_text('System (/)' if p==home else str(p))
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
        art={'Pictures':'files-pictures','Videos':'files-videos','Documents':'files-documents','Music':'files-music','Downloads':'files-downloads','Games':'files-games','Projects':'projects'}.get(v.name)
        picture=ui.centered_pix(art,ref_px(112)) if v.is_dir() and art else folder if v.is_dir() else fileicon
        model.append([picture,v.name,str(v)])
    current=p
    render_home()
    path_text.set_text('This PC    ›' if p==home else str(p)+'    ›    '+str(len(entries))+' items')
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
def bulk_rename(_=None):
    selected=icons.get_selected_items()
    if not selected:
        show_error('Select one or more files before renaming.')
        return
    dlg=Gtk.Dialog(title='Bulk rename',transient_for=win,modal=True)
    dlg.add_buttons('Cancel',0,'Rename',1)
    box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(8),border_width=px(16))
    pattern=Gtk.Entry(placeholder_text='Pattern, for example: Photo-{n}',text='File-{n}')
    box.add(Gtk.Label(label='Use {n} for sequence number',xalign=0,name='muted'))
    box.add(pattern);dlg.get_content_area().add(box);dlg.show_all()
    if dlg.run()!=1:
        dlg.destroy();return
    pattern_text=pattern.get_text().strip();dlg.destroy()
    if not pattern_text or '{n}' not in pattern_text:
        show_error('Pattern must contain {n}.')
        return
    for number,tree_path in enumerate(selected,1):
        row=model[tree_path]
        source=Path(row[2]);suffix='' if source.is_dir() else source.suffix
        target=source.with_name(pattern_text.format(n=number)+suffix)
        if target.exists():continue
        try:source.rename(target)
        except OSError as exc:
            show_error(exc);break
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
for title,action in [('List',toggle),('A–Z',sort),('Import',import_file),('Bulk rename',bulk_rename),('New folder',new_folder),('New sheet',lambda _:subprocess.Popen(['sadique-office','sheets'])),('New document',lambda _:subprocess.Popen(['sadique-office','writer']))]:
    btn=Gtk.Button(label=title)
    btn.connect('clicked',lambda b,f=action:(popover.popdown(),f(b)))
    actions.add(btn)
actions.show_all()
extra.set_popover(popover)
win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
def file_actions(widget,event):
    if event.button==3:
        popover.set_relative_to(win)
        popover.popup()
        return True
    return False
win.connect('button-press-event',file_actions)
def shortcut(name,art,fn,path=None):
    button=Gtk.Button(label=name)
    button.set_image(ui.symbol(art,ref_px(30)))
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
    path_text.set_text('Recent   ›   '+str(len(model))+' files')
    for child in side.get_children():child.set_name('selected' if child.get_label()=='Recent' else 'shortcut')
shortcut('Home','user-home',lambda:visit(home))
shortcut('Recent','document-open-recent',recent)
for path,art in [(home/'Documents','folder-documents'),(home/'Downloads','folder-download'),(home/'Pictures','folder-pictures'),(home/'.local/share/Trash/files','user-trash')]:
    if path.is_dir():shortcut('Trash' if path.name=='files' else path.name,art,lambda v=path:visit(v),path)
shortcut('This PC','computer',lambda:visit(home),home)
icons.connect('item-activated',activate)
win.connect('destroy',Gtk.main_quit)
ui.round_edges(win,ref_px(24))
if len(sys.argv)>1 and Path(sys.argv[1]).is_file():
    path=Path(sys.argv[1]).resolve()
    model.append([fileicon,path.name,str(path)])
    activate(None,0)
    sys.exit()
visit(Path(sys.argv[1]) if len(sys.argv)>1 and Path(sys.argv[1]).is_dir() else home)
win.show_all()
Gtk.main()
