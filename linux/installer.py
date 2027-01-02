#!/usr/bin/python3
import gi, subprocess, threading, json, os, time, base64, hashlib, io, re, secrets
import cairo
from pathlib import Path
gi.require_version('Gtk','3.0')
from gi.repository import Gtk,Gdk,GLib,GdkPixbuf,Pango
import midnight as ui
from disks import available, swaps, valid_size
import system_tools as systools
ui.install()

def _alpha(name,fallback):
    fn=getattr(ui,name,None)
    try:return float(fn()) if callable(fn) else fallback
    except Exception:return fallback
OUTER=_alpha('glass_alpha',.55);INNER=0.0  # ek hi transparency: andar alag layer nahi
ENTRY=0.0;SIDE_A=0.0;HEAD_A=0.0
def _glass(css):
    provider=Gtk.CssProvider();provider.load_from_data(css.encode())
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),provider,740)
win=Gtk.Window(title='SadiqueOS Installer',name='installerWindow')
# FULL SCREEN (user 2027-01-02: "Installation ko full screen kr do
# ta k rola hi khatam ho"): window katai, size badalna, scroller
# kinara, PIN hint/Review/swap row cut -- sab khatam. Window poori
# screen hai, content centre mein capped chauraai par hai (frame
# halign centre), Back/Next footer hamesha neeche nazar ata hai.
# Central transparency/color wahi: outer paint ui.glass_alpha(),
# andar koi alag layer nahi. Radius 0: gol konay full-screen par
# kaale dabbe banatay thay.
ui.round_edges(win,0)
# Multi-monitor: Gdk.Screen.width() tamam monitors ka kul size
# hai, window do monitors par phail jati.  Primary monitor (na
# ho to pehla) ki asal geometry lo, origin samait.
_display=Gdk.Display.get_default()
_monitor=None
if _display is not None:
    _monitor=_display.get_primary_monitor()
    if _monitor is None and _display.get_n_monitors():
        _monitor=_display.get_monitor(0)
if _monitor is not None:
    _geo=_monitor.get_geometry()
    _screen_x,_screen_y=_geo.x,_geo.y
    _screen_w,_screen_h=_geo.width,_geo.height
else:
    _screen_x,_screen_y=0,0
    _screen_w,_screen_h=Gdk.Screen.width(),Gdk.Screen.height()
win.set_default_size(_screen_w,_screen_h)
win.set_size_request(_screen_w,_screen_h)
win._sadique_expected_size=(_screen_w,_screen_h)
win.move(_screen_x,_screen_y)
win.set_resizable(False)
def _installer_size_guard(_w=None,alloc=None):
    # WM/stack transition allocation hata de to foran full-screen
    # wapas lao; match par kuch nahi, recurse kabhi nahi hoga.
    if not win.get_visible():return False
    cw,ch=win.get_size()
    if abs(cw-_screen_w)>2 or abs(ch-_screen_h)>2:
        try:
            win.move(_screen_x,_screen_y);win.resize(_screen_w,_screen_h);win.fullscreen()
        except Exception:pass
    return False
win.connect('size-allocate',_installer_size_guard)
scale=ui.ui_scale(_screen_w,_screen_h)
def px(n):return ui.px(n,_screen_w,_screen_h)
def ref_px(n):return ui.ref_px(n,_screen_w,_screen_h)
win.set_decorated(False)
style=Gtk.CssProvider()
style.load_from_data((b'''
/* Halka glow + embossed glass, matching the demo: a soft rim light and a
   raised top edge instead of the stronger shared window glow. */
window {border:1px solid rgba(69,200,242,.55);border-top:1px solid rgba(127,244,255,.85);box-shadow:inset 0 1px 0 rgba(190,240,255,.35),inset 0 14px 26px rgba(69,200,242,.07),inset 0 -20px 30px rgba(0,8,36,.38),0 10px 28px rgba(0,8,36,.45),0 0 14px rgba(0,174,255,.12);}
#side {background:transparent;border:0;border-right:1px solid rgba(64,96,160,.55);border-radius:0;box-shadow:none;}
#side #rail, #side #selected, #side #done {font-size:1.19em;padding:0 14px;border-radius:15px;}
#side #rail {color:#c7d6f2;background:transparent;border:0;box-shadow:none;}
#side #done {color:#eef5ff;background:transparent;border:0;box-shadow:none;}
#side #selected {color:white;background:linear-gradient(100deg,rgba(0,140,200,.85),rgba(0,190,230,.75),rgba(18,220,245,.65));border:1px solid rgba(127,244,255,.65);box-shadow:inset 0 1px 0 rgba(220,252,255,.55),inset 0 -10px 16px rgba(0,70,140,.35),0 0 12px rgba(0,205,255,.22);}
#hero {font-size:2.39em;font-weight:500;}
#drive, #driveSelected {border-radius:17px;background:linear-gradient(115deg,rgba(30,56,110,.82),rgba(13,24,60,.88) 55%,rgba(20,40,92,.82));border:1px solid rgba(92,140,205,.55);color:white;padding:0;box-shadow:inset 0 1px 0 rgba(190,240,255,.32),inset 0 12px 20px rgba(90,170,255,.10),inset 0 -14px 22px rgba(0,10,40,.42),0 6px 16px rgba(0,8,36,.40),0 0 10px rgba(0,180,255,.07);}
#drive:hover {border-color:rgba(38,234,255,.85);box-shadow:inset 0 1px 0 rgba(210,250,255,.45),inset 0 12px 20px rgba(90,170,255,.14),inset 0 -14px 22px rgba(0,10,40,.42),0 6px 16px rgba(0,8,36,.40),0 0 14px rgba(0,205,255,.20);}
#driveSelected {border-color:rgba(38,234,255,.95);background:linear-gradient(115deg,rgba(16,84,140,.88),rgba(10,44,96,.90) 55%,rgba(14,70,130,.85));box-shadow:inset 0 1px 0 rgba(220,252,255,.50),inset 0 12px 20px rgba(90,210,255,.16),inset 0 -14px 22px rgba(0,10,40,.42),0 6px 16px rgba(0,8,36,.40),0 0 16px rgba(0,205,255,.28);}
#warning, #warningCompact {min-width:__WARN_W__px;background:linear-gradient(100deg,rgba(92,58,14,.72),rgba(40,30,20,.78) 60%,rgba(24,22,40,.82));border:1px solid rgba(240,170,40,.85);border-radius:15px;padding:0;color:white;box-shadow:inset 0 1px 0 rgba(255,220,150,.35),inset 0 -14px 22px rgba(40,18,0,.45),0 6px 16px rgba(0,8,36,.40),0 0 12px rgba(240,170,40,.14);}
#toolbox button {padding:0;color:white;border-radius:15px;background:linear-gradient(145deg,rgba(38,66,124,.85),rgba(14,28,72,.90));border:1px solid rgba(92,140,205,.55);box-shadow:inset 0 1px 0 rgba(190,240,255,.32),inset 0 -8px 14px rgba(0,10,40,.40),0 4px 12px rgba(0,8,36,.38),0 0 8px rgba(0,180,255,.08);}
#toolbox button:hover {border-color:rgba(38,234,255,.85);box-shadow:inset 0 1px 0 rgba(210,250,255,.45),inset 0 -8px 14px rgba(0,10,40,.40),0 0 12px rgba(0,205,255,.20);}
#navBack, #save {padding:0 14px;font-size:1.05em;border-radius:15px;box-shadow:inset 0 1px 0 rgba(190,240,255,.32),inset 0 -10px 16px rgba(0,10,40,.40),0 5px 14px rgba(0,8,36,.40),0 0 9px rgba(0,180,255,.08);}
#navBack {background:linear-gradient(145deg,rgba(38,66,124,.85),rgba(14,28,72,.90));border:1px solid rgba(92,140,205,.55);color:white;}
#navBack:hover {border-color:rgba(38,234,255,.85);}
#save {background:linear-gradient(130deg,rgba(0,119,200,.92),rgba(0,169,221,.90),rgba(18,198,238,.88));border:1px solid rgba(127,244,255,.75);color:white;}
entry placeholder {color:#a9c2e8;opacity:1;}
separator {background:rgba(120,170,230,.38);min-width:1px;min-height:1px;}
#drive #heading, #driveSelected #heading {font-weight:500;}
#save:disabled, #navBack:disabled {background:linear-gradient(145deg,rgba(52,66,104,.55),rgba(30,40,72,.60));border-color:rgba(92,110,155,.45);color:#8d9cb8;box-shadow:inset 0 1px 0 rgba(190,220,255,.16),inset 0 -8px 14px rgba(0,10,40,.35);}
/* Ubuntu-style partition table: glass rows, cyan selection, no typing. */
#detailsCard {padding:10px 16px;border-radius:15px;background:linear-gradient(115deg,rgba(34,59,113,.77),rgba(12,23,57,.78));border:1px solid #40588a;}
#partTable {background:rgba(10,20,52,.55);color:#eef5ff;border-radius:15px;}
/* Selection square nahi: asal rounded pill draw hota hai
   (ui.rounded_tree_selection), CSS wala square band band hai. */
#partTable:selected, #partTable.view:selected {background:transparent;background-image:none;color:white;}
#partTable header button {background:linear-gradient(145deg,rgba(38,66,124,.92),rgba(14,28,72,.94));color:#cfe6ff;border:0;border-bottom:1px solid rgba(92,140,205,.55);padding:8px 10px;font-weight:600;border-radius:0;}
#partTable header button:first-child {border-radius:14px 0 0 0;}
#partTable header button:last-child {border-radius:0 14px 0 0;}
button, entry, combobox button, spinbutton {border-radius:14px;}
checkbutton check, radiobutton radio {border-radius:6px;}
radiobutton radio {border-radius:50%;}
combobox window, menu, popover {border-radius:16px;padding:6px;}
menuitem, popover modelbutton {border-radius:11px;padding:7px 12px;margin:2px 4px;}
menuitem:hover, menuitem:selected, popover modelbutton:hover {background:linear-gradient(100deg,rgba(0,140,200,.85),rgba(0,190,230,.70));color:white;}
list row {border-radius:13px;margin:3px 6px;padding:6px 10px;}
list row:selected, list row:hover {background:linear-gradient(100deg,rgba(0,140,200,.80),rgba(0,190,230,.62));color:white;border-radius:13px;}
scrollbar {background:transparent;border:0;margin:4px 3px;}
scrollbar trough {background:rgba(90,140,205,.16);border-radius:999px;}
scrollbar slider {background:rgba(91,139,205,.78);border:1px solid rgba(127,244,255,.42);border-radius:999px;min-width:10px;min-height:28px;}
scrollbar slider:hover {background:rgba(32,216,242,.86);}
progressbar trough, progressbar progress {border-radius:999px;min-height:12px;}
expander title {border-radius:11px;padding:4px 8px;}
#partScroll {border:1px solid rgba(92,140,205,.55);border-radius:15px;background:rgba(10,20,52,.45);box-shadow:inset 0 1px 0 rgba(190,240,255,.25),0 6px 16px rgba(0,8,36,.35);}
checkbutton {color:#eef5ff;}
scale trough {background:rgba(20,40,92,.85);border:1px solid rgba(92,140,205,.55);border-radius:8px;min-height:10px;}
scale highlight {background:linear-gradient(90deg,rgba(0,169,221,.95),rgba(18,220,245,.95));border-radius:8px;}
scale slider {background:linear-gradient(145deg,rgba(220,252,255,.95),rgba(0,190,230,.95));border:1px solid rgba(127,244,255,.9);border-radius:50%;min-width:22px;min-height:22px;box-shadow:0 0 10px rgba(0,205,255,.45);}
expander title {color:#c7d6f2;}
/* Account page: avatar picker, strength meter, optional PIN. */
#avatarBtn, #presetBtn {background:transparent;background-image:none;border:0;box-shadow:none;padding:0;}
#avatarBtn:hover, #presetBtn:hover {background:rgba(90,170,255,.12);border-radius:50%;}
#choosePic {padding:6px 14px;border-radius:12px;color:white;background:linear-gradient(145deg,rgba(38,66,124,.85),rgba(14,28,72,.90));border:1px solid rgba(92,140,205,.55);}
#choosePic:hover {border-color:rgba(38,234,255,.85);}
#fieldHint {color:#a9c2e8;}
#fieldError {color:#ff8fa8;}
#strengthLabel {color:#c7d6f2;font-weight:600;}
entry.error {border:1px solid #ff5a7a;box-shadow:0 0 10px rgba(255,60,100,.45);}
''').replace(b'__WARN_W__',str(ref_px(640)).encode()))
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),style,677)
# Sharp, bara text: live image mein Xft hinting default off ho to
# Lato halka/blurry parha jata tha. Hinting+antialias yahin on karo
# (sirf installer process), aur installer ka apna text scale shared
# base se 15% bara hai -- window .696W hai, demo ratio par text
# chhota lagta tha. Large-text toggle isi provider ko reload karta
# hai (gtk-font-name CSS font-size ke neeche dab jata tha).
try:
    _settings=Gtk.Settings.get_default()
    _settings.set_property('gtk-xft-antialias',1)
    _settings.set_property('gtk-xft-hinting',1)
    _settings.set_property('gtk-xft-hintstyle','hintslight')
    _settings.set_property('gtk-xft-rgba','rgb')
except Exception:
    pass
def _installer_font_px(factor=1.15):
    base=round(max(13,min(ui.options.get('size',16),21))*
               max(.68,min(1.9,ui.reference_scale()*1672/1280)))
    return max(15,round(base*factor))
_font_provider=Gtk.CssProvider()
def _apply_installer_font(factor=1.15):
    _font_provider.load_from_data((
        'window {font-size:%dpx;}'
        'label, button, entry, checkbutton, treeview {font-weight:500;}'
        '#dialogBody {font-size:1.0em;font-weight:500;}'
        %_installer_font_px(factor)).encode())
_apply_installer_font()
Gtk.StyleContext.add_provider_for_screen(
    Gdk.Screen.get_default(),_font_provider,745)
