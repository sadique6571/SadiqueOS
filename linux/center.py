#!/usr/bin/python3
"""Live desktop tools. Never select or write a target disk automatically."""
import gi, os, sys, subprocess, shutil, json, getpass, signal, math
import cairo
from pathlib import Path
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf, Gio
import midnight as ui
import system_tools as tools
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
mode = sys.argv[1] if len(sys.argv)>1 else 'Home'
win = Gtk.Window()
screen = Gdk.Display.get_default().get_monitor(0).get_geometry()
win.set_default_size(min(1340,screen.width-80),min(718,screen.height-215))
def px(n):return ui.px(n,screen.width,screen.height)
def ref_px(n):return ui.ref_px(n,screen.width,screen.height)
ui.place(win,*{'Store':(.79,.745,.430),'Tasks':(.70,.668,.430),'Power':(.511,.507,.487),
              'Updates':(.725,.786,.432)}.get(mode,(.725,.786,.432)),header=72)
ui.round_edges(win,ref_px(28) if mode=='Power' else None)
head = Gtk.HeaderBar(show_close_button=True,has_subtitle=False)
head.set_size_request(-1,px(52))
ui.window_controls(head,win)
head.pack_start(ui.icon('logo',px(37) if mode=='Store' else 36))
win.connect('destroy', Gtk.main_quit)
root = Gtk.Box(spacing=px(15),border_width=px(13) if mode!='Store' else px(11))
style=Gtk.CssProvider()
style.load_from_data(b'''
#brandline {font-size:1.67em;font-weight:500;}
#side entry {border-radius:15px;}
#side button {border-radius:13px;}
#homeCard {border-radius:17px;}
#appname {font-weight:bold;font-size:1.12em;}
#powerWin {border:1px solid #2fc4f2;border-top:2px solid #8ff2ff;border-radius:28px;box-shadow:inset 0 1px 12px rgba(69,220,255,.42),inset 0 0 0 1px rgba(140,230,255,.12),inset 0 -18px 30px rgba(0,10,60,.35),0 0 22px rgba(0,190,255,.30);}
#action {font-size:1.05em;border-radius:18px;padding:0;background:linear-gradient(160deg,rgba(56,96,172,.58),rgba(17,36,88,.64) 55%,rgba(10,21,62,.70));border:1px solid rgba(115,195,255,.42);box-shadow:inset 0 2px 0 rgba(225,250,255,.55),inset 0 14px 22px rgba(125,205,255,.20),inset 0 -16px 24px rgba(0,5,35,.55),inset 2px 0 0 rgba(195,238,255,.18),inset -2px 0 0 rgba(0,5,35,.35),0 8px 18px rgba(0,0,0,.45),0 0 14px rgba(0,190,255,.20);}
#action:hover {background:linear-gradient(160deg,rgba(76,122,205,.66),rgba(24,52,118,.68) 55%,rgba(13,28,78,.72));border-color:#7fe9ff;box-shadow:inset 0 2px 0 rgba(240,253,255,.70),inset 0 14px 24px rgba(140,220,255,.28),inset 0 -16px 24px rgba(0,5,35,.50),0 10px 22px rgba(0,0,0,.45),0 0 24px rgba(0,210,255,.45);}
#action:active {box-shadow:inset 0 3px 12px rgba(0,5,35,.65),inset 0 -2px 0 rgba(200,240,255,.35),0 3px 10px rgba(0,0,0,.45),0 0 16px rgba(0,200,255,.35);}
#badge {padding:2px 10px;min-width:0;}
#action.poweroff image {color:#ff3355;}
#powerTitle {font-size:2.50em;}
#powerBrand {font-size:1.84em;}
#cancel {border-radius:32px;font-size:1.29em;padding:0;background:linear-gradient(160deg,rgba(56,96,172,.58),rgba(17,36,88,.64) 55%,rgba(10,21,62,.70));border:1px solid rgba(125,205,255,.50);box-shadow:inset 0 2px 0 rgba(225,250,255,.55),inset 0 10px 18px rgba(125,205,255,.20),inset 0 -12px 18px rgba(0,5,35,.55),0 8px 18px rgba(0,0,0,.45),0 0 14px rgba(0,190,255,.20);}
#cancel:hover {border-color:#7fe9ff;box-shadow:inset 0 2px 0 rgba(240,253,255,.70),inset 0 10px 20px rgba(140,220,255,.28),inset 0 -12px 18px rgba(0,5,35,.50),0 10px 22px rgba(0,0,0,.45),0 0 24px rgba(0,210,255,.45);}
#process header button {background:transparent;color:white;border:0;border-bottom:1px solid rgba(96,150,220,.28);box-shadow:none;border-radius:0;padding:10px 14px;font-weight:500;}
#process {background:transparent;border:0;color:white;}
#process.view {background:transparent;}
#tasktable {border:1px solid rgba(70,130,200,.55);border-radius:18px;background:linear-gradient(155deg,rgba(35,62,125,.42),rgba(10,20,56,.55) 55%,rgba(16,28,76,.48));box-shadow:inset 0 2px 0 rgba(190,240,255,.26),inset 0 12px 22px rgba(90,170,255,.08),inset 0 -14px 22px rgba(0,8,36,.36),0 8px 20px rgba(0,8,36,.36),0 0 10px rgba(0,180,255,.07);padding:2px 6px;}
#tasknum {font-size:1.72em;font-weight:500;}
#tasktitle {font-size:1.5em;font-weight:500;}
#process {font-size:1.1em;}
#side.tasks button {font-size:1.16em;}
#tasklabel {font-size:1.02em;color:#e8f2ff;}
#side.tasks {background:transparent;border:0;border-right:1px solid rgba(70,120,200,.30);border-radius:0;padding:2px 14px 2px 2px;}
#side.tasks button {background:linear-gradient(155deg,rgba(43,74,143,.48),rgba(13,25,65,.62) 55%,rgba(20,32,84,.55));border:1px solid rgba(80,140,215,.48);border-radius:14px;padding:0 16px;min-height:47px;box-shadow:inset 0 2px 0 rgba(190,240,255,.30),inset 0 10px 18px rgba(90,170,255,.10),inset 0 -12px 18px rgba(0,8,36,.38),0 6px 16px rgba(0,8,36,.34),0 0 8px rgba(0,180,255,.06);}
#side.tasks button:hover {background:linear-gradient(155deg,rgba(60,105,190,.58),rgba(18,36,90,.66));border-color:rgba(110,220,255,.65);}
#side.tasks button#selected {background:linear-gradient(130deg,#0098d8,#00c8ec 55%,#18dcf2);border:1px solid #7ff4ff;box-shadow:inset 0 2px 0 rgba(230,255,255,.80),inset 0 12px 18px rgba(160,245,255,.30),inset 0 -12px 18px rgba(0,70,150,.34),0 6px 16px rgba(0,180,240,.26),0 0 12px rgba(0,200,255,.18);}
#endtask {background:linear-gradient(130deg,#0098d8,#00c8ec 55%,#18dcf2);border:1px solid #7ff4ff;border-radius:14px;padding:0 22px;font-size:1.12em;box-shadow:inset 0 2px 0 rgba(230,255,255,.80),inset 0 12px 18px rgba(160,245,255,.30),inset 0 -12px 18px rgba(0,70,150,.34),0 6px 16px rgba(0,180,240,.26),0 0 12px rgba(0,200,255,.16);}
#endtask:hover {background:linear-gradient(130deg,#00a9e8,#18d8f2 55%,#3ee8ff);}
headerbar button.titlebutton.square {border-radius:12px;padding:0;box-shadow:inset 0 2px 0 rgba(190,240,255,.30),inset 0 8px 14px rgba(90,170,255,.12),inset 0 -10px 14px rgba(0,8,36,.40),0 5px 12px rgba(0,8,36,.32),0 0 8px rgba(0,180,255,.07);}
#monitorStand {background:linear-gradient(90deg,#162753,#7588b6,#142748);border-radius:5px;}
#result {font-size:1.6em;}
#diskWarn trough, #diskWarn progress {min-height:14px;border-radius:9px;}
#diskWarn progress {background:linear-gradient(105deg,#d98a16,#ffb02e);}
#diskFull trough, #diskFull progress {min-height:14px;border-radius:9px;}
#diskFull progress {background:linear-gradient(105deg,#c81f45,#ff4d6d);}
#diskWarnLabel {color:#ffcf7d;}
#diskFullLabel {color:#ff93a6;}
#side button {border-radius:14px;padding:0 14px;min-height:47px;font-size:1.08em;}
#side button#selected {box-shadow:inset 0 2px 0 rgba(230,255,255,.8),inset 0 12px 18px rgba(160,245,255,.32),inset 0 -12px 18px rgba(0,70,150,.36),0 6px 16px rgba(0,180,240,.28);}
#side entry {min-height:48px;border-radius:999px;padding:0 18px;background:linear-gradient(160deg,rgba(43,74,143,.55),rgba(10,20,56,.68));border:1px solid #3d6db3;box-shadow:inset 0 2px 0 rgba(190,240,255,.30),inset 0 -10px 16px rgba(0,8,36,.35);}
#side entry placeholder {color:#e8f2ff;opacity:1;}
#card,#homeCard {border:1px solid #3d6db3;background:linear-gradient(155deg,rgba(43,74,143,.50),rgba(13,25,65,.66) 55%,rgba(20,32,84,.60));box-shadow:inset 0 2px 0 rgba(190,240,255,.34),inset 0 12px 22px rgba(90,170,255,.11),inset 0 -14px 22px rgba(0,8,36,.40),0 8px 20px rgba(0,8,36,.40),0 0 12px rgba(0,180,255,.08);}
#wall,#selected.wallthumb {padding:0;border-radius:18px;}
#wall {border:1px solid #40588a;}
button#selected.wallthumb {border:3px solid #19e8f2;box-shadow:0 0 16px rgba(0,220,255,.45),inset 0 2px 0 rgba(255,255,255,.5);}
#nobadge {background:transparent;color:transparent;padding:3px 7px;}
#checkbadge {background:#0fd8e8;color:#03263a;border-radius:50%;font-weight:bold;padding:3px 7px;box-shadow:0 0 10px rgba(0,220,255,.6);}
#segmented {border:1px solid #40588a;border-radius:18px;padding:5px;background:linear-gradient(155deg,rgba(30,52,108,.65),rgba(10,20,56,.72));box-shadow:inset 0 2px 0 rgba(190,240,255,.25),inset 0 -10px 18px rgba(0,8,36,.35);}
#segmented button {border:0;background:transparent;box-shadow:none;border-radius:14px;padding:8px 0;}
#segmented button#selected {background:linear-gradient(130deg,#0077c8,#00c8ec,#20d8f2);box-shadow:inset 0 2px 0 rgba(230,255,255,.8),inset 0 -10px 16px rgba(0,70,150,.35),0 6px 16px rgba(0,180,240,.28);}
#accentbtn {padding:0;border-radius:10px;font-weight:bold;color:#041132;}
#dockpill {border-radius:999px;padding:8px 18px;}
#updaterow {padding:14px 20px;}
#result {font-weight:500;}
switch {min-width:64px;min-height:34px;}
switch slider {min-width:28px;min-height:28px;}
.access-card {border-radius:16px;padding:6px 18px;}
#accessHeader {margin-top:-8px;}
.access-card separator {background:rgba(120,170,230,.38);min-width:1px;}
#accessTitle {font-size:1.95em;font-weight:500;}
#accessSub {font-size:1.0em;color:#d7e6ff;}
#accessSampleLabel {font-size:.85em;color:#d7e6ff;}
#accessSample {font-size:1.02em;}
#pointerPreview {border:1px solid #46679f;border-radius:16px;background:linear-gradient(155deg,rgba(43,74,143,.55),rgba(13,25,65,.70));box-shadow:inset 0 2px 0 rgba(190,240,255,.30),inset 0 -12px 20px rgba(0,8,36,.38),0 6px 16px rgba(0,8,36,.32);}
#accessScale trough,#accessScale highlight {min-height:10px;}
#accessScale slider {min-width:24px;min-height:24px;margin:-7px;}
#side button image {margin-right:24px;}
#dockChoice {border-radius:999px;padding:8px 18px;}
#dockChoice#selected {background-image:linear-gradient(130deg,#0098d8,#00c8ec 55%,#18dcf2);border-color:#7ff4ff;color:white;}
#displayDialog {background-image:linear-gradient(155deg,rgba(43,74,143,.55),rgba(13,25,65,.72));border:1px solid #3d6db3;border-radius:20px;}
#searchResult {padding:12px 16px;border-radius:14px;}
#revertBanner {border:1px solid #ffb84d;border-radius:14px;padding:10px 14px;background:rgba(80,45,5,.55);color:#ffe1a8;}
#card,#homeCard,#searchResult,#side button,#action,#cancel,button,#dockChoice {transition:background-image 170ms ease-out,border-color 170ms ease-out,box-shadow 170ms ease-out;}
'''.replace(b'#0077c8',ui._shade(ui.accent_color(),0.72).encode())
 .replace(b'#0098d8',ui._shade(ui.accent_color(),0.82).encode())
 .replace(b'#00c8ec',ui.accent_color().encode())
 .replace(b'#18dcf2',ui._shade(ui.accent_color(),1.18).encode())
 .replace(b'#20d8f2',ui._shade(ui.accent_color(),1.18).encode()))
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),style,661)
# Approved glass family (outer .40 / inner .16 / search .22 / sidebar .12 / header .14
# header from midnight API).  Priority 740 sits above midnight's shared
# 730 layer so these app surfaces cannot drift back to opaque tiles;
# selected/accent states stay saturated.  Sidebars are flush: no inset
# rounded card, no double frame -- only a right divider and the outer
# window's bottom-left corner.
_glass(f'''
window {{background-image:{ui.outer_surface()};}}
headerbar {{background-image:{ui.header_surface()};border:0;border-bottom:1px solid rgba(69,200,242,.14);border-radius:{ref_px(24)}px {ref_px(24)}px 0 0;box-shadow:inset 0 1px 0 rgba(190,240,255,{ui.TOKENS['glass_highlight_alpha']});}}
label {{text-shadow:0 1px 3px rgba(0,4,24,.55);}}
#side {{background-image:{ui.sidebar_surface()};border:0;border-right:1px solid rgba(120,200,255,.20);border-radius:0 0 0 {ref_px(24)}px;box-shadow:none;padding:{px(14)}px {px(12)}px;}}
#side.tasks {{padding:{px(14)}px {px(12)}px;}}
#side button {{background-image:none;background:transparent;border:1px solid transparent;box-shadow:none;}}
#side button:hover {{background-image:{ui.inner_surface()};border-color:rgba(140,205,255,.35);}}
#side button#selected {{background-image:linear-gradient(130deg,{ui._shade(ui.accent_color(),0.82)},{ui.accent_color()} 55%,{ui._shade(ui.accent_color(),1.18)});border-color:#7ff4ff;color:white;}}
#side entry, headerbar entry {{background-image:{ui.entry_surface()};border:1px solid rgba(92,140,205,{ui.TOKENS['glass_border_alpha']});box-shadow:inset 0 1px 0 rgba(190,240,255,{ui.TOKENS['glass_highlight_alpha']});}}
#card,#homeCard,#tasktable,#market,#segmented,#pointerPreview {{background-image:{ui.inner_surface()};border:1px solid rgba(140,205,255,.20);box-shadow:inset 0 1px 0 rgba(190,240,255,{ui.TOKENS['glass_highlight_alpha']});}}
#action,#cancel {{background-image:{ui.inner_surface()};border:1px solid rgba(140,205,255,.24);}}
#action:hover,#cancel:hover {{background-image:{ui.entry_surface()};border-color:#7fe9ff;}}
#powerWin {{border:1px solid rgba(120,220,255,.45);box-shadow:inset 0 1px 0 rgba(210,245,255,.30),0 0 22px rgba(0,190,255,.22);}}
#process,#process.view {{background:transparent;background-image:none;}}
#process header button {{background:transparent;background-image:none;color:white;}}
#creative {{background-image:linear-gradient(100deg,rgba(8,16,56,.72),rgba(8,16,56,.34) 55%,rgba(8,16,56,.10)),url("{(ui.assets/'creative.jpg').as_uri()}");background-size:cover;background-position:center;}}
#muted,.dim-label,label:disabled {{color:#e6f0ff;}}
entry placeholder {{color:#ffffff;opacity:1;text-shadow:0 1px 4px rgba(0,4,28,.85);}}
/* Maximized: solid backing, square corners, no glass strip. */
window.maximized,window.fullscreen {{background-color:{ui.maximized_surface()};border:0;border-radius:0;box-shadow:none;}}
window.maximized headerbar,window.fullscreen headerbar,window.maximized #side,window.fullscreen #side {{border-radius:0;}}
''')
win.add(root)
ui.integrate_header(win,head)