# Glass family override.  Sidebar flush with the outer rounded corner
# (top-left/bottom-left follow the window radius, right side is only a
# divider).  Confirmation dialogs (#sadiqueDialog, incl. the wrong-drive
# check via ui.themed_dialog) are opaque glass so text behind them can
# never overlap the dialog text.
_glass(f'''
window {{background-image:{ui.outer_surface()};border:0;border-radius:0;box-shadow:none;}}
label {{text-shadow:0 1px 2px rgba(0,4,24,.35);}}
#side {{background-image:{ui.sidebar_surface()};border:0;border-right:1px solid rgba(120,200,255,.20);border-radius:0;box-shadow:none;}}
#side #rail,#side #done {{background:transparent;background-image:none;border:0;box-shadow:none;}}
#drive,#driveSelected,#detailsCard,#partScroll {{background-image:{ui.inner_surface()};border:1px solid rgba(140,205,255,.24);box-shadow:inset 0 1px 0 rgba(190,240,255,{ui.TOKENS['glass_highlight_alpha']});}}
#driveSelected {{border-color:rgba(38,234,255,.95);}}
#partTable {{background:transparent;background-image:none;color:#eef5ff;}}
#partTable.view:selected,#partTable.view:selected:backdrop {{background-image:none;background-color:transparent;color:white;}}
#save:disabled,#navBack:disabled {{background-image:linear-gradient(145deg,rgba(52,66,104,.55),rgba(30,40,72,.60));background-color:rgba(52,66,104,.55);color:#8d9cb8;border-color:rgba(92,110,155,.45);box-shadow:none;}}
#partTable header button {{background-image:{ui.entry_surface()};color:#e8f4ff;}}
#partTable header button label {{color:#e8f4ff;}}
#toolbox button,#navBack {{background-image:{ui.inner_surface()};border:1px solid rgba(140,205,255,.30);}}
entry {{background-image:{ui.entry_surface()};border:1px solid rgba(92,140,205,{ui.TOKENS['glass_border_alpha']});color:white;}}
#warning,#warningCompact {{background-image:linear-gradient(100deg,rgba(92,58,14,.58),rgba(40,30,20,.58) 60%,rgba(24,22,40,.58));}}
#pmWindow {{background-image:{ui.outer_surface()};}}
#sadiqueDialog {{background-image:{ui.glass_gradient(False,ui.glass_alpha())};border:1px solid rgba(140,225,255,.55);border-radius:{ref_px(24)}px;box-shadow:inset 0 1px 0 rgba(220,250,255,.35),0 18px 48px rgba(0,0,0,.55);}}
#avatarBtn,#avatarBtn:hover,#presetBtn,#presetBtn:hover {{background:transparent;background-image:none;border:0;box-shadow:none;padding:0;}}
#acctEntry {{min-height:{ref_px(36)}px;padding-top:{ref_px(3)}px;padding-bottom:{ref_px(3)}px;}}
''')
frame=Gtk.Box(spacing=0,border_width=0)
# Content centre mein, capped chauraai: 2560 par text linein
# poori screen tak na phailen, 800 par bhi poora fit ho.
_content_w=min(_screen_w,max(720,ref_px(1500)))
frame.set_size_request(_content_w,-1)
frame.set_halign(Gtk.Align.CENTER)
frame.set_valign(Gtk.Align.FILL)
# Window child seedha fill hota hai, halign nahi manta: outer box
# centre mein rakhta hai taake 2560 par content phaila na ho.
_outer=Gtk.Box(halign=Gtk.Align.CENTER,valign=Gtk.Align.FILL)
_outer.pack_start(frame,False,True,0)
win.add(_outer)
rail=Gtk.Box(name='side',width_request=ref_px(334),orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(13))
brand=Gtk.Box(spacing=ref_px(10),margin_top=ref_px(20),margin_left=ref_px(16),margin_bottom=ref_px(30))
logo=ui.icon('logo',ref_px(54));logo.set_valign(Gtk.Align.CENTER);brand.add(logo)
brand_text=Gtk.Label(xalign=0,valign=Gtk.Align.CENTER)
brand_text.set_markup('<span size="x-large" weight="medium">SadiqueOS</span>\n<span foreground="#c7d6f2">Installer '+ui.os_version()+'</span>')
brand.add(brand_text)
rail.add(brand)
stages=[]
step_names=['Welcome','Language','Disk','Account','Review','Install']
for index,name in enumerate(step_names):
    # Clear breathing room between the radio-style step marker and the
    # label/pill, so the list never looks stuck to the marker.
    row=Gtk.Box(spacing=ref_px(14),margin_left=ref_px(24),margin_right=ref_px(22))
    row.set_size_request(-1,ref_px(58))
    marker=Gtk.DrawingArea()
    marker.set_size_request(ref_px(36),-1)
    marker.state='todo'
    def draw_step(widget,cr,index=index):
        width,height=widget.get_allocated_width(),widget.get_allocated_height()
        cx,cy=width/2,height/2
        radius=ref_px(16)
        # Demo markers: done = cyan ring + check, current = cyan ring with a
        # filled centre, todo = thin muted ring; a faint line joins them.
        cr.set_line_width(max(1.5,ref_px(2)))
        cr.set_source_rgba(.30,.55,.85,.55)
        if index:
            cr.move_to(cx,-ref_px(13));cr.line_to(cx,cy-radius);cr.stroke()
        if index<len(step_names)-1:
            cr.move_to(cx,cy+radius);cr.line_to(cx,height+ref_px(13));cr.stroke()
        if widget.state=='done':
            cr.set_source_rgba(0,.85,.97,.16)
            cr.arc(cx,cy,radius+ref_px(3),0,6.2832);cr.fill()
            cr.set_source_rgb(0,.85,.97)
            cr.arc(cx,cy,radius,0,6.2832);cr.stroke()
            cr.set_line_width(max(2,ref_px(3)));cr.set_line_cap(1);cr.set_line_join(1)
            cr.move_to(cx-ref_px(7),cy);cr.line_to(cx-ref_px(2),cy+ref_px(5));cr.line_to(cx+ref_px(8),cy-ref_px(6));cr.stroke()
        elif widget.state=='current':
            cr.set_source_rgba(0,.85,.97,.20)
            cr.arc(cx,cy,radius+ref_px(4),0,6.2832);cr.fill()
            cr.set_source_rgb(0,.88,.98)
            cr.arc(cx,cy,radius,0,6.2832);cr.stroke()
            cr.arc(cx,cy,ref_px(9),0,6.2832);cr.fill()
        else:
            cr.set_source_rgba(.55,.68,.92,.80)
            cr.arc(cx,cy,radius,0,6.2832);cr.stroke()
        return False
    marker.connect('draw',draw_step)
    row.add(marker)
    # The highlight pill starts beside the marker, as in the demo, instead
    # of painting the whole row including the marker.
    pill=Gtk.Box(name='rail')
    step=Gtk.Label(label=name,xalign=0,valign=Gtk.Align.CENTER,margin_left=ref_px(18))
    pill.pack_start(step,True,True,0)
    row.pack_start(pill,True,True,0)
    stages.append((pill,marker,name))
    rail.add(row)
frame.add(rail)
body=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,border_width=px(12),spacing=px(12))
frame.pack_start(body,True,True,0)
heading=Gtk.Label(name='hero',xalign=0)
caption=Gtk.Box(spacing=px(7),margin_top=ref_px(12),margin_bottom=ref_px(10))
drag=Gtk.EventBox(visible_window=False)
drag.add(heading)
def move(_,event):
    if event.button!=1:return False
    win.begin_move_drag(event.button,int(event.x_root),int(event.y_root),event.time)
    return True
# Full-screen mein drag-move band: heading pakar kar window
# screen se hat jati thi.
#drag.connect('button-press-event',move)
caption.pack_start(drag,True,True,0)
# Accessibility from the first screen: large text, high contrast and an
# on-screen keyboard, without leaving the installer.  Glass stays the
# default; high contrast only replaces it while switched on.
access_state={'large':False,'contrast':False,'provider':None}
def _access_button(label,tip,fn):
    b=Gtk.Button(label=label,tooltip_text=tip,valign=Gtk.Align.CENTER)
    b.get_accessible().set_name(tip)
    b.connect('clicked',fn)
    caption.add(b)
    return b
def toggle_large_text(_btn):
    access_state['large']=not access_state['large']
    _apply_installer_font(1.38 if access_state['large'] else 1.15)
    status.set_text('Large text on.' if access_state['large'] else 'Large text off.')
    status.set_visible(True)
def toggle_high_contrast(_btn):
    screen=Gdk.Screen.get_default()
    if access_state['provider'] is not None:
        Gtk.StyleContext.remove_provider_for_screen(
            screen,access_state['provider'])
        access_state['provider']=None
        access_state['contrast']=False
    else:
        provider=Gtk.CssProvider()
        provider.load_from_data(b'''
window, box, label, entry, button, treeview {background:#000000;color:#ffffff;}
button, entry {border:2px solid #ffffff;border-radius:12px;}
button:focus, entry:focus, checkbutton:focus {border-color:#19f6ff;outline:none;box-shadow:0 0 0 2px rgba(25,246,255,.65),0 0 14px rgba(25,246,255,.40);}
#selected, button:checked {background:#ffe600;color:#000000;}
''')
        Gtk.StyleContext.add_provider_for_screen(screen,provider,790)
        access_state['provider']=provider
        access_state['contrast']=True
    status.set_text('High contrast on.' if access_state['contrast']
                    else 'High contrast off.')
    status.set_visible(True)
def open_keyboard(_btn):
    import shutil
    if shutil.which('onboard'):
        subprocess.Popen(['onboard'])
        status.set_text('On-screen keyboard opened.')
    else:
        status.set_text('On-screen keyboard (onboard) is not in this image yet.')
    status.set_visible(True)
large_text_btn=_access_button('A+','Large text',toggle_large_text)
contrast_btn=_access_button('Contrast','High contrast',toggle_high_contrast)
keyboard_btn=_access_button('Keyboard','On-screen keyboard',open_keyboard)
# No close button in the demo; the live installer is left via Back or by
# shutting down, which also avoids an accidental exit mid-install.
body.add(caption)
stack=Gtk.Stack()
# Homogeneous: Installing page ka content chhota hai, non-homogeneous
# stack par window sikur jati thi aur sidebar mein sirf Welcome
# reh jata tha (run 207).  Saaray pages aik hi size, window stable.
stack.set_hhomogeneous(True)
# V homogeneous OFF: saaray pages ki height sab se baray page jitni
# ho jati thi aur window barh kar footer ko bahir dhakel deti thi
# (run 217). Installing page sikurnay se geometry lock rokta hai.
stack.set_vhomogeneous(False)
# Page transition (approved): 450ms slide+fade between pages,
# direction follows navigation; hard swap khatam.
stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
stack.set_transition_duration(450 if ui.options.get('motion',True) else 0)
body.pack_start(stack,True,True,0)
pages=[];page_scrollers=[]
for n in range(4):
    page=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(12),border_width=px(3))
    page.set_margin_bottom(ref_px(20))
    pages.append(page)
    # Zyada cheezain hon to page scroll ho, window screen se bahir
    # na jaye aur neeche wali cheezain kat na jayen.
    sc=Gtk.ScrolledWindow(name='pageScroll')
    sc.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
    # Overlay scrollbar chhupa rehta hai: neeche cheezain hon to user ko
    # pata hi nahi chalta. Hamesha dikhne wala scrollbar indicator hai,
    # footer (status+nav) stack ke bahir fixed rehta hai.
    sc.set_overlay_scrolling(False)
    sc.set_kinetic_scrolling(True)
    sc.set_propagate_natural_height(False)
    sc.set_min_content_height(0)
    # Natural width bhi propagate na ho: homogeneous stack sab se
    # baray page ki natural chauraai window ki minimum bana deta
    # tha aur window har page par lock se barhti jati thi.
    sc.set_propagate_natural_width(False)
    sc.set_min_content_width(0)
    sc.add(page);page_scrollers.append(sc)
    stack.add_named(sc,str(n))
disk,account,review,copy=pages
# The live image starts at Disk with its region and keyboard already set.
for index,rows in [(-2,['SadiqueOS '+ui.os_version()+'   ·   64-bit','Connect the computer to power and back up your files.','Click a drive or partition to select it — no typing needed.']),
                   (-1,['English (United States)','US keyboard','Pakistan    ·    Asia/Karachi','Change the keyboard in Settings after sign-in.'])]:
    intro=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(12))
    for value in rows:intro.add(Gtk.Label(label=value,name='card',xalign=0,wrap=True))
    # Welcome/Language bhi scroll mein: baray text par kuch katay na,
    # scrollbar indicator dikhe, footer fixed rahe.
    sc=Gtk.ScrolledWindow(name='pageScroll')
    sc.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
    sc.set_overlay_scrolling(False)
    sc.set_kinetic_scrolling(True)
    sc.set_propagate_natural_height(False)
    sc.set_min_content_height(0)
    sc.set_propagate_natural_width(False)
    sc.set_min_content_width(0)
    sc.add(intro)
    stack.add_named(sc,str(index))
# A single selection model drives both keyboard and pointer navigation.
# `select` stays as the hidden plan index; the visible control is the
# Ubuntu-style partition table below, driven entirely by clicks.
select=Gtk.ComboBoxText()
disk.add(Gtk.Label(label='Click a partition to install on it. Mount point and Format are in the list — nothing to type.',
                   xalign=0,wrap=True,name='muted'))
# Columns: device, size, filesystem, free, mount, format, format-allowed,
# plan index (-1 = not installable), note shown when the row is clicked.
part_model=Gtk.ListStore(str,str,str,str,str,bool,bool,int,str)
part_view=Gtk.TreeView(model=part_model,name='partTable')
part_view.set_headers_visible(True)
part_view.set_enable_search(False)
for title,col,width in [('Device',0,ref_px(300)),('Size',1,ref_px(130)),
                        ('Filesystem',2,ref_px(170)),('Free',3,ref_px(130))]:
    # Ellipsize lazmi hai: baghair is ke lamba device text
    # ('/dev/vdc3 · Linux partition') column ki minimum chauraai
    # ban jata tha aur 800x600 par poori installer window 817px
    # ho kar screen se bahir chali jati thi (build 230). Column
    # min_width hi asal hadd hai; zyada text … se kat jaye.
    renderer=Gtk.CellRendererText(ypad=ref_px(8),xpad=ref_px(12),
                                  ellipsize=Pango.EllipsizeMode.END)
    column=Gtk.TreeViewColumn(title,renderer,text=col)
    column.set_min_width(width)
    column.set_expand(col==0)  # full-screen: device naam poora dikhe, katay nahi
    part_view.append_column(column)
mount_choices=Gtk.ListStore(str)
for choice in ('/','/boot/efi','swap','Do not use'):mount_choices.append([choice])
mount_renderer=Gtk.CellRendererCombo(model=mount_choices,text_column=0,editable=False,
                                     has_entry=False,ypad=ref_px(4),xpad=ref_px(10),
                                     ellipsize=Pango.EllipsizeMode.END)
mount_column=Gtk.TreeViewColumn('Mount point',mount_renderer,text=4)
mount_column.set_min_width(ref_px(150))
part_view.append_column(mount_column)
format_renderer=Gtk.CellRendererToggle(ypad=ref_px(6))
format_column=Gtk.TreeViewColumn('Format',format_renderer,active=5,activatable=6)
format_column.set_min_width(ref_px(85))
part_view.append_column(format_column)
def paint_cell(column,renderer,model,it,_data=None):
    # Explicit selected-row paint: CSS :selected on the treeview was
    # flaky after preselect (model selected, row unpainted, run 109
    # band=2), so the active plan row paints cyan at cell level.
    plan=active() if 'active' in globals() else None
    index=model[it][7]
    chosen=bool(plan and index>=0 and index<len(devices)
                and devices[index]['disk']['path']==plan['disk']['path']
                and devices[index]['root']==plan['root'])
    # Square cell band nahi; rounded pill ui.rounded_tree_selection
    # banata hai, yahan sirf text safed hota hai.
    renderer.props.cell_background_rgba=None
    if hasattr(renderer.props,'foreground_rgba'):
        renderer.props.foreground_rgba=Gdk.RGBA(1,1,1,1) if chosen else None
for column in part_view.get_columns():
    for renderer in column.get_cells():
        column.set_cell_data_func(renderer,paint_cell)
ui.rounded_tree_selection(part_view)
part_scroll=Gtk.ScrolledWindow(name='partScroll')
part_scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
part_scroll.set_overlay_scrolling(False)
part_scroll.set_min_content_height(min(ref_px(262),int(_screen_h*0.32)))
part_scroll.set_max_content_height(ref_px(262))
part_scroll.set_propagate_natural_height(False)
part_scroll.add(part_view)
disk.add(part_scroll)
drives=part_view  # old name kept for tests/tools that look for the list
options=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(9))
options.set_no_show_all(True)
disk.add(options)
# Size by slider (blank disks); exact MB typing is advanced-only, below.
size_row=Gtk.Box(spacing=ref_px(14))
options.add(size_row)
size_row.add(Gtk.Label(label='Root size'))
use_all=Gtk.CheckButton(label='Use all space')
use_all.set_active(True)
size_row.add(use_all)
size_scale=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,16,24,1)
size_scale.set_draw_value(False)
size_scale.set_sensitive(False)
size_row.pack_start(size_scale,True,True,0)
size_label=Gtk.Label(label='All space')
size_row.add(size_label)
# Advanced exact-MB entry Root size ke foran neeche hai: pehle yeh
# encrypt/recovery ke baad tha, page scroll ke neeche chhup jata tha
# aur tour ka fallback click Encrypt checkbox par par gaya (build 154).
advanced=Gtk.Expander(label='Advanced (optional)')
size=Gtk.Entry(placeholder_text='Exact root size in MB (empty = all space)',width_chars=34,max_length=9)
size.set_input_purpose(Gtk.InputPurpose.DIGITS)
advanced.add(size)
options.add(advanced)
row=Gtk.Box(spacing=ref_px(14))
options.add(row)
fmt=Gtk.CheckButton(label='Format ext4')
row.add(fmt)
win_check=Gtk.CheckButton(label='Add Windows Boot Manager')
row.add(win_check)
row.add(Gtk.Label(label='Swap'))
swap=Gtk.ComboBoxText()
row.pack_start(swap,True,True,0)
# Encryption (LUKS2).  Validated by
# system_tools here, again in sadique-deploy, and again in the copy
# backend; the passphrase travels only inside the install request to
# the root helper, never to a file or log.
encrypt_check=Gtk.CheckButton(
    label='Encrypt this disk (LUKS2) — passphrase asked at every boot')
encrypt_row=Gtk.Box(spacing=ref_px(14))
encrypt_pass=Gtk.Entry(visibility=False,max_length=128,
                       placeholder_text='Encryption passphrase (12+ characters)')
encrypt_repeat=Gtk.Entry(visibility=False,max_length=128,
                         placeholder_text='Confirm encryption passphrase')
for field in (encrypt_pass,encrypt_repeat):
    field.set_input_purpose(Gtk.InputPurpose.PASSWORD)
    field.set_name('acctEntry')
    encrypt_row.pack_start(ui.password_row(field,'encryption passphrase'),
                           True,True,0)
encrypt_row.set_no_show_all(True)
options.add(encrypt_check)
options.add(encrypt_row)
# Recovery partition: 4 GiB is always carved from the tail of the
# selected OS partition (blank disk: from the selected disk space).
# Windows/neighbouring partitions are never shrunk.
recovery_label=Gtk.Label(
    label='Recovery: 4 GB from selected OS partition · boot “SadiqueOS Recovery” to recover whole OS',
    xalign=0,wrap=True,name='muted')
options.add(recovery_label)
try:
    recovery_boot='sadique.recovery=1' in Path('/proc/cmdline').read_text().split()
except OSError:
    recovery_boot=False
recovery_row=Gtk.Box(spacing=ref_px(14))
keep_files=Gtk.RadioButton(label='Keep my files')
factory_reset=Gtk.RadioButton.new_from_widget(keep_files)
factory_reset.set_label('Factory reset — erase everything')
keep_files.set_active(True)
recovery_row.add(keep_files);recovery_row.add(factory_reset)
recovery_row.set_no_show_all(not recovery_boot)
options.add(recovery_row)
warning=Gtk.Box(name='warning',spacing=ref_px(18),margin_top=ref_px(8))
warning.set_size_request(-1,ref_px(88));warning.set_hexpand(True)
# Demo warning mark: an amber outline triangle with a centred bang, drawn
# vectorially so it stays exact at every resolution.
warn_icon=Gtk.DrawingArea()
warn_icon.set_size_request(ref_px(58),ref_px(58));warn_icon.set_valign(Gtk.Align.CENTER)
warn_icon.set_halign(Gtk.Align.CENTER);warn_icon.set_margin_left(ref_px(24))
def draw_warning(widget,cr):
    width,height=widget.get_allocated_width(),widget.get_allocated_height()
    cx,top=width/2,ref_px(4)
    cr.set_source_rgba(1,.72,.12,.18)
    cr.move_to(cx,top-ref_px(3));cr.line_to(width-ref_px(1),height-ref_px(1));cr.line_to(ref_px(1),height-ref_px(1));cr.close_path();cr.fill()
    cr.set_source_rgb(1,.74,.14);cr.set_line_width(max(2,ref_px(3)));cr.set_line_join(1);cr.set_line_cap(1)
    cr.move_to(cx,top);cr.line_to(width-ref_px(4),height-ref_px(5));cr.line_to(ref_px(4),height-ref_px(5));cr.close_path();cr.stroke()
    cr.move_to(cx,ref_px(24));cr.line_to(cx,ref_px(39));cr.stroke()
    cr.arc(cx,ref_px(47),max(2,ref_px(2)),0,6.2832);cr.fill()
    return False
warn_icon.connect('draw',draw_warning)
warning.add(warn_icon)
warn_divider=Gtk.Separator(orientation=Gtk.Orientation.VERTICAL,margin_top=ref_px(18),margin_bottom=ref_px(18));warning.add(warn_divider)
warn_text=Gtk.Label(xalign=0,wrap=True,valign=Gtk.Align.CENTER,margin_right=ref_px(24))
warn_text.set_markup('<span foreground="#ffc233" weight="bold" size="large">Back up your files before installing.</span>\n<span foreground="#f2f6ff">No changes have been made.</span>')
warning.add(warn_text)
disk.add(warning)
tools=Gtk.Box(spacing=ref_px(10),name='toolbox')
# Square glass buttons with centred glyphs; the long label lives in the
# tooltip and accessible name so the nav row stays like the demo.
edit=Gtk.Button(tooltip_text='Partition manager');edit.set_size_request(ref_px(58),ref_px(58));edit.set_valign(Gtk.Align.CENTER)
edit_icon=ui.drive_image(ref_px(36));edit_icon.set_halign(Gtk.Align.CENTER);edit_icon.set_valign(Gtk.Align.CENTER);edit.add(edit_icon)
edit.get_accessible().set_name('Partition manager')
tools.add(edit)
rescan=Gtk.Button(tooltip_text='Refresh drives');rescan.set_size_request(ref_px(58),ref_px(58));rescan.set_valign(Gtk.Align.CENTER)
refresh_icon=ui.symbol('view-refresh',ref_px(22));refresh_icon.set_halign(Gtk.Align.CENTER);refresh_icon.set_valign(Gtk.Align.CENTER);rescan.add(refresh_icon)
rescan.get_accessible().set_name('Refresh drives')
tools.add(rescan)
tools.set_no_show_all(True)
edit.show_all()
rescan.show_all()
# ---- Account page: picture, username, password strength, optional PIN ----
# The chosen account travels to the privileged deploy helper as a 0600
# JSON payload (see write_account_payload); the install request itself
# keeps its original shape so the current backend keeps working.  The
# PIN never leaves this process in plain form: only a salted scrypt
# record is written to the payload.
RESERVED_USERNAMES={'root','daemon','bin','sys','sync','games','man','lp',
    'mail','news','uucp','proxy','www-data','backup','list','irc','gnats',
    'nobody','systemd-network','systemd-resolve','systemd-timesync',
    'messagebus','lightdm','sshd','casper','ubuntu','admin','administrator'}
USERNAME_RE=re.compile(r'^[a-z_][a-z0-9_-]{0,31}$')
COMMON_PASSWORDS={'password','password123','1234567890','qwerty123','letmein123',
    'sadiqueos','pakistan','iloveyou','admin1234','welcome123'}
WEAK_PINS={'0000','1111','2222','3333','4444','5555','6666','7777','8888','9999',
    '1234','4321','0123','3210','1212','2121','1122','2580','0852','6969','1004','2000'}
AVATAR_PRESETS=[((0.05,0.35,0.85),(0.10,0.75,0.95)),   # indigo -> cyan
                ((0.35,0.15,0.75),(0.75,0.30,0.95)),   # violet
                ((0.02,0.45,0.45),(0.10,0.85,0.65)),   # teal
                ((0.85,0.45,0.05),(0.98,0.75,0.15)),   # amber
                ((0.75,0.12,0.35),(0.98,0.40,0.55)),   # rose
                ((0.16,0.22,0.42),(0.38,0.52,0.85))]   # slate blue
avatar_state={'preset':0,'pixbuf':None}
account_payload_path=None
def display_name_for(name):
    words=[w for w in re.split(r'[_\-]+',name) if w]
    return ' '.join(w.capitalize() for w in words) or 'Sadique'
def full_name_error(name):
    if not name:return 'Enter your full name.'
    if len(name)>64:return 'Full name must be 64 characters or fewer.'
    if not re.match(r"^[A-Za-z][A-Za-z ._'’-]*$",name):
        return 'Full name: letters, spaces, . \' or - only.'
    return ''
def suggest_username(full):
    slug=re.sub(r'[^a-z0-9]+','_',full.strip().lower()).strip('_')
    slug=re.sub(r'_+','_',slug)[:32].strip('_-')
    if slug and not slug[0].isalpha():slug='u_'+slug
    return slug or 'sadique'
def username_error(name):
    if not name:return 'Choose a username.'
    if len(name)>32:return 'Username must be 32 characters or fewer.'
    if not USERNAME_RE.match(name):
        return 'Use lowercase letters, digits, - or _, starting with a letter or _.'
    if name in RESERVED_USERNAMES:return 'That username is reserved by the system.'
    return ''
def password_score(pwd,username=''):
    """0 (very weak) .. 4 (excellent); advisory meter + minimum gate."""
    if not pwd:return 0
    classes=sum(bool(re.search(p,pwd)) for p in (r'[a-z]',r'[A-Z]',r'[0-9]',r'[^A-Za-z0-9]'))
    points=(len(pwd)>=10)+(len(pwd)>=14)+(classes>=2)+(classes>=3)+\
           (classes==4 or len(pwd)>=18)
    lowered=pwd.lower()
    if lowered in COMMON_PASSWORDS or 'password' in lowered:points-=2
    if username and len(username)>=3 and username.lower() in lowered:points-=1
    if len(set(pwd))<=3:points-=2
    if re.search(r'(.)\1\1',pwd):points-=1
    return max(0,min(4,points-1)) if len(pwd)>=10 else min(1,max(0,points-2))
STRENGTH_WORDS=['Very weak','Weak','Fair','Good','Excellent']
def pin_error(pin,pin_repeat):
    if not pin and not pin_repeat:return ''   # PIN is optional
    if not (len(pin)==4 and pin.isdigit()):return 'PIN must be exactly 4 digits, or leave it empty.'
    if pin in WEAK_PINS:return 'That PIN is too easy to guess. Choose another.'
    if pin!=pin_repeat:return 'PINs do not match. Enter the same PIN twice.'
    return ''
def _draw_avatar(widget,cr,size,preset,pixbuf,initial,selected=False):
    cx=cy=size/2;radius=size/2-2
    cr.arc(cx,cy,radius,0,6.2832);cr.clip()
    if pixbuf is not None:
        scale=max(size/pixbuf.get_width(),size/pixbuf.get_height())
        cr.save();cr.translate(cx-pixbuf.get_width()*scale/2,cy-pixbuf.get_height()*scale/2)
        cr.scale(scale,scale);Gdk.cairo_set_source_pixbuf(cr,pixbuf,0,0);cr.paint();cr.restore()
    else:
        (r1,g1,b1),(r2,g2,b2)=AVATAR_PRESETS[preset%len(AVATAR_PRESETS)]
        grad=cairo.LinearGradient(0,0,size,size)
        grad.add_color_stop_rgb(0,r1,g1,b1);grad.add_color_stop_rgb(1,r2,g2,b2)
        cr.set_source(grad);cr.paint()
        cr.set_source_rgba(1,1,1,.92)
        cr.select_font_face('Lato',cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(size*0.44)
        ext=cr.text_extents(initial)
        cr.move_to(cx-ext.width/2-ext.x_bearing,cy-ext.height/2-ext.y_bearing)
        cr.show_text(initial)
    cr.reset_clip();cr.new_path()
    cr.set_line_width(3 if selected else 1.5)
    cr.set_source_rgba(0,.88,.98,.95) if selected else cr.set_source_rgba(.45,.75,1,.55)
    cr.arc(cx,cy,radius-1,0,6.2832);cr.stroke()
    return False
def _initial():
    name=full_name.get_text().strip() or username.get_text().strip()
    return name[0].upper() if name and name[0].isalpha() else 'S'
account.set_spacing(ref_px(4))
account_top=Gtk.Box(spacing=ref_px(24))
account.add(account_top)
avatar_btn=Gtk.Button(name='avatarBtn',tooltip_text='Choose a picture')
avatar_btn.set_size_request(ref_px(72),ref_px(72))
avatar_btn.get_accessible().set_name('Choose a picture')
avatar_draw=Gtk.DrawingArea()
avatar_draw.set_size_request(ref_px(66),ref_px(66))
avatar_draw.connect('draw',lambda w,cr:_draw_avatar(
    w,cr,min(w.get_allocated_width(),w.get_allocated_height()),
    avatar_state['preset'],avatar_state['pixbuf'],_initial()))
avatar_btn.add(avatar_draw)
account_top.add(avatar_btn)
account_side=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(4))
account_top.pack_start(account_side,True,True,0)
account_heading=Gtk.Label(label='Sadique',name='heading',xalign=0)
account_heading.set_no_show_all(True)
account_side.add(Gtk.Label(label='Full name',name='muted',xalign=0))
full_name=Gtk.Entry(placeholder_text='Full name (e.g. Sadique Sadiq)',max_length=64)
full_name.set_text('Sadique')
account_side.add(full_name)
account_side.add(Gtk.Label(label='Username',name='muted',xalign=0))
username=Gtk.Entry(placeholder_text='Username (e.g. sadique)',max_length=32)
username.set_text('sadique')
username.set_input_purpose(Gtk.InputPurpose.ALPHA)
account_side.add(username)
username_hint=Gtk.Label(name='fieldHint',xalign=0,wrap=True)
account_side.add(username_hint)
_username_state={'touched':False,'syncing':False}
def _username_edited(*_):
    if not _username_state['syncing']:_username_state['touched']=True
username.connect('changed',_username_edited)
def _full_name_edited(*_):
    # Full name se username suggestion auto, lekin user ne username
    # khud edit kar diya ho to usay kabhi overwrite nahi karte.
    if not _username_state['touched']:
        _username_state['syncing']=True
        username.set_text(suggest_username(full_name.get_text()))
        _username_state['syncing']=False