def box(vertical=True):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,spacing=px(10))

def label(s,name=''):
    return Gtk.Label(label=s,xalign=0,name=name,wrap=True)

def button(title,fn,name=''):
    b=Gtk.Button(label=title,name=name)
    b.connect('clicked',lambda _:fn())
    return b

def call(*argv):
    if not shutil.which(argv[0]):return ''
    try:
        return subprocess.run(argv,capture_output=True,text=True,timeout=4).stdout.strip()
    except (OSError,subprocess.TimeoutExpired):
        return ''

def launch(*args):
    try:subprocess.Popen(args)
    except OSError:pass  # dm-tool/openbox na ho to crash nahi

def confirm(message):
    d=Gtk.MessageDialog(transient_for=win,modal=True,text=message,buttons=Gtk.ButtonsType.OK_CANCEL);d.set_default_response(Gtk.ResponseType.CANCEL)
    ok=d.run()==Gtk.ResponseType.OK
    d.destroy()
    return ok

def scroll(parent,child):
    view=Gtk.ScrolledWindow()
    # Overlay scrollbar ghayab rehta tha, lamba page neeche se kata
    # lagta tha (Appearance/Store, build 238): asal scrollbar dikhao.
    view.set_overlay_scrolling(False)
    view.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
    view.add(child)
    parent.pack_start(view,True,True,0)
    return view

page=box()
page.set_spacing(px(9))
def card(title,extra=None):
    row=box(False)
    row.set_name('card')
    glyphs={'High contrast':'weather-clear-night','Larger pointer':'input-mouse','Interface animations':'media-playback-start','On-screen keyboard':'input-keyboard','Screen reader':'audio-volume-high','Installed kernel':'computer','Review and install available packages':'software-update-available','Update history':'document-open-recent','Recovery':'view-refresh'}
    if title in glyphs:row.add(ui.symbol(glyphs[title],px(22)))
    row.pack_start(label(title),True,True,0)
    if extra is not None: row.add(extra)
    page.add(row)
    return row

def card2(title,subtitle,extra=None,glyph=None):
    row=box(False);row.set_name('card');row.set_spacing(px(16))
    if glyph:row.add(ui.symbol(glyph,px(26)))
    col=box();col.set_spacing(2);col.set_valign(Gtk.Align.CENTER)
    col.add(label(title,'appname'))
    if subtitle:col.add(label(subtitle,'tag'))
    row.pack_start(col,True,True,0)
    if extra is not None:
        extra.set_valign(Gtk.Align.CENTER);row.add(extra)
    page.add(row);return row

def toggle(title,key,subtitle=''):
    s=Gtk.Switch(active=ui.options[key],valign=Gtk.Align.CENTER)
    def changed(w,_):
        value=w.get_active()
        ui.change(key,value)
        if not value and key in ('clipboard_history','notifications_history'):
            name='clipboard-history.json' if key=='clipboard_history' else 'notifications.json'
            try:(Path.home()/'.config/sadique'/name).unlink(missing_ok=True)
            except OSError:pass
    s.connect('notify::active',changed)
    if subtitle:card2(title,subtitle,s)
    else:card(title,s)


def slider(title,key,low,high):
    s=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,low,high,1);s.set_draw_value(False)
    s.set_value(ui.options[key])
    s.set_size_request(px(366),-1)
    value=Gtk.Label(label=str(ui.options[key])+('%' if key=='glass' else ''))
    def changed(w):
        value.set_text(str(int(w.get_value()))+('%' if key=='glass' else ''))
        ui.debounce('slider-'+key,100,
                    lambda v=int(w.get_value()):ui.change(key,v))
    s.connect('value-changed',changed)
    row=card(title,s);row.add(value)