full_name.connect('changed',_full_name_edited)
preset_row=Gtk.Box(spacing=ref_px(12))
account.add(preset_row)
preset_row.add(Gtk.Label(label='Picture',name='muted',valign=Gtk.Align.CENTER))
preset_buttons=[]
for index in range(len(AVATAR_PRESETS)):
    btn=Gtk.Button(name='presetBtn',tooltip_text='Picture preset %d'%(index+1),
                   valign=Gtk.Align.CENTER)
    btn.set_size_request(ref_px(42),ref_px(42))
    btn.get_accessible().set_name('Picture preset %d'%(index+1))
    draw=Gtk.DrawingArea()
    draw.set_size_request(ref_px(38),ref_px(38))
    draw.connect('draw',lambda w,cr,i=index:_draw_avatar(
        w,cr,min(w.get_allocated_width(),w.get_allocated_height()),i,None,_initial(),
        selected=avatar_state['pixbuf'] is None and avatar_state['preset']==i))
    btn.add(draw)
    def pick_preset(_btn,i=index):
        avatar_state['preset']=i;avatar_state['pixbuf']=None
        avatar_draw.queue_draw()
        for b in preset_buttons:b.get_child().queue_draw()
    btn.connect('clicked',pick_preset)
    preset_buttons.append(btn)
    preset_row.add(btn)
choose_pic=Gtk.Button(name='choosePic',label='Choose file…',valign=Gtk.Align.CENTER)
preset_row.add(choose_pic)
def choose_picture(_btn):
    dialog=Gtk.FileChooserDialog(title='Choose a picture',transient_for=win,
                                 action=Gtk.FileChooserAction.OPEN)
    dialog.add_buttons('_Cancel',Gtk.ResponseType.CANCEL,
                       '_Choose',Gtk.ResponseType.ACCEPT)
    images=Gtk.FileFilter();images.set_name('Images')
    images.add_mime_type('image/png');images.add_mime_type('image/jpeg')
    dialog.add_filter(images)
    if dialog.run()==Gtk.ResponseType.ACCEPT and dialog.get_filename():
        try:
            pixbuf=GdkPixbuf.Pixbuf.new_from_file(dialog.get_filename())
            side=min(pixbuf.get_width(),pixbuf.get_height())
            cropped=pixbuf.new_subpixbuf((pixbuf.get_width()-side)//2,
                                         (pixbuf.get_height()-side)//2,side,side)
            avatar_state['pixbuf']=cropped.scale_simple(256,256,GdkPixbuf.InterpType.HYPER)
            avatar_draw.queue_draw()
            for b in preset_buttons:b.get_child().queue_draw()
            status.set_text('Picture chosen.')
        except GLib.Error:
            status.set_text('That file could not be read as a picture.')
    dialog.destroy()
choose_pic.connect('clicked',choose_picture)
avatar_btn.connect('clicked',choose_picture)
password=Gtk.Entry(visibility=False,placeholder_text='New password (at least 10 characters)')
repeat=Gtk.Entry(visibility=False,placeholder_text='Confirm password')
for field in (password,repeat):
    field.set_input_purpose(Gtk.InputPurpose.PASSWORD)
account.add(Gtk.Label(label='Password',name='muted',xalign=0))
account.add(ui.password_row(password,'password'))
strength_row=Gtk.Box(spacing=ref_px(14))
account.add(strength_row)
strength_draw=Gtk.DrawingArea()
strength_draw.set_size_request(-1,ref_px(10))
strength_draw.set_valign(Gtk.Align.CENTER)
def draw_strength(widget,cr):
    width,height=widget.get_allocated_width(),widget.get_allocated_height()
    score=password_score(password.get_text(),username.get_text().strip())
    colors=[(.95,.35,.45),(.98,.55,.25),(.98,.80,.20),(.35,.85,.45),(.15,.90,.85)]
    seg_w=(width-3*ref_px(8))/4
    for i in range(4):
        x=i*(seg_w+ref_px(8));radius=height/2
        cr.new_sub_path()
        cr.arc(x+radius,height/2,radius,3.1416,4.7124)
        cr.arc(x+seg_w-radius,height/2,radius,4.7124,6.2832)
        cr.arc(x+seg_w-radius,height/2,radius,0,1.5708)
        cr.arc(x+radius,height/2,radius,1.5708,3.1416)
        cr.close_path()
        if i<score:cr.set_source_rgb(*colors[score])
        else:cr.set_source_rgba(.45,.60,.90,.28)
        cr.fill()
    return False
strength_draw.connect('draw',draw_strength)
strength_row.pack_start(strength_draw,True,True,0)
strength_label=Gtk.Label(name='strengthLabel',label='')
strength_row.add(strength_label)
account.add(Gtk.Label(label='Confirm password',name='muted',xalign=0))
account.add(ui.password_row(repeat,'password'))
pin_row=Gtk.Box(spacing=ref_px(14))
account.add(pin_row)
pin=Gtk.Entry(visibility=False,placeholder_text='4-digit PIN (optional)',max_length=4)
pin_repeat=Gtk.Entry(visibility=False,placeholder_text='Confirm PIN',max_length=4)
for field in (pin,pin_repeat):
    field.set_input_purpose(Gtk.InputPurpose.PIN if hasattr(Gtk.InputPurpose,'PIN')
                            else Gtk.InputPurpose.DIGITS)
    field.set_invisible_char('•')
    pin_row.pack_start(ui.password_row(field,'PIN'),True,True,0)
pin_hint=Gtk.Label(name='fieldHint',xalign=0,yalign=0,wrap=True,
                   label='Optional PIN sign-in — reset later with your password.')
# Hint ko do line ki poori jagah pakki do: tang chauraai par text
# do line mein wrap hota hai aur purani 26px request par doosri
# line aadhi kati nazar aati thi (scroller ke kinare par bhi).
pin_hint.set_size_request(-1,ref_px(30))
pin_hint.set_margin_top(ref_px(2))
pin_hint.set_margin_bottom(ref_px(8))
account.add(pin_hint)
for _field in (full_name,username,password,repeat,pin,pin_repeat):_field.set_name('acctEntry')
def _digits_only(field):
    text=field.get_text();clean=''.join(c for c in text if c.isdigit())[:4]
    if clean!=text:
        pos=field.get_position();field.set_text(clean)
        field.set_position(min(pos,len(clean)))
pin.connect('changed',lambda f:_digits_only(f))
pin_repeat.connect('changed',lambda f:_digits_only(f))
def avatar_png_bytes():
    if avatar_state['pixbuf'] is not None:
        ok,data=avatar_state['pixbuf'].save_to_bufferv('png',[],[])
        return bytes(data) if ok else b''
    surface=cairo.ImageSurface(cairo.FORMAT_ARGB32,256,256)
    cr=cairo.Context(surface)
    (r1,g1,b1),(r2,g2,b2)=AVATAR_PRESETS[avatar_state['preset']%len(AVATAR_PRESETS)]
    grad=cairo.LinearGradient(0,0,256,256)
    grad.add_color_stop_rgb(0,r1,g1,b1);grad.add_color_stop_rgb(1,r2,g2,b2)
    cr.set_source(grad);cr.paint()
    cr.set_source_rgba(1,1,1,.92)
    cr.select_font_face('Lato',cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(112)
    ext=cr.text_extents(_initial())
    cr.move_to(128-ext.width/2-ext.x_bearing,128-ext.height/2-ext.y_bearing)
    cr.show_text(_initial())
    buffer=io.BytesIO();surface.write_to_png(buffer)
    return buffer.getvalue()
def pin_record(pin_text):
    salt=secrets.token_bytes(16)
    digest=hashlib.scrypt(pin_text.encode(),salt=salt,n=32768,r=8,p=1,
                          dklen=32,maxmem=64*1024*1024)
    return {'kdf':'scrypt','n':32768,'r':8,'p':1,
            'salt':base64.b64encode(salt).decode(),
            'hash':base64.b64encode(digest).decode()}
def write_account_payload():
    """Hand the account choices to the privileged deploy helper.

    Written 0600 in the live session runtime dir (fallback /tmp) just
    before the install starts and removed when it finishes.  Contains
    the username, display name, avatar PNG and the salted PIN hash
    record -- never the plain PIN or password.  The deploy/copy
    backend must consume this file to create the chosen user, install
    the avatar (AccountsService icon + ~/.face) and store the PIN
    record at /var/lib/sadique/pin/<username>.json (root:lightdm 0660,
    directory 0770) for the greeter/PAM PIN check.
    """
    global account_payload_path
    name=username.get_text().strip()
    payload={'version':1,'username':name,'display_name':full_name.get_text().strip(),
             'avatar_png_base64':base64.b64encode(avatar_png_bytes()).decode(),
             'pin':pin_record(pin.get_text()) if pin.get_text() else None}
    runtime=os.environ.get('XDG_RUNTIME_DIR') or '/tmp'
    path=os.path.join(runtime,'sadique-account.json')
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW,0o600)
    try:
        os.fchmod(fd,0o600)
        data=json.dumps(payload).encode()
        while data:
            data=data[os.write(fd,data):]
    finally:
        os.close(fd)
    account_payload_path=path
    return path
# Body ki asal chauraai ke hisaab se chars cap: fixed 56/64/76
# chars ki natural width lock se barh kar window ko chaura karti thi.
_body_chars=max(36,int((_content_w-ref_px(334)-px(64))/
                       max(7,_installer_font_px()*0.50)))
details=Gtk.Label(name='detailsCard',xalign=0,yalign=0,wrap=True,
                  max_width_chars=_body_chars)
details.set_line_wrap_mode(2)  # WORD_CHAR: lambi line card se bahir na katay
review.add(details)
review.add(Gtk.Label(label='Back up important files. Check the drive above is the one you mean.',xalign=0,name='warning',wrap=True))
def confirm_row(text):
    # Separate wrapping label: a CheckButton's own label refuses to wrap
    # and stretches the whole installer window sideways.
    box=Gtk.CheckButton()
    box.set_active(False)
    label=Gtk.Label(label=text,xalign=0,yalign=0,wrap=True,
                    max_width_chars=max(32,_body_chars-4))
    label.set_use_underline(True)
    label.set_mnemonic_widget(box)
    label.set_size_request(-1,ref_px(58))
    row=Gtk.Box(spacing=ref_px(8))
    row.add(box)
    row.pack_start(label,True,True,0)
    # Poori row clickable: sirf 19px box par click mushkil tha,
    # label par click kuch nahi karta tha (run 209/210 backup tick
    # fail). Label/row kahin bhi click ho to tick toggle ho.
    hit=Gtk.EventBox(visible_window=False)
    hit.add(row)
    hit.connect('button-press-event',
                lambda *_:(box.set_active(not box.get_active()),True)[1])
    review.add(hit)
    return box,label
backup_check,backup_label=confirm_row(
    'I have _backed up important files from this drive (or there is nothing on it to keep).')
# Click-to-confirm replaces typing "INSTALL /dev/…" (Ubuntu asks with
# clicks too); the wrong-drive dialog after this still defaults to Cancel.
check,confirm_label=confirm_row(
    '_Confirm: install SadiqueOS on the drive above. I understand its target will be changed.')
copy.add(ui.icon('logo',120))
progress=Gtk.ProgressBar(show_text=True)
copy.add(progress)
elapsed=Gtk.Label(name='muted')
copy.add(elapsed)
status=Gtk.Label(xalign=0,yalign=0,wrap=True,max_width_chars=_body_chars)
body.add(status)
nav=Gtk.Box(spacing=px(12))
nav.pack_start(tools,False,False,0)
back=Gtk.Button(name='navBack',label='←    Back')
nav.pack_end(Gtk.Label(),False,False,0)
start=Gtk.Button(name='save',label='_Review installation')
start.set_use_underline(True)
forward=Gtk.Button(name='save',label='Next    →')
for b in (start,forward,back):
    b.set_size_request(ref_px(194),ref_px(65))
    b.set_no_show_all(True)
    nav.pack_end(b,False,False,0)
# Install complete par Restart ke saath Shut Down bhi: pehle sirf
# Restart tha (aur woh bhi stage 3 par hidden reh jata tha).
shutdown=Gtk.Button(name='navBack',label='Shut Down')
shutdown.set_size_request(ref_px(194),ref_px(65))
shutdown.set_no_show_all(True)
shutdown.connect('clicked',
                 lambda *_:subprocess.Popen(['systemctl','poweroff']))
nav.pack_end(shutdown,False,False,0)
body.add(nav)
busy=False
page_index=0
disk_ready=False
account_ready=False
cards=[]
def stage(n):
    global page_index
    page_index=n
    for i,(row,marker,title) in enumerate(stages,-2):
        marker.state='done' if i<n else 'current' if i==n else 'todo'
        marker.queue_draw()
        row.set_name('selected' if i==n else 'done' if i<n else 'rail')
    # Disk page keeps the demo's clean spacing: guidance text stays in the
    # status label for tests/screen readers but only errors are shown.
    status.set_visible(n>0)
    if n<0:
        heading.set_text('Welcome to SadiqueOS '+ui.os_version() if n==-2 else 'Language and region')
        stack.set_visible_child_name(str(n))
        tools.hide()
        back.set_visible(n==-1)
        start.hide()
        forward.show()
        forward.set_sensitive(True)
        forward.grab_focus()
        return
    heading.set_text((['Recover SadiqueOS','Create your account','Review recovery','Recovering SadiqueOS'] if recovery_boot else ['Choose a drive.','Create your account','Review installation','Installing SadiqueOS'])[n])
    stack.set_visible_child_name(str(n))
    tools.set_visible(n==0)
    back.set_visible(-2<n<3)
    shutdown.hide()
    start.set_visible(n==2)
    forward.set_visible(n<2)
    if n<3:
        validate()
        if n==1:(username if not username.get_text().strip() else password).grab_focus()
        if n==2:
            p=active()
            if p is None:
                details.set_text('No drive selected yet. Go back and choose a drive first.')
                confirm_label.set_label('_Confirm')
            else:
                boot='Preserve EFI  '+p['efi'] if p['root'] else 'Create GPT, BIOS and EFI partitions'
                root=(size.get_text()+' MB' if size.get_text() else 'All remaining space') if not p['root'] else p['root']
                drive=p['disk']
                model=(drive.get('model') or 'Unknown model').strip()
                details.set_text('Drive    '+model+'    ·    '+drive_size(drive['size'])+'    ('+drive['path']+')'+'\nTarget    '+target(p)+'    ·    mount point /\n\n'+boot+('\nAdd Windows Boot Manager' if p['dual'] else '')+
                    '\nLinux root    '+root+'  ·  '+('Format as ext4 and erase the target' if fmt.get_active() else 'Reuse empty ext4 without formatting')+
                    '\nSwap    '+swap.get_active_text()+
                    '\nRecovery      4 GB from selected OS partition'+(' · keep my files' if recovery_boot and keep_files.get_active() else ' · factory reset' if recovery_boot else '')+
                    '   ·   Encryption    '+('LUKS2 — passphrase at every boot' if encrypt_check.get_active() else 'Off')+
                    '\nAccount    '+username.get_text().strip()+
                    '   ·   Asia/Karachi'+('   ·   PIN sign-in    On' if pin.get_text() else '   ·   PIN sign-in    Off'))
                confirm_label.set_label('_Confirm: install on '+model+' ('+target(p)+'). '+
                    'Target will be '+('formatted and erased.' if fmt.get_active() else 'changed.'))
            backup_check.grab_focus()
            # Page hamesha oopar se khulay: pehle auto-scroll
            # neeche (checkbox tak) le jata tha aur summary ki
            # pehli line kati nazar aati thi. Content ab fit
            # hota hai; lamba ho to scrollbar indicator hai.
            def _show_top():
                adj=page_scrollers[2].get_vadjustment()
                adj.set_value(adj.get_lower())
                details.queue_draw()
                return False
            GLib.idle_add(_show_top)
            GLib.timeout_add(350,_show_top)
def advance(*_):
    if busy or not forward.get_sensitive():return
    if page_index<0:stage(page_index+1)
    elif page_index==0:stage(1)
    elif page_index==1:stage(2 if disk_ready else 0)
def previous(*_):
    if busy or page_index not in (-1,0,1,2):return
    check.set_active(False)
    backup_check.set_active(False)
    stage(page_index-1)
def navigate(_,event):
    if busy:return False
    if event.keyval==Gdk.KEY_Escape and page_index in (-1,0,1,2):
        previous()
        return True
    if page_index==0 and event.keyval==Gdk.KEY_Down and select.get_active()<0 and devices:
        select.set_active(0)
        return True
    # Run 216: drive row cyan band full (27424) lekin slider/next 0 --
    # row model mein selected thi magar plan options chhupe thay.
    # Row click pehle se selected plan par sirf sync_table karta tha
    # aur Down select>=0 par kuch nahi karta tha, is liye koi gesture
    # choose() dobara chala hi nahi sakta tha. Alt+D Alt+B/C ki tarah
    # idempotent hai: pehla eligible plan (dual variant pehle) seedha
    # select karta hai, pehle se wahi ho to choose() dobara chala kar
    # options/Use-all/validate asal state mein wapas lata hai. Dobara
    # dabnay se selection ulta nahi hota. Proof Next ka sensitive
    # hona hai, jo sirf ready plan par hota hai (validate()).
    if page_index==0 and event.state & Gdk.ModifierType.MOD1_MASK \
            and event.keyval in (Gdk.KEY_d,Gdk.KEY_D):
        if devices:
            if select.get_active()!=0:select.set_active(0)
            else:choose()
        return True
    # Alt+U: Use all space seedha ON (idempotent, toggle nahi).
    # Build 231: tick pehle se ON tha lekin tour ka fixed pixel
    # band layout shift (bara font/table) par tick se 50px oopar
    # reh gaya, bright=0 aur click bhi purani jagah par gaya.
    # Asal state route resolution se azaad hai: dobara dabnay se
    # tick ulta nahi hota, exact-MB entry saaf, slider end par.
    if page_index==0 and event.state & Gdk.ModifierType.MOD1_MASK \
            and event.keyval in (Gdk.KEY_u,Gdk.KEY_U):
        if active() and not active()['root']:
            size.set_text('')
            use_all.set_active(True)
            size_changed()
            validate()
        return True
    if event.state & Gdk.ModifierType.MOD1_MASK and event.keyval==Gdk.KEY_n:
        advance()
        return True
    # Run 212: review checkbox pixel proof baar baar fail huwa aur
    # retries tick toggle kartay rahay. Alt+B/Alt+C ab toggle nahi,
    # tick ko seedha ON kartay hain (idempotent): dobara dabnay se
    # tick ulta nahi hota. Mouse se user phir bhi untick kar sakta
    # hai. Proof Review button ka sensitive hona hai, jo sirf dono
    # tick ON honay par hota hai (validate()).
    if page_index==2 and event.state & Gdk.ModifierType.MOD1_MASK:
        if event.keyval in (Gdk.KEY_b,Gdk.KEY_B):
            backup_check.set_active(True);validate();return True
        if event.keyval in (Gdk.KEY_c,Gdk.KEY_C):
            check.set_active(True);validate();return True
    return False
win.connect('key-press-event',navigate)
forward.connect('clicked',advance)
back.connect('clicked',previous)
rescan.connect('clicked',lambda *_:refresh())
devices=[]
live=Path('/cdrom/casper/filesystem.squashfs').is_file()
def active():
    i=select.get_active()
    return devices[i] if 0<=i<len(devices) else None
def target(plan):
    return plan['root'] or plan['disk']['path']
def validate(*_):
    global disk_ready,account_ready
    if busy:return
    p=active()
    mb=size.get_text()
    mb_int=(int(mb) if mb.isascii() and mb.isdigit() and len(mb)<10
            else 0 if not mb else -1)
    encrypt_on=encrypt_check.get_active()
    if p and not p['root']:
        # Blank disk: root size must leave room for ESP, the optional
        # unencrypted /boot partition (encryption).  Only an EMPTY
        # entry means "use all space" (mb_int 0 sentinel); a typed
        # "0"/"000" is a real size request and must be rejected, not
        # silently treated as use-all (build 139 app_test mb='0').
        size_ok=(not mb or mb_int>0) and mb_int>=0 and systools.root_size_ok(
            p['disk']['size'],mb_int,encrypt_on)
    else:
        size_ok=not mb or (mb_int>0 and p and valid_size(p,mb_int))
    encrypt_err='' if recovery_boot else (systools.encryption_error(
        encrypt_on,encrypt_pass.get_text(),encrypt_repeat.get_text(),
        blank=bool(p and not p['root']),
        fmt='format' if fmt.get_active() else 'reuse') if p else '')
    encrypt_row.set_visible(encrypt_on)
    # Row is no-show-all so the first show_all keeps it hidden; the
    # fields themselves must be shown explicitly when encryption is on.
    encrypt_pass.set_visible(encrypt_on)
    encrypt_repeat.set_visible(encrypt_on)
    # Passphrase fields need room: shrink the partition list instead of
    # letting the fields slide under the footer.
    table_h=130 if encrypt_on else 205 if recovery_boot else 245
    part_scroll.set_min_content_height(
        min(ref_px(table_h),int(_screen_h*0.32)))
    part_scroll.set_max_content_height(ref_px(table_h))
    ready=bool(p and size_ok and swap.get_active_id()
               and not encrypt_err)
    disk_ready=ready
    pwd=password.get_text()
    name=username.get_text().strip()
    full_err=full_name_error(full_name.get_text().strip())
    name_err=username_error(name)
    score=password_score(pwd,name)
    pin_err=pin_error(pin.get_text(),pin_repeat.get_text())
    credentials=bool(not full_err and not name_err and not pin_err and len(pwd)>=10 and score>=2
                     and pwd==repeat.get_text() and not any(c in pwd for c in ':\n\r'))
    account_ready=credentials
    account_heading.set_text(full_name.get_text().strip() or display_name_for(name))
    username_hint.set_text(full_err or name_err or 'This is your sign-in name.')
    username_hint.set_name('fieldError' if name_err else 'fieldHint')
    username.get_style_context().add_class('error') if name_err else \
        username.get_style_context().remove_class('error')
    strength_label.set_text(STRENGTH_WORDS[score] if pwd else '')
    strength_draw.queue_draw()
    avatar_draw.queue_draw()
    for b in preset_buttons:b.get_child().queue_draw()
    pin_hint.set_text(pin_err or 'Optional PIN sign-in. Reset it later with your password.')
    pin_hint.set_name('fieldError' if pin_err else 'fieldHint')
    if page_index==0:
        # Only a real error breaks the demo spacing on the disk page.
        status.set_visible(bool(p and (not size_ok or encrypt_err)))
    if page_index==0 and p:
        if encrypt_err:status.set_text(encrypt_err)
        elif not size_ok:status.set_text('Root size must be 16000 to '+str(systools.max_root_mb(p['disk']['size'],encrypt_on))+' MB with these options, or tick Use all space.')
        elif not p['root']:status.set_text('Create GPT and ext4. Drag the size slider, or leave Use all space ticked.')
        elif p['dual']:status.set_text('Windows dual boot   ·   Keep '+p['efi']+'   ·   Linux root '+p['root'])
        else:status.set_text('4 GB recovery will be made from this selected partition; Windows will not be shrunk.')
    if page_index==1:
        if credentials:status.set_text('Account ready.'+(' PIN sign-in is on.' if pin.get_text() else ''))
        elif full_err:status.set_text(full_err)
        elif name_err:status.set_text(name_err)
        elif pin_err:status.set_text(pin_err)
        elif len(pwd)>=10 and score<2:
            status.set_text('Password is too weak. Mix letters, numbers and symbols, or make it longer.')
        else:status.set_text('Use at least 10 characters without a colon. Enter the same password twice.')
    if page_index==2:
        if not ready:status.set_text('Choose a valid drive and size to continue.')
        elif not credentials:status.set_text('Complete your account details to continue.')
        else:status.set_text('Tick both boxes to continue — nothing to type.')
    # Har page ka Next usi page ki shart se: Disk par drive ready,
    # Account par credentials ready.  Pehle Account ready honay par
    # bhi Next disk-ready se bandha tha aur disabled lagta tha.
    forward.set_sensitive(bool((page_index==0 and ready)
                               or (page_index==1 and credentials)))
    start.set_sensitive(bool(ready and credentials and backup_check.get_active() and check.get_active()))
def drive_size(n):
    # Demo units: 256 GB, 1 TB (whole numbers, no decimal noise).
    if n<2**30:return f"{round(n/2**20)} MB"
    if n>=2**40:
        value=n/2**40
        return f"{value:.0f} TB" if abs(value-round(value))<.05 else f"{value:.1f} TB"
    return f"{round(n/2**30)} GB"
syncing=False
def free_text(part):
    # lsblk reports fsavail only for mounted filesystems; installer targets
    # are unmounted, so unknown free space stays an honest dash.
    value=part.get('fsavail')
    try:value=int(value)
    except (TypeError,ValueError):return '—'
    return drive_size(value)
def part_rows():
    """Ubuntu-style rows: every partition of every candidate drive, with
    only the installable root/blank rows carrying a plan index."""
    rows=[];seen=set()
    for i,p in enumerate(devices):
        d=p['disk'];model=(d.get('model') or '').strip()
        if not p['root']:
            if d['path'] in seen:continue
            seen.add(d['path'])
            rows.append([d['path']+'   ·   '+(model or 'Blank disk'),drive_size(d['size']),
                         'blank disk',drive_size(d['size']),'/',
                         True,False,i,'Blank disk setup — GPT, boot partitions and ext4 will be created.'])
            continue
        if (d['path'],p['root']) in seen:continue  # dual on/off variants share rows
        seen.add((d['path'],p['root']))
        used=0
        for part in d.get('children',[]):
            used+=part.get('size',0)
            fs=part.get('fstype') or 'unformatted'
            if part['path']==p['root']:
                rows.append([part['path']+'   ·   Linux partition',drive_size(part['size']),fs,
                             free_text(part),'/',fs!='ext4',fs=='ext4',i,
                             'Linux root. Tick Format to erase it, or reuse it empty.'])
            elif part['path']==p['efi']:
                rows.append([part['path']+'   ·   EFI system',drive_size(part['size']),fs,
                             free_text(part),'/boot/efi',False,False,-1,
                             'EFI system partition — kept as it is.'])
            elif fs=='swap':
                rows.append([part['path']+'   ·   Swap',drive_size(part['size']),fs,
                             '—','swap',False,False,-1,'Existing swap — choose it below if you want it.'])
            elif fs in ('ntfs','BitLocker'):
                rows.append([part['path']+'   ·   Windows',drive_size(part['size']),fs,
                             free_text(part),'Do not use',False,False,-1,
                             'Windows partition — not touched. Install on the Linux partition instead.'])
            else:
                rows.append([part['path'],drive_size(part['size']),fs,
                             free_text(part),'Do not use',False,False,-1,
                             'Not an installable Linux partition — left untouched.'])
        free=d['size']-used
        if free>=2**30:
            rows.append([d['path']+'   ·   Free space',drive_size(free),'—',
                         drive_size(free),'Do not use',False,False,-1,
                         'Free space — open the partition manager (drive button below) to make a partition here.'])
    return rows
def pick(i):
    if 0<=i<len(devices):select.set_active(i)
def sync_table():
    global syncing
    syncing=True
    p=active()
    for row in part_model:
        if row[7]>=0 and p and devices[row[7]]['disk']['path']==p['disk']['path'] \
                and devices[row[7]]['root']==p['root']:
            row[4]='/';row[5]=fmt.get_active()
            part_view.get_selection().select_iter(row.iter)
            # Focus column is required: set_cursor(path) alone left
            # the preselected row unpainted (no cyan band, run 109)
            # even though get_selected() returned it.
            part_view.set_cursor(part_model.get_path(row.iter),
                                 part_view.get_column(0),False)
            # Repaint once idle: preselect during refresh left the
            # row selected in the model but unpainted on screen.
            path=part_model.get_path(row.iter)
            GLib.idle_add(lambda:(part_view.set_cursor(
                path,part_view.get_column(0),False),
                part_view.queue_draw(),Gdk.flush(),False)[3])
        elif row[7]>=0:
            row[4]='Do not use'
    syncing=False
    part_view.queue_draw()
def choose(*_):
    global syncing
    p=active()
    check.set_active(False)
    backup_check.set_active(False)
    options.set_no_show_all(False)
    options.show_all()
    options.set_visible(bool(p))
    warning.set_name('warningCompact' if p else 'warning')
    warning.set_size_request(ref_px(742),ref_px(64) if p else ref_px(105))
    warning.set_margin_top(ref_px(10) if p else ref_px(19))
    options.set_no_show_all(True)
    syncing=True
    size.set_text('')
    use_all.set_active(True)
    size_scale.set_sensitive(False)
    advanced.set_expanded(False)
    fmt.set_active(bool(p and not p['root']))
    fmt.set_sensitive(bool(p and p['root']))
    variants=[q for q in devices if p and q['disk']['path']==p['disk']['path'] and q['root']==p['root']]
    win_check.set_visible(len(variants)>1)
    win_check.set_active(bool(p and p['dual']))
    size_row.set_visible(bool(p and not p['root']))
    advanced.set_visible(bool(p and not p['root']))
    if p and not p['root']:
        max_gb=max(16,systools.max_root_mb(p['disk']['size'])//1000)
        size_scale.set_range(16,max_gb)
        size_scale.set_value(max_gb)
        size_label.set_text('All space ('+drive_size(p['disk']['size'])+')')
    swap.remove_all()
    swap.append('0','No swap')
    for n in ('2','4','8'):swap.append(n,n+' GiB swap file')
    if p:
        if p['root']:
            root=next(v for v in p['disk']['children'] if v['path']==p['root'])
            required=root.get('fstype')!='ext4'
            fmt.set_active(required)
            fmt.set_sensitive(not required)
        for path in swaps(p):swap.append(path,'Existing swap '+path)
        status.set_text('New GPT, boot partitions and ext4 root. Minimum 16 GB.' if not p['root'] else
                        'Only empty ext4 can be reused. Formatting erases all files on '+p['root']+'. EFI will be preserved.')
    # Encryption only on a blank-disk layout (separate /boot).
    blank=bool(p and not p['root'])
    encrypt_check.set_sensitive(blank or recovery_boot)
    if recovery_boot:encrypt_check.set_label('My disk is encrypted — enter passphrase')
    if not blank and not recovery_boot:encrypt_check.set_active(False)
    syncing=False
    # Reusing an existing root (dual boot) also reuses its existing swap
    # partition by default, like Ubuntu; the user can still pick No swap
    # or a swap file.  Defaulting to No swap here left the swap UUID out
    # of fstab and failed the dual check-disk grep silently (build 87).
    existing=swaps(p) if p and p['root'] else []
    if existing:swap.set_active_id(existing[0])
    # Swap file default 4 GiB (user 2027-01-02): 8GB RAM par bhi
    # Browser + AI model bhar jayen to swap + zram system bachate
    # hain. User chahe to No swap khud chun sakta hai.
    else:swap.set_active_id('4')
    # Use all storage pakka default: har choose par tick ON, exact
    # size khali, slider aakhir par aur band, label All space.
    if p and not p['root']:
        syncing=True
        use_all.set_active(True);size.set_text('')
        size_scale.set_value(size_scale.get_adjustment().get_upper())
        size_scale.set_sensitive(False)
        size_label.set_text('All space ('+drive_size(p['disk']['size'])+')')
        syncing=False
    sync_table()
    validate()
    # Options khulnay par poori window repaint: sirf damaged strip
    # paint honay se neeche ka glass ghayb reh jata tha (run 217).
    win.queue_resize();win.queue_draw()
    GLib.idle_add(lambda:(win.queue_resize(),win.queue_draw(),False)[2])
    GLib.timeout_add(150,lambda:(win.queue_resize(),win.queue_draw(),False)[2])
    if p:part_view.grab_focus()
    else:status.set_text('Click a partition in the list, or open the partition manager.' if devices else 'No drive selected.')
refresh_retries=0
def refresh():
    global devices,refresh_retries
    cards.clear()
    part_model.clear()
    select.remove_all()
    devices=[]
    try:
        if live:devices=available()
        for i,p in enumerate(devices):
            d=p['disk']
            part=next((v for v in d.get('children',[]) if v['path']==p['root']),d)
            title='Windows dual boot' if p['dual'] else 'Linux partition' if p['root'] else 'Blank disk setup'
            cards.append(i)
            select.append_text(f"{title}    {target(p)}    {part['size']/2**30:.1f} GiB   {d.get('model') or ''}   EFI {p['efi']}")
        for row in part_rows():part_model.append(row)
        # Preselect the first eligible plan (dual-boot variant first when
        # Windows exists) so keyboard users and the CI tour never depend
        # on a Down keypress landing in the right widget.
        if devices:select.set_active(0)
        else:choose()
        if not live:status.set_text('Boot the live USB to install.')
        elif devices:status.set_text('Selected plan is highlighted. Click another partition to change it.')
        else:
            layout=subprocess.run(['lsblk','-nlo','NAME,FSTYPE,MOUNTPOINTS'],capture_output=True,text=True).stdout
            summary='   '.join(' '.join(l.split()) for l in layout.splitlines() if l.startswith(('sd','nvme','vd','mmcblk')))
            status.set_text('No eligible target. Check partition types and mounted volumes. '+summary[:165])
    except (OSError,ValueError,subprocess.SubprocessError,KeyError):
        devices=[]
        cards.clear()
        part_model.clear()
        select.remove_all()
        choose()
        status.set_text('Unable to verify disks. Installation disabled.')
    stage(0)
    if not live or not devices:status.set_visible(True)
    edit.set_sensitive(live)
    rescan.set_sensitive(live)
    # Drive enumeration can lag installer start in a VM (virtio disk
    # not yet settled / lsblk transiently empty): the list then stayed
    # empty forever because refresh ran only once (run 109: Choose a
    # drive with no vda row, slider=0). Retry for ~30 s; a manual
    # Refresh click also lands here and restarts the chain.
    if live and not devices and refresh_retries<15:
        refresh_retries+=1
        def retry():
            if live and not devices:refresh()
            return False
        GLib.timeout_add_seconds(2,retry)
    elif devices:
        refresh_retries=0
# ---------------------------------------------------------------------------
# Full partition manager (Ubuntu/GParted style), built into the installer.
# Nothing touches the disk while editing: every action goes into a queue,
# the bar graph and table preview the queued result, and Apply shows the
# whole queue again with a backup + destructive confirm before the
# privileged deploy helper re-validates and executes it.
import partitions as pm_core
pm={}
FS_COLORS={'ext4':(0,.62,.95),'btrfs':(0,.78,.68),'xfs':(.55,.38,.95),
           'fat32':(.98,.68,.12),'ntfs':(.30,.48,.95),'swap':(.90,.30,.62),
           'unformatted':(.45,.52,.68)}
def pm_disks():
    if pm.get('source') is not None:return pm['source']
    if not live:
        seen={}
        for plan in devices:seen[plan['disk']['path']]=plan['disk']
        return list(seen.values())
    try:
        from disks import disks as all_disks
        return all_disks()
    except Exception:
        return []
def pm_fmt(n):
    return drive_size(int(n))
def pm_sim():
    sim,errors=pm_core.validate(pm['disk'],pm['ops'])
    pm['sim'],pm['errors']=sim,errors
    return sim,errors
def pm_selected():
    for seg in pm.get('sim',[]):
        if seg['id']==pm.get('selected'):return seg
    return None
def pm_pending(seg_id):
    words=[]
    for op in pm['ops']:
        if op.get('id')!=seg_id:continue
        words.append({'create':'new','delete':'delete','format':'format '+op.get('fs',''),
                      'resize':'resize','move':'move','label':'label',
                      'flags':'flags','mount':'mount '+op.get('mount','')}.get(op['op'],op['op']))
    return ', '.join(words)
def pm_queue(op):
    sim,errors=pm_core.validate(pm['disk'],pm['ops']+[op])
    if errors:
        pm['status'].set_text('Cannot queue: '+'; '.join(errors))
        return False
    pm['ops'].append(op)
    if op['op']=='create':pm['selected']=op['id']
    pm_redraw()
    pm['status'].set_text('Queued: '+pm_core.describe(op)+'  —  nothing written yet.')
    return True
def pm_redraw():
    global syncing_pm
    if not pm.get('win'):return
    sim,errors=pm_sim()
    pm['bar'].queue_draw()
    syncing_pm=True
    pm['model'].clear()
    for seg in sim:
        name=(seg['path'] or 'New partition') if seg['kind']=='part' else 'Free space'
        pm['model'].append([seg['id'],name,seg['fs'] if seg['kind']=='part' else '—',
                            seg.get('mount') or 'Do not use',seg.get('label') or '',
                            pm_fmt(seg['size']),', '.join(seg.get('flags') or []),
                            pm_pending(seg['id']),seg['kind']])
    for row in pm['model']:
        if row[0]==pm.get('selected'):
            pm['view'].get_selection().select_iter(row.iter)
    # Queue list with per-operation remove buttons.
    for child in pm['queue'].get_children():pm['queue'].remove(child)
    if not pm['ops']:
        pm['queue'].add(Gtk.Label(label='Queue is empty — select a partition or free space above.',
                                  xalign=0,name='muted'))
    for index,op in enumerate(pm['ops']):
        row=Gtk.Box(spacing=ref_px(10))
        mark='⚠ ' if op in pm_core.destructive_ops([op]) else ''
        row.pack_start(Gtk.Label(label=f"{index+1}.  {mark}{pm_core.describe(op)}",
                                 xalign=0,wrap=True),True,True,0)
        remove=Gtk.Button(label='×',tooltip_text='Remove from queue')
        remove.set_size_request(ref_px(40),ref_px(40))
        remove.connect('clicked',lambda *_ ,i=index:(pm['ops'].pop(i),pm_redraw()))
        row.add(remove)
        pm['queue'].add(row)
    pm['queue'].show_all()
    seg=pm_selected()
    is_part=bool(seg and seg['kind']=='part')
    is_free=bool(seg and seg['kind']=='free')
    for key,ok in [('new',is_free),('delete',is_part),('resize',is_part),
                   ('format',is_part),('label',is_part),('flags',is_part)]:
        pm['buttons'][key].set_sensitive(ok)
    pm['buttons']['undo'].set_sensitive(bool(pm['ops']))
    pm['buttons']['clear'].set_sensitive(bool(pm['ops']))
    pm['buttons']['apply'].set_sensitive(bool(pm['ops']) and not errors)
    pm['apply'].set_sensitive(bool(pm['ops']) and not errors)
    if errors:
        pm['status'].set_text('Queue problem: '+'; '.join(errors))
    syncing_pm=False
syncing_pm=False
def pm_draw_bar(widget,cr):
    width,height=widget.get_allocated_width(),widget.get_allocated_height()
    total=max(1,pm['disk']['size'])
    x=0.0
    for seg in pm.get('sim',[]):
        w=max(3.0,width*seg['size']/total)
        if seg['kind']=='free':
            cr.set_source_rgba(.16,.22,.40,.95);cr.rectangle(x,6,w,height-12);cr.fill()
            cr.set_source_rgba(.45,.58,.85,.35);cr.set_line_width(1)
            step=ref_px(14)
            for hx in range(int(x)-int(height),int(x+w),int(step)):
                cr.move_to(hx,height-6);cr.line_to(hx+height,6);cr.stroke()
            cr.save();cr.rectangle(x,6,w,height-12);cr.clip()
            for hx in range(int(x)-int(height),int(x+w),int(step)):
                cr.move_to(hx,height-6);cr.line_to(hx+height,6);cr.stroke()
            cr.restore()
        else:
            r,g,b=FS_COLORS.get(seg['fs'],(.4,.5,.7))
            grad=__import__('cairo').LinearGradient(x,0,x,height)
            grad.add_color_stop_rgba(0,r,g,b,.95)
            grad.add_color_stop_rgba(1,r*.45,g*.45,b*.65,.95)
            cr.set_source(grad);cr.rectangle(x,6,w,height-12);cr.fill()
            cr.set_source_rgba(1,1,1,.28);cr.rectangle(x,6,w,(height-12)/2);cr.fill()
        if pm_pending(seg['id']):
            cr.set_source_rgba(1,.75,.15,.9);cr.set_line_width(2)
            cr.set_dash([6,4]);cr.rectangle(x+2,8,w-4,height-16);cr.stroke();cr.set_dash([])
        if seg['id']==pm.get('selected'):
            cr.set_source_rgb(.15,.95,1);cr.set_line_width(3)
            cr.rectangle(x+1.5,4.5,w-3,height-9);cr.stroke()
        if w>ref_px(92):
            cr.set_source_rgb(1,1,1);cr.select_font_face('Lato',0,1)
            cr.set_font_size(ref_px(17))
            name=(seg['path'] or 'New partition') if seg['kind']=='part' else 'Free space'
            cr.move_to(x+ref_px(12),height/2-ref_px(2));cr.show_text(name)
            cr.set_font_size(ref_px(15));cr.set_source_rgba(1,1,1,.88)
            cr.move_to(x+ref_px(12),height/2+ref_px(20))
            cr.show_text((seg['fs']+'  ' if seg['kind']=='part' else '')+pm_fmt(seg['size']))
        x+=w
    return False
def pm_bar_click(_,event):
    width=pm['bar'].get_allocated_width();total=max(1,pm['disk']['size'])
    at=event.x/width*total
    for seg in pm.get('sim',[]):
        if seg['start']<=at<seg['start']+seg['size']:
            pm['selected']=seg['id'];pm_redraw();return True
    return False
def pm_form(title,fields,build):
    """Glass form dialog; fields=[(label,widget)], build()->op or None."""
    dialog=Gtk.Window(title=title,name='sadiqueDialog',modal=True,decorated=False)
    dialog.set_transient_for(pm['win']);dialog.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
    ui.round_edges(dialog)
    shell=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(14),border_width=ref_px(22))
    dialog.add(shell)
    head=Gtk.Label(name='dialogTitle',label=title,xalign=0);shell.add(head)
    grid=Gtk.Grid(row_spacing=ref_px(12),column_spacing=ref_px(16))
    for i,(label,widget) in enumerate(fields):
        grid.attach(Gtk.Label(label=label,xalign=0),0,i,1,1)
        widget.set_hexpand(True)
        grid.attach(widget,1,i,1,1)
    shell.add(grid)
    note=Gtk.Label(xalign=0,wrap=True,max_width_chars=58,name='muted');shell.add(note)
    nav=Gtk.Box(spacing=ref_px(12))
    cancel=Gtk.Button(name='dialogBtn',label='_Cancel');cancel.set_use_underline(True)
    add=Gtk.Button(name='dialogBtnPrimary',label='_Add to queue');add.set_use_underline(True)
    for b in (cancel,add):b.set_size_request(ref_px(190),ref_px(56))
    nav.pack_end(add,False,False,0);nav.pack_end(cancel,False,False,0)
    shell.add(nav)
    result={}
    def confirm(*_):
        op=build()
        if op is None:return
        ops=op['ops'] if op.get('op')=='_multi' else [op]
        sim,errors=pm_core.validate(pm['disk'],pm['ops']+ops)
        if errors:
            note.set_text('Cannot queue: '+'; '.join(errors));return
        result['ops']=ops;dialog.destroy()
    cancel.connect('clicked',lambda *_:dialog.destroy())
    add.connect('clicked',confirm)
    dialog.connect('key-press-event',lambda _w,e:e.keyval==Gdk.KEY_Escape and dialog.destroy())
    dialog.show_all()
    # Modal via main loop nesting, like themed_dialog.
    while dialog.get_visible():
        Gtk.main_iteration_do(True)
    for op in result.get('ops',[]):
        pm['ops'].append(op)
        if op['op']=='create':pm['selected']=op['id']
    if result.get('ops'):
        pm_redraw()
        pm['status'].set_text('Queued: '+'; '.join(pm_core.describe(o) for o in result['ops'])
                              +'  —  nothing written yet.')
    return result.get('ops')
def pm_combo(choices,active=0):
    combo=Gtk.ComboBoxText()
    for choice in choices:combo.append_text(choice)
    combo.set_active(active)
    return combo
def pm_flag_checks(current):
    box=Gtk.Box(spacing=ref_px(14))
    checks={}
    for flag in pm_core.FLAGS:
        check=Gtk.CheckButton(label=flag);check.set_active(flag in current)
        checks[flag]=check;box.add(check)
    return box,checks
def pm_new(*_):
    seg=pm_selected()
    if not seg or seg['kind']!='free':return
    mib=1024**2;max_mb=int(seg['size']//mib)
    size=Gtk.SpinButton.new_with_range(min(256,max_mb),max_mb,256)
    size.set_value(max_mb)
    slider=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,min(256,max_mb),max_mb,256)
    slider.set_value(max_mb);slider.set_draw_value(False)
    slider.connect('value-changed',lambda w:size.set_value(w.get_value()))
    size.connect('value-changed',lambda w:slider.set_value(w.get_value()))
    size_box=Gtk.Box(spacing=ref_px(10));size_box.pack_start(slider,True,True,0)
    size_box.add(size);size_box.add(Gtk.Label(label='MiB'))
    fs=pm_combo(pm_core.FILESYSTEMS,0)
    mount=pm_combo(pm_core.MOUNTS,4)
    label=Gtk.Entry(placeholder_text='Label (optional)',max_length=32)
    flag_box,checks=pm_flag_checks([])
    def build():
        # Queue se aik create hataya gaya ho to ginti wala number
        # maujooda create id se takra jata tha; hamesha sab se baray
        # maujooda number se aage ka lo.
        used=[int(op['id'][3:]) for op in pm['ops']
              if op['op']=='create' and op.get('id','').startswith('new')
              and op['id'][3:].isdigit()]
        number=1+(max(used) if used else 0)
        return {'op':'create','id':f'new{number}','start':int(seg['start']),
                'size':int(size.get_value())*mib,'fs':fs.get_active_text(),
                'label':label.get_text().strip(),'mount':mount.get_active_text(),
                'flags':[f for f,c in checks.items() if c.get_active()]}
    pm_form('New partition in '+pm_fmt(seg['size'])+' free space',
            [('Size',size_box),('Filesystem',fs),('Mount point',mount),
             ('Label',label),('Flags',flag_box)],build)
def pm_format(*_):
    seg=pm_selected()
    if not seg or seg['kind']!='part':return
    fs=pm_combo(pm_core.FILESYSTEMS,
                pm_core.FILESYSTEMS.index(seg['fs']) if seg['fs'] in pm_core.FILESYSTEMS else 0)
    mount=pm_combo(pm_core.MOUNTS,
                   pm_core.MOUNTS.index(seg['mount']) if seg.get('mount') in pm_core.MOUNTS else 4)
    label=Gtk.Entry(text=seg.get('label') or '',max_length=32)
    warn=Gtk.Label(label='⚠ Formatting erases everything on '+seg['path']+'.',xalign=0)
    def build():
        ops=[{'op':'format','id':seg['id'],'fs':fs.get_active_text(),
              'label':label.get_text().strip()}]
        if mount.get_active_text()!='Do not use':
            ops.append({'op':'mount','id':seg['id'],'mount':mount.get_active_text()})
        return {'op':'_multi','ops':ops}
    pm_form('Format '+seg['path'],
            [('Filesystem',fs),('Mount point',mount),('Label',label),('',warn)],build)
def pm_resize(*_):
    seg=pm_selected()
    if not seg or seg['kind']!='part':return
    mib=1024**2
    sim=pm['sim'];index=sim.index(seg)
    after=sim[index+1]['size'] if index+1<len(sim) and sim[index+1]['kind']=='free' else 0
    before=sim[index-1]['size'] if index and sim[index-1]['kind']=='free' else 0
    max_mb=int((seg['size']+after)//mib);cur_mb=int(seg['size']//mib)
    size=Gtk.SpinButton.new_with_range(64,max_mb,64);size.set_value(cur_mb)
    slider=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,64,max_mb,64)
    slider.set_value(cur_mb);slider.set_draw_value(False)
    slider.connect('value-changed',lambda w:size.set_value(w.get_value()))
    size.connect('value-changed',lambda w:slider.set_value(w.get_value()))
    size_box=Gtk.Box(spacing=ref_px(10));size_box.pack_start(slider,True,True,0)
    size_box.add(size);size_box.add(Gtk.Label(label='MiB'))
    move=Gtk.SpinButton.new_with_range(0,int(before//mib),64);move.set_value(0)
    info=Gtk.Label(label=f"Now {pm_fmt(seg['size'])} · free before {pm_fmt(before)} · "
                         f"free after {pm_fmt(after)}",xalign=0)
    def build():
        ops=[]
        if int(move.get_value())>0:
            ops.append({'op':'move','id':seg['id'],
                        'start':int(seg['start']-int(move.get_value())*mib)})
        if int(size.get_value())!=cur_mb:
            ops.append({'op':'resize','id':seg['id'],'size':int(size.get_value())*mib})
        return ops[0] if len(ops)==1 else ({'op':'_multi','ops':ops} if ops else None)
    pm_form('Resize / move '+seg['path'],
            [('',info),('New size',size_box),
             ('Move earlier by (MiB)',move)],build)
def pm_label(*_):
    seg=pm_selected()
    if not seg or seg['kind']!='part':return
    label=Gtk.Entry(text=seg.get('label') or '',max_length=32)
    pm_form('Label '+seg['path'],[('Label',label)],
            lambda:{'op':'label','id':seg['id'],'label':label.get_text().strip()})
def pm_flags(*_):
    seg=pm_selected()
    if not seg or seg['kind']!='part':return
    flag_box,checks=pm_flag_checks(seg.get('flags') or [])
    pm_form('Flags '+seg['path'],[('Flags',flag_box)],
            lambda:{'op':'flags','id':seg['id'],
                    'flags':[f for f,c in checks.items() if c.get_active()]})
def pm_delete(*_):
    seg=pm_selected()
    if not seg or seg['kind']!='part':return
    ok=ui.themed_dialog(pm['win'],'Delete '+seg['path']+'?',
        'Queue deletion of '+seg['path']+' ('+seg['fs']+', '+pm_fmt(seg['size'])+').\n'
        'Nothing is written until you apply the queue, but applying will erase this partition.',
        [('_Cancel',Gtk.ResponseType.CANCEL,''),
         ('_Queue delete',Gtk.ResponseType.YES,'danger')],
        default=Gtk.ResponseType.CANCEL,warning=True)==Gtk.ResponseType.YES
    if ok:pm_queue({'op':'delete','id':seg['id']})
def pm_new_table(*_):
    ok=ui.themed_dialog(pm['win'],'New GPT partition table?',
        'Queue erasing the whole partition table on '+pm['disk']['path']+'.\n'
        'Every partition on this drive will be gone when the queue is applied.',
        [('_Cancel',Gtk.ResponseType.CANCEL,''),
         ('_Queue new table',Gtk.ResponseType.YES,'danger')],
        default=Gtk.ResponseType.CANCEL,warning=True)==Gtk.ResponseType.YES
    if ok:
        pm['ops']=[{'op':'new_table'}]
        pm['selected']=None;pm_redraw()
        sim=pm['sim']
        if sim:pm['selected']=sim[0]['id']
        pm_redraw()
def pm_apply_preview(*_):
    if not pm['ops']:return
    dialog=Gtk.Window(title='Apply partition queue',name='sadiqueDialog',
                      modal=True,decorated=False)
    dialog.set_transient_for(pm['win']);dialog.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
    ui.round_edges(dialog)
    shell=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(14),border_width=ref_px(24))
    dialog.add(shell)
    shell.add(Gtk.Label(name='dialogTitle',xalign=0,
                        label='Apply these changes to '+pm['disk']['path']+'?'))
    lines=[]
    for index,op in enumerate(pm['ops']):
        mark='⚠ ERASES DATA — ' if op in pm_core.destructive_ops([op]) else ''
        lines.append(f"{index+1}.  {mark}{pm_core.describe(op)}")
    shell.add(Gtk.Label(label='\n'.join(lines),xalign=0,wrap=True,max_width_chars=76))
    shell.add(Gtk.Label(name='muted',xalign=0,wrap=True,max_width_chars=76,
                        label='The drive is re-checked before anything is written. '
                              'If its layout changed since this preview, nothing is applied. '
                              'There is no rollback: if a later operation fails, earlier ones stay applied.'))
    backup=Gtk.CheckButton(label='I have backed up important files from this drive.')
    confirm=Gtk.CheckButton(label='Apply the queue above to '+pm['disk']['path']+'.')
    shell.add(backup);shell.add(confirm)
    nav=Gtk.Box(spacing=ref_px(12))
    cancel=Gtk.Button(name='dialogBtn',label='_Cancel');cancel.set_use_underline(True)
    apply_btn=Gtk.Button(name='dialogBtnDanger',label='_Apply queue');apply_btn.set_use_underline(True)
    for b in (cancel,apply_btn):b.set_size_request(ref_px(200),ref_px(58))
    apply_btn.set_sensitive(False)
    def gate(*_):
        apply_btn.set_sensitive(backup.get_active() and confirm.get_active() and live)
    backup.connect('toggled',gate);confirm.connect('toggled',gate)
    if not live:
        shell.add(Gtk.Label(name='muted',xalign=0,
                            label='Preview only here — applying needs the live USB session.'))
    nav.pack_end(apply_btn,False,False,0);nav.pack_end(cancel,False,False,0)
    shell.add(nav)
    result={}
    cancel.connect('clicked',lambda *_:dialog.destroy())
    apply_btn.connect('clicked',lambda *_:(result.update(ok=True),dialog.destroy()))
    dialog.connect('key-press-event',lambda _w,e:e.keyval==Gdk.KEY_Escape and dialog.destroy())
    dialog.show_all()
    while dialog.get_visible():Gtk.main_iteration_do(True)
    if result.get('ok'):pm_apply()
def pm_apply():
    global busy
    busy=True
    pm['win'].set_sensitive(False)
    request=json.dumps({'disk':pm['disk']['path'],'partition_ops':pm['ops'],
                        'fingerprint':pm_core.fingerprint(pm['disk'])}).encode()
    def done(ok,message,mounts):
        global busy
        busy=False
        pm['win'].set_sensitive(True)
        if ok:
            pm['ops']=[]
            pm['win'].destroy();pm['win']=None
            refresh()
            for path,mount in (mounts or {}).items():
                if mount=='/':
                    for i,plan in enumerate(devices):
                        if plan['root']==path:pick(i)
            status.set_text('Partition changes applied. '+message)
            status.set_visible(True)
        else:
            pm['status'].set_text('Apply failed, queue kept: '+message)
    def worker():
        mounts={};message=''
        try:
            with subprocess.Popen(['sudo','-n','/usr/local/sbin/sadique-deploy'],
                                  stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT,text=True,errors='replace') as proc:
                proc.stdin.write(request.decode());proc.stdin.close()
                for line in proc.stdout:
                    if line.startswith('PART '):
                        GLib.idle_add(pm['status'].set_text,line[5:].strip())
                    elif line.startswith('PARTITIONS_OK '):
                        mounts=json.loads(line[14:]).get('mounts',{})
                    elif line.strip():message=line.strip()
                ok=proc.wait()==0
        except (OSError,ValueError) as exc:
            ok=False;message=str(exc)
        GLib.idle_add(done,ok,message,mounts)
    threading.Thread(target=worker,daemon=True).start()
def open_partition_manager(source=None):
    if source is not None:pm['source']=source
    disks_list=pm_disks()
    if not disks_list:
        status.set_text('No idle drive available for the partition manager.')
        status.set_visible(True)
        return None
    win_pm=Gtk.Window(title='Partition Manager',name='pmWindow',
                      modal=True,decorated=False)
    win_pm.set_transient_for(win);win_pm.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
    ui.round_edges(win_pm)
    win_pm.set_default_size(min(ref_px(1420),_screen_w-ref_px(50)),
                            min(ref_px(815),_screen_h-ref_px(70)))
    pm.update(win=win_pm,disks=disks_list,disk=disks_list[0],ops=[],selected=None,
              sim=[],errors=[],buttons={})
    shell=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(12),
                  border_width=ref_px(20))
    win_pm.add(shell)
    # Darmiyan wala hissa scroll ho: zyada partitions/queue hon to
    # header/footer apni jagah, beech wali cheezain scroll.
    middle=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(12))
    middle_scroll=Gtk.ScrolledWindow(name='pageScroll')
    middle_scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
    middle_scroll.set_overlay_scrolling(False)
    middle_scroll.set_propagate_natural_height(False)
    middle_scroll.set_min_content_height(0)
    middle_scroll.add(middle)
    header=Gtk.Box(spacing=ref_px(14))
    header.add(Gtk.Label(name='dialogTitle',label='Partition Manager',xalign=0))
    disk_combo=Gtk.ComboBoxText()
    for d in disks_list:
        disk_combo.append_text(f"{d['path']}  ·  {(d.get('model') or 'Drive').strip()}  ·  {pm_fmt(d['size'])}")
    disk_combo.set_active(0)
    header.pack_start(disk_combo,True,True,0)
    new_table=Gtk.Button(name='dialogBtn',label='New GPT table')
    new_table.set_size_request(ref_px(170),ref_px(52))
    new_table.connect('clicked',pm_new_table)
    header.add(new_table)
    close=Gtk.Button(name='dialogBtn',label='×',tooltip_text='Close partition manager')
    close.set_size_request(ref_px(52),ref_px(52))
    close.connect('clicked',lambda *_:(win_pm.destroy(),pm.update(win=None)))
    header.add(close)
    shell.add(header)
    bar=Gtk.DrawingArea();bar.set_size_request(-1,ref_px(96))
    bar.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
    bar.connect('draw',pm_draw_bar);bar.connect('button-press-event',pm_bar_click)
    pm['bar']=bar;middle.add(bar)
    tools_pm=Gtk.Box(spacing=ref_px(10),homogeneous=True)
    for key,label,handler in [('new','＋ New',pm_new),('delete','Delete',pm_delete),
                              ('resize','Resize / Move',pm_resize),('format','Format',pm_format),
                              ('label','Label',pm_label),('flags','Flags',pm_flags),
                              ('undo','Undo',lambda *_:(pm['ops'].pop(),pm_redraw())),
                              ('clear','Clear queue',lambda *_:(pm.update(ops=[]),pm_redraw())),
                              ('apply','Apply queue',pm_apply_preview)]:
        button=Gtk.Button(name='dialogBtnPrimary' if key=='apply' else 'dialogBtn',label=label)
        button.set_size_request(-1,ref_px(54))
        button.connect('clicked',handler)
        pm['buttons'][key]=button;tools_pm.add(button)
    middle.add(tools_pm)
    model=Gtk.ListStore(str,str,str,str,str,str,str,str,str)
    view=Gtk.TreeView(model=model,name='partTable')
    view.set_enable_search(False)
    for title,col,width in [('Partition',1,ref_px(210)),('Size',5,ref_px(110)),
                            ('Flags',6,ref_px(170)),('Pending',7,ref_px(190))]:
        renderer=Gtk.CellRendererText(ypad=ref_px(5),xpad=ref_px(10),
                                      ellipsize=Pango.EllipsizeMode.END)
        column=Gtk.TreeViewColumn(title,renderer,text=col)
        column.set_min_width(width);view.append_column(column)
    # Filesystem dropdown: the format type is chosen here, not only ext4.
    fs_model=Gtk.ListStore(str)
    for fs in pm_core.FILESYSTEMS:fs_model.append([fs])
    fs_renderer=Gtk.CellRendererCombo(model=fs_model,text_column=0,editable=False,
                                      has_entry=False,ypad=ref_px(3),xpad=ref_px(10),
                                      ellipsize=Pango.EllipsizeMode.END)
    fs_column=Gtk.TreeViewColumn('Filesystem',fs_renderer,text=2)
    fs_column.set_min_width(ref_px(150));view.insert_column(fs_column,1)
    mount_model=Gtk.ListStore(str)
    for mount in pm_core.MOUNTS:mount_model.append([mount])
    mount_renderer_pm=Gtk.CellRendererCombo(model=mount_model,text_column=0,editable=False,
                                            has_entry=False,ypad=ref_px(3),xpad=ref_px(10),
                                            ellipsize=Pango.EllipsizeMode.END)
    mount_column_pm=Gtk.TreeViewColumn('Mount point',mount_renderer_pm,text=3)
    mount_column_pm.set_min_width(ref_px(150));view.insert_column(mount_column_pm,2)
    label_renderer=Gtk.CellRendererText(editable=True,ypad=ref_px(5),xpad=ref_px(10),
                                        ellipsize=Pango.EllipsizeMode.END)
    label_column=Gtk.TreeViewColumn('Label',label_renderer,text=4)
    label_column.set_min_width(ref_px(170));view.insert_column(label_column,3)
    pm['model'],pm['view']=model,view
    def row_id(path):return model[path][0]
    def fs_edited(_,path,text):
        if syncing_pm:return
        seg_id=row_id(path)
        seg=next((s for s in pm['sim'] if s['id']==seg_id),None)
        if seg and seg['kind']=='part' and text!=seg['fs']:
            pm_queue({'op':'format','id':seg_id,'fs':text,
                      'label':seg.get('label') or ''})
    def mount_edited_pm(_,path,text):
        if syncing_pm:return
        pm_queue({'op':'mount','id':row_id(path),'mount':text})
    def label_edited(_,path,text):
        if syncing_pm:return
        pm_queue({'op':'label','id':row_id(path),'label':text.strip()})
    fs_renderer.connect('edited',fs_edited)
    mount_renderer_pm.connect('edited',mount_edited_pm)
    label_renderer.connect('edited',label_edited)
    def selection_changed(selection):
        if syncing_pm:return
        _m,it=selection.get_selected()
        if it:
            pm['selected']=model[it][0];pm_redraw()
    view.get_selection().connect('changed',selection_changed)
    ui.rounded_tree_selection(view)
    scroll=Gtk.ScrolledWindow(name='partScroll')
    scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
    scroll.set_overlay_scrolling(False)
    scroll.set_min_content_height(min(ref_px(235),int(_screen_h*0.30)))
    scroll.set_max_content_height(ref_px(270))
    scroll.set_propagate_natural_height(False)
    scroll.add(view);middle.add(scroll)
    middle.add(Gtk.Label(label='Pending operations — nothing is written until Apply queue is confirmed:',
                        xalign=0,name='muted'))
    queue=Gtk.ListBox();pm['queue']=queue
    queue_scroll=Gtk.ScrolledWindow(name='partScroll')
    queue_scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
    queue_scroll.set_overlay_scrolling(False)
    queue_scroll.set_min_content_height(min(ref_px(118),int(_screen_h*0.16)))
    queue_scroll.set_max_content_height(ref_px(150))
    queue_scroll.set_propagate_natural_height(False)
    queue_scroll.add(queue);middle.add(queue_scroll)
    status_pm=Gtk.Label(xalign=0,wrap=True,name='muted')
    status_pm.set_text('Click a partition or free space. Filesystem, mount point and label '
                       'can be changed in the table; every change queues first.')
    pm['status']=status_pm;middle.add(status_pm)
    shell.pack_start(middle_scroll,True,True,0)
    footer=Gtk.Box(spacing=ref_px(12))
    footer.pack_start(Gtk.Label(name='muted',xalign=0,
                                label='SadiqueOS root ( / ) is ext4; other filesystems are for '
                                      'data, /home, EFI and swap.'),True,True,0)
    close2=Gtk.Button(name='dialogBtn',label='Close')
    apply2=Gtk.Button(name='dialogBtnPrimary',label='Apply queue')
    for b in (close2,apply2):b.set_size_request(ref_px(190),ref_px(56))
    close2.connect('clicked',lambda *_:(win_pm.destroy(),pm.update(win=None)))
    apply2.connect('clicked',pm_apply_preview)
    pm['apply']=apply2
    footer.add(close2);footer.add(apply2);shell.add(footer)
    def disk_changed(combo):
        index=combo.get_active()
        if index<0 or pm['disks'][index] is pm['disk']:return
        pm['disk']=pm['disks'][index];pm['ops']=[]
        pm_sim()
        pm['selected']=pm['sim'][0]['id'] if pm['sim'] else None
        pm_redraw()
    disk_combo.connect('changed',disk_changed)
    pm['disk_combo']=disk_combo
    pm_sim()
    parts=[s for s in pm['sim'] if s['kind']=='part']
    pm['selected']=(parts[0] if parts else pm['sim'][0])['id'] if pm['sim'] else None
    win_pm.show_all()
    pm_redraw()
    return pm