def rounded_cover(src,tw,th,radius):
    """Cover-crop (no stretch, no letterbox) with rounded-corner alpha clip."""
    scale=max(tw/src.get_width(),th/src.get_height())
    scaled=src.scale_simple(max(tw,round(src.get_width()*scale)),max(th,round(src.get_height()*scale)),GdkPixbuf.InterpType.HYPER)
    crop=scaled.new_subpixbuf((scaled.get_width()-tw)//2,(scaled.get_height()-th)//2,tw,th)
    surface=cairo.ImageSurface(cairo.FORMAT_ARGB32,tw,th)
    cr=cairo.Context(surface)
    r=min(radius,tw//2,th//2)
    cr.new_path()
    cr.arc(tw-r,r,r,-math.pi/2,0);cr.arc(tw-r,th-r,r,0,math.pi/2)
    cr.arc(r,th-r,r,math.pi/2,math.pi);cr.arc(r,r,r,math.pi,3*math.pi/2)
    cr.close_path();cr.clip()
    Gdk.cairo_set_source_pixbuf(cr,crop,0,0);cr.paint()
    return Gtk.Image.new_from_surface(surface)

def appearance():
    walls=card('Wallpaper')
    walls.set_size_request(-1,ref_px(152));walls.set_spacing(ref_px(14))
    choices=[];badges=[]
    def _wall_badges(active):
        for j,widget in enumerate(choices):
            widget.set_name('selected' if j==active else 'wall')
            widget.get_style_context().add_class('wallthumb')
            badges[j].set_text('✓' if j==active else '')
            badges[j].set_name('checkbadge' if j==active else 'nobadge')
    def pick(n):
        if ui.daylight():select_style(0)
        # Preset chuna to custom saaf: warna thumbnail preset
        # dikhata aur asal wallpaper custom rehta.
        ui.options['custom_wallpaper']=''
        ui.change('wallpaper',n)
        for j,widget in enumerate(choices):
            widget.set_name('selected' if j==n else 'wall')
            widget.get_style_context().add_class('wallthumb')
            badges[j].set_text('✓' if j==n else '');badges[j].set_name('checkbadge' if j==n else 'nobadge')
    for i,name in enumerate(['Indigo','Midnight','Violet']):
        _preset_active=(ui.options['wallpaper']==i and not ui.daylight()
                        and not ui.options.get('custom_wallpaper'))
        b=Gtk.Button(name='selected' if _preset_active else 'wall',tooltip_text=name+' · Dark theme')
        b.get_style_context().add_class('wallthumb')
        b.connect('clicked',lambda _,n=i:pick(n))
        src=GdkPixbuf.Pixbuf.new_from_file(str(ui.assets/('crystal.jpg' if i==2 else 'creative.jpg' if i==1 else 'wall.jpg')))
        tw,th=ref_px(202),ref_px(108)
        overlay=Gtk.Overlay()
        overlay.add(rounded_cover(src,tw,th,ref_px(16)))
        badge=Gtk.Label(label='✓' if _preset_active else '',name='checkbadge' if _preset_active else 'nobadge',halign=Gtk.Align.END,valign=Gtk.Align.END)
        badge.set_margin_end(10);badge.set_margin_bottom(10)
        overlay.add_overlay(badge);overlay.set_overlay_pass_through(badge,True)
        b.add(overlay);b.set_size_request(tw,th);b.set_relief(Gtk.ReliefStyle.NONE);b.set_valign(Gtk.Align.CENTER)
        choices.append(b);badges.append(badge);walls.add(b)
    custom_row=card2('Custom wallpaper','Choose your own picture, or clear it to use the theme wallpaper')
    def choose_custom():
        dialog=Gtk.FileChooserDialog(title='Choose wallpaper',transient_for=win,action=Gtk.FileChooserAction.OPEN)
        dialog.add_buttons('Cancel',Gtk.ResponseType.CANCEL,'Open',Gtk.ResponseType.OK)
        filt=Gtk.FileFilter();filt.set_name('Images')
        for pattern in ('*.jpg','*.jpeg','*.png','*.webp'):filt.add_pattern(pattern)
        dialog.add_filter(filt)
        if dialog.run()==Gtk.ResponseType.OK and dialog.get_filename():
            ui.change('custom_wallpaper',dialog.get_filename())
            _wall_badges(-1)  # custom active: koi preset check nahi
        dialog.destroy()
    def clear_custom():
        ui.change('custom_wallpaper','')
        _wall_badges(ui.options['wallpaper'] if not ui.daylight() else -1)
    custom_row.add(button('Choose picture',choose_custom,'theme'))
    custom_row.add(button('Clear',clear_custom,'theme'))
    theme=card('Theme')
    seg=Gtk.Box(name='segmented',spacing=0,homogeneous=True)
    seg.set_size_request(ref_px(600),ref_px(54))
    style_buttons=[]
    def select_style(key):
        ui.change('theme',key)
        _wall_badges(ui.options['wallpaper']
                     if not ui.daylight()
                     and not ui.options.get('custom_wallpaper') else -1)
        for j,button in enumerate(style_buttons):button.set_name('selected' if j==key else 'theme')
    for i,name in enumerate(['Dark','Light','Auto']):
        b=button(name,lambda n=i:select_style(n),'selected' if ui.options['theme']==i else 'theme')
        b.set_image(ui.symbol(['weather-clear-night','weather-clear','view-refresh'][i],px(20)))
        b.set_always_show_image(True)
        b.set_tooltip_text('Cyan Crystal wallpaper' if i==1 else name)
        seg.add(b);style_buttons.append(b)
    theme.add(seg)
    row=card('Theme color')
    row.set_spacing(ref_px(8))
    accents=[];adaptive_holder=[];adaptive_handler=[]
    def swatch(n):
        # Theme color sirf accent nahi: poori UI palette isi seed se
        # banti hai (midnight theme_css 745 layer).
        ui.options['theme_color']=n
        ui.options['adaptive_theme']=False
        ui.options['adaptive_accent']=False
        if adaptive_holder and adaptive_handler:
            with adaptive_holder[0].handler_block(adaptive_handler[0]):
                adaptive_holder[0].set_active(False)
        ui.change('accent',n)
        for i,widget in enumerate(accents):
            widget.set_label('✓' if i==n else ('+' if i==len(ui.colors) else ''))
    def paint_swatch(widget,background):
        paint=getattr(widget,'_swatch_paint',None)
        if paint is None:
            paint=Gtk.CssProvider();widget._swatch_paint=paint
            widget.get_style_context().add_provider(paint,755)
        paint.load_from_data(('button {background:'+background+';border-radius:10px;padding:0;color:#041132;box-shadow:inset 0 2px 0 rgba(255,255,255,.45),inset 0 -8px 12px rgba(0,0,0,.25),0 4px 10px rgba(0,8,36,.35);}').encode())
    for i,color in enumerate(ui.colors):
        b=button('✓' if i==ui.options['accent'] and not (ui.options.get('adaptive_theme') or ui.options.get('adaptive_accent')) else '',lambda n=i:swatch(n),'accentbtn')
        b.set_size_request(ref_px(40),ref_px(42));ui.above_tooltip(b,color)
        paint_swatch(b,color)
        row.add(b);accents.append(b)
    # Custom color: rainbow swatch, click par color chooser; chuna rang
    # custom_accent mein save hota hai aur accent index len(colors) hai.
    custom_index=len(ui.colors)
    custom=button('✓' if ui.options.get('accent')==custom_index and not (ui.options.get('adaptive_theme') or ui.options.get('adaptive_accent')) else '+',
                  lambda:None,'accentbtn')
    custom.set_size_request(ref_px(40),ref_px(42))
    ui.above_tooltip(custom,'Custom theme color')
    def paint_custom():
        chosen=str(ui.options.get('custom_accent','') or '')
        if ui.options.get('accent')==custom_index and len(chosen)==7:
            paint_swatch(custom,chosen)
        else:
            paint_swatch(custom,'linear-gradient(135deg,#ff687e,#ffd23d 35%,#2ee66b 65%,#588bff)')
    def choose_custom_color(_widget):
        # Theme-matched picker: undecorated glass dialog (WM titlebar
        # purani lagti thi, corners kaale thay), andar GTK color
        # chooser widget, Cancel/Select glass buttons.
        dialog=Gtk.Window(title='Custom theme color',name='sadiqueDialog',
                          modal=True,decorated=False,resizable=False,
                          transient_for=win)
        dialog.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        ui.round_edges(dialog)
        shell=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        dialog.add(shell)
        header=Gtk.Box(name='dialogHeader',spacing=ref_px(14))
        try:
            logo=ui.icon('logo',ref_px(42));logo.set_valign(Gtk.Align.CENTER)
            header.add(logo)
        except Exception:
            pass
        heading=Gtk.Label(name='dialogTitle',label='Custom theme color',
                          xalign=0,valign=Gtk.Align.CENTER)
        header.pack_start(heading,True,True,0)
        shell.add(header)
        chooser=Gtk.ColorChooserWidget()
        chooser.set_use_alpha(False)
        chooser.set_margin_start(ref_px(20));chooser.set_margin_end(ref_px(20))
        chooser.set_margin_top(ref_px(16))
        rgba=Gdk.RGBA();rgba.parse(ui.accent_color());chooser.set_rgba(rgba)
        shell.add(chooser)
        row=Gtk.Box(spacing=ref_px(14),border_width=ref_px(20))
        row.set_halign(Gtk.Align.END);shell.add(row)
        result={'ok':False,'rgba':None}
        loop=GLib.MainLoop()
        def answer(ok):
            # Destroy ke baad get_rgba kaala deta tha (save #000000):
            # rang pehle capture karo, phir dialog band karo.
            if ok:
                picked=chooser.get_rgba()
                result['rgba']=(picked.red,picked.green,picked.blue)
            result['ok']=ok;dialog.destroy();loop.quit()
        cancel=Gtk.Button(label='Cancel',name='dialogBtn')
        cancel.set_size_request(ref_px(150),ref_px(54))
        cancel.connect('clicked',lambda *_:answer(False));row.add(cancel)
        select=Gtk.Button(label='Select',name='dialogBtnPrimary')
        select.set_size_request(ref_px(150),ref_px(54))
        select.connect('clicked',lambda *_:answer(True));row.add(select)
        dialog.connect('delete-event',lambda *_:(answer(False),True)[1])
        dialog.connect('key-press-event',
            lambda _w,e:answer(False) if e.keyval==Gdk.KEY_Escape else False)
        dialog.show_all();loop.run()
        if result['ok'] and result['rgba']:
            red,green,blue=result['rgba']
            hex_color='#%02x%02x%02x'%(round(red*255),round(green*255),round(blue*255))
            # Save: custom_accent pehle options mein, phir change()
            # accent index ke saath poori prefs file likhta hai.
            ui.options['custom_accent']=hex_color
            ui.options['custom_theme_color']=hex_color
            ui.options['theme_color']=custom_index
            ui.options['adaptive_theme']=False
            ui.options['adaptive_accent']=False
            if adaptive_holder and adaptive_handler:
                with adaptive_holder[0].handler_block(adaptive_handler[0]):
                    adaptive_holder[0].set_active(False)
            ui.change('accent',custom_index)
            for i,widget in enumerate(accents):
                widget.set_label('✓' if i==custom_index else '')
            custom._sadique_tip_text='Custom theme color '+hex_color
            paint_custom()
    custom.connect('clicked',choose_custom_color)
    paint_custom()
    row.add(custom);accents.append(custom)
    # Adaptive toggle aam toggle() se nahi: ON ho to kisi preset
    # swatch par check nahi rehna chahiye (purana green check dekh
    # kar lagta tha green hi chal raha hai), aur OFF par purani
    # adaptive_accent key bhi band ho warna adaptive chalta rehta.
    adaptive_switch=Gtk.Switch(
        active=bool(ui.options.get('adaptive_theme') or ui.options.get('adaptive_accent')),
        valign=Gtk.Align.CENTER)
    def adaptive_changed(w,_):
        value=w.get_active()
        ui.options['adaptive_accent']=False
        ui.change('adaptive_theme',value)
        for i,widget in enumerate(accents):
            widget.set_label('' if value else (
                '✓' if i==ui.options['accent'] else ('+' if i==len(ui.colors) else '')))
    adaptive_handler.append(
        adaptive_switch.connect('notify::active',adaptive_changed))
    adaptive_holder.append(adaptive_switch)
    card2('Adaptive AI theme coloring',
          'Poori theme wallpaper ke rang se khud match ho jaye',
          adaptive_switch)
    # Transparency/Glass blur sirf Display mein hain (user direction):
    # Appearance wali duplicate copy hata di, keys wahi rehti hain.
    # Desktop weather card hata diya gaya hai (Control Center
    # weather rehta hai); dead toggle nahi dikhana.
    toggle('Window tiling','tiling','Super+T tiles open windows; Command Bar can tile too')
    toggle('Visual effects','effects','Blur, shadows, fade and rounded corners (picom)')
    toggle('Reduce motion','motion','Limit animations and transitions across SadiqueOS')
    dock_choices=[]
    dock_values=[('Compact',36),('Medium',44),('Large',52)]
    dock_row=Gtk.Box(spacing=px(8),valign=Gtk.Align.CENTER)
    def choose_dock(value):
        ui.change('dock',value)
        for idx,(_,v) in enumerate(dock_values):
            dock_choices[idx].set_name('selected' if v==value else 'dockChoice')
    for idx,(title,value) in enumerate(dock_values):
        db=button(title,lambda v=value:choose_dock(v),'selected' if ui.options.get('dock',44)==value else 'dockChoice')
        db.get_style_context().add_class('dockChoice')
        dock_row.add(db);dock_choices.append(db)
    card('Taskbar size',dock_row)
    dock_hint=label('Taskbar size is saved and applied live by the desktop shell.','tag')
    page.add(dock_hint)
    toggle('Desktop icons','desktop_icons','Show My Computer and Trash on the desktop')
    slider('Desktop icon size','desktop_icon_size',44,84)
    slider('Text size','size',13,21)
    toggle('High contrast','contrast','Solid surfaces and stronger text contrast')
    toggle('24-hour clock','clock_24h','Use 14:30 instead of 2:30 PM on desktop and taskbar')

def accessibility():
    page.set_spacing(ref_px(13))
    header=box(False);header.set_name('accessHeader');header.set_spacing(ref_px(18))
    header.add(ui.icon('access-header',ref_px(54)))
    heading=box();heading.set_spacing(2);heading.set_valign(Gtk.Align.CENTER)
    heading.add(label('Accessibility','accessTitle'))
    heading.add(label('Make SadiqueOS easier to see, hear, and use.','accessSub'))
    header.add(heading);page.add(header)

    def access_card(height):
        row=box(False);row.set_name('card');row.get_style_context().add_class('access-card')
        row.set_spacing(ref_px(24));row.set_size_request(-1,ref_px(height))
        page.add(row);return row
    def access_icon(row,name):
        image=ui.icon(name,ref_px(40));image.set_valign(Gtk.Align.CENTER)
        image.set_margin_start(ref_px(10));row.add(image);return image
    def access_text(title,subtitle):
        col=box();col.set_spacing(0);col.set_valign(Gtk.Align.CENTER)
        col.add(label(title,'appname'));col.add(label(subtitle,'tag'))
        return col
    def access_switch(row,active,changed):
        switch=Gtk.Switch(active=active,valign=Gtk.Align.CENTER)
        switch.set_size_request(ref_px(62),ref_px(34));switch.set_margin_end(ref_px(14))
        switch.connect('notify::active',lambda w,_:changed(w))
        row.add(switch);return switch

    # Text size, with the sample on the right of the same card (demo layout).
    trow=access_card(131);access_icon(trow,'access-text')
    tmain=access_text('Text size','Make text larger or smaller across SadiqueOS.')
    sample=Gtk.Label(name='accessSample',xalign=0,wrap=True)
    def sample_markup(value):
        sample.set_markup('<span size="'+str(value*1100)+'">The quick brown fox\njumps over the lazy dog.</span>')
    sample_markup(ui.options['size'])
    size=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,13,21,1)
    size.set_name('accessScale');size.set_value(ui.options['size']);size.set_draw_value(False)
    size.set_size_request(ref_px(393),-1);size.set_valign(Gtk.Align.CENTER)
    def resize_size(widget):
        value=int(widget.get_value());sample_markup(value)
        ui.debounce('slider-size',100,lambda v=value:ui.change('size',v))
    size.connect('value-changed',resize_size)
    slider_row=box(False);slider_row.set_spacing(ref_px(6))
    small_a=Gtk.Label(label='A');small_a.set_valign(Gtk.Align.CENTER)
    large_a=Gtk.Label(label='A');large_a.set_markup('<span size="26000">A</span>');large_a.set_valign(Gtk.Align.CENTER)
    slider_row.add(small_a);slider_row.add(size);slider_row.add(large_a)
    tmain.add(slider_row);trow.pack_start(tmain,True,True,0)
    trow.add(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
    sample_col=box();sample_col.set_spacing(ref_px(8));sample_col.set_valign(Gtk.Align.CENTER)
    sample_col.set_size_request(ref_px(232),-1)
    sample_col.add(label('Sample text','accessSampleLabel'));sample_col.add(sample)
    trow.add(sample_col)

    def switch_card(title,subtitle,icon,active,changed):
        row=access_card(61);access_icon(row,icon)
        row.pack_start(access_text(title,subtitle),True,True,0)
        return access_switch(row,active,changed)

    switch_card('High contrast','Increase the contrast between text, icons, and backgrounds.',
                'access-contrast',ui.options['contrast'],
                lambda w:ui.change('contrast',w.get_active()))

    # Larger pointer, with a live preview box on the right (demo layout).
    prow=access_card(125);access_icon(prow,'access-pointer')
    pmain=access_text('Larger pointer','Make the mouse pointer bigger and easier to see.')
    pointer=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,16,64,1)
    pointer.set_name('accessScale');pointer.set_value(ui.options['pointer']);pointer.set_draw_value(False)
    pointer.set_size_request(ref_px(425),-1);pointer.set_valign(Gtk.Align.CENTER)
    def preview_size(value):
        # 16 -> 40, 24 -> 48, 64 -> 82 reference px: every slider step is
        # visible, the initial preview matches the saved value, and the
        # largest preview still fits the 95px-high preview box.
        return ref_px(max(40,min(82,24+int(value))))
    preview_icon=ui.icon('access-pointer',preview_size(ui.options['pointer']))
    preview_icon.set_halign(Gtk.Align.CENTER);preview_icon.set_valign(Gtk.Align.CENTER)
    def resize_pointer(widget):
        value=int(widget.get_value())
        ui.debounce('slider-pointer',100,
                    lambda v=value:ui.change('pointer',v))
        size=preview_size(value)
        # Re-render the SVG at the new size instead of merely changing
        # GtkImage pixel-size on the old pixbuf.
        preview_icon.set_from_pixbuf(ui.pix('access-pointer',size))
        preview_icon.set_pixel_size(size)
    pointer.connect('value-changed',resize_pointer)
    pslider=box(False);pslider.set_spacing(ref_px(6))
    small_pointer=ui.icon('access-pointer',ref_px(20));small_pointer.set_valign(Gtk.Align.CENTER)
    large_pointer=ui.icon('access-pointer',ref_px(34));large_pointer.set_valign(Gtk.Align.CENTER)
    pslider.add(small_pointer);pslider.add(pointer);pslider.add(large_pointer)
    pmain.add(pslider);prow.pack_start(pmain,True,True,0)
    prow.add(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
    preview=Gtk.Box(name='pointerPreview');preview.set_size_request(ref_px(200),ref_px(95))
    preview.set_margin_end(ref_px(11));preview.set_valign(Gtk.Align.CENTER)
    preview.pack_start(preview_icon,True,True,0);prow.add(preview)

    def sticky_changed(widget):
        active=widget.get_active();ui.change('sticky',active)
        if shutil.which('xkbset'):
            launch('xkbset','sticky' if active else '-sticky')
        elif shutil.which('gsettings'):
            call('gsettings','set','org.gnome.desktop.a11y.keyboard','stickykeys-enable','true' if active else 'false')
    switch_card('Sticky keys','Press keys one at a time for keyboard shortcuts.',
                'access-keyboard',ui.options.get('sticky',False),sticky_changed)

    def tool_card(title,subtitle,icon,command):
        running=bool(shutil.which(command) and call('pgrep','-x',command))
        def changed(widget):
            if widget.get_active():
                if shutil.which(command):launch(command)
                elif confirm('Review installation of '+command+'?'):
                    launch('xterm','-hold','-e','sh','-c','sudo apt-get update && sudo apt-get install "$1"','accessibility',command)
                    widget.set_active(False)
                else:widget.set_active(False)
            elif shutil.which(command):
                call('pkill','-x',command)
        switch_card(title,subtitle,icon,running,changed)
    tool_card('On-screen keyboard','Show a touch-friendly keyboard on your screen.','access-keyboard','onboard')
    tool_card('Screen reader','Read aloud text and interface elements.','access-reader','orca')

def banner_pc():
    cpu=next((l.split(':')[-1].strip() for l in Path('/proc/cpuinfo').read_text().splitlines() if l.startswith('model name')),'x86-64')
    mem=int(Path('/proc/meminfo').read_text().split()[1])/1048576
    banner=box(False)
    banner.set_name('card')
    banner.set_spacing(px(32))
    banner.set_size_request(-1,px(189))
    monitor=box()
    monitor.set_spacing(0)
    preview=Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(str(ui.assets/'wall.jpg'),px(213),px(119),True))
    preview.set_name('monitor')
    monitor.add(preview)
    for width,height in [(38,16),(150,7)]:
        base=Gtk.Box(name='monitorStand',halign=Gtk.Align.CENTER)
        base.set_size_request(px(width),px(height))
        monitor.add(base)
    monitor.set_valign(Gtk.Align.CENTER)
    banner.pack_start(monitor,True,False,0)
    banner.add(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
    desc=box()
    desc.set_valign(Gtk.Align.CENTER)
    brand=box(False)
    brand.add(ui.icon('logo',px(33)))
    brand.add(label('SadiqueOS PC','heading'))
    desc.add(brand)
    spec=label('SadiqueOS '+ui.os_version()+' (Midnight Indigo)\n64-bit   |   '+cpu+f'   |   {mem:.0f} GB RAM','tag');spec.set_line_wrap(True);spec.set_ellipsize(0);desc.add(spec)
    about=button('ⓘ   About',lambda:show('System'))
    about.set_halign(Gtk.Align.START)
    desc.add(about)
    banner.pack_start(desc,True,True,0)
    page.add(banner)

def _update_status_async(callback):
    def work():
        count=0
        if shutil.which('apt'):
            output=call('apt','list','--upgradable')
            count=sum(1 for row in output.splitlines() if '[upgradable from' in row)
        GLib.idle_add(callback,count)
    try:
        import threading
        threading.Thread(target=work,daemon=True).start()
    except Exception:
        callback(0)

def home():
    banner_pc()
    total,used,free=shutil.disk_usage(Path.home())
    grid=Gtk.Grid(column_spacing=px(12),row_spacing=px(12),column_homogeneous=True)
    page.add(grid)
    net=any(p.read_text().strip()=='up' for p in Path('/sys/class/net').glob('*/operstate'))
    disk_fraction=used/total if total else 0
    storage_caption=f'{used/2**30:.1f} GiB of {total/2**30:.1f} GiB used'
    if disk_fraction>0.90:storage_caption+=f'  ·  {disk_fraction:.0%} — drive almost full'
    elif disk_fraction>0.75:storage_caption+=f'  ·  {disk_fraction:.0%} — drive filling up'
    cards=[
        ('Display','Resolution, scale, brightness','settings-system',lambda:show('System')),
        ('Wi-Fi','● Connected' if net else 'Check connections','settings-network',lambda:show('Network')),
        ('Sound','Output, input, volume, spatial','volume',lambda:launch('xterm','-e','alsamixer')),
        ('Power','Sleep, screen, power mode','power-shutdown',lambda:launch('sadique-center','Power')),
        ('Storage',storage_caption,'drive',lambda:launch('sadique-files')),
        ('System updates','✓ Up to date','update',lambda:show('Updates'))]
    update_captions={}
    for i,(title,caption,art,fn) in enumerate(cards):
        b=Gtk.Button()
        b.connect('clicked',lambda _,f=fn:f())
        line=box(False)
        line.set_spacing(px(14))
        tile_icon=ui.drive_image(ref_px(84)) if art=='drive' else ui.icon(art,px(46))
        tile_icon.set_valign(Gtk.Align.CENTER);line.add(tile_icon)
        details=box()
        details.set_spacing(3)
        details.add(label(title,'appname'))
        b.set_name('homeCard')
        caption_name='tag'
        if title=='Storage' and disk_fraction>0.90:caption_name='diskFullLabel'
        elif title=='Storage' and disk_fraction>0.75:caption_name='diskWarnLabel'
        caption_label=label(caption,caption_name)
        details.add(caption_label)
        if title=='System updates':update_captions['label']=caption_label
        if title=='Storage':
            bar_name='diskFull' if disk_fraction>0.90 else 'diskWarn' if disk_fraction>0.75 else 'diskbar'
            details.add(Gtk.ProgressBar(fraction=disk_fraction,name=bar_name))
        line.pack_start(details,True,True,0)
        line.add(label('›','heading'))
        b.add(line)
        b.set_size_request(-1,px(72))
        grid.attach(b,i%2,i//2,1,1)
    def update_home_status(count):
        target=update_captions.get('label')
        if target is not None:
            target.set_text('✓ Up to date' if count<=0 else f'{count} update{"s" if count!=1 else ""} available')
        return False
    _update_status_async(update_home_status)

def _scale_text(value):
    text=f'{float(value):.2f}'.rstrip('0').rstrip('.')
    return text if '.' in text else text+'.0'

def _display_outputs():
    """Parse connected xrandr outputs, modes, active/preferred rates and scale."""
    import re as _re
    raw=call('xrandr','--query')
    outputs=[];current=None
    mode_re=_re.compile(r'^(\d{3,5}x\d{3,5})\s+(.+)$')
    rate_re=_re.compile(r'^(\d{2,3}(?:\.\d+)?)([*+]*)$')
    for line in raw.splitlines():
        stripped=line.strip()
        if not stripped:continue
        if not line[:1].isspace():
            current=None
            parts=stripped.split()
            if len(parts)>=2 and parts[1]=='connected':
                item={'name':parts[0],'primary':len(parts)>2 and parts[2]=='primary',
                      'geometry':None,'rotation':'normal','modes':[],'rates':[],
                      'mode_rates':{},'active_mode':None,'active_rate':None,
                      'preferred_rate':None,'scale':1.0,'x':0,'y':0}
                m=_re.search(r'(\d+)x(\d+)\+(\d+)\+(\d+)',stripped)
                if m:
                    item['geometry']=(int(m.group(1)),int(m.group(2)))
                    item['x'],item['y']=int(m.group(3)),int(m.group(4))
                tail=stripped[m.end():] if m else stripped
                before=tail.split('(',1)[0].split()
                for rot in ('normal','left','inverted','right'):
                    if rot in before:item['rotation']=rot;break
                current=item;outputs.append(item)
            continue
        if current is None:continue
        m=mode_re.match(stripped)
        if not m:continue
        mode=m.group(1)
        if mode not in current['modes']:current['modes'].append(mode)
        rates=current['mode_rates'].setdefault(mode,[])
        for token in m.group(2).split():
            rm=rate_re.match(token)
            if not rm:continue
            rate=float(rm.group(1));flags=rm.group(2)
            if not 20<=rate<=240:continue
            if rate not in rates:rates.append(rate)
            if rate not in current['rates']:current['rates'].append(rate)
            if '*' in flags:
                current['active_mode']=mode;current['active_rate']=rate
            if '+' in flags:current['preferred_rate']=rate
    verbose=call('xrandr','--verbose')
    scales={};name=None
    for line in verbose.splitlines():
        stripped=line.strip()
        if not stripped:continue
        if not line[:1].isspace():
            parts=stripped.split()
            name=parts[0] if len(parts)>=2 and parts[1]=='connected' else None
            continue
        if name and stripped.startswith('Transform:'):
            nums=_re.findall(r'-?\d+(?:\.\d+)?',stripped)
            if len(nums)>=9:
                try:
                    a=float(nums[0]);e=float(nums[4])
                    off=[float(nums[i]) for i in (1,2,3,5,6,7)]
                    if a>0 and abs(a-e)<.002 and all(abs(v)<.002 for v in off):
                        scale=round(1/a,2)
                        if .25<=scale<=4.0:scales[name]=scale
                except (TypeError,ValueError):pass
    for item in outputs:item['scale']=scales.get(item['name'],1.0)
    return outputs

def display_settings():
    """Native display configuration with a 15 second safe revert."""
    outputs=_display_outputs()
    dlg=Gtk.Dialog(title='Display',transient_for=win,modal=True)
    dlg.set_name('displayDialog')
    dlg.set_default_size(ref_px(640),-1)
    dlg.add_buttons('Close',0)
    content=dlg.get_content_area()
    wrapper=box();wrapper.set_border_width(px(16));wrapper.set_spacing(px(10))
    content.add(wrapper)
    if not outputs:
        wrapper.add(label('No connected display was reported by xrandr. The display service may be unavailable.'))
        dlg.show_all()
        dlg.run();dlg.destroy();return
    wrappers=[]
    timers=[None]
    previous_config=[None]
    banner=label('','revertBanner');banner.set_no_show_all(True);banner.hide()
    wrapper.add(banner)
    buttons=Gtk.Box(spacing=px(8))
    apply_btn=button('Apply',lambda:None,'save');apply_btn.set_sensitive(False)
    keep_btn=button('Keep changes',lambda:None,'save');keep_btn.set_no_show_all(True);keep_btn.hide()
    revert_btn=button('Revert now',lambda:None);revert_btn.set_no_show_all(True);revert_btn.hide()
    buttons.add(apply_btn);buttons.pack_end(revert_btn,False,False,0);buttons.pack_end(keep_btn,False,False,0)
    wrapper.add(buttons)
    for out in outputs:
        frame=box(False);frame.set_name('card');frame.set_spacing(px(8))
        frame.add(label(out['name'],'appname'))
        res=Gtk.ComboBoxText()
        modes=list(out['modes'])
        geo=None
        if out['geometry']:
            geo=f"{out['geometry'][0]}x{out['geometry'][1]}"
            if geo not in modes:modes.append(geo)
        for mode in modes:res.append(mode,mode)
        initial=out.get('active_mode') if out.get('active_mode') in modes else (geo if geo in modes else (modes[0] if modes else None))
        if initial:res.set_active_id(initial)
        elif modes:res.set_active(0)
        rate=Gtk.ComboBoxText()
        def update_rates(*_,_res=res,_rate=rate,_out=out):
            mode=_res.get_active_id() or _res.get_active_text() or ''
            rates=_out.get('mode_rates',{}).get(mode) or _out.get('rates') or [60.0]
            _rate.remove_all()
            for r in rates:_rate.append_text(f'{r:.2f}')
            target=_out.get('active_rate') if mode==_out.get('active_mode') else None
            if target is None:target=_out.get('preferred_rate')
            if target is None or all(abs(target-r)>.001 for r in rates):target=rates[0]
            wanted=f'{target:.2f}'
            model=_rate.get_model()
            for idx,row in enumerate(model):
                if row[0]==wanted:_rate.set_active(idx);break
            else:_rate.set_active(0)
        update_rates();res.connect('changed',update_rates)
        rot=Gtk.ComboBoxText()
        for value,title in [('normal','Normal'),('left','90° left'),('right','90° right'),('inverted','180°')]:
            rot.append(value,title)
        rot.set_active_id(out['rotation'])
        scale_btn=Gtk.ComboBoxText()
        scale_values=['1.0','1.25','1.5','1.75','2.0']
        current_scale=_scale_text(out.get('scale',1.0))
        if current_scale not in scale_values:scale_values.append(current_scale)
        for value in scale_values:scale_btn.append_text(value)
        scale_btn.set_active(scale_values.index(current_scale))
        pos_x=Gtk.SpinButton.new_with_range(0,16384,1);pos_x.set_value(out['x'])
        pos_y=Gtk.SpinButton.new_with_range(0,16384,1);pos_y.set_value(out['y'])
        for title,ctrl in [('Resolution',res),('Refresh',rate),('Rotation',rot),('Scale',scale_btn),('X',pos_x),('Y',pos_y)]:
            row=Gtk.Box(spacing=px(8));lbl=Gtk.Label(label=title,xalign=0,name='muted');lbl.set_size_request(px(86),-1)
            row.pack_start(lbl,False,False,0);ctrl.set_hexpand(True);row.add(ctrl);frame.add(row)
        wrappers.append((out,res,rate,rot,scale_btn,pos_x,pos_y))
        wrapper.add(frame)
    # Transparency / glass blur (defect 13): Display ke andar hi —
    # wahi keys jo Appearance sliders use kartay hain ('glass' 30-95,
    # default 70 = demo outer 0.40; 'glass_blur' 0-20, default 17).
    # Live-apply + saved hota hai ui.change se; text readability ke
    # liye maximized/app paint floors midnight.py mein rehtay hain.
    glass_frame=box();glass_frame.set_name('card');glass_frame.set_spacing(px(8))
    glass_frame.add(label('Glass','appname'))
    def _glass_slider(title,key,low,high):
        row=Gtk.Box(spacing=px(8))
        row.add(Gtk.Label(label=title,xalign=0,name='muted'))
        scale=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,low,high,1)
        scale.set_draw_value(False)
        scale.set_value(ui.options.get(key,70 if key=='glass' else 17))
        scale.set_hexpand(True)
        value=Gtk.Label(label=str(int(scale.get_value()))+('%' if key=='glass' else ''))
        def changed(w):
            value.set_text(str(int(w.get_value()))+('%' if key=='glass' else ''))
            ui.debounce('glass-'+key,100,
                        lambda v=int(w.get_value()):ui.change(key,v))
        scale.connect('value-changed',changed)
        row.pack_start(scale,True,True,0)
        row.add(value)
        glass_frame.pack_start(row,True,True,0)
    _glass_slider('Transparency','glass',30,95)
    _glass_slider('Glass blur','glass_blur',0,20)
    wrapper.add(glass_frame)
    note=label('Changes are applied only through xrandr and automatically revert after 15 seconds unless you keep them.','tag')
    wrapper.add(note)
    def command_for(out,res,rate,rot,scale_btn,pos_x,pos_y):
        width,height=(res.get_active_text() or '').split('x') if res.get_active_text() else ('', '')
        if not width.isdigit() or not height.isdigit():return None
        args=['xrandr','--output',out['name'],'--mode',f'{width}x{height}']
        if rate.get_active_text():
            args+=['--rate',rate.get_active_text()]
        args+=['--rotate',rot.get_active_id() or 'normal']
        args+=['--scale',scale_btn.get_active_text() or '1.0']
        args+=['--pos',f'{int(pos_x.get_value())}x{int(pos_y.get_value())}']
        return args
    def revert_all():
        for t in timers:
            if t:
                try:GLib.source_remove(t)
                except Exception:pass
        timers[0]=None
        prev=previous_config[0]
        if prev:
            for args in prev:
                try:subprocess.run(args,capture_output=True,timeout=4)
                except Exception:pass
            previous_config[0]=None
    def stop_timer(*_):
        if timers[0]:
            try:GLib.source_remove(timers[0])
            except Exception:pass
        timers[0]=None
    def keep(*_):
        stop_timer();previous_config[0]=None
        banner.hide();keep_btn.hide();revert_btn.hide();apply_btn.set_sensitive(True)
    def revert_clicked(*_):
        revert_all()
        banner.set_text('Reverted to the previous display configuration.');banner.show()
        keep_btn.hide();revert_btn.hide();apply_btn.set_sensitive(True)
    def apply(*_):
        original=_display_outputs()
        prev_cmds=[]
        for out in original:
            mode=out.get('active_mode')
            if not mode and out['geometry']:
                mode=f"{out['geometry'][0]}x{out['geometry'][1]}"
            if mode:
                args=['xrandr','--output',out['name'],'--mode',mode]
                if out.get('active_rate'):
                    args+=['--rate',f"{out['active_rate']:.2f}"]
                args+=['--rotate',out.get('rotation') or 'normal',
                       '--scale',_scale_text(out.get('scale',1.0)),
                       '--pos',f"{out.get('x',0)}x{out.get('y',0)}"]
                prev_cmds.append(args)
        commands=[]
        for out,res,rate,rot,scale_btn,pos_x,pos_y in wrappers:
            cmd=command_for(out,res,rate,rot,scale_btn,pos_x,pos_y)
            if cmd:commands.append(cmd)
        failed=None
        for cmd in commands:
            if not shutil.which('xrandr'):
                failed='xrandr is not installed.';break
            try:
                result=subprocess.run(cmd,capture_output=True,text=True,timeout=6)
            except (OSError,subprocess.TimeoutExpired) as exc:
                failed=str(exc);break
            if result.returncode!=0:
                failed=(result.stderr or result.stdout or 'xrandr rejected the configuration').strip();break
        if failed:
            for cmd in prev_cmds:
                try:subprocess.run(cmd,capture_output=True,timeout=4)
                except Exception:pass
            banner.set_text('Display change failed: '+failed);banner.show();return
        previous_config[0]=prev_cmds
        apply_btn.set_sensitive(False);keep_btn.show();revert_btn.show()
        remaining=[15]
        def tick():
            remaining[0]-=1
            if remaining[0]<=0:
                revert_all()
                banner.set_text('No confirmation received; previous display restored.');banner.show()
                keep_btn.hide();revert_btn.hide();apply_btn.set_sensitive(True)
                return False
            banner.set_text(f'Keep this display setting? Reverting in {remaining[0]}s.')
            banner.show()
            return True
        banner.set_text('Apply complete. Keep this display setting? Reverting in 15s.')
        banner.set_no_show_all(False);banner.show_all()
        timers[0]=GLib.timeout_add_seconds(1,tick)
    apply_btn.connect('clicked',apply)
    keep_btn.connect('clicked',keep)
    revert_btn.connect('clicked',revert_clicked)
    display_closed=[False]
    def close_display(*_):
        if display_closed[0]:return
        display_closed[0]=True
        if previous_config[0]:revert_all()
        else:stop_timer()
        dlg.destroy()
    dlg.connect('response',close_display)
    dlg.connect('delete-event',lambda *_:(close_display(),True)[1])
    dlg.show_all();banner.hide();keep_btn.hide();revert_btn.hide()
    dlg.run()

def system():
    card('SadiqueOS '+ui.os_version()+'    •    '+os.uname().machine+'    •    Linux '+os.uname().release,ui.icon('logo',42))
    idle_label=label('Idle performance: not measured yet')
    def measure_idle():
        import threading
        idle_label.set_text('Measuring idle performance (2 seconds)…')
        def work():
            try:summary=tools.idle_summary(tools.idle_performance(2.0))
            except Exception as exc:summary='Idle measure failed: '+str(exc)
            GLib.idle_add(idle_label.set_text,summary)
        threading.Thread(target=work,daemon=True).start()
    idle_row=box(False);idle_row.set_name('card')
    idle_row.pack_start(idle_label,True,True,0)
    idle_row.add(button('Measure',measure_idle))
    page.add(idle_row)
    card(f'Display    {screen.width} × {screen.height}',button('Configure',display_settings))
    card('Sound',button('Mixer',lambda:launch('xterm','-e','alsamixer')))
    toggle('System sounds','system_sounds','Login, logout, device, notification aur error ki awaz')
    slider('System sound volume','system_sound_volume',0,100)
    card('Processes and memory',button('Task Manager',lambda:launch('sadique-center','Tasks')))
    device_label=label('Devices: checking storage and hardware…')
    def refresh_devices():
        import threading
        def work():
            disk=shutil.disk_usage('/')
            used=disk.used/10**9
            total=disk.total/10**9
            usb='USB data available' if shutil.which('lsusb') else 'USB status unavailable'
            text=f'Device storage: {used:.1f} GB used of {total:.1f} GB  •  {usb}'
            GLib.idle_add(device_label.set_text,text)
        threading.Thread(target=work,daemon=True).start()
    device_row=box(False);device_row.set_name('card')
    device_row.pack_start(device_label,True,True,0)
    device_row.add(button('Review',lambda:launch('xterm','-hold','-e','sh','-c','lsblk -o NAME,SIZE,FSTYPE,FSVER,MODEL,MOUNTPOINTS; echo; if command -v smartctl >/dev/null; then sudo smartctl -H /dev/sda 2>&1; fi')))
    device_row.add(button('Refresh',refresh_devices))
    page.add(device_row);refresh_devices()
    card('Power',button('Options',lambda:launch('sadique-center','Power')))
    card('Disk setup',button('Review disks',lambda:launch('sadique-installer')))
    # Default apps (defect 13 essentials): Gio se asal MIME handlers,
    # set_as_default_for_type user mimeapps mein save karta hai.
    def _default_row(title,mime):
        row=box(False);row.set_name('card')
        row.add(label(title))
        combo=Gtk.ComboBoxText()
        try:
            apps=Gio.AppInfo.get_all()
            handlers=[]
            for app in apps:
                try:
                    if app.supports_mime_type(mime):
                        handlers.append(app)
                except Exception:
                    pass
            handlers.sort(key=lambda a:a.get_display_name())
            current=Gio.AppInfo.get_default_for_type(mime,False)
            seen=set()
            for app in handlers:
                app_id=app.get_id()
                if not app_id or app_id in seen:continue
                seen.add(app_id)
                combo.append(app_id,app.get_display_name())
            if current is not None and current.get_id() in seen:
                combo.set_active_id(current.get_id())
            # Current default list mein na ho to pehli app selected
            # MAT dikhao: woh default nahi hai, aur usi ko chunne
            # par 'changed' fire hi nahi hota tha, yani woh app
            # default ban hi nahi sakti thi. Khaali selection par
            # har asal chunao changed deta hai.
            status=label('','tag')
            def _apply(_c=None,app_id=None):
                chosen=combo.get_active_id() or app_id
                app=next((a for a in handlers if a.get_id()==chosen),None)
                if app is None:return
                try:
                    app.set_as_default_for_type(mime)
                    # Save prove karo: default dobara parh kar wahi
                    # app aye to hi 'set' kaho, warna khamosh fail
                    # user ko dhoka deta tha ke default badal gaya.
                    now=Gio.AppInfo.get_default_for_type(mime,False)
                    ok=now is not None and now.get_id()==chosen
                except Exception:
                    ok=False
                status.set_text('Default set to '+app.get_display_name()
                                if ok else
                                'Could not set default — try again')
            combo.connect('changed',_apply)
            if not seen:
                combo.append('none','No apps found')
                combo.set_active_id('none')
                combo.set_sensitive(False)
        except Exception:
            status=label('','tag')
            combo.append('none','No apps found')
            combo.set_active_id('none')
            combo.set_sensitive(False)
        row.pack_start(combo,True,True,0)
        row.add(status)
        page.add(row)
    _default_row('Default browser','text/html')
    _default_row('Default text editor','text/plain')
    _default_row('Default image viewer','image/png')
    _default_row('Default PDF viewer','application/pdf')
    _default_row('Default video player','video/mp4')
    _default_row('Default music player','audio/mpeg')

def network():
    import threading
    addresses=label('Reading network interfaces…')
    page.add(addresses)
    def query():
        result=call('ip','-brief','address')
        GLib.idle_add(addresses.set_text,result or 'No network interfaces found.')
    threading.Thread(target=query,daemon=True).start()
    card('Wi-Fi and wired connections',button('Manage',lambda:launch('xterm','-e','nmtui')))

def updates():
    icon=ui.icon('update',ref_px(118));icon.set_halign(Gtk.Align.CENTER);page.add(icon)
    result=Gtk.Label(label='You\u2019re up to date',name='result',halign=Gtk.Align.CENTER)
    page.add(result)
    def show_update_status(count):
        if count>0:
            result.set_text(f'{count} update{"s" if count!=1 else ""} available')
        else:
            result.set_text('You\u2019re up to date')
        return False
    _update_status_async(show_update_status)
    check=button('Check for updates',lambda:launch('xterm','-hold','-e','sh','-c','sudo apt-get update && apt list --upgradable'),'save')
    check.set_halign(Gtk.Align.CENTER);check.set_size_request(ref_px(270),ref_px(50))
    page.add(check)
    card2('Automatic updates','Not enabled in this build — use Check for updates to install updates manually.',Gtk.Label(label='Off',name='muted'),'preferences-system')
    # Alag app update (signed feed): har software apna version rakhta
    # hai, update bina poori OS/ISO ke hota hai.  Chup chaap nahi:
    # naam, naya version aur size dikhta hai, user haan kare to hi
    # download/install hota hai.  Signature/hash ghalat ho to helper
    # reject kar deta hai aur purana version chalta rehta hai.
    app_label=label('App updates: not checked yet')
    app_list=box();app_list.set_spacing(px(9))
    def show_app_updates(rows,status_rows):
        for child in app_list.get_children():app_list.remove(child)
        if not rows:
            app_label.set_text('App updates: saaray software up to date hain')
        else:
            app_label.set_text(f'App updates: {len(rows)} available')
            for row in rows:
                def install_app(row=row):
                    if confirm(f"{row['name']} {row['installed']} -> "
                               f"{row['version']} ({row['size_text']}) "
                               'update karun? Purana version rollback '
                               'ke liye rakha jayega.'):
                        launch('xterm','-hold','-e','sudo',
                               'sadique-appupdate','install',row['id'],
                               '--yes')
                card_row=box(False);card_row.set_name('card')
                card_row.set_spacing(px(16))
                col=box();col.set_spacing(2)
                col.set_valign(Gtk.Align.CENTER)
                col.add(label(row['name'],'appname'))
                col.add(label(f"{row['installed']} -> {row['version']} "
                              f"· {row['size_text']}"
                              +(f" · {row['notes']}" if row.get('notes')
                                else ''),'tag'))
                card_row.pack_start(col,True,True,0)
                card_row.add(button('Update',install_app,'save'))
                app_list.add(card_row)
        for row in status_rows:
            if row.get('can_rollback'):
                def rollback_app(row=row):
                    if confirm(f"{row['name']} wapas "
                               f"{row['previous']} par le jaun?"):
                        launch('xterm','-hold','-e','sudo',
                               'sadique-appupdate','rollback',row['id'])
                card_row=box(False);card_row.set_name('card')
                card_row.set_spacing(px(16))
                card_row.pack_start(
                    label(f"{row['name']} {row['version']} "
                          f"(purana {row['previous']} rakha hai)"),
                    True,True,0)
                card_row.add(button('Rollback',rollback_app))
                app_list.add(card_row)
        app_list.show_all()
        return False
    def check_app_updates():
        import threading
        if not shutil.which('sadique-appupdate'):
            app_label.set_text('App updates: helper abhi installed nahi')
            return
        app_label.set_text('App updates: signed feed check ho rahi hai…')
        def work():
            def run(*argv):
                try:
                    done=subprocess.run(argv,capture_output=True,
                                        text=True,timeout=60)
                    return done.stdout.strip(),done.stderr.strip()
                except (OSError,subprocess.TimeoutExpired):
                    return '',''
            out,err=run('sadique-appupdate','--json','check')
            status_out,_=run('sadique-appupdate','--json','status')
            try:
                rows=json.loads(out or '[]')
                status_rows=json.loads(status_out or '[]')
            except ValueError:
                rows,status_rows=[],[]
                GLib.idle_add(app_label.set_text,
                              'App updates: '+(err or 'feed check fail'))
                return
            if err and not rows:
                GLib.idle_add(app_label.set_text,'App updates: '+err)
                return
            GLib.idle_add(show_app_updates,rows,status_rows)
        threading.Thread(target=work,daemon=True).start()
    app_row=box(False);app_row.set_name('card');app_row.set_spacing(px(16))
    app_row.pack_start(app_label,True,True,0)
    app_row.add(button('Check app updates',check_app_updates,'save'))
    page.add(app_row);page.add(app_list)
    # Snapshot before updating + rollback plan.  The helper is honest
    # about ext4 (restore point) vs btrfs (bootable snapshot); full OS
    # rollback is a live-USB reinstall.
    snap_label=label('Restore points: checking…')
    def refresh_snapshots():
        import threading
        def work():
            text='Restore points: helper not installed yet'
            if shutil.which('sadique-snapshot'):
                try:
                    data=json.loads(call('sadique-snapshot','list') or '{}')
                    cap=data.get('capability',{}).get('label','')
                    items=data.get('snapshots',[])
                    text=('Restore points: %d · %s'%(len(items),cap)
                          +(' · latest '+items[0]['name'] if items else ''))
                except Exception:
                    text='Restore points: could not read list'
            GLib.idle_add(snap_label.set_text,text)
        threading.Thread(target=work,daemon=True).start()
    snap_row=box(False);snap_row.set_name('card')
    snap_row.pack_start(snap_label,True,True,0)
    def create_restore_point():
        if confirm('Create a restore point before updating?'):
            launch('xterm','-hold','-e','sh','-c','sudo sadique-snapshot create "Before update"')
    def rollback_restore_point():
        if confirm('Start restore-point rollback? A reboot or live-USB step may be required.'):
            launch('xterm','-hold','-e','sh','-c','sadique-snapshot list; echo; printf "Restore point name: "; read name; sudo sadique-snapshot rollback "$name"')
    snap_row.add(button('Create before update',create_restore_point))
    snap_row.add(button('Rollback…',rollback_restore_point))
    snap_row.add(button('Refresh',refresh_snapshots))
    page.add(snap_row)
    refresh_snapshots()
    # Firmware updates via fwupd/LVFS: check first, install only after
    # the user confirms (some updates stage for next reboot).
    fw_label=label('Firmware: not checked yet')
    def check_firmware():
        import threading
        if not shutil.which('fwupdmgr'):
            fw_label.set_text('Firmware: fwupd is not installed yet')
            return
        fw_label.set_text('Firmware: checking LVFS…')
        def work():
            call('fwupdmgr','refresh')
            count,names=tools.firmware_updates_from_json(
                call('fwupdmgr','get-updates','--json'))
            text=('Firmware: %d update(s) available — %s'
                  %(count,', '.join(names)) if count else
                  'Firmware: up to date (or no LVFS devices found)')
            GLib.idle_add(fw_label.set_text,text)
        threading.Thread(target=work,daemon=True).start()
    def install_firmware():
        if confirm('Download and install firmware updates now? '
                   'Keep the charger connected; some updates apply '
                   'at next restart.'):
            launch('xterm','-hold','-e','sh','-c','sudo fwupdmgr update')
    fw_row=box(False);fw_row.set_name('card')
    fw_row.pack_start(fw_label,True,True,0)
    fw_row.add(button('Check firmware',check_firmware))
    fw_row.add(button('Install firmware',install_firmware))
    page.add(fw_row)
    for title,sub,glyph,fn in [
        ('Driver updates','Get the latest drivers for your hardware','computer',lambda:launch('xterm','-hold','-e','sh','-c','ubuntu-drivers devices 2>/dev/null || echo No driver tool found')),
        ('Update history','View installed updates and changes','document-open-recent',lambda:launch('xterm','-hold','-e','tail','-80','/var/log/apt/history.log')),
        ('Recovery','Reset, go back, or use advanced startup','view-refresh',lambda:show('System'))]:
        b=Gtk.Button(name='card');b.connect('clicked',lambda _,f=fn:f())
        line=box(False);line.set_spacing(px(16))
        line.add(ui.symbol(glyph,px(26)))
        col=box();col.set_spacing(0);col.set_valign(Gtk.Align.CENTER)
        col.add(label(title,'appname'));col.add(label(sub,'tag'))
        line.pack_start(col,True,True,0);line.add(label('›','heading'))
        b.add(line);page.add(b)

BACKEND_ICONS={'firefox':('firefox','org.mozilla.firefox','firefox-esr'),
 'vlc':('vlc','org.videolan.VLC'),'gimp':('gimp','org.gimp.GIMP','gimp-2.10'),
 'libreoffice':('libreoffice-main','libreoffice-startcenter','libreoffice'),
 'inkscape':('inkscape','org.inkscape.Inkscape'),'onboard':('onboard',),
 'audacity':('audacity','org.audacityteam.Audacity'),
 'thunderbird':('thunderbird','org.mozilla.Thunderbird'),
 'galculator':('galculator','accessories-calculator','gnome-calculator','org.gnome.Calculator')}
def backend_icon(pkg,fallback,size):
    """Real app icon from the backend: system icon theme first, then the
    AppStream icon cache (apt DEP-11 data), then the app's .desktop Icon=.
    The bundled SadiqueOS/Colloid SVG is only a fallback when nothing is found."""
    names=list(BACKEND_ICONS.get(pkg,(pkg,)))
    try:
        theme=Gtk.IconTheme.get_default()
        for name in names:
            info=theme.lookup_icon(name,size*2,Gtk.IconLookupFlags.FORCE_SIZE)
            if info:
                pix=info.load_icon()
                if pix:
                    image=Gtk.Image.new_from_pixbuf(ui.trim_center_pixbuf(pix,size))
                    image.set_pixel_size(size);return image
    except Exception:pass
    for root in ('/var/lib/app-info/icons','/usr/share/app-info/icons',
                 str(Path.home()/'.cache/app-info/icons')):
        base=Path(root)
        if not base.is_dir():continue
        for name in names:
            for hit in sorted(base.glob('*/*/'+name+'.*')):
                try:
                    pix=GdkPixbuf.Pixbuf.new_from_file_at_scale(str(hit),size*2,size*2,True)
                    image=Gtk.Image.new_from_pixbuf(ui.trim_center_pixbuf(pix,size))
                    image.set_pixel_size(size);return image
                except Exception:pass
    for folder in ('/usr/share/applications','/var/lib/snapd/desktop/applications',
                   str(Path.home()/'.local/share/applications')):
        for name in names:
            entry=Path(folder)/(name+'.desktop')
            if not entry.is_file():continue
            for row in entry.read_text(errors='ignore').splitlines():
                if row.startswith('Icon='):
                    value=row[5:].strip()
                    if '/' in value and Path(value).is_file():
                        try:
                            pix=GdkPixbuf.Pixbuf.new_from_file_at_scale(value,size*2,size*2,True)
                            image=Gtk.Image.new_from_pixbuf(ui.trim_center_pixbuf(pix,size))
                            image.set_pixel_size(size);return image
                        except Exception:pass
                    elif value:
                        try:
                            info=Gtk.IconTheme.get_default().lookup_icon(value,size*2,Gtk.IconLookupFlags.FORCE_SIZE)
                            if info and info.load_icon():
                                image=Gtk.Image.new_from_pixbuf(ui.trim_center_pixbuf(info.load_icon(),size))
                                image.set_pixel_size(size);return image
                        except Exception:pass
    return ui.icon(fallback,size)

def store():
    import threading
    catalog=[('Firefox','A fast, private web browser','firefox','firefox'),
             ('VLC','Play almost any media','vlc','vlc'),('GIMP','Powerful image editing','gimp','gimp'),
             ('LibreOffice','A complete office suite','libreoffice','libreoffice'),
             ('Inkscape','Vector graphics','inkscape','inkscape'),('Onboard','Keyboard','onboard','onboard'),
             ('Audacity','Sound editor','audacity','audacity'),('Thunderbird','Email','thunderbird','thunderbird'),
             ('Calculator','Calculations','galculator','galculator')]
    groups={'Internet':{'firefox','thunderbird'},'Creative':{'gimp','inkscape','audacity'},
            'Office':{'libreoffice','galculator'},'Media':{'vlc','audacity'},'Accessibility':{'onboard'}}
    compact=screen.height<900
    style=Gtk.CssProvider()
    style.load_from_data(b'''
    #market {border:1px solid #3d6db3;border-radius:24px;padding:8px 9px 10px;background:linear-gradient(155deg,rgba(43,74,143,.62),rgba(13,25,65,.72) 55%,rgba(20,32,84,.66));box-shadow:inset 0 2px 0 rgba(190,240,255,.38),inset 0 14px 24px rgba(90,170,255,.13),inset 0 -16px 24px rgba(0,8,36,.42),inset 2px 0 12px rgba(90,170,255,.08),inset -2px 0 12px rgba(0,8,36,.28),0 8px 20px rgba(0,8,36,.42),0 0 14px rgba(0,180,255,.10);}
    #market #tag {font-size:.88em;color:#d5e4ff;}
    #market #save, #creative #save {border-radius:999px;padding:5px 18px;background:linear-gradient(160deg,#19c8ef,#0098d8 55%,#0878c8);border:1px solid #7ff4ff;box-shadow:inset 0 2px 0 rgba(230,255,255,.75),inset 0 10px 16px rgba(160,245,255,.35),inset 0 -10px 16px rgba(0,60,140,.38),0 6px 16px rgba(0,150,230,.30);}
    #market #save:hover, #creative #save:hover {background:linear-gradient(160deg,#3edcff,#00a9e8 55%,#0a88d8);}
    #market #save:active, #creative #save:active {box-shadow:inset 0 4px 14px rgba(0,50,120,.55),inset 0 -2px 0 rgba(200,250,255,.45);}
    #market #save:disabled {background:#24375a;box-shadow:none;}
    #creative {border:1px solid #7a5ce0;padding:18px 52px;background-position:center 20%;border-radius:26px;box-shadow:inset 0 2px 0 rgba(220,200,255,.45),inset 0 18px 30px rgba(140,90,255,.16),inset 0 -20px 30px rgba(20,0,70,.42),0 8px 22px rgba(30,0,90,.40),0 0 18px rgba(130,80,255,.18);}
    #creative #hero {font-size:3.18em;font-weight:500;}
    #market #caption {font-size:1.42em;font-weight:500;}
    #side button {font-size:1.22em;border-radius:16px;}
    #side button#selected {box-shadow:inset 0 2px 0 rgba(230,255,255,.80),inset 0 12px 18px rgba(160,245,255,.32),inset 0 -12px 18px rgba(0,70,150,.36),0 6px 16px rgba(0,180,240,.28);}
    #side #badge {padding:1px 9px;font-size:.92em;box-shadow:inset 0 1px 0 rgba(230,255,255,.7),inset 0 -6px 10px rgba(0,70,150,.35),0 4px 10px rgba(0,180,240,.30);}
    headerbar entry {border-radius:999px;padding:7px 20px;background:linear-gradient(160deg,rgba(43,74,143,.55),rgba(10,20,56,.68));border:1px solid #3d6db3;box-shadow:inset 0 2px 0 rgba(190,240,255,.30),inset 0 -10px 16px rgba(0,8,36,.35),0 4px 12px rgba(0,8,36,.30);}
    headerbar entry placeholder {color:#e8f2ff;opacity:1;}
    '''+(b'''
    #market {padding:6px;}
    #market #caption {font-size:1.12em;}
    #creative {padding:12px 24px;}
    #creative #hero {font-size:2.15em;}
    ''' if compact else b'').replace(b'#0098d8',ui._shade(ui.accent_color(),0.82).encode()).replace(b'#19c8ef',ui.accent_color().encode()))
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),style,675)
    search=Gtk.SearchEntry(placeholder_text='Search apps, tools, and more',width_chars=54)
    if mode=='Store':
        head.set_custom_title(search)
        head.set_size_request(-1,px(57))
        search.set_size_request(px(474),ref_px(42))
    else:page.add(search)
    hero=box()
    hero.set_name('creative')
    hero.set_size_request(-1,ref_px(186 if compact else 198))
    hero.set_spacing(px(7 if compact else 11))
    hero_title=label('Creative tools','hero')
    hero_title.set_margin_top(px(7 if compact else 12))
    hero.add(hero_title)
    hero.add(label('Design, create, and bring your\nideas to life with powerful apps.'))
    explore=button('Explore',lambda:(categories.set_active(1),filter_apps('Categories')),'save')
    explore.set_size_request(px(116),px(37))
    explore.set_halign(Gtk.Align.START)
    hero.add(explore)
    page.add(hero)
    group=label('Essential apps','heading')
    group.set_margin_top(ref_px(12))
    page.add(group)
    categories=Gtk.ComboBoxText()
    for name in groups:categories.append_text(name)
    categories.set_active(0)
    categories.set_no_show_all(True)
    page.add(categories)
    grid=Gtk.Grid(column_homogeneous=True,column_spacing=ref_px(11),row_spacing=ref_px(24))
    page.add(grid)
    buttons={}
    panels=[]
    installed=set()
    active=['Discover']
    def store_columns():
        width=screen.width
        return 2 if width<1100 else 3 if width<1500 else 4
    def filter_apps(which):
        active[0]=which
        columns=store_columns()
        query=search.get_text().casefold().strip()
        n=0
        for title,pkg,panel in panels:
            show_it=query in (title+' '+pkg).casefold() and (which=='Discover' or which=='Installed' and pkg in installed or which=='Categories' and pkg in groups[categories.get_active_text()])
            panel.set_visible(show_it)
            if show_it:
                grid.child_set_property(panel,'left-attach',n%columns)
                grid.child_set_property(panel,'top-attach',n//columns)
                n+=1
        categories.set_visible(which=='Categories')
        hero.set_visible(which=='Discover' and not query)
        group.set_text(('Essential apps' if which=='Discover' else which) if n else 'No matching applications')
        for key,b in tabs.items():b.set_name('selected' if which==key else 'section')
    categories.connect('changed',lambda _:filter_apps('Categories'))
    tabs={}
    update_badge=None
    if mode=='Store':
        nav=box()
        nav.set_name('side')
        nav.set_size_request(ref_px(279),-1)
        nav.set_spacing(px(9))
        root.set_border_width(0);root.set_spacing(0)
        page_view.set_margin_start(px(15));page_view.set_margin_end(px(11))
        page_view.set_margin_top(px(11));page_view.set_margin_bottom(px(11))
        for title,art in [('Discover','non-starred'),('Categories','view-app-grid'),('Installed','folder-download'),('Updates','view-refresh')]:
            btn=button('',lambda t=title:launch('sadique-center','Updates') if t=='Updates' else filter_apps(t))
            btn.set_size_request(-1,ref_px(59))
            if btn.get_child():btn.remove(btn.get_child())
            line=Gtk.Box(spacing=px(12))
            line.add(ui.symbol(art,px(23)))
            line.pack_start(Gtk.Label(label=title,xalign=0),False,False,0)
            if title=='Updates':
                # Real count only: stays hidden until apt reports one.
                update_badge=Gtk.Label(label='',name='badge')
                update_badge.set_size_request(ref_px(38),ref_px(30));update_badge.set_valign(Gtk.Align.CENTER)
                update_badge.set_no_show_all(True)
                update_badge.hide()
                line.add(update_badge)
            line.pack_start(Gtk.Box(),True,True,0)
            btn.add(line)
            nav.add(btn)
            tabs[title]=btn
        root.pack_start(nav,False,True,0)
        root.reorder_child(nav,0)
    for i,(title,description,pkg,icon) in enumerate(catalog):
        panel=box()
        panel.set_name('market')
        panel.set_spacing(px(3 if compact else 4))
        panel.set_size_request(-1,ref_px(170 if compact else 184))
        app_icon=backend_icon(pkg,icon,ref_px(70 if compact else 74));app_icon.set_halign(Gtk.Align.CENTER);panel.add(app_icon)
        panel.add(Gtk.Label(label=title,name='caption'))
        desc_label=Gtk.Label(label=description,name='tag',wrap=True,justify=Gtk.Justification.CENTER,max_width_chars=32);panel.add(desc_label)
        def install(p=pkg):
            note='Live session changes are temporary. ' if 'boot=casper' in Path('/proc/cmdline').read_text() else ''
            if p in ('firefox','thunderbird'):note+='Ubuntu may require Snap support. '
            if confirm(note+'Review installation of '+p+' in the terminal?'):
                launch('xterm','-hold','-e','sh','-c','sudo apt-get update && sudo apt-get install "$1"','store',p)
        buttons[pkg]=button('Install',install,'save')
        buttons[pkg].set_size_request(ref_px(125),ref_px(42))
        buttons[pkg].set_halign(Gtk.Align.CENTER)
        panel.pack_end(buttons[pkg],False,False,px(4))
        panels.append((title+' '+description,pkg,panel))
        grid.attach(panel,i%store_columns(),i//store_columns(),1,1)
    search.connect('changed',lambda _:ui.debounce(
        'store-search',120,lambda:filter_apps(active[0])))
    if mode=='Store':
        global store_controls
        store_controls=(search,panels,buttons,tabs,categories,explore)
        tabs['Discover'].grab_focus()
        if len(sys.argv)>2:GLib.idle_add(lambda:search.set_text(sys.argv[2]))
    def refresh():
        packages=call('dpkg-query','-W','-f=${Package} ${Status}\n',*buttons.keys())
        if update_badge is not None:
            # Cached package lists only; never run apt-get update or sudo here.
            listing=call('apt','list','--upgradable')
            count=sum(1 for row in listing.splitlines() if '[upgradable from' in row)
            def show_badge():
                if count>0:
                    update_badge.set_text(str(count) if count<100 else '99+')
                    update_badge.set_tooltip_text(f'{count} package update{"s" if count!=1 else ""} available')
                    update_badge.show()
                else:
                    update_badge.hide()
                return False
            GLib.idle_add(show_badge)
        def ready():
            for pkg,b in buttons.items():
                if b.get_parent() and pkg+' install ok installed' in packages:
                    installed.add(pkg)
                    b.set_label('Installed')
                    b.set_sensitive(False)
            if grid.get_visible():filter_apps(active[0])
            return False
        GLib.idle_add(ready)
    threading.Thread(target=refresh,daemon=True).start()

def bluetooth():
    card('Bluetooth devices',button('Manage',lambda:launch('xterm','-hold','-e','bluetoothctl')) if shutil.which('bluetoothctl') else label('Service unavailable'))
    card('Wireless adapters',button('Show status',lambda:launch('xterm','-hold','-e','rfkill','list')))

def _run_passwd(current,new):
    """passwd ko pty se chalao; password kahin likha/log nahi
    hota.  (ok, message) wapas.  Prompt ki tartib: current,
    new, retype — output mein 'password' aane par agli value."""
    import pty, select, time
    values=[current,new,new]
    master,slave=pty.openpty()
    try:
        proc=subprocess.Popen(['passwd'],stdin=slave,stdout=slave,
                              stderr=slave,close_fds=True)
    except OSError as error:
        os.close(master);os.close(slave)
        return False,'passwd chal nahi saka: '+str(error)
    os.close(slave)
    sent=0;output=b'';deadline=time.time()+25
    try:
        while time.time()<deadline:
            if proc.poll() is not None:
                break
            ready,_,_=select.select([master],[],[],0.25)
            if not ready:
                continue
            try:
                chunk=os.read(master,4096)
            except OSError:
                break
            if not chunk:
                break
            output+=chunk
            low=output.lower()
            # Har prompt par aik value: prompts gin kar bhejo.
            prompts=low.count(b'password')
            while sent<min(prompts,len(values)):
                os.write(master,(values[sent]+'\n').encode())
                sent+=1
        if proc.poll() is None:
            proc.kill();proc.wait()
            return False,'Waqt khatam ho gaya, password nahi badla.'
        if proc.returncode==0:
            return True,'Password badal gaya.'
        return False,('Password nahi badla. Current password aur '
                      'naya password dobara check karo.')
    finally:
        try:os.close(master)
        except OSError:pass

def change_password_dialog():
    """Native themed dialog, har field par show-password.
    Terminal wala raasta fallback button mein rehta hai."""
    dialog=Gtk.Window(title='Change password',name='sadiqueDialog',
                      modal=True,decorated=False,resizable=False,
                      transient_for=win)
    dialog.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
    ui.shape_popup(dialog)
    shell=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(12),
                  border_width=ref_px(22))
    dialog.add(shell)
    shell.add(label('Change password','heading'))
    fields={}
    for key,title in (('current','Current password'),
                      ('new','New password (at least 10 characters)'),
                      ('repeat','Confirm new password')):
        shell.add(label(title,'tag'))
        entry=Gtk.Entry(visibility=False)
        fields[key]=entry
        shell.add(ui.password_row(entry,'password'))
    status=label('','tag');status.set_line_wrap(True);shell.add(status)
    row=Gtk.Box(spacing=ref_px(12));row.set_halign(Gtk.Align.END)
    shell.add(row)
    def finish(ok,message):
        status.set_text(message)
        for entry in fields.values():entry.set_text('')
        if ok:
            GLib.timeout_add(900,dialog.destroy)
    def submit(_w=None):
        current=fields['current'].get_text()
        new=fields['new'].get_text()
        if len(new)<10:
            status.set_text('Naya password kam az kam 10 characters ka ho.')
            return
        if new!=fields['repeat'].get_text():
            status.set_text('Naya password dono jagah aik jaisa nahi hai.')
            return
        status.set_text('Password badla ja raha hai…')
        import threading
        def work():
            ok,message=_run_passwd(current,new)
            GLib.idle_add(lambda:(finish(ok,message),False)[1])
        threading.Thread(target=work,daemon=True).start()
    cancel=button('Cancel',lambda:dialog.destroy(),'theme')
    fallback=button('Terminal se karo',
                    lambda:(dialog.destroy(),
                            launch('xterm','-hold','-e','passwd')),'theme')
    save=button('Change password',submit,'save')
    for btn in (fallback,cancel,save):row.add(btn)
    dialog.connect('key-press-event',
        lambda _w,e:dialog.destroy() if e.keyval==Gdk.KEY_Escape else False)
    dialog.show_all()
    fields['current'].grab_focus()

def accounts():
    card('Signed in as   '+getpass.getuser(),ui.symbol('avatar-default',38))
    if 'boot=casper' not in Path('/proc/cmdline').read_text():
        card('Password',button('Change password',change_password_dialog))
        card('Leave this session running',button('Lock',lambda:launch('dm-tool','lock')))

def privacy():
    # Firewall: on by default at install (deny incoming, allow
    # outgoing).  Status is read without root when possible; changing
    # it asks for the administrator password in a terminal.
    fw_status=label('Firewall: checking…')
    def refresh_firewall():
        import threading
        def work():
            text=tools.firewall_status_text(call('ufw','status'))
            if 'unavailable' in text:
                try:
                    conf=Path('/etc/ufw/ufw.conf').read_text()
                    text=('Firewall: ON — incoming blocked by default, '
                          'outgoing allowed' if 'ENABLED=yes' in conf
                          else 'Firewall: OFF — turn it on to block '
                               'incoming connections')
                except OSError:
                    pass
            GLib.idle_add(fw_status.set_text,text)
        threading.Thread(target=work,daemon=True).start()
    fw_row=box(False);fw_row.set_name('card')
    fw_col=box();fw_col.set_spacing(2)
    fw_col.add(fw_status)
    fw_col.add(label('Default: block incoming, allow outgoing. '
                     'No ports are opened automatically.','tag'))
    fw_row.pack_start(fw_col,True,True,0)
    def firewall_on(*_):
        if confirm('Turn the firewall on? Incoming connections will be blocked by default.'):
            launch('xterm','-hold','-e','sh','-c',
                   'sudo ufw default deny incoming && sudo ufw default allow '
                   'outgoing && sudo ufw --force enable && sudo ufw status verbose')
    fw_row.add(button('Turn on',firewall_on))
    fw_row.add(button('Turn off',lambda:launch(
        'xterm','-hold','-e','sh','-c','sudo ufw disable') if confirm(
            'Turn the firewall off? Incoming connections will no '
            'longer be blocked.') else None))
    page.add(fw_row)
    refresh_firewall()
    mgr=Gtk.RecentManager.get_default()
    def clear():
        if confirm('Remove the recent file list? Files on disk will remain.'):mgr.purge_items()
    card('Recent files',button('Clear history',clear))
    toggle('Remember clipboard history','clipboard_history',
           'Save up to 20 clipboard items in ~/.config/sadique/; turning it off clears saved history')
    toggle('Remember notifications','notifications_history',
           'Keep notification history in ~/.config/sadique/; turning it off clears saved history')
    toggle('Do Not Disturb','dnd','Silence notification popups while keeping them in the notification center')
    def clear_saved_history(name,title):
        if confirm('Clear saved '+title+'?'):
            try:(Path.home()/'.config/sadique'/name).unlink(missing_ok=True)
            except OSError:pass
    clip_row=box(False);clip_row.set_name('card')
    clip_row.pack_start(label('Saved clipboard history'),True,True,0)
    clip_row.add(button('Clear',lambda:clear_saved_history('clipboard-history.json','clipboard history')))
    page.add(clip_row)
    note_row=box(False);note_row.set_name('card')
    note_row.pack_start(label('Saved notification history'),True,True,0)
    note_row.add(button('Clear',lambda:clear_saved_history('notifications.json','notification history')))
    page.add(note_row)
    card('Review network connections',button('Network',lambda:show('Network')))
    card('Review your running applications',button('Task Manager',lambda:launch('sadique-center','Tasks')))
    card2('Camera / microphone','Camera and mic permissions depend on app access. System indicators show active use.',
         button('Review devices',lambda:launch('xterm','-hold','-e','sh','-c','ls -l /dev/video* /dev/snd 2>/dev/null || echo No camera or microphone devices found')))
    card('USB devices',button('Review USB',lambda:launch('xterm','-hold','-e','sh','-c','lsusb 2>/dev/null || echo No USB controller data found')))
    card2('App permissions','No broad app-store sandbox is active. Review commands and devices for desktop apps.',
         button('Audit running apps',lambda:launch('sadique-center','Tasks')))

def keyboard():
    current=ui.options.get('keyboard','us')
    for name,value in [('English (US)','us'),('Urdu Phonetic','urd-phonetic'),('Urdu (Pakistan)','pk')]:
        def use(v=value):
            ui.change('keyboard',v)
            layouts='pk,us' if v!='us' else 'us,pk'
            variants='urd-phonetic,' if v=='urd-phonetic' else ',urd-phonetic' if v=='us' else ','
            call('setxkbmap','-layout',layouts,'-variant',variants,'-option','grp:alt_shift_toggle')
            show('Language')
        card(name+('  •  current' if current==value else ''),button('Use keyboard',use))
    card('Switch shortcut    Alt+Shift    •    EN / UR indicator dock mein hai')
    card('Nastaleeq Urdu sample',label('اردو نستعلیق — یہ جملہ نستعلیق فونٹ میں ہے۔'))
    # Time zone (defect 13): asal selector. System zone timedatectl
    # se badlta hai; shell clocks ui option 'timezone' parhtay hain
    # is liye desktop clock foran naya zone dikhata hai.
    tz_row=box(False);tz_row.set_name('card')
    tz_row.add(label('Time zone'))
    tz_combo=Gtk.ComboBoxText()
    _zones=['Asia/Karachi','Asia/Kolkata','Asia/Dubai','Asia/Riyadh','Asia/Tehran',
            'Europe/London','Europe/Berlin','America/New_York','America/Chicago',
            'America/Los_Angeles','Australia/Sydney','UTC']
    _current_tz=str(ui.options.get('timezone','Asia/Karachi'))
    if _current_tz not in _zones:_zones.insert(0,_current_tz)
    for _z in _zones:tz_combo.append(_z,_z)
    tz_combo.set_active_id(_current_tz)
    tz_status=label('','tag')
    def _use_timezone(_combo=None):
        zone_name=tz_combo.get_active_id()
        if not zone_name:return
        ui.change('timezone',zone_name)
        def _set_zone(*argv):
            if not shutil.which(argv[0]):return False
            try:
                return subprocess.run(argv,capture_output=True,timeout=8).returncode==0
            except (OSError,subprocess.SubprocessError):
                return False
        done=_set_zone('timedatectl','set-timezone',zone_name) \
            or _set_zone('pkexec','timedatectl','set-timezone',zone_name)
        tz_status.set_text('Time zone set to '+zone_name+' (desktop clock updated).'
                           if done else
                           'Desktop clock zone saved; system zone needs admin rights.')
    tz_combo.connect('changed',_use_timezone)
    tz_row.pack_start(tz_combo,True,True,0)
    page.add(tz_row)
    page.add(tz_status)

def cups_defaults():
    # Oficio (216x340mm) + narrow margins har printer par default.
    # Driver custom media na mane to Legal (qareebi lamba size) fallback.
    paper=str(ui.options.get('paper','oficio')).lower()
    media={'oficio':'Custom.216x340mm','a4':'A4','legal':'Legal','letter':'Letter'}.get(paper,'Custom.216x340mm')
    pts=str(round(ui.margin_inches()*72))
    names=[]
    for line in call('lpstat','-p').splitlines():
        parts=line.split()
        if len(parts)>1 and parts[0]=='printer':names.append(parts[1])
    for name in names:
        out=call('lpoptions','-p',name,'-o','media='+media,'-o','page-left='+pts,
                 '-o','page-right='+pts,'-o','page-top='+pts,'-o','page-bottom='+pts)
        if not out and media.startswith('Custom'):
            call('lpoptions','-p',name,'-o','media=Legal','-o','page-left='+pts,
                 '-o','page-right='+pts,'-o','page-top='+pts,'-o','page-bottom='+pts)
    return names

def printers():
    status=call('lpstat','-p','-d') or 'CUPS service abhi jawab nahi de raha.'
    card('Printers',label(status))
    paper=str(ui.options.get('paper','oficio')).lower()
    margins=str(ui.options.get('margins','narrow')).lower()
    def cycle_paper():
        order=['oficio','a4','legal','letter']
        ui.change('paper',order[(order.index(paper)+1)%len(order)] if paper in order else 'oficio')
        cups_defaults();show('Printers')
    def cycle_margins():
        order=['narrow','normal','wide']
        ui.change('margins',order[(order.index(margins)+1)%len(order)] if margins in order else 'narrow')
        cups_defaults();show('Printers')
    card('Default paper    '+paper.capitalize()+(' (216 × 340 mm)' if paper=='oficio' else ''),
         button('Change',cycle_paper))
    card('Margins    '+margins.capitalize()+' ('+str(ui.margin_inches())+' inch)',
         button('Change',cycle_margins))
    card('Print as PDF',label('Virtual printer: Print-as-PDF  •  PDF ~/PDF folder mein save hoti hai.'))
    def add_pdf():
        call('lpadmin','-p','Print-as-PDF','-E','-v','cups-pdf:/','-m','drv:///sample.drv/generic.ppd','-D','Print as PDF')
        cups_defaults();show('Printers')
    card('Add / repair Print as PDF',button('Add',add_pdf))
    discovered=call('lpinfo','-v')
    card('USB / network discovery',label(discovered[:900] if discovered else 'Koi device nahi mila. Printer on karke Refresh karein.'))
    name_entry=Gtk.Entry(placeholder_text='Printer name');uri_entry=Gtk.Entry(placeholder_text='Device URI (usb://... ya ipp://...)')
    card('Add printer',name_entry);card('Device URI',uri_entry)
    def add_printer():
        if name_entry.get_text().strip() and uri_entry.get_text().strip():
            call('lpadmin','-p',name_entry.get_text().strip(),'-E','-v',uri_entry.get_text().strip(),'-m','everywhere')
            cups_defaults();show('Printers')
    card('Save printer',button('Add printer',add_printer))
    queue=call('lpq','-a')
    card('Print queue',label(queue or 'Queue khaali hai.'))
    def test_page():
        Path.home().joinpath('PDF').mkdir(exist_ok=True)
        call('lp','-d','Print-as-PDF','/usr/share/cups/data/testprint')
    card('Test page (Print as PDF)',button('Print test page',test_page))
    card('Default / remove',label('Default: lpadmin -d <name>  •  Remove: lpadmin -x <name> (terminal)'))
    card('Refresh',button('Refresh',lambda:show('Printers')))

pages={'Home':home,'System':system,'Network':network,'Bluetooth':bluetooth,'Appearance':appearance,
       'Apps':store,'Accounts':accounts,'Language':keyboard,'Printers':printers,'Accessibility':accessibility,'Privacy':privacy,'Updates':updates}
links={}
active_page=[mode]
def show(name):
    if name not in pages:
        name='Home'
    active_page[0]=name
    for child in page.get_children():child.destroy()
    for key,b in links.items():b.set_name('selected' if key==name else 'section')
    page.set_spacing(px(9))
    if name!='Accessibility':
        title='Welcome, '+getpass.getuser().title()+'.' if name=='Home' else 'System Updates' if name=='Updates' else name
        page.add(label(title,'brandline'))
    pages[name]()
    page.show_all()

SETTINGS_INDEX=[
    ('Home','Display','resolution scale brightness'),('Home','Wi-Fi','network internet connections'),
    ('Home','Sound','audio volume output input'),('Home','Power','sleep battery mode'),
    ('Home','Storage','disk drive files space'),('Home','System updates','updates apt automatic'),
    ('System','Display','resolution rotation refresh arrangement scale xrandr'),
    ('System','Idle performance','cpu memory measure'),('System','Sound','mixer'),
    ('System','Processes and memory','task manager processes'),
    ('System','Devices and drives','storage usb hardware review'),('System','Power','options'),
    ('System','Disk setup','disks installer partition'),
    ('System','Default browser','default apps browser editor image pdf video music'),
    ('System','Default text editor','default apps text editor'),
    ('System','Default image viewer','default apps image photo viewer'),
    ('System','Default PDF viewer','default apps pdf viewer'),
    ('Language','Time zone','date time timezone time zone clock zone'),
    ('Network','Wi-Fi and wired connections','network nmtui interfaces'),
    ('Bluetooth','Bluetooth devices','pair devices'),('Bluetooth','Wireless adapters','rfkill'),
    ('Accounts','Accounts','user password login'),('Appearance','Wallpaper','background theme indigo midnight violet'),
    ('Appearance','Theme','dark light auto'),('Appearance','Theme color','colors swatch'),
    ('Home','Display','transparency glass opacity blur'),
    ('Home','Display','glass blur transparency effects'),('Appearance','Adaptive theme','wallpaper colour matching'),
    ('Appearance','Window tiling','tiles super+t'),('Appearance','Visual effects','compositor blur shadows'),
    ('Appearance','Reduce motion','animations transitions motion'),
    ('Appearance','Theme color','theme color adaptive ai coloring custom wallpaper match'),('Appearance','Taskbar size','dock size compact medium large'),('Appearance','Custom wallpaper','own picture image background'),('Appearance','Desktop icons','icons show hide size'),('Appearance','Text size','font larger smaller'),('Appearance','High contrast','contrast accessibility'),('Appearance','24-hour clock','time format'),
    ('Apps','App Store','apps install store'),('Language','Keyboard','language keyboard layout input'),
    ('Printers','Printers','print queue cups paper margins'),
    ('Accessibility','Accessibility','text size pointer sticky keys screen reader on-screen keyboard animations contrast'),
    ('Privacy','Privacy','firewall location clear history'),('Updates','Automatic updates','updates apt automatic'),
    ('Updates','Check for updates','updates apt'),('Updates','Restore points','snapshot rollback backup'),
    ('Updates','Firmware','fwupd lvfs updates'),('Updates','Driver updates','drivers hardware'),
    ('Updates','Update history','apt log changes'),('Updates','Recovery','reset advanced startup'),
]
def settings():
    nav=box()
    nav.set_name('side')
    nav.set_size_request(ref_px(320),-1)
    nav.set_spacing(px(4))
    search=Gtk.SearchEntry(placeholder_text='Search settings')
    nav.add(search)
    searching=[False]
    def open_page(k):
        active_page[0]=k
        if search.get_text():
            searching[0]=True
            search.set_text('')
            searching[0]=False
        show(k)
    for key,icon in zip(pages,['settings-home','settings-system','settings-network','settings-bluetooth','settings-appearance','settings-apps','settings-accounts','settings-language','settings-system','settings-accessibility','settings-privacy','settings-updates']):
        links[key]=button(key,lambda k=key:open_page(k))
        links[key].set_image(ui.icon(icon,ref_px(34)))
        links[key].set_size_request(-1,ref_px(47))
        links[key].set_always_show_image(True)
        links[key].set_alignment(0,.5)
        nav.add(links[key])
    def find_matches(query):
        q=query.casefold().strip()
        if not q:return []
        words=[w for w in q.split() if w]
        hits=[]
        for page_key,setting,keywords in SETTINGS_INDEX:
            hay=(page_key+' '+setting+' '+keywords).casefold()
            if all(w in hay for w in words):hits.append((page_key,setting))
        return hits
    def scroll_to_setting(setting):
        def walk(widget):
            yield widget
            if isinstance(widget,Gtk.Container):
                for child in widget.get_children():yield from walk(child)
        for widget in walk(page):
            if isinstance(widget,Gtk.Label) and widget.get_text()==setting:
                try:
                    x,y=widget.translate_coordinates(page,0,0)
                    adj=page_view.get_vadjustment()
                    adj.set_value(max(0,min(adj.get_upper()-adj.get_page_size(),y-px(24))))
                    widget.grab_focus()
                except Exception:pass
                break
    def jump(page_key,setting):
        open_page(page_key)
        GLib.idle_add(lambda:(scroll_to_setting(setting),False)[1])
    def render_search(query):
        hits=find_matches(query)
        for child in page.get_children():child.destroy()
        page.set_spacing(px(9));page.add(label('Settings search','brandline'))
        if not hits:
            page.add(label('No matching settings','muted'))
        seen=set()
        for page_key,setting in hits:
            if (page_key,setting) in seen:continue
            seen.add((page_key,setting))
            b=button(page_key+'   ›   '+setting,lambda p=page_key,s=setting:jump(p,s),'card')
            b.set_name('searchResult')
            page.add(b)
        page.show_all()
    def filter_pages(entry):
        if searching[0]:return
        query=entry.get_text().strip()
        if not query:
            for b in links.values():b.set_visible(True)
            show(active_page[0]);return
        matched_pages={p for p,_ in find_matches(query)}
        for k,b in links.items():
            b.set_visible(k in matched_pages or query.casefold() in k.casefold())
        render_search(query)
    search.connect('search-changed',filter_pages)
    root.set_border_width(0);root.set_spacing(0)
    nav_view=scroll(root,nav)
    root.set_child_packing(nav_view,False,True,0,Gtk.PackType.START)
    page_view=scroll(root,page)
    page_view.set_margin_start(px(15));page_view.set_margin_end(px(13))
    page_view.set_margin_top(px(13));page_view.set_margin_bottom(px(13))
    show(mode)
    links[mode].grab_focus()

def tasks():
    # Keep a short history in memory. Only the current user's own tasks can be stopped.
    from collections import deque
    import threading, time
    # Demo window controls: square glass tiles, glyph exactly centered.
    for child in head.get_children():
        if isinstance(child,Gtk.Label) and child.get_name()=='caption':child.set_name('tasktitle')
        if isinstance(child,Gtk.Button) and child.get_style_context().has_class('titlebutton'):
            child.get_style_context().add_class('square')
            child.set_size_request(ref_px(46),ref_px(46))
            glyph=child.get_child()
            if glyph:glyph.set_halign(Gtk.Align.CENTER);glyph.set_valign(Gtk.Align.CENTER)
    nav=box()
    nav.set_name('side')
    nav.get_style_context().add_class('tasks')
    nav.set_size_request(ref_px(288),-1)
    nav.set_spacing(px(11))
    root.set_border_width(0);root.set_spacing(0)
    # Flush sidebar; content inset is exactly ref 20px on right/bottom so
    # the End task button sits 20px from both window edges.
    page.set_margin_start(ref_px(20));page.set_margin_end(ref_px(20))
    page.set_margin_top(ref_px(16));page.set_margin_bottom(ref_px(20))
    root.pack_start(nav,False,True,0)
    root.reorder_child(nav,0)
    page.set_spacing(px(13))
    summary=box(False)
    summary.set_spacing(px(13))
    summary.set_size_request(-1,px(73))
    summary.set_homogeneous(True)
    page.add(summary)
    panels={}
    content=Gtk.Stack()
    content.set_homogeneous(False)
    page.pack_start(content,True,True,0)
    def section(title):
        panel=box()
        content.add_named(panel,title)
        panels[title]=panel
        return panel
    proc=section('Processes')
    charts=section('Performance')
    startup=section('Startup apps')
    services=section('Services')
    samples=[deque(maxlen=45) for _ in range(3)]
    palette=[(.04,.91,1),(.64,.39,.99),(.04,.91,1)]
    def plot(widget,cr,index):
        # Demo sparkline: smooth glowing curve with a soft gradient fill
        # under it, no grid.  The vertical scale follows the recent
        # window (with padding) so a steady 3% disk or 46% memory still
        # shows its real movement instead of a flat line on the floor.
        w,h=widget.get_allocated_width(),widget.get_allocated_height()
        values=list(samples[index])
        if not values:return
        if len(values)==1:values*=2
        lo,hi=min(values),max(values)
        pad=max(.035,(hi-lo)*.65)
        lo,hi=max(0,lo-pad),min(1,hi+pad)
        if hi-lo<.02:hi=min(1,lo+.02)
        top,bottom=h*.16,h*.92
        pts=[(w*j/(len(values)-1),bottom-(bottom-top)*(v-lo)/(hi-lo)) for j,v in enumerate(values)]
        def curve():
            cr.move_to(*pts[0])
            for j in range(len(pts)-1):
                p0=pts[max(0,j-1)];p1=pts[j];p2=pts[j+1];p3=pts[min(len(pts)-1,j+2)]
                cr.curve_to(p1[0]+(p2[0]-p0[0])/6,p1[1]+(p2[1]-p0[1])/6,
                            p2[0]-(p3[0]-p1[0])/6,p2[1]-(p3[1]-p1[1])/6,p2[0],p2[1])
        r,g,b=palette[index]
        curve()
        cr.line_to(w,h);cr.line_to(0,h);cr.close_path()
        fill=cairo.LinearGradient(0,top,0,h)
        fill.add_color_stop_rgba(0,r,g,b,.42)
        fill.add_color_stop_rgba(1,r,g,b,.02)
        cr.set_source(fill);cr.fill()
        cr.set_line_cap(cairo.LINE_CAP_ROUND);cr.set_line_join(cairo.LINE_JOIN_ROUND)
        curve();cr.set_source_rgba(r,g,b,.22);cr.set_line_width(6);cr.stroke()
        curve();cr.set_source_rgb(r,g,b);cr.set_line_width(2.4);cr.stroke()
    meters=[]
    for i,name in enumerate(['CPU','Memory','Disk']):
        panel=box(False)
        panel.set_name('card')
        panel.set_spacing(px(8))
        desc=box()
        desc.set_spacing(0)
        desc.set_valign(Gtk.Align.CENTER)
        desc.add(label(name,'tasklabel'))
        num=label('…','tasknum')
        desc.add(num)
        panel.add(desc)
        small=Gtk.DrawingArea()
        small.set_size_request(ref_px(124),ref_px(56))
        small.set_valign(Gtk.Align.CENTER)
        small.connect('draw',plot,i)
        panel.pack_start(small,True,True,0)
        summary.add(panel)
        detail=Gtk.DrawingArea()
        detail.set_size_request(-1,px(67))
        detail.connect('draw',plot,i)
        charts.add(label(name,'muted'))
        charts.pack_start(detail,True,True,0)
        meters.append((num,small,detail))
    previous=[None]
    disk_previous=[None]
    def disk_busy():
        # Whole-disk I/O busy time (ms), like the demo's Disk activity %.
        busy=0;found=False
        try:lines=Path('/proc/diskstats').read_text().splitlines()
        except OSError:return None
        for line in lines:
            f=line.split()
            if len(f)<13:continue
            name=f[2]
            whole=(len(name)==3 and name[:2] in ('sd','vd','hd')) or \
                  (name.startswith('nvme') and name.count('n')==1) or \
                  (name.startswith('mmcblk') and 'p' not in name[6:])
            if whole:
                found=True;busy=max(busy,int(f[12]))
        return busy if found else None
    def measure():
        # Timer kabhi nahi marta (run 223): pehle chhupa window par
        # return False timer ko hamesha ke liye band kar deta tha
        # aur meter pehle (since-boot ~50%) sample par atka rehta.
        # Ab har tick seed update karta hai; pehla tick sirf seed
        # hai, percent aglay interval se aata hai.
        ticks=list(map(int,Path('/proc/stat').read_text().splitlines()[0].split()[1:9]))
        total,idle=sum(ticks),ticks[3]+ticks[4]
        seed=previous[0]
        previous[0]=(total,idle)
        if seed is None or not win.get_visible():
            return True
        mem={l.split(':')[0]:int(l.split()[1]) for l in Path('/proc/meminfo').read_text().splitlines()}
        busy=disk_busy();now=time.monotonic()
        if busy is None:
            usage=shutil.disk_usage(Path.home());disk=usage.used/usage.total
        elif disk_previous[0] is None:
            disk=0
        else:
            busy0,now0=disk_previous[0]
            disk=max(0,busy-busy0)/max(1,(now-now0)*1000)
        if busy is not None:disk_previous[0]=(busy,now)
        cpu_pct=tools.cpu_percent_between(seed,(total,idle))
        if cpu_pct is None:return True
        for i,value in enumerate([cpu_pct/100.0,1-mem['MemAvailable']/mem['MemTotal'],disk]):
            samples[i].append(max(0,min(1,value)))
            num,small,detail=meters[i]
            # Sirf dikhai dene wali tabdeeli par redraw: wahi rounded
            # % dobara likhna + 6 drawing areas har 1.5s repaint
            # karna glass blur ko idle par bhi jagata tha. Detail
            # chart sirf Performance tab mapped ho tab.
            text=f'{value:.0%}'
            if num.get_text()!=text:
                num.set_text(text)
            if small.get_mapped():
                small.queue_draw()
            if detail.get_mapped():
                detail.queue_draw()
        return True
    measure()
    GLib.timeout_add(1500,measure)
    model=Gtk.ListStore(int,str,float,float,GdkPixbuf.Pixbuf,str)
    tree=Gtk.TreeView(model=model,name='process')
    ui.rounded_tree_selection(tree)
    tree.set_grid_lines(Gtk.TreeViewGridLines.HORIZONTAL)
    tree.set_headers_clickable(True)
    for i,title in [(1,'Name'),(2,'CPU'),(3,'Memory')]:
        col=Gtk.TreeViewColumn(title)
        renderer=Gtk.CellRendererText(ypad=px(10),xpad=12)
        if i==1:
            img=Gtk.CellRendererPixbuf(xpad=10)
            col.pack_start(img,False)
            col.add_attribute(img,'pixbuf',4)
        if i==3:renderer.set_property('xalign',1)
        col.pack_start(renderer,True)
        if i<2:col.add_attribute(renderer,'text',i)
        else:
            def number(column,cell,rows,it,index):
                cell.set_property('text',f'{rows[it][index]:.1f}'+('%' if index==2 else ' MB'))
            col.set_cell_data_func(renderer,number,i)
        col.set_sort_column_id(i)
        col.set_expand(i==1)
        if i>1:col.set_min_width(ref_px(150))
        tree.append_column(col)
    table=box()
    table.set_name('tasktable')
    proc.pack_start(table,True,True,0)
    scroll(table,tree)
    def marker(pid):
        try:return Path('/proc',str(pid),'stat').read_text().rsplit(')',1)[1].split()[19]
        except (IndexError,OSError):return ''
    def friendly(pid,comm):
        # Demo names (Browser, Files, Writer, Music, Desktop) instead of
        # raw comm values like python3/Xvfb/systemd.  The command line
        # tells SadiqueOS's own python apps apart; anything unknown keeps
        # a cleaned-up version of its real name, never a made-up one.
        try:cmd=Path('/proc',str(pid),'cmdline').read_bytes().replace(b'\0',b' ').decode(errors='ignore')
        except OSError:cmd=''
        text=(cmd+' '+comm).lower()
        rules=[
            (('sadique-browser','browser.py','firefox','chromium','netsurf'),'Browser','task-browser'),
            (('sadique-files','files.py'),'Files','folder'),
            (('sheets',),'Sheets','dock_sheets'),
            (('sadique-office','office.py','soffice','libreoffice','abiword'),'Writer','task-writer'),
            (('sadique-player','video.py','mpv','vlc'),'Music','video'),
            (('sadique-center tasks','center.py tasks'),'Task Manager','logo'),
            (('sadique-center store','center.py store'),'App Store','store'),
            (('sadique-center','center.py'),'Settings','dock_control'),
            (('sadique-shell','shell.py'),'Desktop','task-desktop'),
            (('openbox',),'Window Manager','task-desktop'),
            (('picom',),'Compositor','task-desktop'),
            (('sadique-installer','installer.py'),'Installer','drive'),
            (('sadique-greeter','greeter.py'),'Sign in','logo'),
            (('xvfb','xorg','xwayland'),'Display','task-desktop'),
            (('systemd',),'System','gear'),
            (('dbus',),'Services','task-services'),
            (('pipewire','pulseaudio','wireplumber'),'Sound','volume'),
            (('networkmanager',),'Network','wifi'),
            (('bluetoothd',),'Bluetooth','bluetooth'),
            (('gimp',),'GIMP','gimp'),
            (('thunderbird',),'Mail','mail'),
            (('calculator','galculator'),'Calculator','calculator'),
        ]
        for keys,name,icon in rules:
            if any(key in text for key in keys):return name,icon
        clean=comm.strip('()[]').replace('-',' ').replace('_',' ')
        return (clean[:1].upper()+clean[1:] if clean else comm),'page'
    icon_cache={}
    cpu_prev={}  # pid -> (utime+stime ticks, monotonic time)
    collect_state={'running':False,'done':False}
    def cpu_ticks(pid):
        try:
            f=Path('/proc',str(pid),'stat').read_text().rsplit(')',1)[1].split()
            return int(f[11])+int(f[12])
        except (IndexError,OSError,ValueError):return None
    def update():
        # Was: `if not tree.get_mapped(): return True` -- the first call
        # runs before win.show_all(), so the list stayed empty until the
        # 5s timer, and one missing icon asset then raised inside render
        # AFTER model.clear(), leaving it empty forever.  Collect
        # unconditionally, build every row (with icon fallback) before
        # touching the model, and fall back to /proc if ps is missing or
        # returns nothing (e.g. procps absent in a minimal image).
        # Pehli call ke baad chhupa/minimized window collect nahi
        # karta (ps + har process ka cmdline/stat har 5s idle bojh
        # tha), aur aik collect ke oopar doosra thread nahi chalta.
        if collect_state['running']:
            return True
        if collect_state['done'] and not win.get_visible():
            return True
        collect_state['running']=True
        def collect():
            data=[]
            # ps %CPU is a lifetime average (Task Manager showed 96%
            # while the meter read 30%). Measure the interval since
            # the last sample from /proc ticks instead, as a share of
            # total capacity so rows sum near the CPU meter.
            # ALL users, not just ours (run 223): the meter is
            # whole-machine, so a uid-only list could never sum to
            # it — system/X processes burning CPU were invisible
            # while the total showed their load.
            rows=call('ps','-eo','pid=,rss=,comm=','--sort=-rss').splitlines()
            raw=[]
            for row in rows:
                fields=row.split(None,2)
                if len(fields)!=3:continue
                try:pid,rss=int(fields[0]),float(fields[1])/1024
                except ValueError:continue
                raw.append((pid,rss,fields[2],cpu_ticks(pid)))
            if raw and not cpu_prev:
                # First sample: seed, wait briefly, measure a real
                # interval instead of showing 0% or a lifetime average.
                seed=time.monotonic()
                for pid,rss,comm,ticks in raw:
                    if ticks is not None:cpu_prev[pid]=(ticks,seed)
                time.sleep(.35)
                raw=[(pid,rss,comm,cpu_ticks(pid)) for pid,rss,comm,ticks in raw]
            now=time.monotonic();seen=set()
            clk=os.sysconf('SC_CLK_TCK');ncpu=os.cpu_count() or 1
            for pid,rss,comm,ticks in raw:
                seen.add(pid);cpu=0.0
                prev=cpu_prev.get(pid)
                if ticks is not None and prev and now>prev[1]:
                    cpu=max(0.0,100*(ticks-prev[0])/clk/(now-prev[1])/ncpu)
                if ticks is not None:cpu_prev[pid]=(ticks,now)
                data.append((pid,comm,cpu,rss))
            for pid in list(cpu_prev):
                if pid not in seen:del cpu_prev[pid]
            # Sirf top rows: har process ka cmdline/stat parhna aur
            # poori list render karna Task Manager ko khud 15.9% CPU
            # par le jata tha (build 238). Naam/icon/marker sirf
            # dikhai dene wali top 60 rows ke liye.
            data.sort(key=lambda item:(-item[2],-item[3]))
            top=[]
            for pid,comm,cpu,rss in data[:60]:
                name,icon=friendly(pid,comm)
                top.append((pid,name,cpu,rss,icon,marker(pid)))
            data=top
            if not data:
                uid=os.getuid()
                for entry in Path('/proc').iterdir():
                    if not entry.name.isdigit():continue
                    try:
                        if entry.stat().st_uid!=uid:continue
                        comm=(entry/'comm').read_text().strip()
                        stat=(entry/'stat').read_text().rsplit(')',1)[1].split()
                        rss=int(stat[21])*os.sysconf('SC_PAGE_SIZE')/1048576
                    except (OSError,ValueError,IndexError):continue
                    pid=int(entry.name);name,icon=friendly(pid,comm)
                    data.append((pid,name,0.0,rss,icon,marker(pid)))
                data.sort(key=lambda item:-item[3])
            def icon_pix(icon):
                if icon not in icon_cache:
                    try:icon_cache[icon]=ui.pix(icon,px(29))
                    except Exception:
                        try:icon_cache[icon]=ui.pix('logo',px(29))
                        except Exception:icon_cache[icon]=None
                return icon_cache[icon]
            prepared=[(pid,name,cpu,rss,icon_pix(icon),key)
                      for pid,name,cpu,rss,icon,key in data]
            def render():
                collect_state['running']=False
                collect_state['done']=True
                if not tree.get_parent():return False
                # In-place diff: model.clear()+poori list dobara
                # banana har 5s poora tree repaint + selection
                # jhatka deta tha. Wahi pid wahi row par update,
                # sirf naye pid append aur khatam hue remove.
                existing={}
                it=model.get_iter_first()
                while it is not None:
                    existing[model[it][0]]=it
                    it=model.iter_next(it)
                seen=set()
                for pid,name,cpu,rss,pixbuf,key in prepared:
                    seen.add(pid)
                    row=existing.get(pid)
                    if row is None:
                        model.append([pid,name,cpu,rss,pixbuf,key])
                    elif (model[row][1]!=name
                          or abs(model[row][2]-cpu)>=0.05
                          or abs(model[row][3]-rss)>=0.5
                          or model[row][5]!=key):
                        model[row]=[pid,name,cpu,rss,pixbuf,key]
                for pid,row in existing.items():
                    if pid not in seen:
                        model.remove(row)
                return False
            GLib.idle_add(render)
        def run_collect():
            try:
                collect()
            except Exception:
                collect_state['running']=False
        threading.Thread(target=run_collect,daemon=True).start()
        return True
    def end():
        rows,it=tree.get_selection().get_selected()
        if it is None:return
        pid,name=rows[it][:2]
        key=rows[it][5]
        if pid>1 and pid!=os.getpid() and key and confirm(f'End {name} ({pid})? Unsaved work may be lost.'):
            if key==marker(pid):
                try:os.kill(pid,signal.SIGTERM)
                except OSError:pass
            update()
    # Demo footer: only the End task button, bottom-right.  The list
    # refreshes itself, so no Refresh button or user label is needed.
    footer=box(False)
    footer.pack_start(Gtk.Box(),True,True,0)
    end_button=button('',end,'endtask')
    if end_button.get_child():end_button.remove(end_button.get_child())
    end_line=Gtk.Box(spacing=px(11),halign=Gtk.Align.CENTER,valign=Gtk.Align.CENTER)
    end_line.add(ui.icon('task-end',px(21)))
    end_line.add(Gtk.Label(label='End task',valign=Gtk.Align.CENTER))
    end_button.add(end_line)
    end_button.set_size_request(ref_px(208),ref_px(54))
    footer.add(end_button)
    proc.add(footer)
    GLib.timeout_add(5000,update)
    links={}
    svc=label('Reading services…')
    scroll(services,svc)
    def switch(name):
        for title,link in links.items():link.set_name('selected' if name==title else 'section')
        content.set_visible_child_name(name)
        if name=='Services':
            def read():
                names=call('systemctl','list-units','--type=service','--plain','--no-pager','--no-legend')
                GLib.idle_add(svc.set_text,'\n'.join('   '.join(line.split()[:4]) for line in names.splitlines()) or 'No services reported.')
            threading.Thread(target=read,daemon=True).start()
    for title,art in zip(panels,['task-processes','task-performance','task-startup','task-services']):
        b=button('',lambda t=title:switch(t))
        if b.get_child():b.remove(b.get_child())
        line=Gtk.Box(spacing=px(13),valign=Gtk.Align.CENTER)
        line.add(ui.icon(art,px(25)))
        line.add(Gtk.Label(label=title,xalign=0,valign=Gtk.Align.CENTER))
        b.add(line)
        b.set_size_request(-1,ref_px(64))
        links[title]=b
        nav.add(b)
    startup.add(label('Desktop session','heading'))
    startup.add(label('Openbox\nSadiqueOS desktop shell\nOkara weather service','card'))
    startup.add(label('The installer opens only when selected in the live boot menu.','muted'))
    links['Processes'].set_name('selected')
    update()

def power():
    # Demo panel is 854x493 on the 1672x941 reference, centered slightly
    # above screen center; five square tiles fit its inner width exactly
    # (5*140 + 4*18 gaps + 2*40 margins = 854).
    win.set_decorated(False)
    win.set_name('powerWin')
    win.set_default_size(ref_px(854),ref_px(493))
    brand=box(False)
    brand.set_spacing(ref_px(14))
    brand.set_halign(Gtk.Align.CENTER)
    logo=ui.icon('logo',ref_px(64));logo.set_valign(Gtk.Align.CENTER)
    brand.add(logo)
    brand_label=label('SadiqueOS','powerBrand');brand_label.set_valign(Gtk.Align.CENTER)
    brand.add(brand_label)
    page.add(brand)
    page.add(Gtk.Label(label='Power',name='powerTitle'))
    root.set_border_width(0)
    page.set_margin_start(ref_px(40));page.set_margin_end(ref_px(40))
    page.set_margin_top(ref_px(23));page.set_margin_bottom(ref_px(29))
    page.set_valign(Gtk.Align.CENTER)
    page.set_spacing(ref_px(18))
    win.connect('key-press-event',lambda _,e:win.destroy() if e.keyval==Gdk.KEY_Escape else False)
    row=box(False)
    row.set_spacing(ref_px(18))
    row.set_halign(Gtk.Align.CENTER)
    row.set_margin_top(ref_px(8))
    page.add(row)
    def power_button(title,glyph,fn,css_class=None):
        # Custom centered column: Gtk.Button image-on-top pins icon+label to
        # the top of the square glass tile, leaving the bottom half empty.
        b=button('',fn,'action')
        if b.get_child():b.remove(b.get_child())
        if css_class:b.get_style_context().add_class(css_class)
        content=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(16),
                        halign=Gtk.Align.CENTER,valign=Gtk.Align.CENTER)
        glyph_image=ui.icon(glyph,ref_px(50));glyph_image.set_halign(Gtk.Align.CENTER)
        content.add(glyph_image)
        content.add(Gtk.Label(label=title,halign=Gtk.Align.CENTER))
        b.add(content)
        b.set_size_request(ref_px(140),ref_px(140))
        row.add(b)
        return b
    for title,action in [('Sleep','suspend'),('Restart','reboot'),('Shut down','poweroff')]:
        def run(t=title,a=action):
            if confirm(t+' now? Save open documents first.'):
                launch('systemctl',a)
                win.destroy()
        power_button(title,{'poweroff':'power-shutdown','reboot':'power-restart','suspend':'power-sleep'}[action],
                     run,'poweroff' if action=='poweroff' else None)
    if 'boot=casper' not in Path('/proc/cmdline').read_text():
        power_button('Lock','power-lock',lambda:(launch('dm-tool','lock'),win.destroy()))
        def logout():
            if confirm('Log out now? Save open documents first.'):
                ui.play_sound('logout')
                launch('openbox','--exit');win.destroy()
        power_button('Log out','power-logout',logout)
    cancel=button('Cancel',win.destroy,'cancel')
    cancel.set_halign(Gtk.Align.CENTER)
    cancel.set_margin_top(ref_px(26))
    cancel.set_size_request(ref_px(236),ref_px(64))
    page.add(cancel)

if mode in pages:
    win.set_title('Settings')
    head.set_title('Settings')
    ui.title(head,'Settings')
    settings()
else:
    page_view=scroll(root,page)
    win.set_title({'Tasks':'Task Manager','Power':'Power','Store':'App Store'}[mode])
    head.set_title(win.get_title())
    if mode=='Store':
        brand=Gtk.Label(xalign=0)
        brand.set_markup('<span size="x-large">SadiqueOS</span>\n<small>App Store</small>')
        head.pack_start(brand)
    else:ui.title(head,'SadiqueOS    │    Task Manager' if mode=='Tasks' else head.get_title())
    {'Tasks':tasks,'Power':power,'Store':store}[mode]()
# Smooth ease-out open transition (~0.36s, 60fps) via shared helper;
# Reduce motion shows the window at full opacity immediately.
ui.animate_open(win)
win.show_all()
if mode=='Power':head.hide()
if mode=='Store':store_controls[3]['Discover'].grab_focus()
elif mode in pages:links[mode].grab_focus()
Gtk.main()