def editor(_):
    open_partition_manager()
def finish(ok,reason=''):
    global busy,account_payload_path
    busy=False
    # The account payload (avatar + PIN hash) must not linger in the
    # live session after the backend has consumed it.
    if account_payload_path:
        try:os.unlink(account_payload_path)
        except OSError:pass
        account_payload_path=None
    body.set_sensitive(True)
    heading.set_text('Installation complete' if ok else 'Installation failed')
    if ok:
        # Install step par tick (dot nahi): saaray stage done.
        for _row,_marker,_title in stages:
            _marker.state='done';_marker.queue_draw();_row.set_name('done')
    progress.set_text('100%   ·   Complete' if ok else 'Stopped')
    if ok:
        def _finish_tick():
            current=progress.get_fraction()
            progress.set_fraction(min(1.0,current+(1.0-current)*0.12+0.002))
            return progress.get_fraction()<1.0
        GLib.timeout_add(40,_finish_tick)
    status.set_text('Installation complete. Shut down, remove the live USB, then boot from the disk.' if ok else
                    'Installation failed. '+reason+' Do not boot the target. Inspect /var/log/sadique-install.log.')
    start.set_label('Shut down now' if ok else 'Try again');start.set_sensitive(True)
    # Stage 3 par start/shutdown hidden thay — complete par dono
    # dikhao (Shut Down sirf kamyabi par, USB nikaal kar band karna
    # hi mehfooz raasta hai), Back/Next band rakho.
    back.hide();forward.hide()
    start.show()
    shutdown.set_visible(ok)
    if ok:start.grab_focus()
    for widget in (select,size,swap,fmt,check,backup_check,edit,password,repeat,
                   username,pin,pin_repeat,avatar_btn,choose_pic,*preset_buttons,
                   part_view,use_all,size_scale,win_check,encrypt_check,keep_files,factory_reset,
                   encrypt_pass,encrypt_repeat):widget.set_sensitive(False)
def install(_):
    global busy
    if start.get_label() in ('Restart now','Shut down now'):
        subprocess.Popen(['systemctl','poweroff']);return
    if start.get_label()=='Try again':
        # finish() ne saaray controls band kar diye thay aur label
        # 'Restart now'/'Try again' ho gaya tha: dobara koshish par
        # controls wapas kholo, asal label/mnemonic (Alt+R) wapas
        # rakho, phir choose() option sensitivities durust karega.
        # Warna installer band controls ke saath murda ho jata tha.
        start.set_label('_Review installation')
        for widget in (select,size,swap,fmt,check,backup_check,edit,
                       password,repeat,username,pin,pin_repeat,
                       avatar_btn,choose_pic,*preset_buttons,part_view,
                       use_all,size_scale,win_check,encrypt_check,
                       keep_files,factory_reset,encrypt_pass,
                       encrypt_repeat):
            widget.set_sensitive(True)
        choose()
        stage(0);return
    if busy or page_index!=2 or not live or not start.get_sensitive() or not backup_check.get_active():return
    plan=active()
    drive=plan['disk']
    model=(drive.get('model') or 'Unknown model').strip()
    part=next((v for v in drive.get('children',[]) if v['path']==plan['root']),drive)
    summary=('Drive: '+drive['path']+'  ('+model+', '+f"{drive['size']/2**30:.1f} GiB"+')\n'
             'Target: '+target(plan)+'  ('+f"{part['size']/2**30:.1f} GiB"+')\n'
             'If this is not the drive you meant, cancel now. '
             'Installing on the wrong drive will destroy the data on it.\n'
             'Backup: you confirmed important files are backed up.\n')
    if not plan['root']:summary+='Create GPT and new boot partitions. Root size: '+((size.get_text()+' MB') if size.get_text() else 'all remaining space')
    else:summary+='Reuse EFI '+plan['efi']+(' and add Windows Boot Manager' if plan['dual'] else '')
    summary+='\n'+('FORMAT AS EXT4. All files on the target will be lost.' if fmt.get_active() else 'Use empty ext4 without formatting.')
    summary+='\nRecovery: 4 GB from the selected OS partition only; Windows/neighbours not shrunk.'
    if recovery_boot:summary+='\nRecovery choice: '+('keep my files (backed up first; stops if they do not fit)' if keep_files.get_active() else 'FACTORY RESET — everything on the OS partition will be erased')
    summary+='\nSwap: '+swap.get_active_text()
    summary+='\nEncryption: '+('LUKS2, passphrase at every boot. Forgotten passphrase = data cannot be recovered.'
                                if encrypt_check.get_active() else 'off')
    if not Path('/sys/firmware/efi').exists():summary+='\nBIOS boot code on '+drive['path']+' will change.'
    # Custom undecorated glass dialog: Gtk.MessageDialog carried the
    # window manager's old title/status bar beside the themed installer.
    # Default (and Escape) is Cancel; Alt+I is the install mnemonic.
    # Aik hi footer: dialog ke button row ke saath installer ka
    # status+Back/Review footer bhi nazar ata tha (double footer).
    # Dialog khula ho to installer footer chhupa do, band honay par
    # wapas -- layout size lock ki wajah se window nahi hilti.
    nav.hide();status.hide()
    try:
        ok=ui.themed_dialog(
            win,'Wrong-drive check — read this before continuing.',summary,
            [('_Cancel — go back',Gtk.ResponseType.CANCEL,'primary'),
             ('_Install on '+target(plan),Gtk.ResponseType.YES,'danger')],
            default=Gtk.ResponseType.CANCEL,warning=True)==Gtk.ResponseType.YES
    finally:
        nav.show();status.show()
    if not ok:return
    try:
        write_account_payload()
    except (OSError,ValueError) as exc:
        status.set_text('Could not save the account choices: '+str(exc))
        return
    busy=True
    extras={'recovery_mode':'recover' if recovery_boot else 'install',
            'keep_files':bool(keep_files.get_active()),
            'encrypt':bool(encrypt_check.get_active()),
            'encrypt_passphrase':encrypt_pass.get_text()
            if encrypt_check.get_active() and not recovery_boot else '',
            'recovery_passphrase':encrypt_pass.get_text()
            if recovery_boot and encrypt_check.get_active() else ''}
    req=[plan,password.get_text(),swap.get_active_id(),'format' if fmt.get_active() else 'reuse',int(size.get_text() or 0),extras]
    request=json.dumps(req).encode()
    password.set_text('')
    repeat.set_text('')
    pin.set_text('')
    pin_repeat.set_text('')
    encrypt_pass.set_text('')
    encrypt_repeat.set_text('')
    stage(3)
    started=time.monotonic()
    def clock():
        seconds=round(time.monotonic()-started)
        elapsed.set_text('Elapsed    %02d:%02d'%divmod(seconds,60))
        return busy
    GLib.timeout_add_seconds(1,clock)
    progress.show()
    status.set_text('Installing SadiqueOS… Keep power and USB connected.')
    progress_target=[0.0]
    def _progress_tick():
        # Smooth progress (approved): ease toward the stage target,
        # then creep slowly toward the next stage so the bar never
        # sits frozen or jumps in 1/6 steps.
        current=progress.get_fraction()
        goal=min(1.0,progress_target[0]+0.10)
        step=(goal-current)*0.06
        if abs(step)<0.0004:step=0.0004 if goal>current else 0
        progress.set_fraction(max(0.0,min(1.0,current+step)))
        return busy
    GLib.timeout_add(50,_progress_tick)
    def update(n,caption):
        progress_target[0]=n/6
        progress.set_text(f'{round(n/6*100)}%   ·   Stage {n} / 6     {caption}')
        return False
    def worker():
        reason=''
        try:
            with subprocess.Popen(['sudo','-n','/usr/local/sbin/sadique-deploy'],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
                proc.stdin.write(request)
                proc.stdin.close()
                for line in proc.stdout:
                    if line.startswith(b'FAIL '):reason=line[5:].decode().strip()
                    if line.startswith(b'STAGE '):
                        _,n,caption=line.decode().strip().split(' ',2)
                        GLib.idle_add(update,int(n),caption)
                ok=proc.wait()==0
        except OSError:ok=False
        GLib.idle_add(finish,ok,reason)
    threading.Thread(target=worker,daemon=True).start()
select.connect('changed',choose)
for w in (full_name,username,password,repeat,pin,pin_repeat,size,swap):w.connect('changed',validate)
backup_check.connect('toggled',validate)
check.connect('toggled',validate)
encrypt_check.connect('toggled',validate)
for w in (encrypt_pass,encrypt_repeat):w.connect('changed',validate)
def row_clicked(selection):
    if syncing:return
    model,it=selection.get_selected()
    if not it:return
    plan_index,note=model[it][7],model[it][8]
    if plan_index>=0:
        if select.get_active()!=plan_index and not (
                active() and devices[plan_index]['disk']['path']==active()['disk']['path']
                and devices[plan_index]['root']==active()['root']):
            select.set_active(plan_index)
        elif not options.get_visible():
            # Run 216: selected row paint thi lekin options chhupe
            # thay; wahi row click karne se choose() dobara chale.
            choose()
        else:sync_table()
    else:
        status.set_text(note)
        status.set_visible(True)
        sync_table()  # keep the highlight on the real target
part_view.get_selection().connect('changed',row_clicked)
def mount_edited(_,path,text):
    row=part_model[path]
    if row[7]<0:
        status.set_text(row[8]);status.set_visible(True);return
    if text=='/':
        pick(row[7])
    elif text=='Do not use':
        select.set_active(-1)
        status.set_text('Nothing selected. Click a partition and set its mount point to / to install on it.')
        status.set_visible(True)
    sync_table()
mount_renderer.connect('edited',mount_edited)
def format_toggled(_,path):
    row=part_model[path]
    if row[7]>=0 and fmt.get_sensitive():
        fmt.set_active(not fmt.get_active())
format_renderer.connect('toggled',format_toggled)
fmt.connect('toggled',lambda *_:(sync_table(),validate()))
def size_changed(*_):
    global syncing
    if syncing:return
    p=active()
    syncing=True
    if use_all.get_active():
        size.set_text('')
        size_scale.set_value(size_scale.get_adjustment().get_upper())
        size_scale.set_sensitive(False)
        if p:size_label.set_text('All space ('+drive_size(p['disk']['size'])+')')
    else:
        size_scale.set_sensitive(True)
        gb=int(size_scale.get_value())
        size.set_text(str(gb*1000))
        size_label.set_text(str(gb)+' GB')
    syncing=False
    validate()
use_all.connect('toggled',size_changed)
size_scale.connect('value-changed',size_changed)
def advanced_size(*_):
    global syncing
    if syncing:return
    text=size.get_text()
    syncing=True
    if text.isdigit() and int(text)>=16000:
        use_all.set_active(False)
        size_scale.set_sensitive(True)
        size_scale.set_value(min(size_scale.get_adjustment().get_upper(),int(text)/1000))
        size_label.set_text(f"{int(text)/1000:.0f} GB")
    elif not text:
        use_all.set_active(True)
        size_scale.set_sensitive(False)
    else:
        use_all.set_active(False)
    syncing=False
size.connect('changed',advanced_size)
def windows_toggled(*_):
    if syncing:return
    p=active()
    if not p:return
    for i,q in enumerate(devices):
        if q['disk']['path']==p['disk']['path'] and q['root']==p['root'] \
                and q['dual']==win_check.get_active():
            if i!=select.get_active():select.set_active(i)
            return
win_check.connect('toggled',windows_toggled)
start.connect('clicked',install)
edit.connect('clicked',editor)
win.connect('delete-event',lambda *_:busy)
win.connect('destroy',Gtk.main_quit)
ui.install_transitions(win)
win.fullscreen()
win.show_all()
win.fullscreen()
refresh()
size.connect('activate',advance)
full_name.connect('activate',lambda *_:username.grab_focus())
username.connect('activate',lambda *_:password.grab_focus())
password.connect('activate',lambda *_:repeat.grab_focus())
repeat.connect('activate',lambda *_:pin.grab_focus())
pin.connect('activate',lambda *_:pin_repeat.grab_focus())
pin_repeat.connect('activate',advance)
Gtk.main()
