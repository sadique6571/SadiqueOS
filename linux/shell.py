#!/usr/bin/python3
import getpass, os, re
import gi, subprocess, datetime, json, threading, urllib.request, shutil
from pathlib import Path
from functools import lru_cache
from zoneinfo import ZoneInfo
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf
rect=Gdk.Display.get_default().get_monitor(0).get_geometry()
import midnight as ui
scale=ui.ui_scale(rect.width,rect.height)
def px(n): return ui.px(n,rect.width,rect.height)
def ref_px(n): return ui.ref_px(n,rect.width,rect.height)
ui.install()
base=ui.assets
# Timing spec (ms): dock hide/reveal, dock tooltip, every shell popup,
# show-desktop minimize/restore-all.  One place, no magic numbers below.
DOCK_SLIDE_MS=320
TOOLTIP_MS=267
POPUP_MS=200
SHOW_DESKTOP_MS=420
def _alpha(name,default):
    # midnight.py owns the glass levels; defaults are the agreed values
    # (outer .40, inner .16, entry .22) if a build predates a helper.
    fn=getattr(ui,name,None)
    try:
        return max(0.0,min(1.0,float(fn()))) if callable(fn) else default
    except Exception:
        return default
glass_a=_alpha('glass_alpha',0.55)    # outer frosted: dock/panel/launcher
inner_a=0.0    # ek hi transparency: tiles/buttons andar alag layer nahi
entry_a=0.0    # entries andar alag layer nahi
sidebar_a=0.0
header_a=0.0
login_a=_alpha('login_alpha',0.55)
def _glass_bg(alpha):
    return ui.glass_gradient(ui.daylight(),alpha)
def set_visible_if_changed(widget,visible):
    # Visibility sirf state change par badlo: baar baar set_visible/show_all
    # flicker aur tooltip ghost banata hai.
    if widget is not None and widget.get_visible()!=bool(visible):
        widget.set_visible(bool(visible))
        return True
    return False
def _shell_popup_open(exclude=None):
    for name in ('launcher','controls','popup','commandbar_win',
                 '_clipboard_history_w','notification_center_win'):
        win=globals().get(name)
        if win is not None and win is not exclude and win.get_visible():
            return True
    return False
def suppress_dock_tooltips():
    # Popup khulay to dock tooltip/preview band: koi ghost tooltip nahi.
    hide=globals().get('hide_preview')
    if callable(hide):hide()
    widgets=list((globals().get('tray_buttons') or {}).values())
    for name in ('kb_indicator','install_icon'):
        if globals().get(name) is not None:widgets.append(globals()[name])
    for widget in widgets:
        try:widget.set_has_tooltip(False)
        except Exception:pass
def restore_dock_tooltips(exclude=None):
    if _shell_popup_open(exclude=exclude):return
    widgets=list((globals().get('tray_buttons') or {}).values())
    for name in ('kb_indicator','install_icon'):
        if globals().get(name) is not None:widgets.append(globals()[name])
    for widget in widgets:
        try:widget.set_has_tooltip(True)
        except Exception:pass
def popup_transition_200(win,origin=None,direction='up',max_bottom=None):
    # Launcher/Control/Wi-Fi/Volume/Power: sab 200ms, midnight ka
    # popup_transition; close isi ka reverse hai (popup_close_200).
    # max_bottom: slide ke har frame mein panel ka bottom is se neechay
    # na jaye (Control Center: dock top se kam az kam 24px gap).
    win._sadique_popup_ms=POPUP_MS
    if max_bottom is not None:
        win._sadique_max_bottom=max_bottom
        win._sadique_min_dock_gap=ref_px(24)
    import inspect as _inspect
    try:params=_inspect.signature(ui.popup_transition).parameters
    except (TypeError,ValueError):params={}
    kwargs={}
    if 'duration_ms' in params:kwargs['duration_ms']=POPUP_MS
    elif 'duration' in params:kwargs['duration']=POPUP_MS
    if max_bottom is not None:
        for key in ('max_bottom','bottom_limit','max_bottom_y'):
            if key in params:kwargs[key]=max_bottom;break
    if 'direction' in params:kwargs['direction']=direction
    return ui.popup_transition(win,origin=origin,**kwargs)
def popup_close_200(win):
    import inspect as _inspect
    try:params=_inspect.signature(ui.popup_close).parameters
    except (TypeError,ValueError):params={}
    kwargs={}
    if 'duration_ms' in params:kwargs['duration_ms']=POPUP_MS
    elif 'duration' in params:kwargs['duration']=POPUP_MS
    return ui.popup_close(win,**kwargs)
def request_popup_close(win):
    # Har close rasta (toggle, Esc, focus-out, item click) yahin se:
    # _sadique_closing lazmi set ho, warna Esc/dismiss se band hoti
    # window par agli click toggle samajh kar phir close bhejti thi
    # aur panel khulta hi nahi tha (Control Center khaali desktop).
    # Safety: ghost/busy queue atak jaye to 800ms baad destroy, taake
    # global state (controls/launcher/popup) lazmi saaf ho.
    if win is None:return
    if getattr(win,'_sadique_closing',False):
        return
    win._sadique_closing=True
    popup_close_200(win)
    def _force_destroy():
        try:
            if win.get_visible():win.destroy()
        except Exception:pass
        return False
    GLib.timeout_add(800,_force_destroy)
def _popup_toggle_state(win):
    # 'open' = visible panel, click band karay.  'gone' = koi panel
    # nahi ya band/hidden atak gaya: purana destroy karke naya kholo,
    # pehli click kabhi zaya na ho.
    if win is None:return 'gone'
    if getattr(win,'_sadique_closing',False) or not win.get_visible():
        try:win.destroy()
        except Exception:pass
        return 'gone'
    return 'open'
def _repair_desktop_damage():
    # Widget repaint band (user 2027-01-02: "widget q repaint hote
    # hain wo b fixed kr do widget ka jo kaam ho wo krte rahain
    # load q barhana").  Pehle panel band honay par saaray desktop
    # widgets zabardasti queue_draw hotay thay: flicker bhi, load
    # bhi, aur clear-backing ke saath aadha repaint bhi.  Asal
    # usool: widget sirf tab repaint ho jab us ki value badle
    # (clock minute, date, weather update) ya X expose us ka
    # hissa maangay -- GTK expose par sirf damaged hissa khud
    # repaint karta hai, poora widget nahi.  Panel khulna/band
    # hona widget ki value nahi badalta, is liye yahan kuch nahi
    # karna.  Widgets ghayab honay ki asal wajah bhi repaint nahi
    # thi: Clipboard/Notifications apni windows ki list mein nahi
    # thay, bari foreign app samajh kar sync_desktop clock/icons
    # chhupa deta tha -- woh list theek kar di hai.
    return
def make_transparent(win):
    # Desktop window transparent: time/weather/dock ke peechay black
    # backing na ho.  Sirf composited RGBA par, warna backing store
    # khud kaala par sakta hai (midnight.round_edges wala usool).
    screen=win.get_screen()
    visual=screen.get_rgba_visual() if screen else None
    if visual is not None and screen.is_composited():
        win.set_visual(visual)
        win.set_app_paintable(True)
        def clear_backing(widget,cr):
            import cairo
            cr.save();cr.set_operator(cairo.OPERATOR_SOURCE)
            cr.set_source_rgba(0,0,0,0);cr.paint();cr.restore()
            return False
        win.connect('draw',clear_backing)
zone=ZoneInfo('Asia/Karachi')
def _display_zone():
    # Settings > Language time zone option; har tick par taaza taake
    # zone badalnay par clock foran naye zone mein chalay (defect 13).
    name=ui.options.get('timezone','Asia/Karachi')
    try:return ZoneInfo(str(name))
    except Exception:return zone
desk=Gtk.Window(decorated=False,name='desktop')
desk.set_type_hint(Gdk.WindowTypeHint.DESKTOP)
desk.set_accept_focus(False)
desk.set_keep_below(True)
desk.set_skip_taskbar_hint(True)
desk.set_skip_pager_hint(True)
desk.stick()
make_transparent(desk)
desk.move(rect.x,rect.y)
desk.set_default_size(rect.width,rect.height)
fixed=Gtk.Fixed(name='desktopFixed')
desk.add(fixed)
wallpaper_image=Gtk.Image()
fixed.put(wallpaper_image,0,0)
brand_inner=Gtk.Box(spacing=ref_px(6),halign=Gtk.Align.CENTER)
brand_inner.add(ui.icon('logo',ref_px(48)))
brand_inner.add(Gtk.Label(label='SadiqueOS',name='brand'))
brand=Gtk.Box()
brand.set_size_request(ref_px(470),-1)
brand.pack_start(brand_inner,True,False,0)
clock=Gtk.Label(name='time',xalign=.5)
today=Gtk.Label(name='date',xalign=.5)
clock.set_size_request(ref_px(470),-1);today.set_size_request(ref_px(470),-1)
def _brand_clock_homes():
    # SadiqueOS branding time ke oopar, time/date screen ke centre
    # mein lekin thora top ki taraf (user 2027-01-02).  Ek hi jagah
    # se position: resolution badlay/refresh/entry sab yahi use karte
    # hain, taake koi purani bottom-right/centre jagah par na reh jaye.
    cx=rect.width//2-ref_px(235)
    clock_y=rect.height//2-ref_px(180)
    return [(brand,cx,clock_y-ref_px(80)),(clock,cx,clock_y),
            (today,cx,clock_y+ref_px(118))]
for _widget,_x,_y in _brand_clock_homes():
    fixed.put(_widget,_x,_y)
# Live session only: Ubuntu-style Install icon on the desktop (and dock
# below).  Installed systems never show it.  SADIQUE_LIVE=1 is the
# preview/test override.
live_session=(os.environ.get('SADIQUE_LIVE')=='1'
              or Path('/cdrom/casper/filesystem.squashfs').is_file()
              or 'boot=casper' in Path('/proc/cmdline').read_text(errors='ignore'))
install_icon=None
if live_session:
    install_icon=Gtk.Button(name='installIcon',tooltip_text='Install SadiqueOS')
    install_icon.get_accessible().set_name('Install SadiqueOS')
    cell=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(8),
                 halign=Gtk.Align.CENTER,valign=Gtk.Align.CENTER)
    glyph=ui.icon('drive',ref_px(66));glyph.set_halign(Gtk.Align.CENTER)
    cell.add(glyph)
    caption=Gtk.Label(label='Install\nSadiqueOS',justify=Gtk.Justification.CENTER,
                      halign=Gtk.Align.CENTER)
    cell.add(caption)
    install_icon.add(cell)
    install_icon.set_size_request(ref_px(118),ref_px(118))
    fixed.put(install_icon,ref_px(24),ref_px(24))
# Default desktop shortcuts: My Computer and Trash.  They share the same
# glass button language as the live Install shortcut and stay hidden when a
# maximized app covers the desktop (sync_desktop handles that).
desktop_icon_buttons=[]
def _desktop_icon_y(index):
    # Right column: installed mein top se, live mein Install icon
    # (y=36, height=118) ke neeche se, taake overlap na ho.
    base=170 if install_icon is not None else 24
    step=max(128,max(44,min(84,int(ui.options.get('desktop_icon_size',62))))+56)
    return ref_px(base)+index*ref_px(step)
def _desktop_icon(label,art,handler,column):
    button=Gtk.Button(name='desktopIcon',tooltip_text=label)
    button.get_accessible().set_name(label)
    cell=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(7),
                 halign=Gtk.Align.CENTER,valign=Gtk.Align.CENTER)
    glyph=Gtk.Image.new_from_pixbuf(ui.centered_pix(art,ref_px(max(44,min(84,int(ui.options.get('desktop_icon_size',62)))))));button._sadique_art=art;button._sadique_glyph=glyph
    glyph.set_halign(Gtk.Align.CENTER)
    cell.add(glyph)
    caption=Gtk.Label(label=label,justify=Gtk.Justification.CENTER,
                      halign=Gtk.Align.CENTER,ellipsize=3,max_width_chars=16)
    cell.add(caption)
    button.add(cell)
    button.set_size_request(ref_px(132),ref_px(118))
    button.connect('clicked',handler)
    fixed.put(button,ref_px(24),_desktop_icon_y(column))
    desktop_icon_buttons.append(button)
    return button
def _open_computer(button):
    launch('sadique-files',str(Path.home()),origin=widget_rect(button))
def _open_trash(button):
    trash=Path.home()/'.local/share/Trash/files'
    try:trash.mkdir(parents=True,exist_ok=True)
    except OSError:pass
    launch('sadique-files','--trash',origin=widget_rect(button))
_desktop_icon('My Computer','computer',_open_computer,0)
_desktop_icon('Trash','trash',_open_trash,1)
_desktop_icon('Sadique AI','ai',lambda b:launch('sadique-ai',origin=widget_rect(b)),2)
def tick():
    now=datetime.datetime.now(_display_zone())
    text=now.strftime('%H:%M' if ui.options.get('clock_24h') else '%I:%M %p')
    if clock.get_text()!=text:
        clock.set_text(text)
    date=now.strftime('%A, %d %B')
    if today.get_text()!=date:
        today.set_text(date)
    if 'update_taskbar_clock' in globals():
        try:update_taskbar_clock()
        except Exception:pass
    GLib.timeout_add_seconds(61-now.second,tick)
    return False
tick()
style=Gtk.CssProvider()
style.load_from_data(f"""
#desktopMenu {{background:transparent;background-color:transparent;border-radius:{ref_px(18)}px;box-shadow:none;padding:{ref_px(6)}px;}} #desktopMenu menuitem {{border-radius:{ref_px(12)}px;}}
#desktop, #desktopFixed {{background:transparent;background-image:none;border:0;box-shadow:none;}}
#brand, #time, #date {{background:transparent;background-image:none;border:0;box-shadow:none;text-shadow:0 2px 14px rgba(0,5,35,.55);}}
#brand {{font-size:{ref_px(30)}px;font-weight:600;}}
#installIcon {{padding:{ref_px(10)}px;border-radius:{ref_px(20)}px;color:white;background:linear-gradient(165deg,rgba(86,138,215,.55),rgba(28,52,118,.62) 46%,rgba(12,24,68,.78));border:1px solid rgba(155,222,255,.62);box-shadow:inset 0 2px 0 rgba(230,250,255,.62),inset 0 -12px 20px rgba(0,5,35,.58),0 8px 22px rgba(0,0,0,.48),0 0 18px rgba(0,200,255,.30);}}
#installIcon:hover {{border-color:rgba(190,242,255,.95);box-shadow:inset 0 2px 0 rgba(245,253,255,.8),inset 0 -12px 20px rgba(0,5,35,.5),0 10px 26px rgba(0,0,0,.5),0 0 28px rgba(0,220,255,.55);}}
#installIcon label {{font-size:{ref_px(16)}px;font-weight:600;color:white;}}
#desktopIcon {{padding:{ref_px(10)}px;border-radius:{ref_px(20)}px;color:white;background:linear-gradient(165deg,rgba(86,138,215,.40),rgba(28,52,118,.48) 46%,rgba(12,24,68,.60));border:1px solid rgba(155,222,255,.46);box-shadow:inset 0 2px 0 rgba(230,250,255,.46),inset 0 -12px 20px rgba(0,5,35,.46),0 8px 22px rgba(0,0,0,.38),0 0 16px rgba(0,200,255,.20);{"transition:all 180ms ease-out;" if ui.options.get('motion',True) else ""}}}
#desktopIcon:hover {{border-color:rgba(190,242,255,.95);background:linear-gradient(165deg,rgba(110,165,240,.60),rgba(40,75,160,.62) 46%,rgba(17,35,92,.70));box-shadow:inset 0 2px 0 rgba(245,253,255,.78),inset 0 -12px 20px rgba(0,5,35,.46),0 10px 26px rgba(0,0,0,.46),0 0 26px rgba(0,220,255,.48);}}
#desktopIcon:active {{box-shadow:inset 0 4px 14px rgba(0,5,35,.62),inset 0 -2px 0 rgba(200,240,255,.40),0 4px 12px rgba(0,0,0,.42);}}
#desktopIcon label {{font-size:{ref_px(15)}px;font-weight:600;color:white;text-shadow:0 1px 6px rgba(0,5,35,.65);}}
#time {{font-family:Lato;font-weight:300;font-size:{ref_px(86)}px;}}
#date {{font-size:{ref_px(29)}px;}}
#dock {{background:transparent;background-image:none;border:0;box-shadow:none;}} #taskbarTime {{font-size:{ref_px(21)}px;font-weight:700;color:white;}} #taskbarDate {{font-size:{ref_px(15)}px;color:#dceaff;}} #dockBtn {{min-width:{ref_px(52)}px;min-height:{ref_px(52)}px;padding:0;}} #dock #showDesktopBtn {{min-width:{ref_px(10)}px;padding:0;background:rgba(255,255,255,.14);background-image:none;border:0;border-left:1px solid rgba(170,248,255,.40);border-radius:0;box-shadow:none;}} #dock #showDesktopBtn:hover {{background:rgba(170,248,255,.28);}}
#dockGlass {{background-image:linear-gradient(150deg,rgba(52,96,190,{glass_a:.3f}),rgba(30,58,140,{glass_a:.3f}),rgba(52,66,160,{glass_a:.3f}));border:0;border-top:1px solid rgba(100,210,255,.48);border-radius:0;box-shadow:inset 0 1px 0 rgba(210,250,255,.22),0 -4px 18px rgba(0,0,0,.32),0 0 14px rgba(0,190,255,.16);}}
#dock #dockCell, #dock #trayCell {{background:transparent;background-image:none;border:0;box-shadow:none;}}
#dock.dockGlow #dockGlass {{border-color:rgba(170,248,255,.85);}}
tooltip {{padding:{ref_px(8)}px {ref_px(12)}px;font-size:{ref_px(14)}px;background-image:linear-gradient(128deg,rgba(52,96,190,{glass_a:.3f}),rgba(30,58,140,{glass_a:.3f}),rgba(52,66,160,{glass_a:.3f}));border:1px solid rgba(170,248,255,.42);border-radius:{ref_px(14)}px;color:white;background-color:transparent;box-shadow:inset 0 1px 0 rgba(190,240,255,.35);}} tooltip label {{color:white;background:transparent;}}
#dock separator {{background:#527399;min-width:1px;}}
#dock button {{padding:0;border-radius:{ref_px(16)}px;background:transparent;border:1px solid transparent;box-shadow:none;}} #dock separator {{min-width:1px;}} #dock button image, #dock button label {{margin:0;padding:0;}} #runDot {{color:#19f6ff;font-size:{ref_px(9)}px;font-weight:700;text-shadow:0 0 6px #19f6ff;}} #dockBtn {{}} #dockBtn.running {{border-bottom:2px solid rgba(25,246,255,.78);}} #dockBtn.focused {{background:linear-gradient(150deg,rgba(45,138,226,.52),rgba(10,45,110,.42));border-bottom:3px solid #19f6ff;}} #dock button:hover {{background:transparent;background-image:none;border-color:transparent;box-shadow:none;}}
#launcher, #panel {{background-image:{ui.outer_surface()};}}
#app {{padding:{ref_px(4)}px;background:transparent;border:1px solid transparent;box-shadow:none;}}
#launcher #app:hover {{background:rgba(37,92,154,.32);border-color:#298fd4;}}
#launcher #subtle {{padding:{ref_px(4)}px {ref_px(6)}px;background:transparent;border:1px solid transparent;box-shadow:none;}}
#launcher #subtle image {{margin-right:{px(10)}px;}}
#launcher #subtle:hover {{background:rgba(39,103,188,.4);}}
#launcher #filter image, #launcher #selected image {{margin-right:9px;}}
#launcher #app label {{font-size:{ref_px(17)}px;}}
#launcher separator {{background:#354b76;}}
#launcher #selected {{background:linear-gradient(130deg,#005baf,#00acc7,#077bbb);}}
/* Frosted weather glass: inner alpha wahi (wallpaper streak peechay se
   nazar aye, solid slab nahi), oopar halki diagonal sheen streak, aur
   label par soft shadow taake bright streak par bhi text saaf parha jaye. */
#panel #weather, #desktop #weather {{background:linear-gradient(115deg,rgba(190,240,255,.08),rgba(190,240,255,0) 42%,rgba(120,200,255,.04) 68%,rgba(120,200,255,0)),linear-gradient(160deg,rgba(18,58,125,{inner_a:.3f}),rgba(21,68,121,{inner_a:.3f}) 45%,rgba(10,35,87,{inner_a:.3f}));color:white;border:1px solid rgba(140,220,255,.55);border-radius:{ref_px(24)}px;padding:{ref_px(10)}px {ref_px(12)}px;box-shadow:inset 0 2px 0 rgba(220,250,255,.55),inset 0 14px 24px rgba(120,200,255,.16),inset 0 -14px 24px rgba(0,5,35,.28),inset 2px 0 0 rgba(180,235,255,.20),inset -2px 0 0 rgba(0,5,35,.18),0 8px 20px rgba(0,0,0,.28),0 0 16px rgba(0,190,255,.20);}}
#panel #weather label, #desktop #weather label {{color:white;text-shadow:0 1px 8px rgba(0,5,35,.65);}}
#weatherDetail {{font-size:{ref_px(16)}px;color:#dceaff;}}
#weatherHour {{font-size:{ref_px(16)}px;font-weight:600;}}
#weatherHourBox {{background:rgba(10,40,100,{inner_a:.3f});border:1px solid rgba(140,220,255,.35);border-radius:{ref_px(12)}px;padding:{ref_px(5)}px;}}
#panel button image, #panel button label {{margin:0;padding:0;}}
#panel #powerBtn {{padding:0;margin:0;min-width:{ref_px(52)}px;min-height:{ref_px(52)}px;border-radius:{ref_px(16)}px;background:linear-gradient(160deg,rgba(96,150,225,.95),rgba(43,74,143,.92) 48%,rgba(13,25,70,.96));border:1px solid rgba(170,230,255,.75);box-shadow:inset 0 2px 0 rgba(235,252,255,.75),inset 0 10px 16px rgba(150,220,255,.28),inset 0 -10px 16px rgba(0,5,35,.60),inset 2px 0 0 rgba(200,240,255,.28),inset -2px 0 0 rgba(0,5,35,.40),0 6px 16px rgba(0,0,0,.50),0 0 16px rgba(0,205,255,.35);}} #panel #powerBtn:hover {{background:linear-gradient(160deg,rgba(120,175,245,.98),rgba(37,92,154,.95) 50%,rgba(16,35,90,.96));border-color:#7fe9ff;box-shadow:inset 0 2px 0 rgba(255,255,255,.85),inset 0 10px 18px rgba(160,230,255,.38),inset 0 -10px 16px rgba(0,5,35,.55),0 8px 20px rgba(0,0,0,.50),0 0 22px rgba(0,220,255,.55);}} #panel #powerBtn:active {{box-shadow:inset 0 3px 10px rgba(0,5,35,.65),inset 0 -2px 0 rgba(200,240,255,.35),0 2px 8px rgba(0,0,0,.45);}}
#panel #plainPower {{background:transparent;background-image:none;border:1px solid transparent;box-shadow:none;padding:0;}} #panel #plainPower:hover {{background:rgba(0,190,255,.16);border-color:rgba(127,244,255,.45);}} #panel #plainPower image {{margin:0;padding:0;}}
/* Visible keyboard focus ring everywhere (dock, launcher, panel, popups). */
button:focus, entry:focus {{outline:none;border-color:#19f6ff;box-shadow:0 0 0 1px rgba(25,246,255,.45),0 0 14px rgba(25,246,255,.35);}}
/* Volume/launcher/dock focus rectangle nahi, sirf halka glow. */
#panel scale:focus, #panel button:focus, #launcher #app:focus, #dock button:focus {{outline:none;outline-offset:0;border-color:rgba(127,244,255,.55);box-shadow:0 0 12px rgba(0,205,255,.30);}}
#launcher entry:focus {{outline:none;border-color:#19c8e8;box-shadow:inset 0 1px 8px rgba(25,200,232,.25);}}
#commandbar {{background:linear-gradient(125deg,rgba(52,96,190,{glass_a:.3f}),rgba(30,58,140,{glass_a:.3f}),rgba(52,66,160,{glass_a:.3f}));border:1px solid rgba(170,248,255,0.38);border-radius:{px(22)}px;color:white;box-shadow:inset 0 2px 0 rgba(240,255,255,0.28),0 18px 48px rgba(0,0,0,.48),0 0 16px rgba(0,225,255,0.18);}}
#commandbar entry {{background:linear-gradient(165deg,rgba(86,138,215,{entry_a:.3f}),rgba(28,52,118,{entry_a:.3f}) 46%,rgba(12,24,68,{entry_a:.3f}));color:white;border:1px solid #385784;border-radius:{ref_px(16)}px;padding:{ref_px(12)}px {ref_px(16)}px;font-size:{ref_px(20)}px;min-height:{ref_px(34)}px;}}
#commandbar #cmdRow {{background:transparent;border:1px solid transparent;box-shadow:none;border-radius:{ref_px(14)}px;padding:{ref_px(6)}px;}}
#commandbar #cmdRow:hover, #commandbar #cmdRow.selected {{background:linear-gradient(165deg,rgba(53,196,255,.55),rgba(0,120,220,.45));border-color:#19f6ff;box-shadow:0 0 14px rgba(0,205,255,.35),inset 0 1px 0 rgba(230,250,255,.55);}}
#commandbar #cmdTile {{background:linear-gradient(145deg,rgba(43,74,143,.55),rgba(16,29,77,.45),rgba(42,29,99,.5));border:1px solid rgba(90,140,205,.55);border-radius:{ref_px(12)}px;}}
#commandbar label {{color:white;}} #commandbar #cmdSub {{color:#b9d2f7;font-size:{px(12)}px;}}
#switcher {{background:linear-gradient(125deg,rgba(52,96,190,{glass_a:.3f}),rgba(30,58,140,{glass_a:.3f}),rgba(52,66,160,{glass_a:.3f}));border:1px solid #3e82bb;border-radius:{px(26)}px;color:white;box-shadow:inset 0 1px 0 rgba(210,245,255,.20),0 18px 48px rgba(0,0,0,.42);}}
#switcher label {{color:white;}}
#switcher #card {{background:rgba(40,84,160,{inner_a:.3f});border:1px solid rgba(120,190,255,.28);border-radius:{px(18)}px;padding:{px(10)}px;box-shadow:inset 0 1px 0 rgba(210,245,255,.12);}}
#switcher.motion #card, #switcher.motion #cardSelected {{transition:all 140ms ease-in-out;}}
#switcher #cardSelected, #switcher #card.selected, #switcher #card:focus {{background:linear-gradient(140deg,rgba(0,165,245,.95),rgba(0,105,220,.90),rgba(90,55,205,.90));border:2px solid #19f6ff;box-shadow:0 0 0 2px rgba(25,246,255,.55),0 8px 24px rgba(0,160,255,.45),inset 0 1px 8px rgba(255,255,255,.35);outline:none;}}
#switcher #cardTitle {{font-size:{px(14)}px;font-weight:600;}}
#switcher #cardSub {{font-size:{px(11)}px;color:#b9d2f7;}}
#launcher #hint {{font-size:{px(11)}px;color:#8fb3e8;}}
#launcher #recentApp {{padding:{px(4)}px {px(10)}px;border-radius:{px(12)}px;background:rgba(37,92,154,.30);border:1px solid rgba(90,140,205,.5);}}
#launcher #recentApp:hover {{background:rgba(39,103,188,.5);border-color:#19f6ff;}}
#shotPreview {{background:linear-gradient(125deg,rgba(52,96,190,{glass_a:.3f}),rgba(30,58,140,{glass_a:.3f}),rgba(52,66,160,{glass_a:.3f}));border:1px solid #3e82bb;border-radius:{px(18)}px;color:white;}}
#clipboardHistory, #notificationCenter {{background-image:linear-gradient(145deg,rgba(38,82,168,.92),rgba(10,28,78,.94) 58%,rgba(24,35,112,.92));border:1px solid rgba(127,244,255,.55);border-radius:{px(18)}px;color:white;box-shadow:inset 0 1px 0 rgba(210,250,255,.28),0 14px 34px rgba(0,0,0,.46),0 0 18px rgba(0,190,255,.22);}}
#clipboardHistory label, #notificationCenter label {{color:white;}}
#clipboardCard, #notificationCard {{background-image:{ui.inner_surface()};border:1px solid rgba(140,205,255,.26);border-radius:{px(14)}px;padding:{px(4)}px;}}
#clipboardCard:hover, #notificationCard:hover {{background-image:{ui.entry_surface()};border-color:#19f6ff;}}
#shotPreview label, #shotAnnotate label {{color:white;}} #shotAnnotate {{border:1px solid #3e82bb;border-radius:{px(24)}px;color:white;}}
#launcher, #panel {{background:linear-gradient(125deg,rgba(52,96,190,{glass_a:.3f}),rgba(30,58,140,{glass_a:.3f}),rgba(52,66,160,{glass_a:.3f}));}}
/* Demo top border glow: bright cyan line along the TOP edge and
   following both rounded top corners (border-radius matches the
   round_edges shape radius, inset corner shadows carry the glow
   around the arc); bottom corners stay faint. */
#panel {{background:radial-gradient(circle at 0 0,rgba(220,255,255,0.12),rgba(0,235,255,0.06) 10%,transparent 30%),radial-gradient(circle at 100% 0,rgba(220,255,255,0.12),rgba(0,235,255,0.06) 10%,transparent 30%),radial-gradient(circle at 0 100%,rgba(220,255,255,0.11),rgba(0,235,255,0.05) 10%,transparent 30%),radial-gradient(circle at 100% 100%,rgba(220,255,255,0.11),rgba(0,235,255,0.05) 10%,transparent 30%),linear-gradient(125deg,rgba(52,96,190,{glass_a:.3f}),rgba(30,58,140,{glass_a:.3f}),rgba(52,66,160,{glass_a:.3f}));background-size:cover;border:1px solid rgba(170,248,255,0.38);border-radius:{px(22)}px;box-shadow:inset 0 2px 0 rgba(240,255,255,0.28),inset 0 -2px 0 rgba(200,250,255,0.22),inset 2px 0 0 rgba(220,255,255,0.22),inset -2px 0 0 rgba(220,255,255,0.22),inset 6px 6px 6px rgba(0,235,255,0.12),inset -6px 6px 6px rgba(0,235,255,0.12),inset 6px -6px 6px rgba(0,235,255,0.11),inset -6px -6px 6px rgba(0,235,255,0.11),0 0 12px rgba(0,225,255,0.15),0 0 4px rgba(190,250,255,0.19);}}
/* Embossed glass: bright top rim + inner top light, deep bottom shade,
   side rims and a soft drop shadow so every tile/bar reads raised. */
#panel button {{border-radius:{ref_px(18)}px;padding:{ref_px(10)}px {ref_px(14)}px;background:linear-gradient(165deg,rgba(86,138,215,{inner_a:.3f}),rgba(30,56,125,{inner_a:.3f}) 46%,rgba(13,26,72,{inner_a:.3f}));border:1px solid rgba(155,222,255,.38);box-shadow:inset 0 2px 0 rgba(230,250,255,.62),inset 0 12px 20px rgba(140,210,255,.20),inset 0 -12px 20px rgba(0,5,35,.28),inset 2px 0 0 rgba(190,238,255,.22),inset -2px 0 0 rgba(0,5,35,.18),0 7px 18px rgba(0,0,0,.28),0 0 14px rgba(0,190,255,.20);}}
#panel button:hover {{background:linear-gradient(165deg,rgba(110,165,240,.34),rgba(40,75,160,.36) 46%,rgba(17,35,92,.42));border-color:rgba(190,242,255,.85);box-shadow:inset 0 2px 0 rgba(245,253,255,.78),inset 0 12px 22px rgba(160,225,255,.30),inset 0 -12px 20px rgba(0,5,35,.52),inset 2px 0 0 rgba(210,246,255,.30),inset -2px 0 0 rgba(0,5,35,.34),0 9px 22px rgba(0,0,0,.50),0 0 20px rgba(0,215,255,.38);}}
#panel button:active {{box-shadow:inset 0 4px 14px rgba(0,5,35,.68),inset 0 -2px 0 rgba(200,240,255,.38),inset 2px 0 6px rgba(0,5,35,.35),0 3px 10px rgba(0,0,0,.45),0 0 10px rgba(0,190,255,.22);}}
#panel #bar {{background:linear-gradient(165deg,rgba(86,138,215,{inner_a:.3f}),rgba(28,52,118,{inner_a:.3f}) 46%,rgba(12,24,68,{inner_a:.3f}));border:1px solid rgba(155,222,255,.38);padding:{ref_px(6)}px {ref_px(18)}px;border-radius:{ref_px(18)}px;box-shadow:inset 0 2px 0 rgba(230,250,255,.58),inset 0 12px 20px rgba(140,210,255,.18),inset 0 -12px 20px rgba(0,5,35,.28),inset 2px 0 0 rgba(190,238,255,.20),inset -2px 0 0 rgba(0,5,35,.18),0 7px 18px rgba(0,0,0,.28),0 0 14px rgba(0,190,255,.18);}}
#panel scale trough, #panel scale highlight {{min-height:{ref_px(15)}px;border-radius:{ref_px(8)}px;}}
#panel scale trough {{background:linear-gradient(180deg,rgba(4,12,45,.85),rgba(45,80,150,.75));border:1px solid rgba(140,215,255,.45);box-shadow:inset 0 3px 7px rgba(0,0,0,.65),inset 0 -1px 0 rgba(200,242,255,.45);}}
#panel scale highlight {{background:linear-gradient(180deg,#7ff2ff,#00b7f2 52%,#0066e8);box-shadow:inset 0 2px 0 rgba(255,255,255,.75),inset 0 -3px 6px rgba(0,40,140,.55),0 0 12px rgba(0,205,255,.45);}}
#panel scale slider {{min-width:{ref_px(26)}px;min-height:{ref_px(26)}px;background:radial-gradient(circle at 35% 28%,#ffffff,#dff6ff 55%,#9fd4f2);border:1px solid rgba(255,255,255,.95);box-shadow:inset 0 2px 3px rgba(255,255,255,.95),inset 0 -4px 7px rgba(70,130,200,.55),0 4px 10px rgba(0,0,0,.50),0 0 14px rgba(0,220,255,.55);}}
#panel #heading {{font-size:{ref_px(31)}px;}}
#panel #hero {{font-weight:normal;font-size:{ref_px(54)}px;}}
#panel button:checked, #panel #selected {{background:linear-gradient(165deg,#35c4ff,#0098ff 42%,#0a5cff 78%,#224aff);border:1px solid rgba(200,250,255,.9);color:white;box-shadow:inset 0 2px 0 rgba(240,254,255,.85),inset 0 14px 24px rgba(170,240,255,.38),inset 0 -14px 24px rgba(0,20,120,.55),inset 2px 0 0 rgba(220,250,255,.35),inset -2px 0 0 rgba(0,20,120,.40),0 8px 22px rgba(0,0,0,.48),0 0 24px rgba(0,170,255,.65);}}
#launcher {{background:radial-gradient(circle at 0 0,rgba(220,255,255,0.12),rgba(0,235,255,0.06) 10%,transparent 30%),radial-gradient(circle at 100% 0,rgba(220,255,255,0.12),rgba(0,235,255,0.06) 10%,transparent 30%),radial-gradient(circle at 0 100%,rgba(220,255,255,0.11),rgba(0,235,255,0.05) 10%,transparent 30%),radial-gradient(circle at 100% 100%,rgba(220,255,255,0.11),rgba(0,235,255,0.05) 10%,transparent 30%),linear-gradient(125deg,rgba(52,96,190,{glass_a:.3f}),rgba(30,58,140,{glass_a:.3f}),rgba(52,66,160,{glass_a:.3f}));background-size:cover;border:1px solid rgba(170,248,255,0.38);border-radius:{px(22)}px;box-shadow:inset 0 2px 0 rgba(240,255,255,0.28),inset 0 -2px 0 rgba(200,250,255,0.22),inset 2px 0 0 rgba(220,255,255,0.22),inset -2px 0 0 rgba(220,255,255,0.22),inset 6px 6px 6px rgba(0,235,255,0.12),inset -6px 6px 6px rgba(0,235,255,0.12),inset 6px -6px 6px rgba(0,235,255,0.11),inset -6px -6px 6px rgba(0,235,255,0.11),0 0 12px rgba(0,225,255,0.15),0 0 4px rgba(190,250,255,0.19);}}
#launcherBody, #panelBody {{background:transparent;background-image:none;border:0;box-shadow:none;}}
/* Calendar: Gtk.Calendar default white hai, Midnight Indigo glass par
   white slab theme se takrata hai. Inner glass, safed text, cyan
   selected din, doosre mahine ke din halke. */
#panel #monthView {{background-image:linear-gradient(160deg,rgba(18,58,125,{inner_a:.3f}),rgba(21,68,121,{inner_a:.3f}) 45%,rgba(10,35,87,{inner_a:.3f}));border:1px solid rgba(140,220,255,.45);border-radius:{ref_px(18)}px;padding:{ref_px(10)}px;}}
#panel #monthNav {{background-image:none;background-color:rgba(0,190,255,.16);color:white;border:1px solid rgba(140,220,255,.40);border-radius:{ref_px(10)}px;box-shadow:none;}}
#panel #monthTitle {{color:white;font-weight:700;}}
#panel #monthHead, #panel #monthWeek {{color:#9fd8ff;font-weight:700;}}
#panel #monthDay {{color:white;}}
#panel #monthOther {{color:rgba(190,215,255,.38);}}
#panel #monthToday {{color:white;font-weight:700;background-image:linear-gradient(165deg,#35e0ff,#0098ff);border-radius:{ref_px(12)}px;}}


#launcher entry {{background:linear-gradient(165deg,rgba(86,138,215,{entry_a:.3f}),rgba(28,52,118,{entry_a:.3f}) 46%,rgba(12,24,68,{entry_a:.3f}));box-shadow:inset 0 2px 0 rgba(230,250,255,.55),inset 0 12px 20px rgba(140,210,255,.16),inset 0 -12px 20px rgba(0,5,35,.28),inset 2px 0 0 rgba(190,238,255,.20),inset -2px 0 0 rgba(0,5,35,.18),0 7px 18px rgba(0,0,0,.45),0 0 14px rgba(0,190,255,.18);color:white;border-color:#385784;padding:{ref_px(12)}px {ref_px(16)}px {ref_px(12)}px {ref_px(54)}px;border-radius:{ref_px(16)}px;font-size:{ref_px(18)}px;min-height:{ref_px(30)}px;}} #launcher entry placeholder {{color:#d7e6ff;opacity:1;}} #launcher #searchHint {{color:#c9dcf7;font-size:{ref_px(18)}px;}}
#launcher #filter, #launcher #selected {{padding:{ref_px(10)}px;border-radius:{ref_px(16)}px;font-size:{ref_px(18)}px;}} #launcher #filter {{background:linear-gradient(165deg,rgba(86,138,215,{inner_a:.3f}),rgba(28,52,118,{inner_a:.3f}) 46%,rgba(12,24,68,{inner_a:.3f}));border:1px solid rgba(155,222,255,.58);box-shadow:inset 0 2px 0 rgba(230,250,255,.58),inset 0 12px 20px rgba(140,210,255,.18),inset 0 -12px 20px rgba(0,5,35,.56),inset 2px 0 0 rgba(190,238,255,.20),inset -2px 0 0 rgba(0,5,35,.36),0 7px 18px rgba(0,0,0,.46),0 0 14px rgba(0,190,255,.18);}} #launcher #selected {{background:linear-gradient(165deg,#35e0ff,#00b7f2 45%,#0098ff);border:1px solid rgba(200,250,255,.9);color:white;box-shadow:inset 0 2px 0 rgba(240,254,255,.85),inset 0 14px 24px rgba(170,240,255,.38),inset 0 -14px 24px rgba(0,20,120,.45),0 8px 22px rgba(0,0,0,.48),0 0 24px rgba(0,200,255,.65);}} #launcher #app {{border-radius:{ref_px(16)}px;}} #launcher #app:hover {{background:linear-gradient(165deg,rgba(86,138,215,.28),rgba(28,52,118,.32) 46%,rgba(12,24,68,.38));border:1px solid rgba(155,222,255,.55);box-shadow:inset 0 2px 0 rgba(230,250,255,.55),inset 0 -12px 20px rgba(0,5,35,.50),0 7px 18px rgba(0,0,0,.45),0 0 16px rgba(0,200,255,.35);}} #launcher #app image, #launcher #app label {{margin:0;padding:0;}}
#launcher #user {{padding:{ref_px(12)}px;border-radius:50%;background:linear-gradient(165deg,rgba(86,138,215,.42),rgba(28,52,118,.48) 46%,rgba(12,24,68,.56));border:1px solid rgba(155,222,255,.38);box-shadow:inset 0 2px 0 rgba(230,250,255,.62),inset 0 -10px 16px rgba(0,5,35,.58),0 6px 16px rgba(0,0,0,.48),0 0 14px rgba(0,190,255,.25);}} #launcher #footerBtn {{padding:0;min-width:{ref_px(52)}px;min-height:{ref_px(52)}px;border-radius:{ref_px(14)}px;background:linear-gradient(165deg,rgba(86,138,215,{inner_a:.3f}),rgba(30,56,125,{inner_a:.3f}) 46%,rgba(13,26,72,{inner_a:.3f}));border:1px solid rgba(155,222,255,.38);box-shadow:inset 0 2px 0 rgba(230,250,255,.62),inset 0 12px 20px rgba(140,210,255,.20),inset 0 -12px 20px rgba(0,5,35,.28),inset 2px 0 0 rgba(190,238,255,.22),inset -2px 0 0 rgba(0,5,35,.18),0 7px 18px rgba(0,0,0,.28),0 0 14px rgba(0,190,255,.20);}} #launcher #footerBtn image {{margin:0;padding:0;}} #launcher #subtle {{border-radius:{ref_px(12)}px;}} #launcher #subtle:hover {{background:linear-gradient(165deg,rgba(86,138,215,.28),rgba(28,52,118,.32) 46%,rgba(12,24,68,.38));border:1px solid rgba(155,222,255,.50);box-shadow:inset 0 2px 0 rgba(230,250,255,.50),inset 0 -10px 16px rgba(0,5,35,.50),0 6px 16px rgba(0,0,0,.42),0 0 14px rgba(0,200,255,.28);}}
""".encode())
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),style,690)
def _preview_css():
    light=ui.daylight()
    text='#142651' if light else 'white'
    muted='#435779' if light else '#e8f1ff'
    border='rgba(120,170,225,.55)' if light else 'rgba(170,248,255,.42)'
    glow='rgba(60,120,210,.18)' if light else 'rgba(0,205,255,.28)'
    install_bg=ui.stack_surface(ui.frost_overlay(light,165),
        'none')
    return f'''
#dockPreview {{background-image:{ui.glass_gradient(light,ui.glass_alpha())};border:1px solid {border};border-radius:{ref_px(20)}px;padding:{ref_px(10)}px;box-shadow:0 0 18px {glow};}}
#dockPreview #previewTitle {{font-size:{ref_px(17)}px;font-weight:700;color:{text};}}
#dockPreview #previewText {{font-size:{ref_px(15)}px;color:{muted};}}
#dockPreview #previewThumb {{border-radius:{ref_px(14)}px;border:1px solid {border};padding:0;}}
#dockPreview #playerDisc {{min-width:{ref_px(40)}px;min-height:{ref_px(40)}px;border-radius:50%;padding:0;background:radial-gradient(circle at 35% 30%,#ffffff,#dff6ff 58%,#9fd4f2);border:1px solid white;color:#08204a;box-shadow:0 0 16px rgba(0,205,255,.45),inset 0 1px 8px rgba(255,255,255,.8);}}
#dockPreview #playerStep {{min-width:{ref_px(32)}px;min-height:{ref_px(32)}px;border-radius:{ref_px(10)}px;padding:0;}}
/* Icon ke gird koi tile/border/glow/shadow nahi, har state mein:
   hover/focus/running/focused/press par bhi icon seedha glass par.
   Running nishani sirf neeche wala dot hai.  Yeh layer (740) shared
   glass_css (730) ke hover/focus tile se oopar hai. */
#installIcon {{background-image:{install_bg};border:1px solid {border};box-shadow:inset 0 2px 0 rgba(245,253,255,.8),0 10px 26px rgba(0,5,35,.32);}}
#installIcon label {{color:{text};font-weight:700;text-shadow:none;}}
#desktopIcon {{background-image:{install_bg};border:1px solid {border};}}
#desktopIcon:hover {{background-image:{ui.entry_surface(light)};border-color:rgba(127,233,255,.9);box-shadow:inset 0 2px 0 rgba(245,253,255,.78),inset 0 -12px 20px rgba(0,5,35,.46),0 10px 26px rgba(0,0,0,.46),0 0 26px rgba(0,220,255,.48);}}
#desktopIcon:active {{box-shadow:inset 0 4px 14px rgba(0,5,35,.62),inset 0 -2px 0 rgba(200,240,255,.40);}}
#desktopIcon label {{color:{text};text-shadow:none;}}
#dock button, #dock button:hover, #dock button:focus,
#dock button:active, #dock button.running, #dock button.focused,
#dock button.dockRing {{background:transparent;background-image:none;border:1px solid transparent;box-shadow:none;outline:none;}}
#dock #showDesktopBtn {{background:rgba(255,255,255,.14);background-image:none;border:0;border-left:1px solid rgba(170,248,255,.40);border-radius:0;box-shadow:none;}}
#dock #showDesktopBtn:hover {{background:rgba(170,248,255,.30);}}
'''
preview_style=Gtk.CssProvider()
preview_style.load_from_data(_preview_css().encode())
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),preview_style,740)
def wallpaper():
    mode=ui.options['wallpaper']
    light=ui.daylight()
    if light:desk.get_style_context().add_class('light')
    else:desk.get_style_context().remove_class('light')
    filename='crystal.jpg' if light else 'violet.jpg' if mode==2 else 'wall.jpg'
    custom=str(ui.options.get('custom_wallpaper','') or '')
    source=custom if custom and Path(custom).is_file() else str(base/filename)
    try:
        photo=GdkPixbuf.Pixbuf.new_from_file_at_scale(source,rect.width,rect.height,False)
    except Exception:
        # Kharab custom picture shell na giraye: theme wallpaper wapas.
        photo=GdkPixbuf.Pixbuf.new_from_file_at_scale(
            str(base/filename),rect.width,rect.height,False)
        custom=''
    wallpaper_image.set_from_pixbuf(photo.flip(True) if mode==1 and not light and not custom else photo)
wallpaper()
desk.show_all()
dock=Gtk.Window(name="dock",decorated=False,resizable=False)
dock.set_type_hint(Gdk.WindowTypeHint.DOCK)
# Dock window transparent: magnification headroom kaali patti na banay.
# Glass sirf #dockGlass box par hai (single glass, aik border).
make_transparent(dock)
# Windows-style taskbar: hamesha show, autohide nahi. Keep-above taake
# koi window is ke oopar na aye, aur bottom strut hamesha reserve hai
# taake maximized app taskbar ke oopar hi rukay (work area wahi khatam).
dock.set_keep_above(True)
dock.set_skip_taskbar_hint(True)
dock.set_skip_pager_hint(True)
dock.stick()
dock_overlay=False  # purana autohide khatam: taskbar hamesha visible hai
dock_bottom_margin=0  # Win11 taskbar: full-width, screen ke neeche kinare se chipki hui
# Maximize target dock ke oopar rukay, strip na banay, dock neeche rahay.
ui.dock_bottom_reserve=ref_px(60+dock_bottom_margin)
# Magnification headroom: the dock WINDOW is taller than the glass box
# by this much transparent space, so a 2.0x icon can rise above the
# glass.  The glass box itself never grows (user correction).
# 112, not 64: launch bounce (52) + magnification wave lift (10) on a
# 2.0x icon (116) rises 38 ref px above the old 64px headroom, so the
# icon top was cut flat during the bounce (user correction). 112
# leaves a 10 ref px margin at the highest bounce frame; the glass
# box, strut and dock_top() all derive from this, so nothing else
# moves.
DOCK_HEADROOM=0  # Windows-style taskbar has no macOS magnification headroom

def dock_top():
    # Top of the GLASS box, not the window (window includes the
    # transparent magnification headroom above the glass).
    height=dock.get_size()[1] if dock.get_visible() else 0
    if height<10:height=ref_px(60+DOCK_HEADROOM)
    return (rect.y+rect.height-ref_px(dock_bottom_margin)-height
            +ref_px(DOCK_HEADROOM))
# Sab panels/popups ka aik hi gap (user 2027-01-01: neeche space
# zyada thi, S menu aur Control Center ka gap ek jesa ho).
# Bottom 18 ref taskbar se, right 24 ref screen kinare se.
PANEL_BOTTOM_GAP=18
PANEL_RIGHT_GAP=24
def panel_bottom():
    return dock_top()-ref_px(PANEL_BOTTOM_GAP)
def place_panel(win,width,height,x,y,max_bottom=None):
    # Demo-measured panel geometry (1672x941 refs): set size+position
    # before show with static gravity.  Moving only inside size-allocate
    # let the WM place the panel offset from its demo spot.
    # max_bottom: settled panel ka bottom is se neechay kabhi nahi
    # (panel_bottom(), dock par overlap kabhi na ho).
    win.set_gravity(Gdk.Gravity.STATIC)
    win.set_default_size(width,height)
    # Size lock (run 223 Launcher strip): default size alone was
    # beaten by the transient first allocation (search strip), and
    # the transition snapshot/shape froze that strip. A toplevel
    # size_request makes the contractual panel size the requisition
    # from the first frame; _sadique_expected_size lets the open
    # transition wait for/re-assert exactly this size.
    win._sadique_expected_size=(width,height)
    win.set_size_request(width,height)
    win.move(x,y)
    def _verified(*_):
        if not win.get_visible():return False
        ew,eh=getattr(win,'_sadique_expected_size',(width,height))
        cw,ch=win.get_size()
        if abs(cw-ew)>2 or abs(ch-eh)>2:
            try:win.resize(ew,eh)
            except Exception:pass
        return False
    GLib.timeout_add(80,_verified)
    GLib.timeout_add(350,_verified)
    def clamp(obj,a):
        tx=min(x,rect.x+rect.width-a.width-ref_px(8))
        ty=min(y,rect.y+rect.height-a.height-ref_px(8))
        if max_bottom is not None:ty=min(ty,max_bottom-a.height)
        if obj.get_position()!=(tx,ty):obj.move(tx,ty)
    win.connect('size-allocate',clamp)
_dock_x11=[None]
def dock_strut(*_):
    # Gdk.property_change does not exist in this PyGObject build, so the
    # strut is written through libX11 directly (same for EWMH reads below:
    # Gdk.property_get raises "Could not caller allocate argument 6").
    win=dock.get_window()
    if not win or not hasattr(win,'get_xid'):return
    width,height=dock.get_size()
    if width<10 or height<10:return  # not allocated yet; size-allocate refires
    if _dock_x11[0] is None:
        try:
            import ctypes
            lib=ctypes.CDLL('libX11.so.6')
            lib.XOpenDisplay.restype=ctypes.c_void_p
            lib.XOpenDisplay.argtypes=[ctypes.c_char_p]
            lib.XInternAtom.restype=ctypes.c_ulong
            lib.XInternAtom.argtypes=[ctypes.c_void_p,ctypes.c_char_p,ctypes.c_int]
            lib.XChangeProperty.argtypes=[ctypes.c_void_p,ctypes.c_ulong,ctypes.c_ulong,
                ctypes.c_ulong,ctypes.c_int,ctypes.c_int,ctypes.c_void_p,ctypes.c_int]
            lib.XFlush.argtypes=[ctypes.c_void_p]
            display=lib.XOpenDisplay(None)
            _dock_x11[0]=(ctypes,lib,display) if display else False
        except OSError:
            _dock_x11[0]=False
    if not _dock_x11[0]:return
    ctypes,lib,display=_dock_x11[0]
    # Geometry from position()'s formula, not get_position(): at realize /
    # size-allocate time the WM has not moved the dock yet, so the live
    # position is stale (0,0) and would reserve the whole screen height.
    x=max(0,rect.x)  # full-width taskbar, centre floating nahi
    # Strut hamesha reserve: maximized app ka work area taskbar ke
    # oopar khatam hota hai, bilkul Windows ki tarah. Autohide nahi
    # hai, is liye strut kabhi drop nahi hota aur app resize race
    # bhi nahi hota.
    bottom=min(rect.height,height-ref_px(DOCK_HEADROOM)+ref_px(dock_bottom_margin))
    # _NET_WM_STRUT_PARTIAL: left,right,top,bottom, then start/end pairs;
    # the bottom strip spans only the dock's own x range.
    values=[0,0,0,bottom,0,0,0,0,0,0,x,x+width-1]
    cardinal=lib.XInternAtom(display,b'CARDINAL',False)
    for name,data in (('_NET_WM_STRUT_PARTIAL',values),('_NET_WM_STRUT',values[:4])):
        atom=lib.XInternAtom(display,name.encode(),False)
        buf=(ctypes.c_ulong*len(data))(*data)
        lib.XChangeProperty(display,win.get_xid(),atom,cardinal,32,0,buf,len(data))
    lib.XFlush(display)
dock.connect('realize',dock_strut)
dock.connect('size-allocate',dock_strut)
dock.connect('configure-event',dock_strut)
dock.connect('map-event',dock_strut)
# Demo ratios (01-Desktop, 1672 ref): dock 992x94, app centres 91 apart,
# icon 58 (62% of dock height), tray centres 58 apart, glyph 34.
row=Gtk.Box(spacing=0,border_width=0,valign=Gtk.Align.CENTER)
row.set_margin_start(ref_px(8));row.set_margin_end(0);row.set_margin_top(ref_px(2));row.set_margin_bottom(ref_px(2))
# Win11-style taskbar: S icon apps ke saath bilkul centre mein.
# Left spacer tray jitna chaura rakha jata hai (position() mein
# mirror hota hai) taake app group screen ke asal centre par rahe,
# tray ke bojh se left na khiske. Alag Start button nahi hai:
# apps ki pehli entry hi SadiqueOS S icon (launcher) hai.
left_spacer=Gtk.Box()
app_zone=Gtk.Box(spacing=ref_px(4),valign=Gtk.Align.CENTER,halign=Gtk.Align.CENTER)
row.pack_start(left_spacer,False,False,0)
row.pack_start(app_zone,True,True,0)
# Glass box wraps the row; transparent headroom above it is window
# space only, so magnified icons rise over the wallpaper, not glass.
dock_glass=Gtk.Box(name='dockGlass')
dock_glass.set_size_request(rect.width,-1)  # taskbar full-width, natural size par na rukay
dock.set_default_size(rect.width,ref_px(60))
dock_glass.set_margin_top(ref_px(DOCK_HEADROOM))
dock_glass.pack_start(row,True,True,0)  # full-width taskbar: row poori chauraai le
def _dock_glass_draw(widget,cr):
    # Bina compositor frosted backdrop: blurred wallpaper glass ke
    # peeche, streak halki nazar aye, solid navy slab nahi.  Compositor
    # ho to midnight ka helper no-op hai (asal picom blur chalega).
    try:
        top=widget.get_toplevel();tx,ty=top.get_position()
        dx,dy=widget.translate_coordinates(top,0,0)
        a=widget.get_allocation()
        ui.paint_frosted_backdrop(cr,tx+dx,ty+dy,a.width,a.height,px(22))
    except Exception:
        pass
    return False
dock_glass.connect('draw',_dock_glass_draw)
# Icon layer: poori dock window (glass + headroom) par overlay, taake
# 2.0x icon cell se bahir oopar bhi poora draw ho, clip na ho.  Pehle
# har icon apni 76px DrawingArea mein draw hota tha aur GTK usay cell
# par flat clip kar deta tha.  Box/cell centres bilkul fixed rehte
# hain, sirf icon barta hai.  Events pass-through: click/hover button
# par hi jata hai.
dock_root=Gtk.Overlay(name='dockRoot')
dock_root.add(dock_glass)
dock_icon_layer=Gtk.DrawingArea(name='dockIconLayer')
# DrawingArea ki apni GdkWindow poori dock par phail kar pointer
# rok leti thi: set_overlay_pass_through akela kafi nahi nikla,
# button ko enter-notify milta hi nahi tha, is liye na
# magnification hoti thi na preview khulta tha (run 122 diff 0).
# No-window layer parent par draw hoti hai, events button par
# jate hain, icon phir bhi cell se bahir headroom mein draw hota
# hai kyunke allocation poori dock window hai.
dock_icon_layer.set_has_window(False)
dock_root.add_overlay(dock_icon_layer)
dock_root.set_overlay_pass_through(dock_icon_layer,True)
dock.add(dock_root)
def dock_icon_rect(entry):
    # Icon ka rect dock window ke andar: cell centre, bottom-anchored.
    button=entry.get('button')
    if button is None:return None
    try:
        dx,dy=button.translate_coordinates(dock,0,0)
    except Exception:
        return None
    a=button.get_allocation()
    size=ref_px(entry['size'])
    cx=dx+a.width/2+ref_px(entry.get('offset',0))
    cy=dy+a.height/2-ref_px(entry.get('lift',0)+entry.get('wave_lift',0))
    return (cx-size/2,cy-size/2,size,size)
def draw_dock_icons(area,cr):
    # Icon ke gird koi backdrop/backing/tile NAHI (user correction
    # 2026-12-26: "black icon ke ird gird hai").  Pehle magnified icon
    # ke peeche rounded blurred-wallpaper backdrop paint hota tha,
    # wahi har icon ke gird gehra kaala tile ban kar nazar ata tha.
    # Ab icon seedha dock glass par draw hota hai: glass ke andar
    # transparent corners mein glass, headroom mein X shape icon ke
    # alpha mask tak hai is liye wahan asal wallpaper dikhta hai.
    # Chhote icon pehle, centre (sab se bara) sab se aakhir mein:
    # parosi kabhi centre ke oopar charh kar usay kaatay nahi.
    for entry in sorted(globals().get('dock_anim',[]),
                        key=lambda e:e['size']):
        rect_icon=dock_icon_rect(entry)
        if rect_icon is None:continue
        x,y,size,_h=rect_icon
        pix=ui.centered_pix(entry['name'],round(size))
        # Icon ke neeche koi kaala ellipse shadow nahi: magnified
        # icon ke gird sirf glass/wallpaper nazar ana chahiye
        # (user correction 2026-12-26).
        Gdk.cairo_set_source_pixbuf(cr,pix,x,y);cr.paint()
    return False
dock_icon_layer.connect('draw',draw_dock_icons)
def dock_update_shape():
    # Bina compositor transparent headroom kaale backing se bhar jata
    # tha (kaali patti).  X shape glass box + magnified icons tak
    # rakho: baqi headroom asal mein khali, click bhi paar jata hai.
    # Compositor ho tab bhi shape click-through ke liye sahi hai.
    win=dock.get_window()
    if win is None:return
    width,height=dock.get_size()
    if width<10 or height<10:return
    import cairo as _cairo
    # Glass box rounded hai: shape bhi rounded, warna right/left
    # corners par kaala backing square nazar ata tha.  2px strips.
    import math as _math2
    gy=ref_px(DOCK_HEADROOM);gh=height-gy;radius=0  # Win11 taskbar: kinare seedhay
    region=_cairo.Region()
    for strip_y in range(gy,gy+gh,2):
        centre=strip_y+1
        dy=centre-gy  # taskbar neeche flush hai, sirf top corners gol
        inset=round(radius-_math2.sqrt(max(0,radius*radius-(radius-dy)**2))) if dy<radius else 0
        region.union(_cairo.RectangleInt(inset,strip_y,max(1,width-2*inset),min(2,gy+gh-strip_y)))
    for entry in globals().get('dock_anim',[]):
        rect_icon=dock_icon_rect(entry)
        if rect_icon is None:continue
        x,y,size,_h=rect_icon
        if y<ref_px(DOCK_HEADROOM):
            # Shape icon ke asal alpha mask jitni hi: rounded-rect
            # shape ke transparent corners bina compositor kaale
            # square ban kar icon ke gird nazar aate thay (user
            # correction 2026-12-26).  Mask se bahir asal wallpaper
            # dikhta hai, koi backing/shadow/square nahi.
            for rx,ry,rw,rh in _icon_alpha_runs(entry['name'],round(size)):
                region.union(_cairo.RectangleInt(
                    max(0,int(x)+rx),max(0,int(y)+ry),rw,rh))
    win.shape_combine_region(region,0,0)
_icon_alpha_cache={}
def _icon_alpha_runs(name,size):
    """Icon alpha mask ke 2px-step runs, (name,size) par cached."""
    key=(name,size)
    runs=_icon_alpha_cache.get(key)
    if runs is not None:return runs
    runs=[]
    try:
        pix=ui.centered_pix(name,size)
        if pix is not None and pix.get_has_alpha():
            data=pix.get_pixels();stride=pix.get_rowstride()
            channels=pix.get_n_channels()
            pw,ph=pix.get_width(),pix.get_height()
            for row in range(0,ph,2):
                base=row*stride;start=None
                for col in range(0,pw,2):
                    alpha=data[base+col*channels+3]
                    if alpha>24 and start is None:start=col
                    elif alpha<=24 and start is not None:
                        runs.append((start,row,col-start,2));start=None
                if start is not None:
                    runs.append((start,row,pw-start,2))
    except Exception:
        runs=[]
    if not runs:
        # Alpha na mile to poora icon rect (purana behaviour).
        runs=[(0,0,size,size)]
    if len(_icon_alpha_cache)>96:_icon_alpha_cache.clear()
    _icon_alpha_cache[key]=runs
    return runs
dock.connect('size-allocate',lambda *_:dock_update_shape())
dock.connect('map-event',lambda *_:(dock_update_shape(),False)[1])
_launch_origin=[None]  # dock/launcher icon rect for the genie open anim
def widget_rect(widget):
    try:
        top=widget.get_toplevel();x,y=top.get_position()
        dx,dy=widget.translate_coordinates(top,0,0)
        a=widget.get_allocation()
        return (x+dx,y+dy,a.width,a.height)
    except Exception:
        return None
def launch(*args,origin=None):
    dismiss=globals().get('show_desktop_overlay_dismiss')
    if callable(dismiss):dismiss()
    env=dict(os.environ)
    rect=origin or _launch_origin[0]
    if rect:env['SADIQUE_ORIGIN']=','.join(str(int(v)) for v in rect)
    try:
        subprocess.Popen(args,env=env)
    except OSError:
        # Notification ka asal caller: app na khulay to khamoshi
        # nahi, saaf notification (pehle show_notification kahin
        # se call hi nahi hoti thi).
        notify=globals().get('show_notification')
        if callable(notify):
            notify('App nahi khuli',
                   f"{args[0] if args else 'App'} start nahi ho saki.")
if install_icon is not None:
    install_icon.connect('clicked',lambda b:launch('sadique-installer',origin=widget_rect(b)))
def optional_app(executable):
    path=shutil.which(executable)
    if not path and Path('/snap/bin',executable).is_file():path='/snap/bin/'+executable
    if path:launch(path)
    else:launch('sadique-center','Store',executable)
def pick(kind):
    dlg=Gtk.FileChooserDialog(title='Open '+kind, action=Gtk.FileChooserAction.OPEN)
    dlg.add_buttons('Cancel',0,'Open',1)
    if dlg.run()==1:
        launch({'PDF':'sadique-viewer','Pictures':'sadique-viewer','Video':'sadique-player'}[kind],dlg.get_filename())
    dlg.destroy()
def window(title):
    w=Gtk.Window(title=title)
    ui.round_edges(w)
    h=Gtk.HeaderBar(title=title,show_close_button=True)
    ui.window_controls(h,w)
    w.set_position(Gtk.WindowPosition.CENTER)
    box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(16),border_width=px(28))
    w.add(box)
    ui.integrate_header(w,h)
    w.set_default_size(480,310)
    return w,box
def settings():
    launch('sadique-center','Home')
# --- Recent apps (launcher) -------------------------------------------------
recent_apps_file=Path.home()/'.config/sadique/recent-apps.json'
def recent_apps():
    try:
        data=json.loads(recent_apps_file.read_text())
        return [t for t in data if isinstance(t,str)][:6] if isinstance(data,list) else []
    except (OSError,ValueError):
        return []
def record_recent(title):
    if not title or title=='SadiqueOS':return
    titles=[title]+[t for t in recent_apps() if t!=title]
    try:
        recent_apps_file.parent.mkdir(parents=True,exist_ok=True)
        recent_apps_file.write_text(json.dumps(titles[:6]))
    except OSError:
        pass
# --- Night light (schedule 19:00-07:00 Asia/Karachi, manual override) -------
night_light={'on':False,'manual':False,'monitor':None}
def night_monitor():
    if night_light['monitor']:return night_light['monitor']
    try:
        out=subprocess.run(['xrandr','--query'],timeout=3,capture_output=True,text=True).stdout
    except (OSError,subprocess.SubprocessError):
        return None
    for line in out.splitlines():
        if ' connected' in line:
            night_light['monitor']=line.split()[0]
            break
    return night_light['monitor']
def apply_night_light(on,manual=False):
    if manual:night_light['manual']=True
    night_light['on']=bool(on)
    if 'active_modes' in globals():active_modes[0]=bool(on)
    monitor=night_monitor()
    if monitor:
        launch('xrandr','--output',monitor,'--gamma','1:0.85:0.68' if on else '1:1:1')
def night_schedule_check():
    # Auto schedule only until the user toggles Night Light by hand this
    # session; a manual choice then wins for the rest of the session.
    if not night_light['manual']:
        hour=datetime.datetime.now(zone).hour
        want=hour>=19 or hour<7
        if want!=night_light['on'] or not night_light['monitor']:
            apply_night_light(want)
    return True
def dismiss_when_unfocused(w):
    # Pehli click par panel lazmi khula rahe: jo window kabhi active
    # hui hi nahi (WM ne focus nahi diya, set_focus(None) waghera)
    # usay focus poll band nahi karay ga -- pehle 360+280ms mein
    # Control Center khud band ho jata tha aur tour ko khaali
    # desktop milta tha.  Auto-close sirf tab jab window aik dafa
    # active ho chuki ho, ya 6s guzar jayein, pointer panel se
    # bahir ho aur user ne panel ko chhua bhi na ho.
    import time as _time
    state={'seen_active':False,'interacted':False,
           'shown_at':_time.monotonic()}
    def _mark_active(*_):
        state['seen_active']=True
        return False
    w.connect('focus-in-event',_mark_active)
    def _mark_interacted(*_):
        state['interacted']=True
        state['seen_active']=True
        return False
    w.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
    w.connect('button-press-event',_mark_interacted)
    def _pointer_inside():
        try:
            display=Gdk.Display.get_default()
            seat=display.get_default_seat()
            _screen,px_,py_=seat.get_pointer().get_position()
            x,y=w.get_position();width,height=w.get_size()
            return x<=px_<x+width and y<=py_<y+height
        except Exception:
            return False
    def armed():
        if not w.get_visible():
            return False
        if w.is_active():
            state['seen_active']=True
        def leave(*_):
            def after_focus_change():
                if (w.get_visible() and state['seen_active']
                        and not w.is_active()):
                    request_popup_close(w)
                return False
            GLib.timeout_add(90,after_focus_change)
            return False
        w.connect('focus-out-event',leave)
        def other_window():
            if not w.get_visible():
                return False
            if w.is_active():
                state['seen_active']=True
                return True
            active=Gdk.Screen.get_default().get_active_window()
            if not active or active==w.get_window():
                return True
            if state['seen_active']:
                request_popup_close(w)
                return False
            # Kabhi active nahi hui: pehli click ka panel bachao.
            if (not state['interacted']
                    and _time.monotonic()-state['shown_at']>6
                    and not _pointer_inside()):
                request_popup_close(w)
                return False
            return True
        GLib.timeout_add(280,other_window)
        return False
    GLib.timeout_add(360,armed)
forecast=None
def weather_card(compact=True):
    """Detailed NASA weather card for the desktop and Control Center.

    Day artwork is the spotless NASA SDO/HMI Quick-Look Continuum
    frame (2020-01-16 16:15 UTC), cropped and yellow-graded at
    assets/nasa/sun.jpg; night keeps the real moon-phase artwork.
    No vector/brown-coin substitute is ever drawn.
    """
    # Compact height content ke hisab se: koi fixed 224 nahi, warna
    # Offline (sirf top row) mein card aadha khali reh jata tha.
    # Desktop aur Control Center dono yehi compact card use karte hain.
    card=Gtk.Box(name='weather',orientation=Gtk.Orientation.VERTICAL,
                 spacing=ref_px(4))
    state={'key':None,'frame':0}
    def build():
        current=forecast and forecast.get('current')
        air=forecast and forecast.get('air') or {}
        daytime=bool(current.get('is_day',1)) if current else 6<=datetime.datetime.now(zone).hour<18
        key=(id(forecast),daytime,compact)
        if state['key']==key:
            return True
        state['key']=key
        for child in card.get_children():
            card.remove(child)
        code=current['weather_code'] if current else -1
        aqi=air.get('us_aqi') or air.get('european_aqi')
        pm25=air.get('pm2_5')
        visibility=current.get('visibility') if current else None
        cloud_cover=current.get('cloud_cover',0) if current else 0
        smog=bool((aqi is not None and aqi>=150) or (pm25 is not None and pm25>=55))
        fog=bool(code in (45,48) or (visibility is not None and visibility<1000))
        if not current:summary='Offline'
        elif smog:summary='Smog'
        elif fog:summary='Fog'
        elif code==0:summary='Clear'
        elif code<=3:summary='Cloudy'
        elif code<=67:summary='Rain'
        elif code<=77:summary='Snow'
        elif code<95:summary='Showers'
        else:summary='Storm'
        temp=str(round(current['temperature_2m']))+'°C' if current else '—°C'
        detail_parts=[]
        if current:
            if current.get('wind_speed_10m') is not None:
                detail_parts.append(f"Wind {round(current['wind_speed_10m'])} km/h")
            if current.get('relative_humidity_2m') is not None:
                detail_parts.append(f"Humidity {round(current['relative_humidity_2m'])}%")
        if aqi is not None:
            detail_parts.append(f'AQI {round(aqi)}')
        weather_detail='  ·  '.join(detail_parts)
        if daytime:
            artwork='sun.jpg'  # NASA HMI continuum sun, priority asset
        else:
            known_new=datetime.datetime(2000,1,6,18,14,tzinfo=datetime.timezone.utc)
            age=(datetime.datetime.now(datetime.timezone.utc)-known_new).total_seconds()/86400
            phase=(age%29.53058867)/29.53058867
            artwork=f"moon{(4+round(phase*8))%8}.jpg"
        source=GdkPixbuf.Pixbuf.new_from_file_at_scale(
            str(base/'nasa'/artwork),ref_px(220),ref_px(220),True)
        # HMI asset pehle hi disc-only crop hai; halka sa centre crop
        # kaalay kinare hata deta hai, asal NASA texture wahi rehti hai.
        # Chaand ki tasveer mein disc 730 mein se ~692px hai aur
        # baqi kaala background hai.  .92 crop disc kaat deta tha
        # aur kaala hissa gol clip ke andar kaala dabba ban jata
        # tha.  Moon par poori tasveer lo, kaalay hisse ko
        # roshni ke hisaab se transparent karo: asal phase waisa
        # hi rahega, peeche stars/wallpaper nazar ayenge, kinara
        # saaf gol hoga.  Sooraj wala rasta bilkul nahi badla.
        # NASA SDO frame mein disc tasveer ka ~92% hai; .985 crop
        # kaala kinara gol clip ke andar le aata tha. .915 crop
        # sirf disc rakhta hai, kaala ring/text bahir reh jata hai.
        crop=round(min(source.get_width(),source.get_height())*(.915 if daytime else 1.0))
        source=source.new_subpixbuf((source.get_width()-crop)//2,
                                    (source.get_height()-crop)//2,crop,crop)
        if daytime:
            # SDO/AIA frame asal mein gehra sunehra/bhoora hai
            # (median takreeban RGB 101,70,0), is liye chhoti
            # weather card par sooraj peela nahi lagta tha.
            # NASA texture wahi rakho, sirf roshni ko saaf peeli
            # range mein grade karo: saaye narangi-peelay,
            # darmiyan bright peela, roshan hisse halka peela.
            # Kaalay nishan/ring is se khatam ho jate hain.
            w,h=source.get_width(),source.get_height()
            raw=source.get_pixels();stride=source.get_rowstride()
            nch=source.get_n_channels();rgb=bytearray(w*h*3)
            for yy in range(h):
                row=yy*stride
                for xx in range(w):
                    i=row+xx*nch;o=(yy*w+xx)*3
                    lum=(raw[i]*3+raw[i+1]*6+raw[i+2])//10
                    t=max(0.0,min(1.0,(lum-18)/205.0))**.62
                    if t<.5:
                        u=t*2
                        r=255;g=round(168+(208-168)*u);b=round(8*u)
                    else:
                        u=(t-.5)*2
                        r=255;g=round(208+(240-208)*u);b=round(8+(118-8)*u)
                    rgb[o],rgb[o+1],rgb[o+2]=r,g,b
            source=GdkPixbuf.Pixbuf.new_from_bytes(
                GLib.Bytes.new(bytes(rgb)),GdkPixbuf.Colorspace.RGB,
                False,8,w,h,w*3)
        if not daytime:
            w,h=source.get_width(),source.get_height()
            raw=source.get_pixels();stride=source.get_rowstride()
            nch=source.get_n_channels();rgba=bytearray(w*h*4)
            for yy in range(h):
                row=yy*stride
                for xx in range(w):
                    i=row+xx*nch;o=(yy*w+xx)*4
                    r,g,b=raw[i],raw[i+1],raw[i+2]
                    lum=(r*3+g*6+b)//10
                    rgba[o],rgba[o+1],rgba[o+2]=r,g,b
                    rgba[o+3]=0 if lum<=10 else min(255,(lum-10)*5)
            source=GdkPixbuf.Pixbuf.new_from_bytes(
                GLib.Bytes.new(bytes(rgba)),GdkPixbuf.Colorspace.RGB,
                True,8,w,h,w*4)
        weathericon=Gtk.DrawingArea()
        weathericon.set_size_request(ref_px(84 if compact else 110),
                                    ref_px(72 if compact else 96))
        weathericon.get_accessible().set_name(
            'NASA sun' if daytime else 'Moon phase')
        def paint_sky(widget,cr):
            import cairo,math
            width,height=widget.get_allocated_width(),widget.get_allocated_height()
            x,y=width/2,height/2
            radius=min(width,height)*.46
            # Saari paint gol clip mein: smog/fog ke badal poori
            # widget par phail kar sooraj ke gird square backing
            # banate thay (user 2026-12-27). Sirf gol sooraj.
            cr.save();cr.arc(x,y,min(width,height)/2-1,0,2*math.pi);cr.clip()
            t=state['frame']/2.0  # 500ms tick: t asal seconds mein
            if not daytime:
                for i in range(26):
                    sx=(i*47)%max(1,int(width));sy=(i*29)%max(1,int(height))
                    tw=.35+.65*abs(math.sin(t*1.3+i))
                    cr.set_source_rgba(1,1,1,.55*tw)
                    cr.arc(sx,sy,1.15,0,2*math.pi);cr.fill()
            if daytime:
                glow_radius=min(radius*1.16,min(width,height)/2-2)
                glow=cairo.RadialGradient(x,y,radius*.55,x,y,glow_radius)
                glow.add_color_stop_rgba(0,1,.86,.18,.30)
                glow.add_color_stop_rgba(.72,1,.78,.08,.13)
                glow.add_color_stop_rgba(1,1,.72,0,0)
                cr.set_source(glow);cr.arc(x,y,glow_radius,0,2*math.pi);cr.fill()
            if not daytime:
                # Halki chaandi glow + earthshine: kaala dabba nahi,
                # sirf gol kinare ke gird naram roshni.
                glow=cairo.RadialGradient(x,y,radius*.6,x,y,radius*1.14)
                glow.add_color_stop_rgba(0,.85,.90,1,.16)
                glow.add_color_stop_rgba(.8,.75,.82,1,.07)
                glow.add_color_stop_rgba(1,.7,.8,1,0)
                cr.set_source(glow);cr.arc(x,y,radius*1.14,0,2*math.pi);cr.fill()
                cr.set_source_rgba(.75,.82,1,.10)
                cr.arc(x,y,radius,0,2*math.pi);cr.fill()
            # Clip the square NASA image to the disc; texture original hai.
            # Moon disc tasveer ka ~94.8% hai, is liye scale itna ke
            # disc bilkul radius par aye, kinara kata na ho.
            cr.save();cr.arc(x,y,radius,0,2*math.pi);cr.clip()
            scale=(radius*2)/min(source.get_width(),source.get_height())
            if not daytime:scale/=0.948
            cr.translate(x,y);cr.scale(scale,scale)
            Gdk.cairo_set_source_pixbuf(cr,source,-source.get_width()/2,-source.get_height()/2)
            cr.paint()
            if daytime:
                shine=cairo.RadialGradient(x-radius*.34,y-radius*.38,0,
                                           x-radius*.34,y-radius*.38,radius*1.05)
                shine.add_color_stop_rgba(0,1,1,.82,.34)
                shine.add_color_stop_rgba(.48,1,.94,.42,.13)
                shine.add_color_stop_rgba(1,1,.88,.20,0)
                cr.set_source(shine);cr.arc(x,y,radius,0,2*math.pi);cr.fill()
            cr.restore()
            if daytime:
                cr.set_source_rgba(1,.90,.34,.72)
                cr.set_line_width(max(1.2,radius*.018))
                cr.arc(x,y,radius-.7,0,2*math.pi);cr.stroke()
            def cloud(cx,cy,scale,alpha,tone=(.93,.97,1)):
                for dx,dy,r in [(-.62,.10,.42),(-.25,-.12,.58),(.18,-.16,.66),(.58,.08,.46),(0,.16,.72)]:
                    grad=cairo.RadialGradient(cx+dx*radius*scale,cy+dy*radius*scale,0,cx+dx*radius*scale,cy+dy*radius*scale,r*radius*scale)
                    grad.add_color_stop_rgba(0,*tone,alpha)
                    grad.add_color_stop_rgba(1,*tone,0)
                    cr.save();cr.arc(cx+dx*radius*scale,cy+dy*radius*scale,r*radius*scale,0,2*math.pi);cr.clip()
                    cr.set_source(grad);cr.paint();cr.restore()
            cloudy=code in (1,2,3) or cloud_cover>=35 or code>=51
            if cloudy and not fog and not smog:
                drift=((t*9)%(width+radius*2))-radius
                cloud(drift,y+radius*.48,1.05,.34 if daytime else .55)
                cloud(width-drift*.72,y+radius*.68,.78,.24 if daytime else .38)
            if fog or smog:
                tone=(.96,.90,.76) if smog and daytime else (.72,.64,.52) if smog else (.88,.93,1)
                for row in range(5):
                    yy=y-radius*.25+row*radius*.34
                    offset=math.sin(t*.8+row*1.7)*radius*.28
                    for cx in (x-radius*.85+offset,x+offset,x+radius*.85-offset):
                        cloud(cx,yy,1.15,(.03 if daytime else .09) if smog else (.18 if daytime else .16),tone)  # raat ko halka, warna chaand peela dabba ban jata tha
                if smog:
                    for i in range(42):
                        px_=(i*37+t*(12+i%5)*3)%max(1,int(width))
                        py_=(i*23+math.sin(t+i)*5)%max(1,int(height))
                        cr.set_source_rgba(.98,.88,.58,.10 if daytime else .38)
                        cr.arc(px_,py_,1.5,0,2*math.pi);cr.fill()
            if 51<=code<=67 or 80<=code<=82 or code>=95:
                cr.set_line_cap(cairo.LINE_CAP_ROUND)
                for i in range(34):
                    rx=(i*31)%max(1,int(width));ry=((i*43)+t*95)%max(1,int(height))
                    cr.set_source_rgba(.62,.86,1,.78);cr.set_line_width(2)
                    cr.move_to(rx,ry);cr.line_to(rx-5,ry+13);cr.stroke()
            if 71<=code<=77 or code in (85,86):
                for i in range(38):
                    sx=(i*29+math.sin(t*1.4+i)*8)%max(1,int(width));sy=((i*37)+t*34)%max(1,int(height))
                    cr.set_source_rgba(1,1,1,.92);cr.arc(sx,sy,2.2,0,2*math.pi);cr.fill()
            if code>=95 and int(t*2)%4==0:
                cr.set_source_rgba(1,.88,.25,.96);cr.set_line_width(4);cr.set_line_join(cairo.LINE_JOIN_ROUND)
                cr.move_to(x+radius*.55,y+radius*.05);cr.line_to(x+radius*.28,y+radius*.55)
                cr.line_to(x+radius*.52,y+radius*.55);cr.line_to(x+radius*.18,y+radius*1.08);cr.stroke()
            cr.restore()
            return False
        weathericon.connect('draw',paint_sky)
        top=Gtk.Box(spacing=ref_px(10))
        top.add(weathericon)
        report=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(1),
                       valign=Gtk.Align.CENTER)
        daily=(forecast or {}).get('daily') or {}
        hourly=(forecast or {}).get('hourly') or {}
        today=(current or {}).get('time','')[:10]
        di=daily.get('time',[]).index(today) if today in daily.get('time',[]) else 0
        def daily_value(key):
            values=daily.get(key) or []
            return values[di] if di<len(values) else None
        feels=(current or {}).get('apparent_temperature')
        hi,lo=daily_value('temperature_2m_max'),daily_value('temperature_2m_min')
        sub=summary
        if feels is not None:sub+=f'  ·  Feels like {round(feels)}°'
        if hi is not None and lo is not None:
            sub+=f'  ·  H {round(hi)}°  L {round(lo)}°'
        for line,style in [('Okara  ·  '+temp,'heading'),(sub,'muted')]:
            label=Gtk.Label(label=line,name=style,xalign=0,wrap=False,ellipsize=3)
            label.set_max_width_chars(46)
            report.add(label)
        top.pack_start(report,True,True,0)
        card.add(top)
        if not current:
            # Offline saaf layout: koi fake data nahi, sirf wajah wali
            # aik line; card phir bhi content jitna hi uncha rehta hai.
            card.add(Gtk.Label(
                label='Weather will appear when you are back online.',
                name='weatherDetail',xalign=0))
        # Detail grid: only fields the API actually returned, no fakes.
        details=[]
        times=hourly.get('time') or []
        probs=hourly.get('precipitation_probability') or []
        now=(current or {}).get('time','')
        start=next((k for k,t in enumerate(times) if t>now),None)
        next_hours=[]
        if start is not None:
            temps=hourly.get('temperature_2m') or []
            for k in range(start,min(start+4,len(times))):
                if k<len(temps) and temps[k] is not None:
                    next_hours.append((times[k],temps[k]))
            chances=[probs[k] for k in range(start,min(start+4,len(probs)))
                     if probs[k] is not None]
            if chances:details.append(f'Rain chance {round(max(chances))}%')
        if current and current.get('wind_speed_10m') is not None:
            wind=f"Wind {round(current['wind_speed_10m'])} km/h"
            direction=current.get('wind_direction_10m')
            if direction is not None:
                wind+=' '+['N','NE','E','SE','S','SW','W','NW'][round(direction/45)%8]
            details.append(wind)
        if current and current.get('relative_humidity_2m') is not None:
            details.append(f"Humidity {round(current['relative_humidity_2m'])}%")
        grid=Gtk.Grid(column_spacing=ref_px(18),row_spacing=ref_px(2),
                      column_homogeneous=True)
        cells=list(details)
        if aqi is not None:
            if aqi<=50:word,color='acha','#37e08b'
            elif aqi<=100:word,color='mamooli','#ffd23d'
            elif aqi<=150:word,color='kharab','#ff9f43'
            else:word,color='bohat kharab','#ff5a5a'
            cells.append(f'AQI {round(aqi)} · <span foreground="{color}"><b>{word}</b></span>')
        for n,text in enumerate(cells[:4]):
            label=Gtk.Label(name='weatherDetail',xalign=0)
            label.set_markup(text)
            grid.attach(label,n%2,n//2,1,1)
        if cells:card.add(grid)
        if next_hours:
            row=Gtk.Box(spacing=ref_px(8),homogeneous=True)
            for when,value in next_hours:
                hour=int(when[11:13])
                stamp=f"{hour%12 or 12} {'AM' if hour<12 else 'PM'}"
                chip=Gtk.Label(name='weatherHour',xalign=.5)
                chip.set_markup(f'{stamp}\n<b>{round(value)}°C</b>')
                box=Gtk.Box(name='weatherHourBox',halign=Gtk.Align.FILL)
                chip.set_halign(Gtk.Align.CENTER)
                box.pack_start(chip,True,True,0)
                row.add(box)
            card.add(row)
        sunrise,sunset=daily_value('sunrise'),daily_value('sunset')
        if sunrise and sunset:
            def clock12(stamp):
                hour,minute=int(stamp[11:13]),stamp[14:16]
                return f"{hour%12 or 12}:{minute} {'AM' if hour<12 else 'PM'}"
            card.add(Gtk.Label(
                label=f'Sunrise {clock12(sunrise)}  ·  Sunset {clock12(sunset)}',
                name='weatherDetail',xalign=0))
        # Card ki apni visibility sync_desktop ke paas hai:
        # show_all() us hide ko palat deta tha aur card maximized
        # app ke peechay flicker/aadha nazar ata tha.  Sirf naye
        # children show karo, parent ko resize batao (Fixed mein
        # purani allocation card ko aadha kaat deti thi).
        for child in card.get_children():
            child.show_all()
        card.queue_resize()
        parent=card.get_parent()
        if parent is not None:
            parent.queue_resize()
        state['icon']=weathericon
        state['animated']=bool(not daytime or code>=1 or cloud_cover>=35
                                or fog or smog)
        start_animation()
        return True
    def start_animation():
        # Clear day is static; Reduce Motion never animates.  The desktop
        # card hides while an app is open: skip redraws but keep the
        # timer so animation resumes on return.  Destroyed popup cards
        # (Control Center) stop for good.
        if state.get('animating') or not state.get('animated'):
            return
        if not ui.options['motion']:
            return
        state['animating']=True
        def animate():
            if card.get_toplevel() is card or not ui.options['motion']:
                state['animating']=False;return False
            icon=state.get('icon')
            if forecast and icon is not None and icon.get_mapped() and card.get_visible():
                state['frame']+=1;icon.queue_draw()
            return True
        # 8fps ki jagah 4fps: paint_sky gradients mehngay hain,
        # badal/taaray 4fps par bhi naram lagtay hain, idle sasta.
        GLib.timeout_add(500,animate)
    build()
    # Forecast badaltay hi card foran rebuild ho sakay; 1s timer sirf
    # background refresh hai, asal update us par latki nahi rehni chahiye.
    card.refresh_weather=build
    def refresh():
        if card.get_toplevel() is card:
            return False  # destroyed popup card
        if card.get_mapped() and card.get_visible():
            build()
            start_animation()
        return True
    GLib.timeout_add_seconds(30,refresh)
    return card

desktop_weather=weather_card(compact=True)
def fit_desktop_weather_width():
    # Offline sirf top row + aik line hai: card width bhi compact,
    # warna right side aadha khaali lagta hai.  Online detail grid
    # aur hour chips ke liye demo wali poori 445 width wapas.
    online=bool(forecast and forecast.get('current'))
    desktop_weather.set_size_request(ref_px(445 if online else 380),-1)
# Height bhi content ke hisab se (Offline chhota, online poora) —
# branding/time ki jagah waisi ki waisi rehti hai.
fit_desktop_weather_width()
# User 2027-01-02: weather desktop se hata diya. Card sirf Control
# Center mein khulta hai; desktop par branding/clock/icons rehte hain.
desktop_weather.set_no_show_all(True);desktop_weather.hide()
launcher=None
def _fuzzy_score(query,text):
    """Subsequence fuzzy match: 'wrt' -> Writer. Lower is better."""
    q=query.casefold().strip();t=text.casefold()
    if not q:return 0
    if q in t:return t.index(q)
    pos=0;score=100
    for ch in q:
        found=t.find(ch,pos)
        if found<0:return None
        score+=found-pos;pos=found+1
    return score
def _calc_result(query):
    """Safe calculator for launcher/command bar: numbers + - * / % ( )."""
    q=query.strip().replace('x','*').replace('×','*').replace('÷','/')
    if len(q)>100:return None  # bara hisaab launcher ko atka na de
    if not re.fullmatch(r'[0-9+\-*/().% ]+',q) or not any(c in q for c in '+-*/%'):
        return None
    try:
        import ast,operator
        ops={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,
             ast.Div:operator.truediv,ast.Mod:operator.mod,ast.USub:operator.neg,
             ast.UAdd:operator.pos}
        def ev(node):
            if isinstance(node,ast.Expression):return ev(node.body)
            if isinstance(node,ast.Constant) and isinstance(node.value,(int,float)):return node.value
            if isinstance(node,ast.BinOp) and type(node.op) in ops:
                return ops[type(node.op)](ev(node.left),ev(node.right))
            if isinstance(node,ast.UnaryOp) and type(node.op) in ops:
                return ops[type(node.op)](ev(node.operand))
            raise ValueError
        value=ev(ast.parse(q,mode='eval'))
        return ('%g'%value)
    except Exception:
        return None
def _file_results(query,limit=4):
    """Home folders ki halki file search, poora disk scan nahi."""
    if len(query.strip())<2:return []
    out=[]
    for folder in ('Documents','Downloads','Pictures','Music','Videos','Desktop'):
        base=Path.home()/folder
        try:
            for path in base.iterdir():
                score=_fuzzy_score(query,path.name)
                if score is not None:out.append((score,path))
        except OSError:pass
    out.sort(key=lambda item:(item[0],item[1].name.casefold()))
    return [path for _score,path in out[:limit]]


def menu(origin=None):
    global launcher
    if _popup_toggle_state(launcher)=='open':
        request_popup_close(launcher)
        return
    launcher=None
    suppress_dock_tooltips()
    w=Gtk.Window(name='launcher',decorated=False,resizable=False)
    launcher=w
    ui.round_edges(w)
    def clear(*_):
        global launcher
        if launcher is w:launcher=None
        restore_dock_tooltips(exclude=w)
        _repair_desktop_damage()
    w.connect('destroy',clear)
    w.set_keep_above(True)
    w.set_skip_taskbar_hint(True)
    dismiss_when_unfocused(w)
    w.connect('key-press-event',lambda _,e:request_popup_close(w) if e.keyval==Gdk.KEY_Escape else False)
    popup_transition_200(w,origin=origin,max_bottom=panel_bottom())
    body=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(10),border_width=ref_px(22),name='launcherBody')
    w.add(body)
    head=Gtk.Box(spacing=px(15))
    body.pack_start(head,False,False,0)
    search=Gtk.Entry(placeholder_text='Search apps and files')
    # no entry icon: GTK shrinks it; overlay glyph below is demo-sized
    search.set_size_request(-1,ref_px(54))
    # Overlay hint: the theme's placeholder node renders near-invisible on
    # the glass panel, so draw the demo hint ourselves and hide it on type.
    search_wrap=Gtk.Overlay()
    search_wrap.add(search)
    glyph=ui.symbol('system-search',ref_px(24));glyph.set_halign(Gtk.Align.START);glyph.set_valign(Gtk.Align.CENTER);glyph.set_margin_start(ref_px(18))
    search_wrap.add_overlay(glyph);search_wrap.set_overlay_pass_through(glyph,True)
    hint=Gtk.Label(label='Search apps and files',name='searchHint',halign=Gtk.Align.START,valign=Gtk.Align.CENTER,margin_start=ref_px(58))
    search_wrap.add_overlay(hint);search_wrap.set_overlay_pass_through(hint,True)
    search.connect('changed',lambda e:hint.set_visible(not e.get_text()))
    head.pack_start(search_wrap,True,True,0)
    body.set_size_request(ref_px(689),ref_px(605))
    shortcuts=[apps[i] for i in (1,2,3,4,7,5)]+[
        ('dock_sheets','Sheets',lambda:launch('sadique-office','sheets')),
        apps[6],('mail','Mail',lambda:optional_app('thunderbird')),
        ('calculator','Calculator',lambda:optional_app('galculator')),
        ('dock_pdf','PDF',lambda:pick('PDF')),
        ('drive','Tasks',lambda:launch('sadique-center','Tasks')),
        ('drive','Install SadiqueOS',lambda:launch('sadique-installer')),
        ('page','Notepad',lambda:launch('sadique-notepad')),('ai','Sadique AI',lambda:launch('sadique-ai')),('switches','Controls',lambda:control(None)),('drive','Terminal',lambda:launch('sadique-terminal')),('folder','Documents',lambda:launch('sadique-files',str(Path.home()/'Documents')))]
    if not live_session:
        shortcuts=[a for a in shortcuts if a[1]!='Install SadiqueOS']
    filters=Gtk.Box(spacing=ref_px(20),homogeneous=True)
    body.add(filters)
    pinned=Gtk.Button(label='Pinned',name='selected')
    all_apps=Gtk.Button(label='All apps',name='filter')
    for button,asset in [(pinned,'pin'),(all_apps,'view-app-grid')]:
        button.set_image(ui.icon(asset,ref_px(24)) if asset=='pin' else ui.symbol(asset,ref_px(22)))
        button.set_size_request(-1,ref_px(54))
        button.set_always_show_image(True)
    filters.add(pinned)
    filters.add(all_apps)
    grid=Gtk.Grid(column_spacing=ref_px(10),row_spacing=ref_px(10),column_homogeneous=True)
    scroll=Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
    scroll.set_min_content_height(ref_px(202))
    scroll.set_max_content_height(ref_px(202))
    scroll.set_propagate_natural_height(True)
    scroll.add(grid)
    body.add(scroll)
    def run(fn,button=None):
        if button is not None:_launch_origin[0]=widget_rect(button)
        request_popup_close(w)
        fn()
    def fill(*_):
        for item in grid.get_children():grid.remove(item)
        query=search.get_text().casefold().strip()
        scored=[(_fuzzy_score(query,a[1]),a) for a in shortcuts]
        visible=[a for score,a in sorted((x for x in scored if x[0] is not None),
                                         key=lambda x:x[0])]
        calc=_calc_result(query)
        if calc is not None:
            visible.insert(0,('calculator','= '+calc,lambda:optional_app('galculator')))
        for item in entries:
            if query and _fuzzy_score(query,item.get_display_name()) is not None:
                visible.append(('page',item.get_display_name()[:12],lambda v=item:launch('sadique-files',v.get_uri_display())))
        for path in _file_results(query):
            visible.append(('page',path.name[:12],
                            lambda v=path:launch('sadique-files',str(v))))
        if not query and pinned.get_name()=='selected':visible=visible[:10]
        for i,(n,title,fn) in enumerate(visible):
            button=Gtk.Button(name='app');button.set_can_focus(False)
            col=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(5),halign=Gtk.Align.CENTER,valign=Gtk.Align.CENTER)
            img=ui.icon(n,ref_px(58));img.set_halign(Gtk.Align.CENTER);col.add(img)
            lab=Gtk.Label(label=title,xalign=.5,halign=Gtk.Align.CENTER);col.add(lab)
            button.add(col)
            button.connect('clicked',lambda b,f=fn,t=title:(record_recent(t),run(f,b)))
            grid.attach(button,i%5,i//5,1,1)
        if not visible:grid.attach(Gtk.Label(label='No matching applications'),0,0,4,1)
        grid.show_all()
    def switch(button):
        for b in (pinned,all_apps):b.set_name('selected' if b==button else 'filter')
        fill()
    for b in (pinned,all_apps):b.connect('clicked',switch)
    body.add(Gtk.Separator())
    recent=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(8))
    body.pack_start(recent,True,True,0)
    entries=sorted((item for item in Gtk.RecentManager.get_default().get_items() if item.is_local() and item.exists()),key=lambda item:item.get_modified(),reverse=True)[:2]
    fill()
    recent.add(Gtk.Label(label='Recent' if entries else 'Recent   ·   No files yet',xalign=0,name='muted'))
    for item in entries:
        btn=Gtk.Button(label=item.get_display_name()[:40],name='subtle')
        asset={'.docx':'dock_writer','.xlsx':'dock_sheets','.pdf':'dock_pdf'}.get(Path(item.get_display_name()).suffix.lower(),'page')
        btn.set_image(ui.icon(asset,ref_px(36)))
        btn.set_size_request(-1,ref_px(46))
        btn.set_always_show_image(True)
        btn.set_alignment(0,.5)
        btn.connect('clicked',lambda _,v=item:run(lambda:launch('sadique-files',v.get_uri_display())))
        recent.add(btn)
    if len(entries)<=2:
        # Recent ke neeche bari khaali jagah thi (run 131): quick
        # folders ki aik row us jagah ko asal kaam se bharti hai.
        folders=Gtk.Box(spacing=ref_px(10),homogeneous=True)
        for label,asset,path in (
                ('Documents','files-documents',Path.home()/'Documents'),
                ('Downloads','files-downloads',Path.home()/'Downloads'),
                ('Pictures','files-pictures',Path.home()/'Pictures'),
                ('Music','files-music',Path.home()/'Music'),
                ('Videos','files-videos',Path.home()/'Videos')):
            btn=Gtk.Button(name='app');btn.set_can_focus(False)
            btn.set_size_request(-1,ref_px(76))
            col=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(4),
                        halign=Gtk.Align.CENTER,valign=Gtk.Align.CENTER)
            img=ui.icon(asset,ref_px(40));img.set_halign(Gtk.Align.CENTER);col.add(img)
            col.add(Gtk.Label(label=label,xalign=.5,halign=Gtk.Align.CENTER))
            btn.add(col)
            btn.connect('clicked',lambda _,p=path:run(lambda:launch('sadique-files',str(p))))
            folders.add(btn)
        recent.add(folders)
    # Enter must launch the current result even during SearchEntry's debounce.
    search.connect('changed',fill)
    search.connect('activate',lambda _:next((b.clicked() for b in reversed(grid.get_children()) if isinstance(b,Gtk.Button)),None))
    bottom=Gtk.Box(spacing=ref_px(12))
    body.add(Gtk.Separator())
    body.add(bottom)
    user=ui.symbol('avatar-default',ref_px(24))
    user.set_name('user')
    bottom.add(user)
    bottom.pack_start(Gtk.Label(label='Sadique' if getpass.getuser()=='root' else getpass.getuser().title(),xalign=0),True,True,0)
    if True:
        lock=Gtk.Button(tooltip_text='Lock',name='footerBtn')
        lock.get_accessible().set_name('Lock')
        lock.add(ui.symbol('system-lock-screen',ref_px(24)))
        lock.connect('clicked',lambda _:run(lambda:launch('dm-tool','lock')))
        bottom.add(lock)
    power=Gtk.Button(tooltip_text='Power',name='footerBtn')
    power.get_accessible().set_name('Power')
    power.add(ui.symbol('system-shutdown',ref_px(24)))
    def open_power(_):
        anchor=widget_rect(power)
        run(lambda:power_popup(power,anchor=anchor))
    power.connect('clicked',open_power)
    bottom.add(power)
    # Demo 02-S-menu panel, weather strip removed (weather lives on the
    # desktop under the clock now): 689x605 ref, horizontally centred,
    # bottom edge PANEL_BOTTOM_GAP ref above the dock top.
    pw,ph=ref_px(689),ref_px(605)
    # Weather card se overlap nahi (offline compact 380, online 445):
    # centred jagah agar card ke andar jaye to launcher utna right
    # shift, lekin screen ke andar hi rahay.
    lx=rect.x+(rect.width-pw)//2
    weather_width=desktop_weather.get_allocated_width()
    if weather_width<10:
        weather_width=ref_px(445 if forecast and forecast.get('current')
                             else 380)
    weather_right=rect.x+ref_px(37)+weather_width+ref_px(10)
    if desktop_weather.get_visible() and lx<weather_right:
        lx=min(weather_right,rect.x+rect.width-pw-ref_px(8))
    place_panel(w,pw,ph,lx,panel_bottom()-ph,max_bottom=panel_bottom())
    w.show_all()
    w.present()
    search.grab_focus()
    def type_to_search(_,event):
        if search.has_focus() or event.state & (Gdk.ModifierType.CONTROL_MASK|Gdk.ModifierType.MOD1_MASK|Gdk.ModifierType.SUPER_MASK):return False
        char=Gdk.keyval_to_unicode(event.keyval)
        if char and chr(char).isprintable() and not chr(char).isspace():
            search.grab_focus()
            search.set_text(search.get_text()+chr(char))
            search.set_position(-1)
            return True
        return False
    w.connect('key-press-event',type_to_search)
apps=[
    ('logo','SadiqueOS',menu),('folder','Files',lambda:launch('sadique-files')),
    ('dock_writer','Writer',lambda:launch('sadique-office','writer')),
    ('store','Store',lambda:launch('sadique-center','Store')),
    ('photos','Photos',lambda:pick('Pictures')),
    ('browser','Browser',lambda:launch('sadique-browser')),
    ('video','Player',lambda:launch('sadique-player')),
    ('ai','Sadique AI',lambda:launch('sadique-ai')),('dock_control','Settings',settings)]
apps=[apps[i] for i in (0,1,5,4,3,2,6,7,8)]
if live_session:
    apps.insert(1,('drive','Install SadiqueOS',lambda:launch('sadique-installer')))
preview=None
preview_anim_source=None
hover_source=None
preview_refresh=None
preview_close_source=None
preview_button=None
preview_title=None
thumbnail_cache={}

# Har dock icon ka kaam, Roman Urdu mein.  Program band ho to sirf ye
# popup aata hai; band program ka koi fake thumbnail nahi banta.
DOCK_INFO={
    'SadiqueOS':'Launcher — saari apps',
    'Install SadiqueOS':'SadiqueOS install karein',
    'Files':'Files aur folders',
    'Browser':'Internet browser',
    'Photos':'Tasveerein aur PDF',
    'Store':'App Store',
    'Writer':'Documents likhein',
    'Player':'Music aur video',
    'Sadique AI':'Local AI assistant',
    'Settings':'System settings',
}

def _preview_sources_clear():
    global hover_source,preview_refresh,preview_close_source
    for name in ('hover_source','preview_refresh','preview_close_source'):
        source=globals()[name]
        if source:
            GLib.source_remove(source)
            globals()[name]=None

def hide_preview(*_):
    global preview,preview_button,preview_title,preview_anim_source
    if preview_anim_source:
        GLib.source_remove(preview_anim_source);preview_anim_source=None
    _preview_sources_clear()
    if preview:
        preview.destroy()
        preview=None
    preview_button=None
    preview_title=None
    return False

def _schedule_preview_close():
    global preview_close_source
    if preview_close_source:
        GLib.source_remove(preview_close_source)
    def close():
        global preview_close_source
        preview_close_source=None
        hide_preview()
        return False
    preview_close_source=GLib.timeout_add(260,close)
    return False

def _cancel_preview_close():
    global preview_close_source
    if preview_close_source:
        GLib.source_remove(preview_close_source)
        preview_close_source=None
    return False

def _dock_window_match(title,info):
    """Score a foreign window for a dock app; 0 means not this app."""
    name=(info.get('title') or '').casefold()
    cls=(info.get('class') or '').casefold()
    if title=='Install SadiqueOS':
        return 100 if 'installer' in name or 'installer' in cls else 0
    if title=='Files':
        return 100 if name in ('sadique files','files') or 'sadique-files' in cls else 0
    if title=='Browser':
        return 100 if name.endswith('sadique browser') or 'sadique-browser' in cls else 0
    if title=='Photos':
        return 100 if 'viewer' in name or 'sadique-viewer' in cls else 0
    if title=='Store':
        return 100 if name=='app store' else 0
    if title=='Sadique AI':
        return 100 if name=='sadique ai' or 'sadique-ai' in cls else 0
    if title=='Settings':
        return 100 if name=='settings' else 0
    if title=='Writer':
        return 100 if name=='sadique writer' or 'sadique-office' in cls else 0
    if title=='Player':
        return 100 if name in ('sadique player','music') or 'sadique-player' in cls else 0
    return 0

def _matching_dock_windows(title,windows=None):
    if title=='SadiqueOS':
        return []
    if windows is None:
        try:
            windows=list_windows()
        except Exception:
            return []
    scored=[(_dock_window_match(title,info),info) for info in windows]
    scored=[item for item in scored if item[0]]
    # list_windows is most-recent first; keep that order inside a score.
    scored.sort(key=lambda item:-item[0])
    return [info for _,info in scored]

_xcomposite=[None]
def _composite_lib():
    if _xcomposite[0] is None:
        try:
            lib=ctypes.CDLL('libXcomposite.so.1')
            lib.XCompositeQueryExtension.restype=ctypes.c_int
            lib.XCompositeQueryExtension.argtypes=[ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_int),ctypes.POINTER(ctypes.c_int)]
            lib.XCompositeRedirectWindow.argtypes=[ctypes.c_void_p,
                ctypes.c_ulong,ctypes.c_int]
            lib.XCompositeUnredirectWindow.argtypes=[ctypes.c_void_p,
                ctypes.c_ulong,ctypes.c_int]
            lib.XCompositeNameWindowPixmap.restype=ctypes.c_ulong
            lib.XCompositeNameWindowPixmap.argtypes=[ctypes.c_void_p,
                ctypes.c_ulong]
            _xcomposite[0]=lib
        except OSError:
            _xcomposite[0]=False
    return _xcomposite[0] or None
def _xcomposite_pixbuf(xid):
    """Window ki asal tasveer XComposite pixmap se (original code).

    pixbuf_get_from_window sirf saamne wali window deta hai: peeche
    chhupi ya minimized window ka hissa kaala/ghayb ata tha, Alt+Tab
    ka bara preview isi liye khaali lagta tha.  Compositor (picom)
    chal raha ho to window pehle se redirected hai, sirf pixmap ka
    naam lo; na ho to Automatic redirect karke kaam ke baad wapas
    unredirect kar do (picom ki redirect ko kabhi haath nahi lagana).
    """
    conn=x11();lib=_composite_lib()
    if not conn or lib is None or not xid:return None
    xlib,display=conn
    event_base=ctypes.c_int();error_base=ctypes.c_int()
    if not lib.XCompositeQueryExtension(display,ctypes.byref(event_base),
                                         ctypes.byref(error_base)):
        return None
    composited=False
    try:
        screen=Gdk.Screen.get_default()
        composited=bool(screen and screen.is_composited())
    except Exception:
        composited=False
    redirected=False;pixmap=0;image=None
    try:
        if not composited:
            lib.XCompositeRedirectWindow(display,xid,0)  # Automatic
            redirected=True
            # Chhupi hui window ka purana backing store sirf khulay
            # hissay ka hota hai, baqi kaala rectangle ata tha.
            # Expose bhej kar app se poori window dobara paint
            # karwao, phir pixmap lo.
            xlib.XClearArea.argtypes=[ctypes.c_void_p,ctypes.c_ulong,
                ctypes.c_int,ctypes.c_int,ctypes.c_uint,ctypes.c_uint,
                ctypes.c_int]
            xlib.XClearArea(display,xid,0,0,0,0,True)
            xlib.XSync.argtypes=[ctypes.c_void_p,ctypes.c_int]
            xlib.XSync(display,False)
            time.sleep(0.05)
        pixmap=lib.XCompositeNameWindowPixmap(display,xid)
        if not pixmap:return None
        # Geometry/depth pixmap se, phir XGetImage se pixels.
        root_ret=ctypes.c_ulong();gx=ctypes.c_int();gy=ctypes.c_int()
        gw=ctypes.c_uint();gh=ctypes.c_uint();border=ctypes.c_uint()
        depth=ctypes.c_uint()
        xlib.XGetGeometry.restype=ctypes.c_int
        xlib.XGetGeometry.argtypes=[ctypes.c_void_p,ctypes.c_ulong,
            ctypes.POINTER(ctypes.c_ulong),ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_int),ctypes.POINTER(ctypes.c_uint),
            ctypes.POINTER(ctypes.c_uint),ctypes.POINTER(ctypes.c_uint),
            ctypes.POINTER(ctypes.c_uint)]
        if not xlib.XGetGeometry(display,pixmap,ctypes.byref(root_ret),
                ctypes.byref(gx),ctypes.byref(gy),ctypes.byref(gw),
                ctypes.byref(gh),ctypes.byref(border),ctypes.byref(depth)):
            return None
        width,height=int(gw.value),int(gh.value)
        if width<8 or height<8 or depth.value not in (24,32):return None
        class XImage(ctypes.Structure):
            _fields_=[('width',ctypes.c_int),('height',ctypes.c_int),
                ('xoffset',ctypes.c_int),('format',ctypes.c_int),
                ('data',ctypes.POINTER(ctypes.c_ubyte)),
                ('byte_order',ctypes.c_int),('bitmap_unit',ctypes.c_int),
                ('bitmap_bit_order',ctypes.c_int),
                ('bitmap_pad',ctypes.c_int),('depth',ctypes.c_int),
                ('bytes_per_line',ctypes.c_int),
                ('bits_per_pixel',ctypes.c_int),
                ('red_mask',ctypes.c_ulong),('green_mask',ctypes.c_ulong),
                ('blue_mask',ctypes.c_ulong),('obdata',ctypes.c_void_p),
                ('funcs',ctypes.c_void_p*16)]
        xlib.XGetImage.restype=ctypes.POINTER(XImage)
        xlib.XGetImage.argtypes=[ctypes.c_void_p,ctypes.c_ulong,
            ctypes.c_int,ctypes.c_int,ctypes.c_uint,ctypes.c_uint,
            ctypes.c_ulong,ctypes.c_int]
        image=xlib.XGetImage(display,pixmap,0,0,width,height,
                             (1<<64)-1,2)  # AllPlanes, ZPixmap
        if not image:return None
        img=image.contents
        if img.bits_per_pixel!=32 or not img.data:return None
        stride=int(img.bytes_per_line)
        raw=ctypes.string_at(img.data,stride*height)
        # BGRA/BGRX -> RGBA, aik hi pass; alpha 0 wali jagah opaque
        # rakho warna glass window preview mein ghayb ho jati hai.
        rgba=bytearray(width*height*4)
        for row in range(height):
            src=raw[row*stride:row*stride+width*4]
            dst=row*width*4
            rgba[dst:dst+width*4:4]=src[2::4]
            rgba[dst+1:dst+width*4:4]=src[1::4]
            rgba[dst+2:dst+width*4:4]=src[0::4]
            rgba[dst+3:dst+width*4:4]=b'\xff'*width
        pixbuf=GdkPixbuf.Pixbuf.new_from_bytes(
            GLib.Bytes.new(bytes(rgba)),GdkPixbuf.Colorspace.RGB,True,8,
            width,height,width*4)
        return pixbuf
    except Exception:
        return None
    finally:
        if image:
            try:
                # XDestroyImage macro hai, symbol nahi: XImage ke
                # funcs.destroy_image (offset 88+8) ko call karo.
                addr=ctypes.cast(image,ctypes.c_void_p).value
                fn=ctypes.cast(addr+96,ctypes.POINTER(ctypes.c_void_p))[0]
                ctypes.CFUNCTYPE(ctypes.c_int,ctypes.c_void_p)(fn)(addr)
            except Exception:
                pass
        if pixmap:
            try:
                xlib.XFreePixmap.argtypes=[ctypes.c_void_p,ctypes.c_ulong]
                xlib.XFreePixmap(display,pixmap)
            except Exception:
                pass
        if redirected:
            try:lib.XCompositeUnredirectWindow(display,xid,0)
            except Exception:pass
        try:xlib.XFlush(display)
        except Exception:pass
def _thumbnail_usable(pixbuf):
    """Thumbnail ke liye sirf kaala/transparent reject karo.

    ui.pixbuf_is_usable ghost ke liye hai aur flat frame bhi reject
    karta hai -- lekin khaali Writer safha ya saada app window
    asal mein flat hi hoti hai, us ka preview khaali icon ban
    jata tha.
    """
    if pixbuf is None:return False
    try:
        width,height=pixbuf.get_width(),pixbuf.get_height()
        if width<40 or height<40:return False
        channels=pixbuf.get_n_channels();stride=pixbuf.get_rowstride()
        data=pixbuf.get_pixels();samples=black=transparent=0
        for gy in range(12):
            y=min(height-1,round((gy+.5)*height/12))
            for gx in range(16):
                x=min(width-1,round((gx+.5)*width/16))
                i=y*stride+x*channels
                samples+=1
                if data[i]<9 and data[i+1]<9 and data[i+2]<9:black+=1
                if channels>3 and data[i+3]<24:transparent+=1
        return black<samples*0.85 and transparent<samples*0.85
    except Exception:
        return False
def _capture_window_pixbuf(info,allow_minimized=False):
    """Capture one real window; reject black/transparent backing stores.

    XComposite pehle (chhupi/minimized window bhi), phir purana
    pixbuf_get_from_window fallback.  Cache mein 960px se bari
    tasveer nahi rakhtay: Alt+Tab bara preview itna hi mangta hai
    aur har window ki full-size copy memory/perf dono khaati thi.
    """
    if not info or (info.get('minimized') and not allow_minimized):
        return None
    pixbuf=_xcomposite_pixbuf(info['xid'])
    if pixbuf is None and not info.get('minimized'):
        current_desktop=_current_desktop()
        if (info.get('desktop',-1) not in (-1,current_desktop)
                and current_desktop is not None):
            return None
        try:
            foreign=GdkX11.X11Window.foreign_new_for_display(
                Gdk.Display.get_default(),info['xid'])
            if foreign is None:
                return None
            pixbuf=Gdk.pixbuf_get_from_window(
                foreign,0,0,foreign.get_width(),foreign.get_height())
        except (TypeError,ValueError,GLib.Error,AttributeError):
            return None
    if not _thumbnail_usable(pixbuf):
        return None
    if pixbuf.get_width()>960:
        scale=960/pixbuf.get_width()
        pixbuf=pixbuf.scale_simple(960,max(1,round(pixbuf.get_height()*scale)),
                                   GdkPixbuf.InterpType.BILINEAR)
    thumbnail_cache[info['xid']]=(pixbuf,info.get('title') or '')
    if len(thumbnail_cache)>24:  # band windows ki tasveerein jama na hon
        for stale in list(thumbnail_cache)[:-24]:
            thumbnail_cache.pop(stale,None)
    return pixbuf

def _scaled_thumbnail(pixbuf):
    width=ref_px(288)
    height=max(1,round(width*pixbuf.get_height()/max(1,pixbuf.get_width())))
    height=min(height,ref_px(190))
    width=max(1,round(height*pixbuf.get_width()/max(1,pixbuf.get_height())))
    return pixbuf.scale_simple(width,height,GdkPixbuf.InterpType.BILINEAR)

def player_command(command):
    """Control the real Player queue through its per-user Unix socket."""
    import socket as _socket
    path=Path(os.environ.get('XDG_RUNTIME_DIR') or '/tmp')/f"sadique-player-{os.getuid()}.sock"
    try:
        with _socket.socket(_socket.AF_UNIX,_socket.SOCK_STREAM) as conn:
            conn.settimeout(.35)
            conn.connect(str(path))
            conn.sendall((json.dumps({'command':command})+'\n').encode())
            conn.setblocking(False)
            raw=b''
            deadline=time.monotonic()+.5
            context=GLib.MainContext.default()
            while not raw.endswith(b'\n') and len(raw)<8192 and time.monotonic()<deadline:
                # Player alag process hai, lekin main context pump karne se
                # hover refresh/transition bhi nahi rukta.
                while context.pending():
                    context.iteration(False)
                try:
                    chunk=conn.recv(4096)
                except BlockingIOError:
                    time.sleep(.01);continue
                if not chunk:
                    break
                raw+=chunk
        result=json.loads(raw.decode() or '{}')
        return result if isinstance(result,dict) else None
    except (OSError,ValueError):
        return None

def dock_preview(button,title):
    """Open program: live thumbnail.  Band program: Roman Urdu popup."""
    global preview,hover_source,preview_refresh,preview_button,preview_title,preview_anim_source
    hover_source=None
    if _shell_popup_open():return False  # popup khula hai: tooltip ghost na ho
    hide_preview()
    preview_button=button
    preview_title=title
    card=Gtk.Window(type=Gtk.WindowType.POPUP,name='dockPreview',
                    decorated=False,resizable=False)
    card.set_accept_focus(False)
    card.set_keep_above(True)
    ui.round_edges(card,ref_px(20))
    card.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK|Gdk.EventMask.LEAVE_NOTIFY_MASK)
    card.connect('enter-notify-event',lambda *_:_cancel_preview_close())
    card.connect('leave-notify-event',lambda *_:_schedule_preview_close())
    box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(8),
                border_width=ref_px(12),name='dockPreviewBody')
    card.add(box)
    header=Gtk.Box(spacing=ref_px(9))
    icon_name=next((name for name,label,_ in apps if label==title),'logo')
    header.add(ui.icon(icon_name,ref_px(26)))
    title_label=Gtk.Label(label=title,xalign=0,name='previewTitle')
    header.pack_start(title_label,True,True,0)
    status_label=Gtk.Label(label='',name='tag')
    header.add(status_label)
    box.add(header)
    thumb_button=Gtk.Button(name='previewThumb')
    thumb_image=Gtk.Image()
    thumb_button.add(thumb_image)
    box.add(thumb_button)
    info_label=Gtk.Label(label='',name='previewText',wrap=True,xalign=0)
    info_label.set_max_width_chars(34)
    box.add(info_label)
    transport=Gtk.Box(spacing=ref_px(8),halign=Gtk.Align.CENTER)
    previous=Gtk.Button(name='playerStep',tooltip_text='Previous')
    previous.get_accessible().set_name('Previous')
    previous.add(ui.symbol('media-skip-backward',ref_px(18)))
    disc=Gtk.Button(name='playerDisc',tooltip_text='Play')
    disc.get_accessible().set_name('Play')
    disc_image=ui.symbol('media-playback-start',ref_px(20))
    disc.add(disc_image)
    following=Gtk.Button(name='playerStep',tooltip_text='Next')
    following.get_accessible().set_name('Next')
    following.add(ui.symbol('media-skip-forward',ref_px(18)))
    transport.add(previous);transport.add(disc);transport.add(following)
    box.add(transport)
    arrow=Gtk.Label(label='▼',name='tag',halign=Gtk.Align.CENTER)
    box.add(arrow)
    state={'info':None,'mode':None}
    def set_player_state(result):
        playing=bool(result and result.get('playing'))
        disc_image.set_from_icon_name(
            ('media-playback-pause' if playing else 'media-playback-start')+'-symbolic',
            Gtk.IconSize.BUTTON)
        disc_image.set_pixel_size(ref_px(20))
        disc.set_tooltip_text('Pause' if playing else 'Play')
        disc.get_accessible().set_name('Pause' if playing else 'Play')
        enabled=bool(result and result.get('ok'))
        for control in (previous,disc,following):
            control.set_sensitive(enabled)
        if result and result.get('title'):
            title_label.set_text(str(result['title'])[:48])
    def run_player(command):
        result=player_command(command)
        set_player_state(result)
        refresh()
        return True
    previous.connect('clicked',lambda *_:run_player('previous'))
    disc.connect('clicked',lambda *_:run_player('toggle'))
    following.connect('clicked',lambda *_:run_player('next'))
    def activate(*_):
        info=state.get('info')
        hide_preview()
        if title=='SadiqueOS':
            if launcher:launcher.present()
            else:menu(button)
        elif info:
            activate_window(info)
        return True
    thumb_button.connect('clicked',activate)
    def refresh():
        if preview is not card:
            return False
        pixbuf=None
        info=None
        mode='closed'
        if title=='SadiqueOS' and launcher is not None and launcher.get_visible():
            gdk_window=launcher.get_window()
            if gdk_window is not None:
                try:
                    pixbuf=Gdk.pixbuf_get_from_window(
                        gdk_window,0,0,gdk_window.get_width(),gdk_window.get_height())
                except (TypeError,ValueError,GLib.Error):
                    pixbuf=None
                if not ui.pixbuf_is_usable(pixbuf):
                    pixbuf=None
            if pixbuf is not None:
                mode='open'
                title_label.set_text('SadiqueOS Launcher')
        else:
            matches=_matching_dock_windows(title)
            if matches:
                info=matches[0]
                pixbuf=_capture_window_pixbuf(info)
                if pixbuf is not None:
                    mode='open'
                elif info['xid'] in thumbnail_cache:
                    pixbuf=thumbnail_cache[info['xid']][0]
                    mode='cached'
                else:
                    mode='open-unavailable'
                if len(matches)>1:
                    status_label.set_text(f"{len(matches)} windows")
                else:
                    status_label.set_text('')
                if info.get('title'):
                    title_label.set_text(str(info['title'])[:48])
        if title=='Player' and mode=='open':
            frame=player_command('frame')
            if frame and frame.get('frame'):
                try:
                    candidate=GdkPixbuf.Pixbuf.new_from_file(frame['frame'])
                    if ui.pixbuf_is_usable(candidate):pixbuf=candidate
                except Exception:pass
        state['info']=info
        state['mode']=mode
        if pixbuf is not None:
            thumb_image.set_from_pixbuf(_scaled_thumbnail(pixbuf))
            thumb_button.show()
            if mode=='cached':
                if info and info.get('minimized'):
                    info_label.set_text('Yeh program minimized hai; aakhri live tasveer dikha rahe hain. Click karne se program saamne aa jaye ga.')
                else:
                    info_label.set_text('Yeh program doosray workspace mein open hai; aakhri live tasveer dikha rahe hain. Click karne se program saamne aa jaye ga.')
                info_label.show()
            else:
                info_label.hide()
        else:
            thumb_button.hide()
            if mode=='open-unavailable':
                info_label.set_text('Yeh program open hai, lekin is waqt is ki live tasveer nahi mil rahi. Click karne se program saamne aa jaye ga.')
            else:
                title_label.set_text(title)
                info_label.set_text(DOCK_INFO.get(title,'Yeh program abhi band hai. Click karne se khul jaye ga.'))
            info_label.show()
        if title=='Player' and mode in ('open','cached','open-unavailable'):
            transport.show()
            set_player_state(player_command('state'))
        else:
            transport.hide()
        # Har 250ms refresh par resize(1,1) popup ko flicker/shrink
        # karta tha; OCR frame usi darmiyan aye to text garbled parhta
        # tha (build 118). Content signature na badle to resize nahi.
        pix=thumb_image.get_pixbuf()
        signature=(mode,title_label.get_text(),status_label.get_text(),
                   info_label.get_text(),info_label.get_visible(),
                   thumb_button.get_visible(),transport.get_visible(),
                   (pix.get_width(),pix.get_height()) if pix else None)
        if state.get('signature')!=signature:
            state['signature']=signature
            card.resize(1,1)
        # Icon size/lift badle to popup gap barqarar rakho.
        locate(card,card.get_allocation())
        return True
    rise=[ref_px(10) if ui.options.get('motion',True) else 0]
    def locate(window,allocation):
        # Popup magnified icon ke TOP se oopar, saaf gap ke saath:
        # glass top se naapne par 2.0x icon glass se oopar nikalta
        # hai aur popup usay cover kar leta tha (user correction
        # 2026-12-26).  Rise animation ke shuru mein bhi gap bacha
        # rehta hai (16-10=6px), icon kabhi cover nahi hota.
        anchor=dock_top()
        entry=next((e for e in globals().get('dock_anim',[])
                    if e.get('button') is button),None)
        if entry is not None:
            rect_icon=dock_icon_rect(entry)
            if rect_icon is not None:
                anchor=dock.get_position()[1]+rect_icon[1]
        brect=widget_rect(button)
        centre=brect[0]+brect[2]//2 if brect else rect.x+rect.width//2
        left=centre-allocation.width//2
        left=max(rect.x+ref_px(8),min(left,rect.x+rect.width-allocation.width-ref_px(8)))
        top=max(rect.y+ref_px(8),
                round(anchor)-allocation.height-ref_px(16))+rise[0]
        if window.get_position()!=(left,top):window.move(left,top)
    card.connect('size-allocate',locate)
    preview=card
    # Tooltip 267ms fade+rise, glass panel (CSS #dockPreview). Chhota
    # text popup hai: halka 0.40 glass par wallpaper streak text ke
    # oopar se guzar kar parhna mushkil kar deti thi (build 117 OCR
    # content missing), is liye sirf is popup ka tint 0.68 hai --
    # Player text-zone wali readability rule, baqi glass halka hi hai.
    card.set_opacity(0 if ui.options.get('motion',True) else 1)
    card.show_all()
    refresh()
    if ui.options.get('motion',True):
        import time as _time
        started=_time.monotonic();start_rise=rise[0]
        def rise_tick():
            global preview_anim_source
            if preview is not card:
                preview_anim_source=None;return False
            t=min(1.0,(_time.monotonic()-started)*1000/TOOLTIP_MS)
            e=1-(1-t)**3
            rise[0]=round(start_rise*(1-e));card.set_opacity(e)
            alloc=card.get_allocation();locate(card,alloc)
            if t>=1:
                rise[0]=0;card.set_opacity(1);preview_anim_source=None
                return False
            return True
        preview_anim_source=GLib.timeout_add(16,rise_tick)
    preview_refresh=GLib.timeout_add(100 if title=='Player' else 250,refresh)
    return False

# Compatibility name for older tests; behaviour is the new dock preview.
def file_preview(button):
    return dock_preview(button,'Files')

def schedule_preview(button,title,event=None):
    global hover_source
    if _shell_popup_open():
        hide_preview();return False
    if preview is not None and preview_button is button and preview_title==title:
        _cancel_preview_close()
        return False
    hide_preview()
    hover_source=GLib.timeout_add(TOOLTIP_MS,lambda:dock_preview(button,title))
    return False

def preview_leave(button,event=None):
    if preview_button is button:
        _schedule_preview_close()
    elif hover_source:
        _preview_sources_clear()
    return False


dock_icons=[]
dock_dots={}
dock_buttons={}
dock_anim=[]
dock_cells=[]
tray_cells=[]
dock_applied_value=[None]
dock_factor_value=[1.0]
def dock_factor():
    try:value=float(ui.options.get('dock',44))
    except (TypeError,ValueError):value=44.0
    return max(.82,min(1.18,value/44.0))
def taskbar_height_ref():
    # Dock size setting (36/44/52) taskbar ki height bhi badalti hai:
    # compact 46, medium 56, large 66 ref px. Cell/icon isi ke andar
    # rehte hain, kuch kat-ta nahi.
    return round(60*dock_factor())
def apply_dock_size(force=False):
    """Dock size option ko Win11 taskbar par lagao. Medium (44) par
    bar 56ref, cell 52ref, icon 32ref (S icon 30ref)."""
    value=ui.options.get('dock',44)
    if not force and value==dock_applied_value[0]:return
    initial=dock_applied_value[0] is None
    dock_applied_value[0]=value
    factor=dock_factor();dock_factor_value[0]=factor
    cell=round(ref_px(52)*factor)
    row.set_spacing(0)
    row.set_margin_start(round(ref_px(8)*factor))
    row.set_margin_end(0)
    row.set_margin_top(round(ref_px(2)*factor))
    row.set_margin_bottom(round(ref_px(2)*factor))
    app_zone.set_spacing(round(ref_px(4)*factor))
    for button,body in dock_cells:
        button.set_size_request(cell,cell);body.set_size_request(cell,cell)
    targets=[]
    for entry in dock_anim:
        base=round((30 if entry['name']=='logo' else 32)*factor)
        entry['base']=base;targets.append(base)
    if dock_anim:
        if initial:
            for entry,base in zip(dock_anim,targets):
                entry['size']=base;entry['offset']=0;entry['wave_lift']=0
                entry['target']=(float(base),0.0,0.0)
                entry['pos']=[float(base),0.0,0.0];entry['vel']=[0.0,0.0,0.0]
        else:
            dock_animate_sizes(targets,160,[0]*len(dock_anim),[0]*len(dock_anim))
    tray_cell=round(ref_px(52)*factor)
    for body,button,glyph,asset in tray_cells:
        body.set_size_request(tray_cell,tray_cell)
        button.set_size_request(tray_cell,tray_cell)
        glyph.set_size_request(round(ref_px(30)*factor),round(ref_px(30)*factor))
        glyph.set_from_pixbuf(ui.centered_pix(asset,round(ref_px(30)*factor)))
    if 'kb_indicator' in globals():
        kb_indicator.set_size_request(tray_cell,tray_cell)
    for _extra in globals().get('tray_extra_buttons',[]):
        _extra.set_size_request(tray_cell,tray_cell)
    tray_row.set_spacing(round(ref_px(4)*factor))
    ui.dock_bottom_reserve=ref_px(taskbar_height_ref())
    if 'dock' in globals() and dock.get_visible():
        position()
        try:dock_strut()
        except Exception:pass
def dock_set_size(entry,size,offset=None,wave_lift=None):
    entry['size']=size
    if offset is not None:entry['offset']=offset
    if wave_lift is not None:entry['wave_lift']=wave_lift
    dock_icon_layer.queue_draw()
    dock_update_shape()
def dock_animate_sizes(targets,duration=140,offsets=None,lifts=None):
    # Damped-spring magnification (original implementation, KDockW
    # se sirf khayal liya: velocity-preserving spring, code copy
    # nahi).  Har icon ki size/offset/lift apni velocity rakhti hai;
    # cursor ulta ghume to animation restart nahi hoti, wahin se
    # physical tareeqay se palatti hai -- jhatka nahi lagta.
    # Button/cell aur glass box bilkul fixed rehte hain.
    if offsets is None:offsets=[e.get('offset',0) for e in dock_anim]
    if lifts is None:lifts=[e.get('wave_lift',0) for e in dock_anim]
    for entry,size,offset,lift in zip(dock_anim,targets,offsets,lifts):
        entry['target']=(float(size),float(offset),float(lift))
        entry.setdefault('vel',[0.0,0.0,0.0])
        entry.setdefault('pos',[float(entry['size']),
                                float(entry.get('offset',0)),
                                float(entry.get('wave_lift',0))])
    if not ui.options.get('motion',True):
        for entry in dock_anim:
            entry['pos']=list(entry['target']);entry['vel']=[0.0,0.0,0.0]
            dock_set_size(entry,round(entry['target'][0]),
                          round(entry['target'][1]),
                          round(entry['target'][2]))
        return
    if any(e.get('src') for e in dock_anim):
        return  # spring pehle se chal raha hai, target update kaafi hai
    import time as _time
    # duration chhota = sakht spring (press dip), bara = naram wave.
    stiffness=42000.0/max(60.0,float(duration))  # ~233 @180ms
    damping=2*0.92*(stiffness**0.5)              # halka under-damped
    last=[_time.monotonic()]
    def tick():
        now=_time.monotonic();dt=min(0.05,now-last[0]);last[0]=now
        settled=True
        steps=max(1,int(dt/0.004)+1);h=dt/steps
        for entry in dock_anim:
            pos,vel,target=entry['pos'],entry['vel'],entry['target']
            for _ in range(steps):
                for i in range(3):
                    accel=stiffness*(target[i]-pos[i])-damping*vel[i]
                    vel[i]+=accel*h;pos[i]+=vel[i]*h
            if max(abs(target[i]-pos[i]) for i in range(3))>0.4 or \
                    max(abs(v) for v in vel)>6:
                settled=False
            else:
                pos[:]=target;vel[:]=[0.0,0.0,0.0]
            entry['size']=round(pos[0]);entry['offset']=round(pos[1])
            entry['wave_lift']=round(pos[2])
        # X shape har frame dobara banana mehenga hai; sirf jab
        # rounded size/offset/lift asal mein badlay tab update karo.
        shape_key=tuple((e['size'],e['offset'],e['wave_lift'])
                        for e in dock_anim)
        if shape_key!=tick.__dict__.get('shape_key'):
            # Rounded size/offset/lift wahi hai to tasveer bhi
            # wahi hai: repaint sirf asal tabdeeli par (load).
            dock_icon_layer.queue_draw()
            tick.__dict__['shape_key']=shape_key
            dock_update_shape()
        if settled:
            for entry in dock_anim:entry['src']=None
            return False
        return True
    src=GLib.timeout_add(16,tick)
    for entry in dock_anim:entry['src']=src
def dock_magnify(index):
    # Win11 taskbar mein magnification nahi hoti. Hover par icon
    # apnay base size par hi rehta hai (preview/tooltip alag se
    # chalta hai); headroom 0 hai is liye bara icon kat jata.
    dock_animate_sizes([e['base'] for e in dock_anim],140,
                       [0]*len(dock_anim),[0]*len(dock_anim))
def dock_press(index,button):
    # Click: maujooda (magnified) size se halka dip, phir wapas usi
    # size par.  Pehle base-6 target tha: 2x bara icon press par
    # aadha ho jata tha, phir base+5, phir magnify -- teen jhatkay.
    if not ui.options.get('motion',True):
        return
    entry=dock_anim[index]
    for src in entry.pop('press_srcs',[]):
        GLib.source_remove(src)
    current=entry.get('target',(entry['size'],))[0]
    targets=[max(30,round(current*0.92)) if i==index else e['size']
             for i,e in enumerate(dock_anim)]
    dock_animate_sizes(targets,70)
    def bounce():
        entry['press_srcs']=[s for s in entry.get('press_srcs',[])
                             if s]
        dock_animate_sizes([round(current) if i==index else e['size']
                            for i,e in enumerate(dock_anim)],110)
        return False
    entry['press_srcs']=[GLib.timeout_add(90,bounce)]
    button.get_style_context().add_class('dockRing')
    entry['press_srcs'].append(GLib.timeout_add(
        360,lambda:(button.get_style_context().remove_class('dockRing'),
                    False)[1]))
def _dock_context_menu(button,title,action,event):
    menu=Gtk.Menu(name='desktopMenu');ui.round_edges(menu,ref_px(18))
    def add(label,fn):
        item=Gtk.MenuItem(label=label)
        item.connect('activate',lambda _i,f=fn:f());menu.append(item)
    add('Open '+title,lambda:dock_click(title,action,button))
    add('Show all windows',lambda:open_switcher('app',1))
    matches=_matching_dock_windows(title)
    if matches:
        add('Minimize',lambda:minimize_window(matches[0],widget_rect(button)))
        def close_window():
            win=foreign_window(matches[0]['xid'])
            if win is not None:win.destroy()
        add('Close window',close_window)
    add('Pinned to dock',lambda:show_notification(title,'Yeh app dock par pinned hai.'))
    menu.show_all();menu.popup_at_pointer(event)
    menu.connect('hide',lambda *_:menu.destroy())
    return True

# Koi alag Start button nahi: S icon apps ke centre group ki pehli
# entry hai (apps[0] logo -> menu/launcher), Win11 ki tarah.
for name,title,action in apps:
    button=Gtk.Button(tooltip_text=title,name='dockBtn')
    button.set_size_request(ref_px(52),ref_px(52));button.set_halign(Gtk.Align.CENTER);button.set_valign(Gtk.Align.CENTER)
    # Fixed 76px cell; icon dock_icon_layer par DRAW hota hai (poori
    # window, headroom समेत) centred/bottom-anchored, is liye 2.0x par
    # oopar clip nahi hota.  Layout kabhi nahi badalta: dock box fixed,
    # sirf icon barta hai, parosi wave ke saath (approved v2).
    dock_icons.append((name,dock_icon_layer))
    entry={'name':name,'icon':dock_icon_layer,'button':button,
           'base':30 if name=='logo' else 32,
           'size':30 if name=='logo' else 32,'src':None,'lift':0,
           'offset':0,'wave_lift':0}
    dock_anim.append(entry)
    index=len(dock_anim)-1
    def hover(btn,event,i=index):
        if event.detail==Gdk.NotifyType.INFERIOR:return False
        dock_magnify(i if event.type==Gdk.EventType.ENTER_NOTIFY else None)
        return False
    button.connect('enter-notify-event',hover)
    button.connect('leave-notify-event',hover)
    def _dock_press(b,e,i=index,t=title,f=action):
        if e.button==3:return _dock_context_menu(b,t,f,e)
        if ui.options.get('motion',True):
            dock_press(i,b)
        return False
    button.connect('button-press-event',_dock_press)
    if title=='Files':
        files_button=button
    button.set_has_tooltip(False)
    button.connect('enter-notify-event',lambda b,e,t=title:schedule_preview(b,t,e))
    button.connect('leave-notify-event',lambda b,e,t=title:preview_leave(b,e))
    # Overlay: icon stays exactly centered; running dot floats at bottom
    # edge instead of pushing the icon above center.
    cell=Gtk.Overlay(name='dockCell',halign=Gtk.Align.CENTER,valign=Gtk.Align.CENTER)
    cell.set_size_request(ref_px(52),ref_px(52))
    cell.add(Gtk.Box(name='dockCell'))  # icon overlay layer par hai
    dot=Gtk.Label(label='●',name='runDot')
    dot.set_halign(Gtk.Align.CENTER);dot.set_valign(Gtk.Align.END);dot.set_margin_bottom(ref_px(4));dot.set_opacity(0)
    cell.add_overlay(dot)
    dock_dots[title]=dot
    dock_buttons[title]=button
    dock_cells.append((button,cell))
    button.add(cell)
    button.connect('clicked',lambda b,f=action,t=title:(hide_preview(),dock_click(t,f,b)))
    app_zone.pack_start(button,False,False,0)
_was_running=set()
_dot_state={}
def refresh_dots():
    # Sirf apne launcher/python processes ke cmdline parho: har 2s
    # poora /proc parhna idle wakeup ko mehnga banata tha. comm
    # pehle filter hai (sadique-* launcher ya python app).
    cmds=[]
    for proc in Path('/proc').glob('[0-9]*'):
        try:
            comm=(proc/'comm').read_text().strip()
            if not (comm.startswith('sadique') or comm.startswith('python')):
                continue
            cmds.append((proc/'cmdline').read_bytes().replace(b'\0',b' ').decode(errors='ignore'))
        except OSError:pass
    joined='\n'.join(cmds)
    # Window list aik dafa: pehle har title ke liye do dafa
    # list_windows() chalta tha (X property queries ka bojh).
    try:
        _wins=list_windows()
    except Exception:
        _wins=[]
    checks={'Files':'sadique-files','Browser':'sadique-browser','Store':'sadique-center Store','Photos':'sadique-viewer','Writer':'sadique-office writer','Player':'sadique-player','Settings':'sadique-center Home','Sadique AI':'sadique-ai','Install SadiqueOS':'sadique-installer'}
    for title,needle in checks.items():
        if title not in dock_dots:continue
        matches=_matching_dock_windows(title,_wins)
        running=bool(matches) or needle in joined
        focused=any(info.get('active') and not info.get('minimized') for info in matches)
        # Widget sirf state badlay tab chhedo: har 2s opacity/text/
        # class/tooltip likhna dock ko invalidate karke picom blur
        # dobara karwata tha, idle par bhi.
        state=(running,focused,len(matches))
        if _dot_state.get(title)!=state:
            _dot_state[title]=state
            dock_dots[title].set_opacity(1 if running else 0)
            dock_dots[title].set_text('●' if len(matches)<=1 else f'{len(matches)}')
            button=dock_buttons.get(title)
            if button is not None:
                ctx=button.get_style_context()
                (ctx.add_class if running else ctx.remove_class)('running')
                (ctx.add_class if focused else ctx.remove_class)('focused')
                button.set_tooltip_text(title + (f' · {len(matches)} windows' if len(matches)>1 else ''))
        if title in _was_running and not running and ui.options.get('motion',True):
            titles=[t for _,t,_ in apps]
            if title in titles:
                i=titles.index(title);base=dock_anim[i]['base']
                dock_animate_sizes([base+6 if k==i else e['size']
                                    for k,e in enumerate(dock_anim)],130)
                GLib.timeout_add(150,lambda:(dock_magnify(None),False)[1])
        (_was_running.add if running else _was_running.discard)(title)
    return True
refresh_dots();GLib.timeout_add(3000,refresh_dots)
# --- X11 window helpers (EWMH via libX11; Gdk.property_get/change are
# broken/absent in this PyGObject build, so properties go through Xlib) ----
import ctypes, struct, time
try:
    gi.require_version('GdkX11','3.0')
    from gi.repository import GdkX11
except (ValueError,ImportError):
    GdkX11=None
_x11=[None]
_x11_error_handler=[None]  # kept alive: Xlib holds only the function pointer
_atom_cache={}
def x11():
    if _x11[0] is None:
        try:
            lib=ctypes.CDLL('libX11.so.6')
            lib.XOpenDisplay.restype=ctypes.c_void_p
            lib.XOpenDisplay.argtypes=[ctypes.c_char_p]
            lib.XInternAtom.restype=ctypes.c_ulong
            lib.XInternAtom.argtypes=[ctypes.c_void_p,ctypes.c_char_p,ctypes.c_int]
            lib.XDefaultRootWindow.restype=ctypes.c_ulong
            lib.XDefaultRootWindow.argtypes=[ctypes.c_void_p]
            lib.XSendEvent.argtypes=[ctypes.c_void_p,ctypes.c_ulong,ctypes.c_int,
                                      ctypes.c_long,ctypes.c_void_p]
            lib.XGetWindowProperty.restype=ctypes.c_int
            lib.XGetWindowProperty.argtypes=[ctypes.c_void_p,ctypes.c_ulong,ctypes.c_ulong,
                ctypes.c_long,ctypes.c_long,ctypes.c_int,ctypes.c_ulong,
                ctypes.POINTER(ctypes.c_ulong),ctypes.POINTER(ctypes.c_int),
                ctypes.POINTER(ctypes.c_ulong),ctypes.POINTER(ctypes.c_ulong),
                ctypes.POINTER(ctypes.POINTER(ctypes.c_ubyte))]
            lib.XFree.argtypes=[ctypes.c_void_p]
            lib.XFlush.argtypes=[ctypes.c_void_p]
            # Reading a window that closed a moment ago (stale xid in the
            # client list) must not kill the shell: Xlib's default error
            # handler exits the process on BadWindow.
            _x11_error_handler[0]=ctypes.CFUNCTYPE(
                ctypes.c_int,ctypes.c_void_p,ctypes.c_void_p)(lambda *_:0)
            lib.XSetErrorHandler(_x11_error_handler[0])
            display=lib.XOpenDisplay(None)
            _x11[0]=(lib,display) if display else False
        except OSError:
            _x11[0]=False
    return _x11[0] or None
def atom_id(name):
    if name not in _atom_cache:
        conn=x11()
        _atom_cache[name]=conn[0].XInternAtom(conn[1],name.encode(),False) if conn else None
    return _atom_cache[name]
def send_client_message(window_xid,atom_name,data):
    """Send an EWMH client message to the root window (activate/desktop)."""
    conn=x11()
    if not conn:return False
    lib,display=conn
    class ClientMessage(ctypes.Structure):
        _fields_=[('type',ctypes.c_int),('serial',ctypes.c_ulong),
                  ('send_event',ctypes.c_int),('display',ctypes.c_void_p),
                  ('window',ctypes.c_ulong),('message_type',ctypes.c_ulong),
                  ('format',ctypes.c_int),('data',ctypes.c_long*5)]
    event=ClientMessage()
    event.type=33  # ClientMessage
    event.send_event=True
    event.display=display
    event.window=window_xid
    event.message_type=atom_id(atom_name)
    event.format=32
    for i,value in enumerate((list(data)+[0]*5)[:5]):
        event.data[i]=value
    root=lib.XDefaultRootWindow(display)
    mask=(1<<20)|(1<<19)  # SubstructureRedirectMask | SubstructureNotifyMask
    ok=lib.XSendEvent(display,root,False,mask,ctypes.byref(event))
    lib.XFlush(display)
    return bool(ok)
def root_window():
    return Gdk.get_default_root_window()
def prop_raw(win,atom_name,type_name):
    """(format, raw bytes) of an X property, (0, b'') when absent."""
    if win is None:return 0,b''
    conn=x11()
    if not conn:return 0,b''
    lib,display=conn
    if isinstance(win,int):
        xid=win
    else:
        try:
            xid=win.get_xid()
        except (TypeError,GLib.Error,AttributeError):
            return 0,b''
    actual=ctypes.c_ulong();fmt=ctypes.c_int()
    count=ctypes.c_ulong();after=ctypes.c_ulong()
    data=ctypes.POINTER(ctypes.c_ubyte)()
    status=lib.XGetWindowProperty(display,xid,atom_id(atom_name),0,1<<20,False,
        atom_id(type_name) or 0,ctypes.byref(actual),ctypes.byref(fmt),
        ctypes.byref(count),ctypes.byref(after),ctypes.byref(data))
    if status!=0 or not data:return 0,b''
    try:
        # Format-32 values come back in long-sized (8-byte) slots.
        size=count.value*(8 if fmt.value==32 else fmt.value//8)
        return fmt.value,ctypes.string_at(data,size)
    finally:
        lib.XFree(data)
def prop_ints(win,atom_name,type_name='CARDINAL'):
    fmt,raw=prop_raw(win,atom_name,type_name)
    if fmt==32:
        count=len(raw)//8
        return [value & 0xFFFFFFFF for value in
                struct.unpack('=%dQ'%count,raw[:count*8])] if count else []
    if fmt==16:
        count=len(raw)//2
        return list(struct.unpack('=%dH'%count,raw[:count*2])) if count else []
    if fmt==8:
        return list(raw)
    return []
def prop_bytes(win,atom_name,type_name='UTF8_STRING'):
    return prop_raw(win,atom_name,type_name)[1]
def prop_text(win,atom_name):
    for type_name in ('UTF8_STRING','STRING'):
        raw=prop_bytes(win,atom_name,type_name)
        if raw:
            return raw.split(b'\x00')[0].decode('utf-8','replace').strip()
    return ''
def foreign_window(xid):
    if GdkX11 is None or not xid:return None
    # GTK 3 exposes X11Window; there is no GdkX11.Window in this build.
    cls=getattr(GdkX11,'X11Window',None) or getattr(GdkX11,'Window',None)
    if cls is None:return None
    try:
        return cls.foreign_new_for_display(Gdk.Display.get_default(),xid)
    except (TypeError,ValueError,GLib.Error,AttributeError):
        return None
def own_xids():
    xids=set()
    for name in ('desk','dock','show_desktop_hotspot','launcher','controls','preview','popup','switcher_win','shot_win','commandbar_win','show_desktop_peek_overlay','show_desktop_min_overlay','_clipboard_history_w','notification_center_win','annotate_win'):
        win=globals().get(name)
        gdk_win=win.get_window() if win else None
        if gdk_win is not None and hasattr(gdk_win,'get_xid'):
            try:xids.add(gdk_win.get_xid())
            except (TypeError,GLib.Error,AttributeError):pass
    return xids
def active_xid():
    values=prop_ints(root_window(),'_NET_ACTIVE_WINDOW','WINDOW')
    return values[0] if values else 0
def window_states(xid):
    return set(prop_ints(xid,'_NET_WM_STATE','ATOM'))
_list_windows_cache=[0.0,None]
def list_windows():
    # sync_desktop (750ms) + refresh_dots (3s) + previews sab aik hi
    # EWMH scan maangte thay; 400ms cache X queries ka bojh kaat-ta
    # hai, haalat phir bhi taaza rehti hai (CPU, build 238).
    import time as _time
    now=_time.monotonic()
    if _list_windows_cache[1] is not None and now-_list_windows_cache[0]<0.4:
        return _list_windows_cache[1]
    result=_list_windows_uncached()
    _list_windows_cache[0]=now;_list_windows_cache[1]=result
    return result
def _list_windows_uncached():
    """Open app windows, most-recently-used first (stacking order reversed)."""
    root=root_window()
    xids=prop_ints(root,'_NET_CLIENT_LIST_STACKING','WINDOW') or \
         prop_ints(root,'_NET_CLIENT_LIST','WINDOW')
    if not xids:  # wmctrl / xdotool fallback when EWMH lists are unavailable
        if shutil.which('wmctrl'):
            try:
                out=subprocess.run(['wmctrl','-l'],timeout=3,capture_output=True,text=True).stdout
                xids=[int(line.split()[0],16) for line in out.splitlines() if line.split()]
            except (OSError,ValueError,subprocess.SubprocessError):
                xids=[]
        if not xids and shutil.which('xdotool'):
            try:
                out=subprocess.run(['xdotool','search','--onlyvisible','--name',''],
                                   timeout=3,capture_output=True,text=True).stdout
                xids=[int(value) for value in out.split() if value.isdigit()]
            except (OSError,ValueError,subprocess.SubprocessError):
                xids=[]
    skip_types={atom_id(name) for name in ('_NET_WM_WINDOW_TYPE_DOCK',
                '_NET_WM_WINDOW_TYPE_DESKTOP','_NET_WM_WINDOW_TYPE_SPLASH')}
    skip_taskbar=atom_id('_NET_WM_STATE_SKIP_TASKBAR')
    hidden=atom_id('_NET_WM_STATE_HIDDEN')
    mine=own_xids()
    active=active_xid()
    windows=[]
    for xid in reversed(xids):
        if not xid or xid in mine:continue
        win=foreign_window(xid)
        if win is None:continue
        types=set(prop_ints(win,'_NET_WM_WINDOW_TYPE','ATOM'))
        states=set(prop_ints(win,'_NET_WM_STATE','ATOM'))
        if types & skip_types or skip_taskbar in states:continue
        title=prop_text(win,'_NET_WM_NAME') or prop_text(win,'WM_NAME')
        wm_class=prop_text(win,'WM_CLASS')
        if not title and not wm_class:continue
        desktop=prop_ints(win,'_NET_WM_DESKTOP')
        # Geometry+maximized save karo: show-desktop restore par
        # Writer kata/khiska wapas ata tha kyunke restore ke paas
        # asal rect tha hi nahi (run 207).
        try:
            geo=(win.get_position()[0],win.get_position()[1],
                 win.get_width(),win.get_height())
        except Exception:
            geo=None
        max_atoms={atom_id('_NET_WM_STATE_MAXIMIZED_VERT'),
                   atom_id('_NET_WM_STATE_MAXIMIZED_HORZ')}
        windows.append({'xid':xid,'title':title or wm_class,'class':wm_class,
                        'desktop':desktop[0] if desktop else 0,
                        'minimized':hidden in states,'active':xid==active,
                        'geometry':geo,
                        'fullscreen':atom_id('_NET_WM_STATE_FULLSCREEN') in states,
                        'maximized':max_atoms.issubset(states)})
    return windows
def window_icon(xid,size):
    values=prop_ints(foreign_window(xid),'_NET_WM_ICON')
    if len(values)>=3:
        width,height=values[0],values[1]
        if 0<width<=512 and 0<height<=512 and len(values)>=2+width*height:
            rgba=bytearray()
            for argb in values[2:2+width*height]:
                rgba+=bytes(((argb>>16)&255,(argb>>8)&255,argb&255,(argb>>24)&255))
            try:
                pix=GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(rgba)),
                        GdkPixbuf.Colorspace.RGB,True,8,width,height,width*4)
                return pix.scale_simple(size,size,GdkPixbuf.InterpType.BILINEAR)
            except (TypeError,ValueError,GLib.Error):
                pass
    return None
def _current_desktop():
    current=prop_ints(root_window(),'_NET_CURRENT_DESKTOP')
    return current[0] if current else None
def window_thumbnail(info,width,height):
    pix=_capture_window_pixbuf(info,allow_minimized=True)
    if pix is None:
        cached=thumbnail_cache.get(info.get('xid'))
        pix=cached[0] if cached else None
    if pix is None:return None
    # Letterbox ka kaala kinara preview ko khaali banata tha; asal
    # window ko frame ke aspect par centre-crop karo, stretch nahi.
    scale=max(width/pix.get_width(),height/pix.get_height())
    scaled=pix.scale_simple(max(width,round(pix.get_width()*scale)),
                            max(height,round(pix.get_height()*scale)),
                            GdkPixbuf.InterpType.BILINEAR)
    x=(scaled.get_width()-width)//2;y=(scaled.get_height()-height)//3
    return scaled.new_subpixbuf(x,y,width,height)
def server_time():
    # GdkX11.x11_get_server_time hangs in this build (verified under
    # Xvfb+Openbox: it never returns, freezing the shell). Timestamp 0
    # (CurrentTime) is accepted by Openbox for _NET_ACTIVE_WINDOW.
    return 0
def activate_window(info):
    xid=info['xid'] if isinstance(info,dict) else info
    if send_client_message(xid,'_NET_ACTIVE_WINDOW',[2,server_time(),active_xid(),0,0]):
        return True
    if shutil.which('wmctrl'):
        return subprocess.run(['wmctrl','-i','-a',hex(xid)]).returncode==0
    if shutil.which('xdotool'):
        return subprocess.run(['xdotool','windowactivate',str(xid)]).returncode==0
    win=foreign_window(xid)
    if win is not None:
        win.show();win.focus(0);return True
    return False
def minimize_window(info,origin=None):
    xid=info['xid'] if isinstance(info,dict) else info
    win=foreign_window(xid)
    if win is not None and hasattr(win,'iconify'):
        # Genie shrink into the dock icon, then iconify for real.
        try:
            w,h=win.get_width(),win.get_height()
            x,y=win.get_origin()[-2:]
            pix=Gdk.pixbuf_get_from_window(win,0,0,w,h)
        except Exception:
            pix=None
        if ui.pixbuf_is_usable(pix):
            thumbnail_cache[xid]=(pix,info.get('title','') if isinstance(info,dict) else '')
            def finish():
                win.iconify()
                def check():
                    try:
                        if win.is_visible():
                            win.show();win.iconify()
                    except Exception:pass
                    return False
                GLib.timeout_add(80,check)
            if ui.ghost_transition(pix,(x,y,w,h),origin or ui.origin_rect(),
                                    SHOW_DESKTOP_MS,1.0,0.9,'linear',finish,
                                    mode='lamp-down',ready=win.hide):
                return True
        win.iconify();return True
    if shutil.which('wmctrl'):
        return subprocess.run(['wmctrl','-i','-r',hex(xid),'-b','add,hidden']).returncode==0
    if shutil.which('xdotool'):
        return subprocess.run(['xdotool','windowminimize',str(xid)]).returncode==0
    return False
def switch_desktop(index):
    root=root_window()
    root_xid=root.get_xid() if root is not None and hasattr(root,'get_xid') else 0
    if send_client_message(root_xid,'_NET_CURRENT_DESKTOP',[index,server_time(),0,0,0]):
        return True
    if shutil.which('wmctrl'):
        return subprocess.run(['wmctrl','-s',str(index)]).returncode==0
    if shutil.which('xdotool'):
        return subprocess.run(['xdotool','set_desktop',str(index)]).returncode==0
    return False

# --- Window tiling (Super+T) -------------------------------------------------
def tile_rects(count,area,gap):
    """Pure layout: 1 full, 2 columns, 3 main+stack, 4 grid, more = grid."""
    x,y,w,h=area
    if count<=0:return []
    if count==1:return [(x,y,w,h)]
    if count==2:
        cw=(w-gap)//2
        return [(x,y,cw,h),(x+cw+gap,y,w-cw-gap,h)]
    if count==3:
        mw=round(w*.56);sw=w-mw-gap;sh=(h-gap)//2
        return [(x,y,mw,h),(x+mw+gap,y,sw,sh),(x+mw+gap,y+sh+gap,sw,h-sh-gap)]
    import math
    cols=math.ceil(math.sqrt(count));rows=math.ceil(count/cols)
    cw=(w-gap*(cols-1))//cols;ch=(h-gap*(rows-1))//rows
    out=[]
    for i in range(count):
        col,row=i%cols,i//cols
        width=w-(cw+gap)*(cols-1) if col==cols-1 else cw
        height=h-(ch+gap)*(rows-1) if row==rows-1 else ch
        out.append((x+col*(cw+gap),y+row*(ch+gap),width,height))
    return out
def move_resize_window(xid,target):
    # Unmaximize first, then EWMH move/resize (gravity NW, x/y/w/h, pager src).
    send_client_message(xid,'_NET_WM_STATE',
        [0,atom_id('_NET_WM_STATE_MAXIMIZED_VERT'),
         atom_id('_NET_WM_STATE_MAXIMIZED_HORZ'),2,0])
    flags=1|(15<<8)|(2<<12)
    return send_client_message(xid,'_NET_MOVERESIZE_WINDOW',
                               [flags,target[0],target[1],target[2],target[3]])
def tile_windows():
    if not ui.options.get('tiling',True):return False
    current=prop_ints(root_window(),'_NET_CURRENT_DESKTOP')
    desktop=current[0] if current else 0
    windows=[w for w in list_windows()
             if not w['minimized'] and w['desktop'] in (desktop,0xFFFFFFFF)]
    if not windows:return False
    gap=ref_px(18)
    area=(rect.x+gap,rect.y+gap,rect.width-2*gap,
          rect.height-gap-ref_px(150))  # keep the dock strip clear
    for info,target in zip(windows,tile_rects(len(windows),area,gap)):
        move_resize_window(info['xid'],target)
    if windows:activate_window(windows[0])
    return True

# --- Command Bar (Super+Space) ----------------------------------------------
commandbar_win=None
def command_items():
    items=[]
    for info in list_windows():
        items.append(('window','Switch to '+info['title'],'Open window',
                      lambda i=info:activate_window(i)))
    for name,title,action in apps:
        if title=='SadiqueOS':continue
        items.append((name,title,'App',action))
    items += [
        ('dock_sheets','Sheets','App',lambda:launch('sadique-office','sheets')),
        ('drive','Terminal','App',lambda:launch('sadique-terminal')),
        ('page','Notepad','App',lambda:launch('sadique-notepad')),
        ('ai','Sadique AI','App',lambda:launch('sadique-ai')),
        ('switches','Control Center','System',lambda:control(None)),
        ('clipboard','Clipboard History','System',open_clipboard),
        ('notifications-disabled','Notification Center','System',open_notification_center),
        ('photos','Screenshot · Full screen','System',lambda:take_screenshot('full')),
        ('photos','Screenshot · Window','System',lambda:take_screenshot('window')),
        ('photos','Screenshot · Region','System',lambda:take_screenshot('region')),
        ('drive','Tile windows','Super+T',tile_windows),
        ('dock_control','Appearance','Settings',lambda:launch('sadique-center','Appearance')),
        ('drive','Power','System',lambda:power_popup(None)),
    ]
    if live_session:
        items.append(('drive','Install SadiqueOS','Live',lambda:launch('sadique-installer')))
    return items
def open_commandbar():
    global commandbar_win
    if _popup_toggle_state(commandbar_win)=='open':
        request_popup_close(commandbar_win);return True
    commandbar_win=None
    w=Gtk.Window(name='commandbar',decorated=False,resizable=False)
    commandbar_win=w
    ui.round_edges(w,px(22))
    w.set_keep_above(True);w.set_skip_taskbar_hint(True)
    popup_transition_200(w,direction='down')  # drops from the top edge, 200ms
    dismiss_when_unfocused(w)
    body=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(12),
                 border_width=ref_px(20))
    body.set_size_request(ref_px(760),-1)
    w.add(body)
    entry=Gtk.Entry(placeholder_text='Type an app, window or action…')
    body.add(entry)
    results=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(6))
    body.add(results)
    body.add(Gtk.Label(label='↑↓ select · Enter open · Esc close · Super+T tile',
                       name='cmdSub',halign=Gtk.Align.CENTER))
    state={'rows':[],'index':0,'items':[]}
    def close():
        global commandbar_win
        commandbar_win=None
    w.connect('destroy',lambda *_:close())
    def run(item):
        popup_close_200(w);item[3]()
    def highlight():
        for i,row in enumerate(state['rows']):
            context=row.get_style_context()
            if i==state['index']:context.add_class('selected')
            else:context.remove_class('selected')
    def fill(*_):
        for child in results.get_children():results.remove(child)
        query=entry.get_text().casefold().strip()
        scored=[]
        for it in command_items():
            score=_fuzzy_score(query,it[1]+' '+it[2])
            if score is not None:scored.append((score,it))
        visible=[it for _score,it in sorted(scored,key=lambda x:x[0])][:7]
        calc=_calc_result(query)
        if calc is not None:
            visible.insert(0,('calculator',f'{query} = {calc}','Calculator',
                              lambda:optional_app('galculator')))
        for path in _file_results(query,2):
            visible.append(('page',path.name,'File',
                            lambda v=path:launch('sadique-files',str(v))))
        visible=visible[:7]
        state['items']=visible;state['rows']=[];state['index']=0
        for item in visible:
            row=Gtk.Button(name='cmdRow')
            line=Gtk.Box(spacing=ref_px(14),halign=Gtk.Align.START,
                         valign=Gtk.Align.CENTER)
            tile=Gtk.Box(name='cmdTile',halign=Gtk.Align.CENTER,valign=Gtk.Align.CENTER)
            tile.set_size_request(ref_px(52),ref_px(52))
            try:
                glyph=ui.icon(item[0],ref_px(36))
            except Exception:
                glyph=ui.symbol('application-x-executable',ref_px(30))
            glyph.set_halign(Gtk.Align.CENTER);glyph.set_valign(Gtk.Align.CENTER)
            tile.add(glyph);line.add(tile)
            text=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(2),
                         valign=Gtk.Align.CENTER)
            text.add(Gtk.Label(label=item[1][:52],xalign=0))
            text.add(Gtk.Label(label=item[2],name='cmdSub',xalign=0))
            line.add(text);row.add(line)
            row.connect('clicked',lambda _b,it=item:run(it))
            results.add(row);state['rows'].append(row)
        if not visible:
            results.add(Gtk.Label(label='No matching app, window or action',
                                  name='cmdSub',halign=Gtk.Align.CENTER))
        results.show_all();highlight()
    def keys(_w,event):
        if event.keyval==Gdk.KEY_Escape:
            popup_close_200(w);return True
        if event.keyval in (Gdk.KEY_Down,Gdk.KEY_Up) and state['rows']:
            step=1 if event.keyval==Gdk.KEY_Down else -1
            state['index']=(state['index']+step)%len(state['rows'])
            highlight();return True
        if event.keyval in (Gdk.KEY_Return,Gdk.KEY_KP_Enter) and state['items']:
            run(state['items'][state['index']]);return True
        return False
    entry.connect('changed',fill)
    w.connect('key-press-event',keys)
    w.connect('size-allocate',
              lambda win,a:win.move(rect.x+(rect.width-a.width)//2,rect.y+ref_px(28)))
    fill();w.show_all();w.present();entry.grab_focus()
    return True

# --- Alt+Tab app switcher / Super+Tab workspace switcher --------------------
# Bara preview: selected window ki bari asal tasveer (XComposite)
# oopar, baqi windows chhotay cards neeche -- Windows jaisa, lekin
# code apna.  Selection badlay to sirf bari tasveer badalti hai,
# window ka size fixed rehta hai (jump nahi).
switcher_win=None
switcher_state=None
_switcher_provider=[None]
_switcher_gen=[0]
def _switcher_css_once():
    # Provider har open par dobara lagana leak tha aur purani
    # provider nayi par race karti thi; aik dafa, hamesha ke liye.
    if _switcher_provider[0] is not None:return
    provider=Gtk.CssProvider()
    provider.load_from_data(
        b'#switcher #cardSelected{background:linear-gradient(140deg,'
        b'rgba(0,140,220,.82),rgba(0,90,200,.78),rgba(70,45,180,.78));'
        b'border:1px solid #35e8ff;box-shadow:0 0 0 1px '
        b'rgba(53,232,255,.45),0 8px 24px rgba(0,160,255,.35),'
        b'inset 0 1px 0 rgba(255,255,255,.35);}'
        b'#switcher #bigPreview{background:rgba(40,84,160,.22);'
        b'border:1px solid rgba(120,200,255,.38);border-radius:20px;'
        b'box-shadow:inset 0 1px 0 rgba(210,245,255,.18);}'
        b'#switcher #bigTitle{font-size:16px;font-weight:600;}'
        b'#switcher #switchHint{font-size:12px;color:#b9d2f7;}')
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(),provider,800)
    _switcher_provider[0]=provider
def close_switcher(activate=False):
    global switcher_win,switcher_state
    state,switcher_state=switcher_state,None
    win,switcher_win=switcher_win,None
    if state is not None:
        state['closed']=True
    gen=_switcher_gen[0]
    def finish():
        # Naya switcher khul gaya ho to purani fade usay activate
        # ya destroy na kare (race).
        if win:win.destroy()
        if activate and state and state['items'] and \
                _switcher_gen[0]==gen:
            item=state['items'][state['index']]
            if state['kind']=='app':activate_window(item)
            else:switch_desktop(item['index'])
        return False
    if win and ui.options.get('motion',True):
        started=time.monotonic();base=win.get_opacity()
        def fade():
            t=min(1.0,(time.monotonic()-started)*1000/120)
            try:win.set_opacity(base*(1-t))
            except Exception:return finish()
            return True if t<1 else finish()
        GLib.timeout_add(16,fade)
        return False
    return finish()
def _switcher_big_update(state):
    """Selected window ki bari tasveer + title update karo."""
    big=state.get('big_image');title=state.get('big_title')
    if big is None or not state['items']:return
    item=state['items'][state['index']]
    if title is not None:
        title.set_text(item['title']+
                       ('  ·  minimized' if item.get('minimized') else ''))
    thumb=window_thumbnail(item,state['big_w'],state['big_h'])
    if thumb is not None:
        big.set_from_pixbuf(thumb)
    else:
        icon=window_icon(item['xid'],px(96))
        if icon is not None:big.set_from_pixbuf(icon)
        else:big.set_from_icon_name('view-app-grid',Gtk.IconSize.DIALOG)
def switcher_advance(direction):
    state=switcher_state
    if not state or not state['items']:return
    state['index']=(state['index']+direction)%len(state['items'])
    state['last_nav']=time.monotonic()
    for i,card in enumerate(state['cards']):
        context=card.get_style_context()
        if i==state['index']:
            context.add_class('selected');card.set_name('cardSelected')
        else:
            context.remove_class('selected');card.set_name('card')
    if direction:
        _switcher_big_update(state)
def open_switcher(kind,direction=1):
    global switcher_win,switcher_state
    if switcher_state and switcher_state['kind']==kind:
        switcher_advance(direction)  # repeated Alt+Tab while held
        return True
    if switcher_state:close_switcher()
    _switcher_gen[0]+=1
    if kind=='app':
        items=list_windows()
        if not items:return True
        index=1 if direction>0 and len(items)>1 and items[0]['active'] else \
              (len(items)-1 if direction<0 else 0)
        heading='Switch app'
    else:
        root=root_window()
        count=prop_ints(root,'_NET_NUMBER_OF_DESKTOPS')
        total=max(1,count[0] if count else 1)
        current_values=prop_ints(root,'_NET_CURRENT_DESKTOP')
        current=current_values[0] if current_values else 0
        names=[part.decode('utf-8','replace')
               for part in prop_bytes(root,'_NET_DESKTOP_NAMES').split(b'\x00') if part]
        counts=[0]*total
        for info in list_windows():
            if 0<=info['desktop']<total:counts[info['desktop']]+=1
        items=[{'index':i,'title':names[i] if i<len(names) and names[i] else f'Workspace {i+1}',
                'current':i==current,'windows':counts[i]} for i in range(total)]
        index=(current+direction)%total
        heading='Workspaces'
    _switcher_css_once()
    w=Gtk.Window(name='switcher',decorated=False,resizable=False)
    # Picom animation presets sirf external apps ke liye hain; class
    # na ho to switcher par appear preset lag kar woh invisible
    # phans jata tha (pictures check, picom ke saath).
    w.set_wmclass('sadique-shell','sadique-shell')
    switcher_win=w
    ui.round_edges(w,ui.token_px('radius_panel',rect.width,rect.height))
    if ui.options['motion']:w.get_style_context().add_class('motion')
    w.set_keep_above(True)
    w.set_skip_taskbar_hint(True)
    w.set_skip_pager_hint(True)
    w.stick()
    body=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(14),border_width=px(20))
    w.add(body)
    head=Gtk.Box(spacing=px(16))
    head.pack_start(Gtk.Label(label=heading,name='heading',xalign=0),False,False,0)
    modifier='Alt' if kind=='app' else 'Super'
    hint=Gtk.Label(label=f'{modifier}+Tab choose  ·  release {modifier} open  ·  Esc cancel',
                   name='switchHint',xalign=1)
    head.pack_end(hint,False,False,0)
    body.pack_start(head,False,False,0)
    # Bara preview sirf app switcher mein; size screen ke hisaab se
    # lekin fixed, taake selection badalnay par window jump na kare.
    big_w=min(int(rect.width*0.46),ref_px(760))
    big_h=min(int(big_w*9/16),int(rect.height*0.36))
    big_image=None;big_title=None
    if kind=='app':
        frame=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(8),
                      name='bigPreview')
        frame.set_size_request(big_w+px(24),big_h+px(62))
        big_image=Gtk.Image()
        big_image.set_size_request(big_w,big_h)
        big_image.set_halign(Gtk.Align.CENTER)
        big_image.set_valign(Gtk.Align.CENTER)
        big_image.set_margin_top(px(12));big_image.set_margin_left(px(12));big_image.set_margin_right(px(12))
        frame.pack_start(big_image,True,True,0)
        big_title=Gtk.Label(name='bigTitle',xalign=0.5,ellipsize=3)
        big_title.set_max_width_chars(60)
        big_title.set_margin_bottom(px(10));frame.pack_start(big_title,False,False,0)
        frame.set_halign(Gtk.Align.CENTER)
        body.pack_start(frame,False,False,0)
    flow=Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,
                     max_children_per_line=min(len(items),6),min_children_per_line=1,
                     column_spacing=px(12),row_spacing=px(12),homogeneous=True)
    _cols=min(len(items),6);_card_w=px(176)
    flow.set_size_request(_cols*_card_w+(_cols-1)*px(12),-1)
    flow.set_halign(Gtk.Align.CENTER)
    body.pack_start(flow,False,False,0)
    _content_w=max(big_w+px(24),_cols*_card_w+(_cols-1)*px(12),px(640))
    body.set_size_request(_content_w+px(40),-1)
    w.set_default_size(_content_w+px(40),-1)
    cards=[]
    state={'kind':kind,'items':items,'index':index,'cards':cards,
           'opened':time.monotonic(),'last_nav':time.monotonic(),
           'armed':False,'closed':False,'big_image':big_image,
           'big_title':big_title,'big_w':big_w,'big_h':big_h}
    switcher_state=state
    for i,item in enumerate(items):
        card=Gtk.Button(name='card')
        card.set_can_focus(False);card.set_size_request(px(176),px(154))
        col=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(6))
        if kind=='app':
            # Thumbnail show ke baad: capture main loop rok deta tha
            # aur switcher kaala rectangle ban kar band ho jata tha
            # (pictures check).  Pehle icon, phir idle par thumbnail.
            icon=window_icon(item['xid'],px(48))
            _img=Gtk.Image.new_from_pixbuf(icon) if icon else ui.symbol('view-app-grid',px(44))
            _img.set_size_request(px(148),px(84))
            col.add(_img)
            def _fill_thumb(img=_img,it=item):
                if switcher_state is not state or state.get('closed'):
                    return False
                thumb=window_thumbnail(it,px(148),px(84))
                if thumb:img.set_from_pixbuf(thumb)
                return False
            GLib.timeout_add(450,_fill_thumb)
            title=Gtk.Label(label=item['title'],name='cardTitle',ellipsize=3)
            title.set_max_width_chars(18)
            col.add(title)
            sub='Minimized' if item['minimized'] else 'Open'
            col.add(Gtk.Label(label=sub,name='cardSub',ellipsize=3))
        else:
            col.add(Gtk.Label(label=str(i+1),name='hero'))
            title=Gtk.Label(label=item['title'],name='cardTitle',ellipsize=3)
            title.set_max_width_chars(18)
            col.add(title)
            detail=f"{item['windows']} window" + ('s' if item['windows']!=1 else '')
            if item['current']:detail+='  ·  current'
            col.add(Gtk.Label(label=detail,name='cardSub'))
        card.add(col)
        card.connect('clicked',lambda _,n=i:(state.__setitem__('index',n),close_switcher(True)))
        flow.add(card)
        cards.append(card)
    switcher_advance(0)
    GLib.timeout_add(550,lambda:(_switcher_big_update(state),False)[1]
                  if switcher_state is state and not state.get('closed')
                  else False)
    # Live preview: sirf selected window, 600ms par -- har card ko
    # baar baar capture karna perf khaata tha.
    if kind=='app':
        def refresh_big():
            if switcher_state is not state or state.get('closed'):
                return False
            _switcher_big_update(state)
            return True
        GLib.timeout_add(600,refresh_big)
    def on_key_press(_,event):
        key=event.keyval
        if key==Gdk.KEY_Escape:
            close_switcher();return True
        if key in (Gdk.KEY_Return,Gdk.KEY_KP_Enter):
            close_switcher(True);return True
        if key==Gdk.KEY_ISO_Left_Tab or (key==Gdk.KEY_Tab and
                event.state & Gdk.ModifierType.SHIFT_MASK):
            switcher_advance(-1);return True
        if key in (Gdk.KEY_Tab,Gdk.KEY_Right,Gdk.KEY_Down):
            switcher_advance(1);return True
        if key in (Gdk.KEY_Left,Gdk.KEY_Up):
            switcher_advance(-1);return True
        if key==Gdk.KEY_Home and state['items']:
            switcher_advance(-state['index']);return True
        if key==Gdk.KEY_End and state['items']:
            switcher_advance(len(state['items'])-1-state['index']);return True
        if key==Gdk.KEY_Page_Down:
            switcher_advance(3);return True
        if key==Gdk.KEY_Page_Up:
            switcher_advance(-3);return True
        return False
    def on_key_release(_,event):
        release_keys=(Gdk.KEY_Alt_L,Gdk.KEY_Alt_R) if kind=='app' else \
                     (Gdk.KEY_Super_L,Gdk.KEY_Super_R,Gdk.KEY_Meta_L,Gdk.KEY_Meta_R)
        if event.keyval in release_keys:
            # Grace wahi jo poll mein hai: foran release par bhi
            # switcher aik jhalak dikhe, poll band kar dega.
            if time.monotonic()-state['opened']>0.6:
                close_switcher(True)
            return True
        return False
    w.connect('key-press-event',on_key_press)
    w.connect('key-release-event',on_key_release)
    w.connect('destroy',lambda *_:close_switcher() if switcher_win is w else None)
    def _place_switcher(win,a):
        # Dock ke oopar gap lazmi: switcher kabhi dock ko na dhake.
        y=rect.y+(rect.height-a.height)//2
        y=min(y,rect.y+rect.height-a.height-px(132))
        win.move(rect.x+(rect.width-a.width)//2,max(rect.y+px(8),y))
    w.connect('size-allocate',_place_switcher)
    # Opacity fade nahi: set_opacity(0) par switcher picom ke saath
    # invisible phans jata tha, window banta tha lekin dikhta nahi
    # tha (pictures check).  Seedha show, cards par CSS transition hai.
    w.show_all()
    w.present()
    w.grab_focus()
    mask=Gdk.ModifierType.MOD1_MASK if kind=='app' else Gdk.ModifierType.SUPER_MASK
    def poll_modifier():
        if switcher_state is not state:return False
        held=False
        try:
            seat=Gdk.Display.get_default().get_default_seat()
            keyboard=seat.get_keyboard() if seat else None
            if keyboard:held=bool(keyboard.get_modifier_state() & mask)
        except (TypeError,GLib.Error,AttributeError):
            held=False
        now=time.monotonic()
        if held:
            state['armed']=True
        elif state['armed'] and now-state['opened']>0.6:
            # Grace: Alt foran chhut jaye to bhi switcher aik jhalak
            # dikhe, warna khulte hi band ho jata tha aur user ko
            # switcher nazar hi nahi ata tha (pictures check).
            close_switcher(True);return False
        elif now-state['last_nav']>0.9 and now-state['opened']>0.9:
            close_switcher(True);return False
        return True
    GLib.timeout_add(100,poll_modifier)
    return True
# --- Dock click: focus/minimize running app instead of relaunching ----------
dock_patterns={
    'Files':('sadique files','files'),
    'Browser':('sadique browser','sadique-browser','browser'),
    'Photos':('sadiqueos viewer','photos','viewer'),
    'Store':('app store','store','sadique-center','center'),
    'Writer':('sadique writer','writer'),
    'Player':('sadique player','player'),
    'Settings':('settings','sadique-center','center'),
}
def dock_launch_bounce(title):
    # Launch bounce: icon uchhalta hai jab tak app ki window na
    # aye; window atay hi ruk jata hai.  Cap 6 hops (~2.4s) taake
    # app na khulay to hamesha bounce na karta rahe (KDockW se
    # khayal, code apna).  Heights har hop par ghatti hain.
    if not ui.options.get('motion',True):return
    titles=[t for _,t,_ in apps]
    if title not in titles:return
    entry=dock_anim[titles.index(title)]
    if entry.get('bouncing'):return
    entry['bouncing']=True
    import time as _time,math as _math
    started=_time.monotonic();last_check=[0.0]
    def stop():
        entry['bouncing']=False;entry['lift']=0
        dock_icon_layer.queue_draw();dock_update_shape()
        return False
    def tick():
        t=(_time.monotonic()-started)*1000
        if t-last_check[0]>120:
            last_check[0]=t
            try:
                if _matching_dock_windows(title):return stop()
            except Exception:
                pass
        if t>=2400:return stop()
        hop=t%400/400
        height=(8,7,6,5,4,3)[min(5,int(t//400))]  # taskbar ke andar chhota hop, icon katay nahi
        entry['lift']=round(height*_math.sin(_math.pi*hop))
        dock_icon_layer.queue_draw();dock_update_shape()
        return True
    GLib.timeout_add(16,tick)
def dock_click(title,action,button=None):
    # Show-desktop minimize ke baad dock click normal hai:
    # saved list saaf, windows minimized rahein, click activate kare.
    show_desktop_overlay_dismiss()
    origin=widget_rect(button) if button is not None else None
    _launch_origin[0]=origin
    if title=='SadiqueOS':
        menu(origin);return
    record_recent(title)
    matches=_matching_dock_windows(title)
    best=matches[0] if matches else None
    if best is None:
        needles=dock_patterns.get(title,())
        best_score=0
        for info in list_windows():
            hay_title=info['title'].casefold()
            hay_class=info['class'].casefold()
            score=0
            for needle in needles:
                if needle in hay_title:score=max(score,2)
                elif needle in hay_class:score=max(score,1)
            if score>best_score:
                best,best_score=info,score
    if best is None:
        dock_launch_bounce(title)
        action()
    elif len(matches)>1:
        active_index=next((i for i,m in enumerate(matches) if m.get('active')),0)
        if matches[active_index].get('active') and not matches[active_index].get('minimized'):
            minimize_window(matches[active_index],origin)
        else:
            activate_window(matches[(active_index+1)%len(matches)])
    elif best['active'] and not best['minimized']:
        minimize_window(best,origin)
    else:
        activate_window(best)
# --- Dock auto-hide over fullscreen / maximized windows ---------------------
dock_revealed=[False]  # dock currently floated over a maximized/fullscreen app
dock_obstruct_key=[None]  # (xid,fullscreen) currently covering the dock strip
dock_reveal_armed=[True]  # bottom reveal needs a fresh edge entry
def dock_obstructed():
    """(xid, is_fullscreen) of a maximized/fullscreen app on this
    workspace owning the bottom strip, else None. Any such window counts,
    not only the active one: a maximized app behind a small focused
    window still covers the dock."""
    root=root_window()
    current=prop_ints(root,'_NET_CURRENT_DESKTOP')
    current=current[0] if current else 0
    mine=own_xids()
    fullscreen=atom_id('_NET_WM_STATE_FULLSCREEN')
    max_vert=atom_id('_NET_WM_STATE_MAXIMIZED_VERT')
    max_horz=atom_id('_NET_WM_STATE_MAXIMIZED_HORZ')
    hidden=atom_id('_NET_WM_STATE_HIDDEN')
    skip_types={atom_id(name) for name in ('_NET_WM_WINDOW_TYPE_DOCK',
                '_NET_WM_WINDOW_TYPE_DESKTOP','_NET_WM_WINDOW_TYPE_SPLASH')}
    xids=(prop_ints(root,'_NET_CLIENT_LIST_STACKING','WINDOW') or
          prop_ints(root,'_NET_CLIENT_LIST','WINDOW'))
    for xid in xids:
        if not xid or xid in mine:continue
        if set(prop_ints(xid,'_NET_WM_WINDOW_TYPE','ATOM')) & skip_types:continue
        states=window_states(xid)
        if hidden in states:continue  # minimized: strip is free again
        if not (fullscreen in states or
                (max_vert in states and max_horz in states)):continue
        desktop=prop_ints(xid,'_NET_WM_DESKTOP')
        if desktop and desktop[0] not in (current,0xFFFFFFFF):continue
        return xid,fullscreen in states
    return None
def dock_autohide():
    # Naam purana hai, kaam ulta hai: taskbar hamesha show rakho.
    # Windows ki tarah koi autohide/reveal nahi -- maximized app
    # strut ki wajah se taskbar ke oopar rukta hai, taskbar kabhi
    # neeche slide ya hide nahi hoti. Yeh poll sirf is liye hai ke
    # koi purani haalat (entry animation ke baad offset/opacity,
    # keep-below) taskbar ko chhupa na de.
    if globals().get('entry_running',[False])[0]:
        return True
    if dock_slide.get('src'):
        GLib.source_remove(dock_slide['src']);dock_slide['src']=None
    dock_slide['target']=True
    if not dock.get_visible():
        dock.show_all()
    if entry_dock_offset[0]!=0:
        entry_dock_offset[0]=0;position()
    if dock.get_opacity()<1:
        dock.set_opacity(1)
    # Har 250ms restack request CPU/X bojh hai: sirf haalat
    # badlay tab lagao.
    if not globals().get('_dock_keep_above_set'):
        globals()['_dock_keep_above_set']=True
        dock.set_keep_below(False)
        dock.set_keep_above(True)
    return True
# --- Screenshot modes (Print key / command bar) -----------------------------
shot_win=None

def _save_screenshot_pix(pix,path=None):
    pictures=Path.home()/'Pictures'
    try:
        pictures.mkdir(parents=True,exist_ok=True)
        if path is None:
            stamp=datetime.datetime.now(zone).strftime('%Y%m%d-%H%M%S')
            path=pictures/f'Screenshot-{stamp}.png'
            n=1
            while path.exists():
                path=pictures/f'Screenshot-{stamp}-{n}.png';n+=1
        pix.savev(str(path),'png',[],[])
        return path,pictures
    except (OSError,GLib.Error):
        return None,None

def _draw_shape(cr,shape):
    """Aik shape (pen/line/rect/arrow) cairo par; image coordinates."""
    points=shape.get('points') or []
    if not points:
        return
    cr.set_source_rgba(*shape.get('color',(1,.25,.25,1)))
    cr.set_line_width(max(1.5,shape.get('width',4)))
    cr.set_line_cap(1);cr.set_line_join(1)  # round cap/join
    kind=shape.get('kind','pen')
    if kind=='rect' and len(points)>=2:
        x,y,w,h=ui.normalize_rect(points[0][0],points[0][1],
                                  points[-1][0],points[-1][1])
        cr.rectangle(x,y,w,h);cr.stroke()
        return
    if kind in ('line','arrow') and len(points)>=2:
        (x1,y1),(x2,y2)=points[0],points[-1]
        cr.move_to(x1,y1);cr.line_to(x2,y2);cr.stroke()
        if kind=='arrow':
            head=max(10,shape.get('width',4)*3.2)
            for hx,hy in ui.arrow_head_points(x1,y1,x2,y2,head):
                cr.move_to(x2,y2);cr.line_to(hx,hy);cr.stroke()
        return
    if len(points)==1:
        cr.arc(points[0][0],points[0][1],
               max(1.5,shape.get('width',4)/2),0,6.2832);cr.fill()
        return
    cr.move_to(*points[0])
    for point in points[1:]:
        cr.line_to(*point)
    cr.stroke()

def _annotate_pixbuf(pix,strokes,color=(1,.25,.25,1)):
    import cairo
    sw,sh=pix.get_width(),pix.get_height()
    surface=cairo.ImageSurface(cairo.FORMAT_ARGB32,sw,sh)
    cr=cairo.Context(surface)
    Gdk.cairo_set_source_pixbuf(cr,pix,0,0);cr.paint()
    for stroke in strokes:
        shape=dict(stroke)
        shape.setdefault('color',color)
        shape.setdefault('width',max(3,sw//320))
        _draw_shape(cr,shape)
    surface.flush()
    return Gdk.pixbuf_get_from_surface(surface,0,0,sw,sh)

annotate_win=None
def open_screenshot_annotator(path,pix):
    """Theme-matched Annotate: rounded glass, header/status bar,
    centred+clamped, tools pen/line/rect/arrow/eraser/crop, swatches,
    undo/clear, rotate/resize, offline image analysis, Save copy.
    Close/Esc/Alt+F4 sab destroy karte hain (tour close bhi)."""
    global annotate_win
    if annotate_win is not None:
        try:annotate_win.destroy()
        except Exception:pass
        annotate_win=None
    state={'pix':pix,'shapes':[],'undo':[],'tool':'pen',
           'color_name':'Red','color':(1,.22,.28,1),'width':None,
           'active':None,'crop_start':None,'crop_now':None}
    work=(rect.x,rect.y,rect.width,max(240,panel_bottom()-rect.y))
    # Header+2 toolbar rows+status ke liye jagah chhor kar canvas.
    chrome_h=px(330);chrome_w=px(36)
    max_w=min(work[2]-px(48),px(1040));max_h=min(work[3]-chrome_h,px(620))
    def fit():
        sw,sh=state['pix'].get_width(),state['pix'].get_height()
        scale=min(max_w/max(1,sw),max_h/max(1,sh),1.0)
        return scale,max(1,round(sw*scale)),max(1,round(sh*scale))
    scale,dw,dh=fit()
    state['scale']=scale
    w=Gtk.Window(title='Annotate screenshot',name='shotAnnotate')
    annotate_win=w
    w.set_wmclass('sadique-shell','sadique-shell')
    w.set_keep_above(True);w.set_skip_pager_hint(True)
    parts=ui.themed_window(
        w,'Annotate screenshot',
        subtitle=(path.name if path else 'Screenshot'),
        status='Drag on the image to draw',
        work_area=work,default_size=(dw+chrome_w,dh+chrome_h))
    body=parts['body'];body.set_spacing(px(8))
    body.set_border_width(px(12))
    def _gone(*_):
        global annotate_win
        if annotate_win is w:annotate_win=None
        _repair_desktop_damage()
    w.connect('destroy',_gone)
    # --- Toolbar row 1: tools -------------------------------------
    tools_row=Gtk.Box(spacing=px(6))
    body.pack_start(tools_row,False,False,0)
    tool_buttons={}
    def set_status(extra=''):
        sw,sh=state['pix'].get_width(),state['pix'].get_height()
        text=(f"Drag on the image to draw  ·  Tool: {state['tool'].title()}"
              f"  ·  Colour: {state['color_name']}  ·  {sw}×{sh}px"
              f"  ·  {round(state['scale']*100)}%")
        if extra:text+='  ·  '+extra
        parts['set_status'](text)
    selecting=[False]
    def select_tool(name):
        if selecting[0]:
            return
        selecting[0]=True
        try:
            state['tool']=name
            for key,button in tool_buttons.items():
                button.set_active(key==name)
        finally:
            selecting[0]=False
        hints={'pen':'drag to draw','line':'drag for a straight line',
               'rect':'drag a rectangle','arrow':'drag an arrow',
               'eraser':'drag over marks to erase them',
               'crop':'drag the part to keep, release to crop'}
        set_status(hints.get(name,''))
    for name,label in [('pen','Pen'),('line','Line'),('rect','Rectangle'),
                       ('arrow','Arrow'),('eraser','Eraser'),
                       ('crop','Crop')]:
        button=Gtk.ToggleButton(label=label)
        button.get_style_context().add_class('sadique-tool')
        button.set_tooltip_text(label+' tool')
        button.connect('clicked',lambda _b,n=name:select_tool(n))
        tool_buttons[name]=button;tools_row.add(button)
    width_button=Gtk.Button(label='Width: M')
    width_button.get_style_context().add_class('sadique-tool')
    widths=[('S',0.6),('M',1.0),('L',1.8)];width_index=[1]
    def cycle_width(*_):
        width_index[0]=(width_index[0]+1)%len(widths)
        width_button.set_label('Width: '+widths[width_index[0]][0])
        set_status()
    width_button.connect('clicked',cycle_width);tools_row.add(width_button)
    # --- Toolbar row 2: swatches; row 3: actions ------------------
    # Aik hi row choti screen par window ko screen se bara kar deti
    # thi (proof 1421px); alag rows har size par fit hain.
    row2=Gtk.Box(spacing=px(6))
    body.pack_start(row2,False,False,0)
    row3=Gtk.Box(spacing=px(6))
    body.pack_start(row3,False,False,0)
    colors=[('Red',(1,.22,.28,1),'#ff3847'),('Yellow',(1,.86,.20,1),'#ffdb33'),
            ('Cyan',(0.1,.85,1,1),'#1ad9ff'),('Green',(.25,.95,.45,1),'#40f273'),
            ('White',(1,1,1,1),'#ffffff'),('Black',(0,0,0,1),'#111111')]
    swatches={}
    for name,color,hexcode in colors:
        button=Gtk.Button(tooltip_text=name)
        button.get_style_context().add_class('sadique-swatch')
        if name==state['color_name']:
            button.get_style_context().add_class('sadique-selected')
        content=Gtk.Box(spacing=px(5))
        chip=Gtk.Label(label='  ')
        chip_provider=Gtk.CssProvider()
        chip_provider.load_from_data(
            f'label{{background:{hexcode};border-radius:6px;'
            f'border:1px solid rgba(255,255,255,.7);}}'.encode())
        chip.get_style_context().add_provider(chip_provider,800)
        chip.set_size_request(px(18),px(18))
        content.add(chip);content.add(Gtk.Label(label=name))
        button.add(content)
        def pick(_b,n=name,c=color):
            state['color_name']=n;state['color']=c
            for key,btn in swatches.items():
                ctx=btn.get_style_context()
                if key==n:ctx.add_class('sadique-selected')
                else:ctx.remove_class('sadique-selected')
            set_status()
        button.connect('clicked',pick)
        swatches[name]=button;row2.add(button)
    # --- Canvas ----------------------------------------------------
    area=Gtk.DrawingArea();area.set_size_request(dw,dh)
    area.set_halign(Gtk.Align.CENTER)
    # FILL hota to area canvas se lamba ho kar neeche kaali patti
    # banata tha (proof); CENTRE par allocation asal dh jitni hai.
    area.set_valign(Gtk.Align.CENTER)
    body.pack_start(area,True,True,0)
    scaled_cache={'pix':None,'key':None}
    def scaled_pix():
        sw,sh=state['pix'].get_width(),state['pix'].get_height()
        key=(id(state['pix']),sw,sh,dw,dh)
        if scaled_cache['key']!=key:
            scaled_cache['key']=key
            scaled_cache['pix']=state['pix'].scale_simple(
                dw,dh,GdkPixbuf.InterpType.BILINEAR)
        return scaled_cache['pix']
    def draw(_widget,cr):
        cr.set_source_rgb(.02,.04,.12);cr.paint()
        Gdk.cairo_set_source_pixbuf(cr,scaled_pix(),0,0);cr.paint()
        cr.save();cr.scale(state['scale'],state['scale'])
        for shape in state['shapes']:
            _draw_shape(cr,shape)
        if state['crop_start'] and state['crop_now']:
            x,y,cw,ch=ui.normalize_rect(
                state['crop_start'][0],state['crop_start'][1],
                state['crop_now'][0],state['crop_now'][1])
            cr.set_source_rgba(0.1,0.9,1,.18);cr.rectangle(x,y,cw,ch)
            cr.fill();cr.set_source_rgba(1,1,1,.95)
            cr.set_line_width(2/max(state['scale'],.01))
            cr.rectangle(x,y,cw,ch);cr.stroke()
        cr.restore()
        return False
    area.connect('draw',draw)
    # --- AI / offline analysis line (hidden until asked) ----------
    analysis=Gtk.Label(name='muted',xalign=0,wrap=True,selectable=True)
    analysis.set_max_width_chars(100)
    analysis.set_size_request(max(320,dw-px(44)),-1)
    analysis_scroll=Gtk.ScrolledWindow()
    analysis_scroll.set_policy(Gtk.PolicyType.NEVER,
                               Gtk.PolicyType.AUTOMATIC)
    analysis_scroll.set_max_content_height(px(84))
    analysis_scroll.set_propagate_natural_height(True)
    analysis_scroll.add(analysis)
    analysis_scroll.set_no_show_all(True)
    body.pack_start(analysis_scroll,False,False,0)
    # --- Undo / image ops -----------------------------------------
    def snapshot():
        state['undo'].append((state['pix'],
                              [dict(s,points=list(s['points']))
                               for s in state['shapes']]))
        del state['undo'][:-30]
    def refit():
        nonlocal scale,dw,dh
        scale,dw,dh=fit();state['scale']=scale
        area.set_size_request(dw,dh)
        w.resize(min(work[2]-px(24),dw+chrome_w),
                 min(work[3]-px(24),dh+chrome_h))
        area.queue_draw();set_status()
    def undo(*_):
        if not state['undo']:
            set_status('nothing to undo');return
        state['pix'],state['shapes']=state['undo'].pop()
        refit()
    def clear_all(*_):
        if state['shapes']:
            snapshot();state['shapes']=[]
            area.queue_draw();set_status('cleared (Undo brings it back)')
    def rotate(*_):
        snapshot()
        try:
            state['pix']=state['pix'].rotate_simple(
                GdkPixbuf.PixbufRotation.CLOCKWISE)
        except Exception:
            state['undo'].pop();set_status('rotate unavailable');return
        state['shapes']=[];refit()
    def resize_half(*_):
        sw,sh=state['pix'].get_width(),state['pix'].get_height()
        if min(sw,sh)<40:
            set_status('already small');return
        snapshot()
        state['pix']=state['pix'].scale_simple(
            max(1,sw//2),max(1,sh//2),GdkPixbuf.InterpType.BILINEAR)
        state['shapes']=[];refit()
    def analyze(*_):
        # Choti screen par patti spare jagah se zyada na barhay:
        # window screen se bahir kabhi nahi (800x600 proof).
        spare=work[3]-w.get_size()[1]
        analysis_scroll.set_min_content_height(
            max(24,min(px(64),spare)))
        analysis_scroll.set_max_content_height(
            max(24,min(px(84),spare+px(16))))
        analysis_scroll.set_visible(True)
        analysis.show()
        analysis.set_text('Analysing offline…')
        base=state['pix']
        def work_thread():
            stats=ui.image_stats(base.get_pixels(),base.get_width(),
                                 base.get_height(),
                                 base.get_n_channels(),
                                 base.get_rowstride())
            ocr_text='';ocr_available=bool(shutil.which('tesseract'))
            if ocr_available:
                tmp_path=None
                try:
                    import tempfile
                    with tempfile.NamedTemporaryFile(
                            suffix='.png',delete=False) as tmp:
                        tmp_path=tmp.name
                    base.savev(tmp_path,'png',[],[])
                    out=subprocess.run(
                        ['tesseract',tmp_path,'stdout','--psm','6'],
                        capture_output=True,text=True,timeout=15)
                    ocr_text=(out.stdout or '').strip()
                except Exception:
                    ocr_text=''
                finally:
                    if tmp_path:
                        Path(tmp_path).unlink(missing_ok=True)
            lines=ui.describe_image(stats,ocr_text,ocr_available)
            if ocr_text:
                try:
                    import localai
                    summary=localai.summarize(ocr_text)
                    keys=', '.join(localai.keywords(ocr_text))
                    if summary:
                        lines.append('Local AI summary of the text: '
                                     +summary)
                    if keys:
                        lines.append('Keywords: '+keys)
                except Exception:
                    pass
            def _show_lines():
                if annotate_win is w:  # band window par na likho
                    analysis.set_text('\n'.join(lines))
                    set_status('offline analysis ready')
                return False
            GLib.idle_add(_show_lines)
        threading.Thread(target=work_thread,daemon=True).start()
    def save_copy(*_):
        try:
            annotated=_annotate_pixbuf(state['pix'],state['shapes'])
            stamp=datetime.datetime.now(zone).strftime('%Y%m%d-%H%M%S')
            pictures=Path.home()/'Pictures'
            pictures.mkdir(parents=True,exist_ok=True)
            out=pictures/f'Screenshot-{stamp}-annotated.png';n=1
            while out.exists():
                out=pictures/f'Screenshot-{stamp}-annotated-{n}.png';n+=1
            annotated.savev(str(out),'png',[],[])
            set_status('Saved · '+out.name)
            show_screenshot_preview(out,annotated)
        except Exception as exc:
            set_status('Could not save annotation: '+str(exc))
    for label,fn,tip in [('Undo',undo,'Undo last change (Ctrl+Z)'),
                         ('Clear',clear_all,'Remove all marks'),
                         ('Rotate',rotate,'Rotate image 90° clockwise'),
                         ('Resize 50%',resize_half,'Halve image size'),
                         ('AI analysis',analyze,
                          'Offline local analysis: colours, '
                          'brightness, OCR text if available'),
                         ('Save copy',save_copy,'Save annotated copy'),
                         ('Close',lambda *_:w.destroy(),'Close')]:
        button=Gtk.Button(label=label,tooltip_text=tip)
        button.get_style_context().add_class('sadique-tool')
        button.connect('clicked',fn);row3.add(button)
    # --- Pointer ----------------------------------------------------
    def to_image(x,y):
        sw,sh=state['pix'].get_width(),state['pix'].get_height()
        return (max(0,min(sw,x/state['scale'])),
                max(0,min(sh,y/state['scale'])))
    def base_width():
        sw=state['pix'].get_width()
        return max(3,sw//240)*widths[width_index[0]][1]
    def erase_at(point):
        radius=max(12,base_width()*4)
        def seg_dist(a,b):
            ax,ay=a;bx,by=b;px_,py_=point
            dx,dy=bx-ax,by-ay
            t=0 if dx*dx+dy*dy==0 else max(0,min(1,
                ((px_-ax)*dx+(py_-ay)*dy)/(dx*dx+dy*dy)))
            return ((px_-(ax+t*dx))**2+(py_-(ay+t*dy))**2)**.5
        def hit(shape):
            pts=shape['points']
            if shape.get('kind')=='rect' and len(pts)>=2:
                x,y,rw,rh=ui.normalize_rect(pts[0][0],pts[0][1],
                                            pts[-1][0],pts[-1][1])
                pts=[(x,y),(x+rw,y),(x+rw,y+rh),(x,y+rh),(x,y)]
            if len(pts)==1:
                return seg_dist(pts[0],pts[0])<=radius
            return any(seg_dist(pts[i],pts[i+1])<=radius
                       for i in range(len(pts)-1))
        kept=[s for s in state['shapes'] if not hit(s)]
        if len(kept)!=len(state['shapes']):
            state['shapes']=kept;area.queue_draw()
    def press(_w,event):
        if event.button!=1:
            return False
        point=to_image(event.x,event.y)
        if state['tool']=='crop':
            state['crop_start']=point;state['crop_now']=point
            return True
        snapshot()
        if state['tool']=='eraser':
            state['active']='eraser';erase_at(point);return True
        shape={'kind':state['tool'],'points':[point],
               'color':state['color'],'width':base_width()}
        state['shapes'].append(shape);state['active']=shape
        area.queue_draw()
        return True
    def motion(_w,event):
        if not (event.state & Gdk.ModifierType.BUTTON1_MASK):
            return False
        point=to_image(event.x,event.y)
        if state['tool']=='crop' and state['crop_start']:
            state['crop_now']=point;area.queue_draw();return True
        if state['active']=='eraser':
            erase_at(point);return True
        shape=state['active']
        if shape is None:
            return False
        if shape['kind']=='pen':
            last=shape['points'][-1]
            shape['points'].append(point)
            # Sirf naye segment ke aas-paas repaint (CPU/damage).
            pad=shape['width']*state['scale']+4
            x=min(last[0],point[0])*state['scale']-pad
            y=min(last[1],point[1])*state['scale']-pad
            area.queue_draw_area(int(x),int(y),
                                 int(abs(point[0]-last[0])
                                     *state['scale']+2*pad),
                                 int(abs(point[1]-last[1])
                                     *state['scale']+2*pad))
        else:
            shape['points']=[shape['points'][0],point]
            area.queue_draw()
        return True
    def release(_w,event):
        if state['tool']=='crop' and state['crop_start']:
            x,y,cw,ch=ui.normalize_rect(
                state['crop_start'][0],state['crop_start'][1],
                state['crop_now'][0],state['crop_now'][1])
            state['crop_start']=state['crop_now']=None
            sw,sh=state['pix'].get_width(),state['pix'].get_height()
            x,y=int(max(0,x)),int(max(0,y))
            cw,ch=int(min(cw,sw-x)),int(min(ch,sh-y))
            if cw>=8 and ch>=8:
                snapshot()
                state['pix']=state['pix'].new_subpixbuf(
                    x,y,cw,ch).copy()
                state['shapes']=[];refit()
                set_status(f'cropped to {cw}×{ch}px')
            else:
                area.queue_draw();set_status('crop too small')
            return True
        state['active']=None
        return True
    area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK
                    |Gdk.EventMask.BUTTON1_MOTION_MASK
                    |Gdk.EventMask.BUTTON_RELEASE_MASK)
    area.connect('button-press-event',press)
    area.connect('motion-notify-event',motion)
    area.connect('button-release-event',release)
    def keys(_w,event):
        if (event.state & Gdk.ModifierType.CONTROL_MASK
                and event.keyval in (Gdk.KEY_z,Gdk.KEY_Z)):
            undo();return True
        return False
    w.connect('key-press-event',keys)
    select_tool('pen')
    w.show_all();w.present()
    return w

def _region_selection(callback):
    """Native fullscreen region selector. callback((x,y,w,h)) on success,
    callback(None) on cancel, callback('unavailable') if selector failed."""
    try:
        overlay=Gtk.Window(type=Gtk.WindowType.POPUP,name='shotRegion')
        overlay.set_decorated(False);overlay.set_resizable(False)
        overlay.set_skip_taskbar_hint(True);overlay.set_skip_pager_hint(True)
        overlay.set_keep_above(True);overlay.set_app_paintable(True)
        overlay.set_opacity(.38)
        overlay.move(rect.x,rect.y);overlay.set_default_size(rect.width,rect.height)
        state={'start':None,'end':None}
        def draw(widget,cr):
            cr.set_source_rgba(.02,.08,.22,.35);cr.paint()
            if state['start'] and state['end']:
                x1,y1=state['start'];x2,y2=state['end']
                rx,ry=min(x1,x2),min(y1,y2);rw,rh=abs(x2-x1),abs(y2-y1)
                cr.set_source_rgba(0.1,0.9,1,.22);cr.rectangle(rx,ry,rw,rh);cr.fill()
                cr.set_source_rgba(1,1,1,.95);cr.set_line_width(2);cr.rectangle(rx+.5,ry+.5,max(0,rw-1),max(0,rh-1));cr.stroke()
            cr.set_source_rgba(1,1,1,.95)
            cr.select_font_face('Sans');cr.set_font_size(max(15,rect.width//55))
            cr.move_to(rect.width/2-max(160,rect.width//12),max(36,rect.height//12))
            cr.show_text('Drag to select a region  ·  Esc to cancel')
            return False
        area=Gtk.DrawingArea();area.set_size_request(rect.width,rect.height)
        area.connect('draw',draw);overlay.add(area)
        def press(_w,event):
            if event.button==1:
                state['start']=(event.x,event.y);state['end']=(event.x,event.y);area.queue_draw()
            return True
        def motion(_w,event):
            if state['start'] and (event.state & Gdk.ModifierType.BUTTON1_MASK):
                state['end']=(max(0,min(rect.width,event.x)),max(0,min(rect.height,event.y)));area.queue_draw()
            return True
        def done():
            selected=None
            if state['start'] and state['end']:
                x1,y1=state['start'];x2,y2=state['end']
                rx,ry=min(x1,x2),min(y1,y2);rw,rh=abs(x2-x1),abs(y2-y1)
                if rw>=4 and rh>=4:selected=(int(rx),int(ry),int(rw),int(rh))
            overlay.destroy()
            callback(selected)
        def release(_w,event):
            if event.button==1:done()
            return True
        def key(_w,event):
            if event.keyval==Gdk.KEY_Escape:
                overlay.destroy();callback(None);return True
            return False
        area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK|Gdk.EventMask.BUTTON1_MOTION_MASK|Gdk.EventMask.BUTTON_RELEASE_MASK|Gdk.EventMask.KEY_PRESS_MASK)
        area.connect('button-press-event',press)
        area.connect('motion-notify-event',motion)
        area.connect('button-release-event',release)
        area.connect('key-press-event',key)
        overlay.connect('key-press-event',key)
        overlay.show_all();overlay.present();area.grab_focus()
        try:
            display=Gdk.Display.get_default();seat=display.get_default_seat()
            if seat is not None:
                seat.grab(overlay.get_window(),Gdk.SeatCapabilities.POINTER,True,None,None,None)
        except Exception:
            pass
        return True
    except Exception:
        callback('unavailable')
        return False

def show_screenshot_preview(path,pix,note=''):
    global shot_win
    if shot_win:
        try:shot_win.destroy()
        except Exception:pass
    w=Gtk.Window(name='shotPreview',decorated=False,resizable=False)
    shot_win=w
    ui.round_edges(w,px(18))
    w.set_keep_above(True)
    w.set_skip_pager_hint(True)
    w.connect('key-press-event',lambda _,e:w.destroy() if e.keyval==Gdk.KEY_Escape else False)
    w.connect('destroy',lambda *_:globals().update(shot_win=None) if shot_win is w else None)
    dismiss_when_unfocused(w)
    box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(8),border_width=px(14))
    w.add(box)
    box.add(Gtk.Label(label='Screenshot saved' if not note else 'Screenshot saved  ·  '+note,name='heading',xalign=0))
    thumb_width=px(300)
    thumb_height=max(1,round(pix.get_height()*thumb_width/max(1,pix.get_width())))
    box.add(Gtk.Image.new_from_pixbuf(pix.scale_simple(thumb_width,thumb_height,
                                                       GdkPixbuf.InterpType.BILINEAR)))
    name_label=Gtk.Label(label=path.name,name='muted',xalign=0,ellipsize=3)
    name_label.set_max_width_chars(42)
    box.add(name_label)
    def act_copy(*_):
        try:Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_image(pix)
        except Exception:pass
        name_label.set_text('Copied to clipboard  ·  '+path.name)
    def act_viewer(*_):
        launch('sadique-viewer',str(path))
    def act_save_as(*_):
        dlg=Gtk.FileChooserDialog(title='Save screenshot as',transient_for=w,action=Gtk.FileChooserAction.SAVE)
        dlg.add_buttons('Cancel',0,'Save',1);dlg.set_current_name(path.name)
        dlg.set_current_folder(str(path.parent))
        if dlg.run()==1:
            target=Path(dlg.get_filename())
            if not target.name.lower().endswith('.png'):target=target.with_name(target.name+'.png')
            try:shutil.copyfile(path,target);name_label.set_text('Saved   ·   '+target.name)
            except OSError as exc:name_label.set_text('Could not save: '+str(exc))
        dlg.destroy()
    buttons=Gtk.Box(spacing=px(6),homogeneous=True)
    for label,fn in [('Open in Viewer',act_viewer),('Copy',act_copy),('Open folder',lambda *_:launch('sadique-files',str(path.parent)))]:
        b=Gtk.Button(label=label);b.connect('clicked',fn);buttons.add(b)
    box.add(buttons)
    buttons2=Gtk.Box(spacing=px(6),homogeneous=True)
    for label,fn in [('Save As…',act_save_as),('Annotate',lambda *_:open_screenshot_annotator(path,pix)),('Close',lambda *_:w.destroy())]:
        b=Gtk.Button(label=label);b.connect('clicked',fn);buttons2.add(b)
    box.add(buttons2)
    w.connect('size-allocate',lambda win,a:win.move(
        rect.x+rect.width-a.width-px(18),rect.y+rect.height-a.height-px(120)))
    w.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK|Gdk.EventMask.LEAVE_NOTIFY_MASK)
    hover={'inside':False};deadline=[time.monotonic()+10]
    def enter(*_):
        hover['inside']=True;deadline[0]=time.monotonic()+10;return False
    def leave(*_):
        hover['inside']=False;deadline[0]=time.monotonic()+10;return False
    w.connect('enter-notify-event',enter);w.connect('leave-notify-event',leave)
    w.connect('focus-in-event',lambda *_:deadline.__setitem__(0,time.monotonic()+10) or False)
    w.show_all();w.present()
    def auto_close():
        if shot_win is not w:return False
        try:active=w.is_active()
        except Exception:active=False
        if hover['inside'] or active:
            deadline[0]=time.monotonic()+10;return True
        if time.monotonic()>=deadline[0]:
            w.destroy();return False
        return True
    GLib.timeout_add(500,auto_close)

def take_screenshot(mode='full'):
    global shot_win
    if mode=='region':
        helper=shutil.which('gnome-screenshot')
        if helper:
            subprocess.Popen([helper,'--area'])
            return True
        def selected(region):
            if region is None:return
            if region=='unavailable':
                _capture_screen(None,note='Region selector unavailable — full screen captured')
                return
            x,y,w,h=region
            try:
                root=root_window()
                pix=Gdk.pixbuf_get_from_window(root,rect.x+x,rect.y+y,w,h)
            except Exception:
                pix=None
            if pix is None:
                _capture_screen(None,note='Could not crop region — full screen captured')
            else:
                _capture_screen(pix)
        _region_selection(selected)
        return True
    _capture_screen(None,mode=mode)
    return True

def _capture_screen(pix=None,mode='full',note=''):
    try:
        if pix is None:
            root=root_window()
            if mode=='window':
                active=Gdk.Screen.get_default().get_active_window()
                if active is not None:
                    g=active.get_geometry()
                    pix=Gdk.pixbuf_get_from_window(root,g.x,g.y,g.width,g.height)
                else:
                    pix=Gdk.pixbuf_get_from_window(root,rect.x,rect.y,rect.width,rect.height)
            else:
                pix=Gdk.pixbuf_get_from_window(root,rect.x,rect.y,rect.width,rect.height)
    except (TypeError,ValueError,GLib.Error,AttributeError):
        pix=None
    if not pix:return
    path,pictures=_save_screenshot_pix(pix)
    if path is None:return
    show_screenshot_preview(path,pix,note=note)

# --- Battery / network hover tooltips for dock control buttons --------------
def battery_text():
    base=Path('/sys/class/power_supply')
    try:
        supplies=sorted(base.iterdir()) if base.is_dir() else []
    except OSError:
        supplies=[]
    for supply in supplies:
        try:
            if (supply/'type').read_text().strip()!='Battery':continue
            capacity=(supply/'capacity').read_text().strip()
            status=(supply/'status').read_text().strip()
            return f'Battery {capacity}% · {status}'
        except OSError:
            continue
    return 'Battery: none (AC power)'
def network_text():
    if shutil.which('nmcli'):
        active=run_text('nmcli','-t','-f','NAME,TYPE','connection','show','--active')
        if active:
            name,kind=(active.splitlines()[0].split(':')+[''])[:2]
            detail=f'{name} ({kind})' if kind else name
            wifi=run_text('nmcli','-t','-f','IN-USE,SIGNAL,SSID','device','wifi','list')
            for line in wifi.splitlines():
                parts=line.split(':')
                if len(parts)>=3 and parts[0].strip()=='*':
                    detail+=f' · signal {parts[1]}%'
                    break
            return 'Network: '+detail
    if shutil.which('ip'):
        route=run_text('ip','route','get','1.1.1.1')
        match=re.search(r'dev (\S+).*?src (\S+)',route)
        if match:return f'Network: {match[1]} · {match[2]}'
        addresses=run_text('ip','-brief','address','show','scope','global')
        if addresses:
            first=addresses.splitlines()[0].split()
            if len(first)>=3:return f'Network: {first[0]} · {first[2]}'
    return 'Network: not connected'
def control_tooltip(asset):
    if asset=='wifi':
        return network_text()
    if asset=='volume':
        match=re.search(r'\[(\d+)%\]',run_text('amixer','sget','Master'))
        volume=f'Volume {match[1]}%' if match else 'Volume'
        return volume+'\n'+battery_text()
    return battery_text()+'\n'+network_text()
controls=None
active_modes=[False,False]
def control(button=None):
    global controls
    if _popup_toggle_state(controls)=='open':
        request_popup_close(controls)
        return
    controls=None
    suppress_dock_tooltips()
    w=Gtk.Window(title='Control Center',decorated=False,resizable=False)
    ui.round_edges(w,px(22))
    w.set_keep_above(True)
    w.set_skip_taskbar_hint(True)
    w.connect('key-press-event',lambda _,e:request_popup_close(w) if e.keyval==Gdk.KEY_Escape else False)
    # Slide aur settled dono mein bottom panel_bottom() par.
    popup_transition_200(w,origin=widget_rect(button) if button is not None else None,
                         max_bottom=panel_bottom())
    dismiss_when_unfocused(w)
    b=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,name='panelBody')
    # Cheezein zyada hon to scroll lazmi: choti screen par Control
    # Center cut nahi hoga, andar scroll aa jayega.
    _csc=Gtk.ScrolledWindow()
    _csc.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
    _csc.set_overlay_scrolling(True)
    _csc.add(b);w.add(_csc)
    hdr=Gtk.Box(spacing=ref_px(12),margin_start=ref_px(6))
    hdr.pack_start(Gtk.Label(label='Control Center',name='heading',xalign=0),True,True,0)
    power=Gtk.Button(tooltip_text='Power',name='plainPower',halign=Gtk.Align.CENTER,valign=Gtk.Align.CENTER)
    power.set_size_request(ref_px(52),ref_px(52))
    power.set_margin_start(0);power.set_margin_end(0);power.set_margin_top(0);power.set_margin_bottom(0)
    try:
        raw=Gtk.IconTheme.get_default().load_icon('system-shutdown-symbolic',ref_px(72),0)
        centered=ui.trim_center_pixbuf(raw,ref_px(36))
        # Symbolic icons render black; recolor to white keeping alpha shape.
        pixels=centered.get_pixels();stride=centered.get_rowstride();ch=centered.get_n_channels()
        for yy in range(centered.get_height()):
            for xx in range(centered.get_width()):
                i=yy*stride+xx*ch;pixels[i]=pixels[i+1]=pixels[i+2]=255
        glyph=Gtk.Image.new_from_pixbuf(centered)
    except Exception:
        glyph=ui.symbol('system-shutdown',ref_px(36))
    glyph.set_halign(Gtk.Align.CENTER);glyph.set_valign(Gtk.Align.CENTER)
    glyph.set_margin_start(0);glyph.set_margin_end(0);glyph.set_margin_top(0);glyph.set_margin_bottom(0)
    power.add(glyph)
    power.connect('clicked',lambda _:power_popup(power,anchor=widget_rect(power)))
    hdr.add(power)
    b.add(hdr)
    controls=w
    def _controls_gone(*_):
        if globals().get('controls') is w:globals().update(controls=None)
        restore_dock_tooltips(exclude=w)
        _repair_desktop_damage()
    w.connect('destroy',_controls_gone)
    w.set_name('panel')
    if ui.daylight():w.get_style_context().add_class('light')
    w.set_position(Gtk.WindowPosition.NONE)
    # Control Center dock se gap: settled bottom dock top se 42px oopar,
    # slide frame mein kam az kam 24px (max_bottom oopar transition mein),
    # dock par overlap kabhi nahi.
    # Weather compact hai to panel bhi content jitna: offline card
    # chhota, panel ke neeche khaali slab nahi.  Online detail anay
    # par fit_control() height wapas barha deta hai.
    pw=ref_px(530)
    ph=ref_px(760 if forecast and forecast.get('current') else 650)
    ph=min(ph,panel_bottom()-ref_px(16))  # choti screen par slider na katay, andar scroll hai
    place_panel(w,pw,ph,rect.x+rect.width-pw-ref_px(PANEL_RIGHT_GAP),panel_bottom()-ph,
                max_bottom=panel_bottom())
    b.set_border_width(ref_px(20))
    b.set_spacing(ref_px(14))
    def pair():
        line=Gtk.Box(spacing=ref_px(14),homogeneous=True)
        b.add(line)
        return line
    def tile(btn,icon,title,size=30):
        # Custom centered content: Gtk.Button's built-in image+label box is
        # offset by theme margins, so icon+text never sat exact-center.
        content=Gtk.Box(spacing=ref_px(14),halign=Gtk.Align.START,valign=Gtk.Align.CENTER,margin_start=ref_px(26))
        img=ui.symbol(icon,ref_px(size+6));img.set_size_request(ref_px(42),ref_px(42));img.set_halign(Gtk.Align.CENTER);img.set_valign(Gtk.Align.CENTER)
        lab=Gtk.Label(label=title);lab.set_halign(Gtk.Align.START);lab.set_valign(Gtk.Align.CENTER);lab.set_xalign(0);lab.set_yalign(.5)
        content.add(img);content.add(lab);btn.add(content);btn._state_lab=lab;btn._state_title=title
        btn.set_halign(Gtk.Align.FILL);btn.set_valign(Gtk.Align.FILL)
        return btn
    if forecast is None:
        try:weather()
        except Exception:pass
    b.add(weather_card(compact=True))
    radios=pair()
    def background_job(fn,complete):
        def work():
            try:result=fn()
            except (OSError,subprocess.SubprocessError):result=''
            GLib.idle_add(lambda: (complete(result) if w.get_visible() else None,False)[1])
        threading.Thread(target=work,daemon=True).start()
    def output(*argv):
        return subprocess.run(argv,timeout=3,capture_output=True,text=True).stdout.strip()
    for kind,title in [('wlan','Wi-Fi'),('bluetooth','Bluetooth')]:
        btn=tile(Gtk.Button(),'network-wireless-signal-excellent' if kind=='wlan' else 'bluetooth',title)
        def toggle(button,kind=kind,title=title,change=True):
            button.set_sensitive(False)
            def query():
                state=output('rfkill','-n','-o','SOFT','list',kind)
                if change and state:
                    output('rfkill','unblock' if state.startswith('blocked') else 'block',kind)
                    state=output('rfkill','-n','-o','SOFT','list',kind)
                return state
            def display(state):
                _on=state.startswith('unblocked')
                button.set_tooltip_text('Unavailable' if not state else ('Off' if state.startswith('blocked') else 'On'))
                button.set_sensitive(bool(state))
                button.set_name('selected' if _on else 'radio')
                # On/Off tile par wazeh likha ho, sirf rang nahi.
                button._state_lab.set_text(button._state_title+('  ·  On' if _on else '  ·  Off' if state else '  ·  —'))
            background_job(query,display)
        toggle(btn,change=False)
        btn.connect('clicked',toggle)
        radios.add(btn)
    monitor=[None]
    def brightness(n):
        if monitor[0]:
            # Keep night-light gamma in the same call; a bare --brightness
            # would reset the gamma ramp and silently cancel Night Light.
            launch('xrandr','--output',monitor[0],'--brightness',str(max(n,20)/100),
                   '--gamma','1:0.85:0.68' if night_light['on'] else '1:1:1')
    def audio(n):launch('amixer','-q','sset','Master',str(n)+'%')
    def make_slider(name,icon,callback):
        line=Gtk.Box(spacing=ref_px(14),name='bar')
        line.set_size_request(-1,ref_px(70))
        b.add(line)
        sicon=ui.symbol('display-brightness' if name=='light' else 'audio-volume-high',ref_px(30))
        sicon.set_halign(Gtk.Align.CENTER);sicon.set_valign(Gtk.Align.CENTER);line.add(sicon)
        slider=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,0,100,1)
        slider.set_name(name)
        slider.set_draw_value(False);slider.set_valign(Gtk.Align.CENTER)
        slider.set_value(72 if name=='light' else 58)
        label=Gtk.Label(label='…',xalign=.5,yalign=.5,valign=Gtk.Align.CENTER)
        label.set_size_request(ref_px(38),-1)
        slider.set_sensitive(False)
        pending=[None]
        def adjust(s):
            value=int(s.get_value())
            label.set_text(str(value)+'%')
            if pending[0]:GLib.source_remove(pending[0])
            def commit():
                pending[0]=None
                callback(value)
                return False
            pending[0]=GLib.timeout_add(75,commit)
        def ready(raw):
            if name=='audio':
                value=re.search(r'\[(\d+)%\]',raw)
                if not value:label.set_text('—');return
                n=int(value[1])
            else:
                monitor[0]=next((l.split()[0] for l in raw.splitlines() if ' connected ' in l),None)
                if not monitor[0]:label.set_text('—');return
                match=re.search(r'Brightness: ([0-9.]+)',raw)
                n=round(float(match[1])*100) if match else 100
            slider.set_value(n)
            label.set_text(str(n)+'%')
            slider.connect('value-changed',adjust)
            slider.set_sensitive(True)
        line.pack_start(slider,True,True,0)
        background_job(lambda:output('amixer','sget','Master') if name=='audio' else output('xrandr','--verbose'),ready)
    buttons=pair()
    night=tile(Gtk.ToggleButton(tooltip_text='Auto on 7 PM-7 AM (Asia/Karachi) until you toggle it yourself'),'display-brightness','Night Light')
    # Sync from the schedule/manual state without marking it manual; only a
    # real user toggle counts as a manual override for this session.
    night.set_active(night_light['on']);night.set_name('selected' if night.get_active() else 'radio')
    night.connect('toggled',lambda b:b.set_name('selected' if b.get_active() else 'radio'))
    night.connect('toggled',lambda btn:apply_night_light(btn.get_active(),manual=True))
    buttons.add(night)
    focus=tile(Gtk.ToggleButton(tooltip_text='Hide the clock and date while working'),'find-location','Focus',29)
    focus.set_active(active_modes[1]);focus.set_name('selected' if focus.get_active() else 'radio')
    focus.connect('toggled',lambda b:b.set_name('selected' if b.get_active() else 'radio'))
    def focus_mode(btn):
        active_modes[1]=btn.get_active()
        for target in (clock,today):set_visible_if_changed(target,not btn.get_active())
    focus.connect('toggled',focus_mode)
    buttons.add(focus)
    for line in (buttons,radios):
        for item in line.get_children():item.set_size_request(-1,ref_px(82))
    modes=pair()
    dnd=tile(Gtk.ToggleButton(tooltip_text='Notifications band rakho'),'notifications-disabled','Do Not Disturb',29)
    dnd.set_active(bool(ui.options.get('dnd',False)))
    dnd.set_name('selected' if dnd.get_active() else 'radio')
    def _dnd(btn):
        ui.options['dnd']=btn.get_active();ui.write()
        btn.set_name('selected' if btn.get_active() else 'radio')
    dnd.connect('toggled',_dnd);modes.add(dnd)
    motion=tile(Gtk.ToggleButton(tooltip_text='Animations kam karo'),'media-playback-start','Reduce Motion',29)
    motion.set_active(not ui.options.get('motion',True))
    motion.set_name('selected' if motion.get_active() else 'radio')
    def _motion(btn):
        ui.options['motion']=not btn.get_active();ui.write();ui.apply()
        btn.set_name('selected' if btn.get_active() else 'radio')
    motion.connect('toggled',_motion);modes.add(motion)
    for item in modes.get_children():item.set_size_request(-1,ref_px(82))
    make_slider('light','sunlight',brightness)
    make_slider('audio','volume',audio)
    def fit_control():
        # Forecast panel khulay mein aye to weather card barhta hai;
        # panel bottom dock-gap par fixed rakh kar height fit karo.
        if not w.get_visible():
            return False
        # Asal content locked pw/ph se bara ho sakta hai (detailed
        # weather + DND/Reduce row): position hamesha asal size se
        # rakho, warna right side aur taskbar dono par cut hota hai
        # (user report build 224 preview). Right/bottom gap unified.
        pref_w=b.get_preferred_width()[1]
        pref_h=b.get_preferred_height_for_width(max(pw,pref_w))[1]
        avail_h=panel_bottom()-ref_px(16)
        target_w=max(pw,min(pref_w,rect.width-ref_px(48)))
        target_h=max(ref_px(520),min(pref_h,avail_h))
        if abs(w.get_size()[0]-target_w)>2 or abs(w.get_size()[1]-target_h)>2:
            w.resize(target_w,target_h)
            w._sadique_expected_size=(target_w,target_h)
        aw,ah=w.get_size()
        aw=max(aw,target_w);ah=max(ah,target_h)
        tx=rect.x+rect.width-aw-ref_px(PANEL_RIGHT_GAP)
        ty=panel_bottom()-ah
        if w.get_position()!=(tx,ty):
            w.move(tx,ty)
        return True
    GLib.timeout_add(300,fit_control)
    w.show_all()
    w.present()
    # set_focus(None) panel ko kabhi active nahi honay deta tha aur
    # dismiss poll usay khultay hi band kar deta tha.  Focus do taake
    # Esc/focus-out asal kaam karein; ring sirf halka glow hai.
    w.set_accept_focus(True)
    GLib.idle_add(lambda:(w.grab_focus(),False)[1])
    return w
sep=Gtk.Separator(orientation=Gtk.Orientation.VERTICAL,valign=Gtk.Align.CENTER)
sep.set_size_request(1,ref_px(36))
row.pack_start(sep,False,False,0)
popup=None
def close_popup():
    global popup
    if popup:
        request_popup_close(popup)
def make_popup(button,title,width=340,anchor=None,placement='dock'):
    global popup
    if _popup_toggle_state(popup)=='open':
        close_popup();return None
    popup=None  # band/hidden popup par naya kholo, click zaya nahi
    suppress_dock_tooltips()  # popup khulay to dock tooltip band, ghost na ho
    w=Gtk.Window(title=title,decorated=False,resizable=False,name='panel')
    ui.round_edges(w,px(18));w.set_keep_above(True);w.set_skip_taskbar_hint(True)
    w.connect('key-press-event',lambda _,e:close_popup() if e.keyval==Gdk.KEY_Escape else False)
    anchor=anchor or (widget_rect(button) if button is not None else None)
    popup_transition_200(w,origin=anchor,max_bottom=panel_bottom())
    dismiss_when_unfocused(w)
    box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(12),border_width=ref_px(20))
    box.set_size_request(ref_px(width),-1)
    # Wi-Fi networks / lambi list ho to popup ke andar scroll lazmi,
    # cheezein screen se bahir cut nahi hongi.
    _psc=Gtk.ScrolledWindow()
    _psc.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
    _psc.set_overlay_scrolling(True)
    _psc.set_max_content_height(ref_px(640))
    _psc.set_propagate_natural_height(True)
    _psc.add(box);w.add(_psc)
    title_label=Gtk.Label(label=title,name='heading',xalign=0);box.add(title_label)
    def locate(obj,a):
        # Dock-anchored (Wi-Fi/Volume/Calendar): settled bottom
        # panel_bottom() par, right gap PANEL_RIGHT_GAP; overlap nahi.
        if placement=='below-anchor' and anchor:
            left=anchor[0]+anchor[2]//2-a.width//2
            top=anchor[1]+anchor[3]+ref_px(10)
            top=min(top,panel_bottom()-a.height)
        else:
            centre=anchor[0]+anchor[2]//2 if anchor else rect.x+rect.width//2
            left=centre-a.width//2
            top=panel_bottom()-a.height
        left=max(rect.x+ref_px(PANEL_RIGHT_GAP),min(left,rect.x+rect.width-a.width-ref_px(PANEL_RIGHT_GAP)))
        top=max(rect.y+8,top)
        if obj.get_position()!=(left,top):obj.move(left,top)
    w.connect('size-allocate',locate)
    popup=w
    def _popup_gone(*_):
        if globals().get('popup') is w:globals().update(popup=None)
        restore_dock_tooltips(exclude=w)
        _repair_desktop_damage()
    w.connect('destroy',_popup_gone)
    return w,box
def power_popup(button=None,anchor=None):
    # Power bhi wahi 200ms popup transition, close reverse.
    made=make_popup(button,'Power',320,anchor=anchor,
                    placement='below-anchor' if anchor else 'dock')
    if not made:return
    w,box=made
    for label,action in [('Lock',lambda:launch('dm-tool','lock')),
                         ('Restart / Shut down…',lambda:launch('sadique-center','Power')),
                         ('Cancel',None)]:
        btn=Gtk.Button(label=label)
        btn.connect('clicked',lambda _,a=action:(close_popup(),a() if a else None))
        box.add(btn)
    w.show_all();w.present()
def run_text(*argv):
    try:return subprocess.run(argv,timeout=4,capture_output=True,text=True).stdout.strip()
    except (OSError,subprocess.SubprocessError):return ''
def volume_popup(button):
    made=make_popup(button,'Volume',520)
    if not made:return
    w,box=made
    # Row panel ke andar aik inner bar mein: icon + 300px slider +
    # % label sab usi row ke andar, bahir latka hua nahi.
    line=Gtk.Box(spacing=ref_px(12),name='bar');box.add(line)
    line.set_size_request(-1,ref_px(64))
    glyph=ui.symbol('audio-volume-high',ref_px(27))
    glyph.set_halign(Gtk.Align.CENTER);glyph.set_valign(Gtk.Align.CENTER)
    line.add(glyph)
    slider=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,0,100,1)
    slider.set_draw_value(False);slider.set_size_request(ref_px(300),-1)
    slider.set_valign(Gtk.Align.CENTER)
    slider.set_can_focus(False)  # focus rectangle nahi
    label=Gtk.Label(label='…',valign=Gtk.Align.CENTER)
    label.set_size_request(ref_px(48),-1)
    match=re.search(r'\[(\d+)%\]',run_text('amixer','sget','Master'))
    slider.set_value(int(match[1]) if match else 50);label.set_text(str(int(slider.get_value()))+'%')
    def adjust(s):
        value=int(s.get_value());label.set_text(str(value)+'%')
        launch('amixer','-q','sset','Master',str(value)+'%')
    slider.connect('value-changed',adjust)
    line.pack_start(slider,True,True,0);line.add(label)
    mute=Gtk.Button(label='Mute / Unmute')
    mute.set_size_request(ref_px(300),ref_px(44));mute.set_halign(Gtk.Align.CENTER)
    mute.set_can_focus(False)  # focus rectangle nahi
    mute.connect('clicked',lambda _:launch('amixer','-q','sset','Master','toggle'))
    box.add(mute);w.show_all();w.present();w.set_focus(None)
def wifi_popup(button):
    made=make_popup(button,'Wi-Fi & Bluetooth',380)
    if not made:return
    w,box=made
    box.add(Gtk.Label(label='Connected',name='muted',xalign=0))
    connected=run_text('nmcli','-t','-f','NAME,TYPE','connection','show','--active')
    box.add(Gtk.Label(label=connected.split(':')[0] if connected else 'Not connected',xalign=0))
    box.add(Gtk.Label(label='Available Wi-Fi',name='muted',xalign=0))
    seen=[]
    for entry in run_text('nmcli','-t','-f','SSID,SIGNAL,SECURITY','device','wifi','list').splitlines():
        parts=entry.split(':')
        if parts and parts[0] and parts[0] not in seen:
            seen.append(parts[0])
            btn=Gtk.Button(label=parts[0]+('   '+parts[1]+'%' if len(parts)>1 else ''))
            btn.connect('clicked',lambda _,s=parts[0]:launch('nmcli','device','wifi','connect',s))
            box.add(btn)
    if not seen:box.add(Gtk.Label(label='No networks found',xalign=0))
    box.add(Gtk.Separator())
    box.add(Gtk.Label(label='Bluetooth',name='muted',xalign=0))
    bt=Gtk.Button(label='Bluetooth settings')
    bt.connect('clicked',lambda _:(close_popup(),launch('sadique-center','Bluetooth')))
    box.add(bt)
    devices=run_text('bluetoothctl','devices','Connected')
    box.add(Gtk.Label(label=devices or 'No Bluetooth device connected',xalign=0,wrap=True))
    w.show_all();w.present()
tray_buttons={}
tray_row=Gtk.Box(spacing=max(2,ref_px(4)),valign=Gtk.Align.FILL)
row.pack_end(tray_row,False,False,0)
for asset,tip,action in [('wifi','Wi-Fi & Bluetooth',wifi_popup),('volume','Volume',volume_popup),('switches','Control Center',lambda b:control(b))]:
    button=Gtk.Button(tooltip_text=tip,name='dockBtn')
    button.set_size_request(ref_px(52),ref_px(52));button.set_halign(Gtk.Align.CENTER);button.set_valign(Gtk.Align.CENTER)
    tile=Gtk.Box(name='trayCell',halign=Gtk.Align.CENTER,valign=Gtk.Align.CENTER)
    tile.set_size_request(ref_px(52),ref_px(52))
    glyph=Gtk.Image.new_from_pixbuf(ui.centered_pix(asset,ref_px(30)))
    glyph.set_size_request(ref_px(30),ref_px(30))
    glyph.set_halign(Gtk.Align.CENTER);glyph.set_valign(Gtk.Align.CENTER);glyph.set_margin_start(0);glyph.set_margin_end(0);glyph.set_margin_top(0);glyph.set_margin_bottom(0)
    tile.pack_start(glyph,True,False,0);button.add(tile)
    button.connect('clicked',lambda _,a=action,b=button:a(b))
    button.get_accessible().set_name(tip)
    tray_buttons[tip]=button
    tray_buttons[asset]=button
    # Live hover tooltip: battery (sysfs) + network (nmcli, ip fallback),
    # refreshed on every hover so it is never stale.
    def hover_tip(widget,x,y,keyboard,tooltip,a=asset,label=tip):
        if _shell_popup_open():return False
        tooltip.set_text(label+'\n'+control_tooltip(a))
        return True
    button.connect('query-tooltip',hover_tip)
    def tray_hover(btn,event,g=glyph,a=asset):
        if event.detail==Gdk.NotifyType.INFERIOR:return False
        if ui.options.get('motion',True):
            size=(33 if event.type==Gdk.EventType.ENTER_NOTIFY else 30)*dock_factor_value[0]
            g.set_from_pixbuf(ui.centered_pix(a,round(ref_px(size))))
        return False
    button.connect('enter-notify-event',tray_hover)
    button.connect('leave-notify-event',tray_hover)
    button.set_margin_start(0);button.set_margin_end(0)
    cell=Gtk.Box(halign=Gtk.Align.CENTER,valign=Gtk.Align.CENTER)
    cell.set_size_request(ref_px(52),ref_px(52));cell.add(button)
    tray_cells.append((cell,button,glyph,asset))
    tray_row.pack_start(cell,False,False,0)
kb_indicator=Gtk.Button(name='dockBtn',tooltip_text='Keyboard: English / Urdu Phonetic (Alt+Shift)')
kb_label=Gtk.Label(label='UR' if ui.options.get('keyboard')=='urd-phonetic' else 'EN')
kb_indicator.add(kb_label);kb_indicator.set_size_request(ref_px(52),ref_px(52))
kb_indicator.set_halign(Gtk.Align.CENTER);kb_indicator.set_valign(Gtk.Align.CENTER)
def set_keyboard(urdu):
    kb_label.set_text('UR' if urdu else 'EN')
    ui.change('keyboard','urd-phonetic' if urdu else 'us')
    launch('setxkbmap','-layout','pk,us' if urdu else 'us,pk','-variant','urd-phonetic,' if urdu else ',urd-phonetic','-option','grp:alt_shift_toggle')
def toggle_keyboard(*_):
    # EN click par popup khulay (pehle seedha toggle hota tha,
    # user ko laga kuch huwa hi nahi): dono layout wazeh chunao.
    menu=Gtk.Menu()
    for label,urdu in (('English (EN)',False),('Urdu Phonetic (UR)',True)):
        item=Gtk.CheckMenuItem(label=label)
        item.set_active((kb_label.get_text()=='UR')==urdu)
        item.connect('activate',lambda _i,u=urdu:set_keyboard(u))
        menu.append(item)
    menu.show_all()
    menu.popup_at_widget(kb_indicator,Gdk.Gravity.NORTH,Gdk.Gravity.SOUTH,None)
kb_indicator.connect('clicked',toggle_keyboard)
tray_row.pack_start(kb_indicator,False,False,0)
# Quick tray actions: clipboard and notification center.
tray_extra_buttons=[]
for _tip,_glyph,_fn in (
    ('Clipboard','clipboard','open_clipboard'),
    ('Notifications','notifications-disabled','open_notification_center')):
    # open_clipboard/open_notification_center abhi defined nahi hain
    # (neeche aatay hain): naam rakho, click par globals se uthao,
    # warna shell load hotay hi NameError.
    _button=Gtk.Button(name='dockBtn',tooltip_text=_tip)
    _button.set_size_request(ref_px(52),ref_px(52));_button.set_halign(Gtk.Align.CENTER);_button.set_valign(Gtk.Align.CENTER)
    _button.add(ui.symbol(_glyph,ref_px(24)))
    _button.connect('clicked',lambda _b,n=_fn:globals()[n]())
    tray_extra_buttons.append(_button)
    tray_row.pack_start(_button,False,False,0)
# Windows-style live clock and date, compact and fixed in the right tray.
taskbar_clock=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=0,
                      valign=Gtk.Align.CENTER,halign=Gtk.Align.END,
                      margin_start=ref_px(8),margin_end=ref_px(4))
taskbar_time=Gtk.Label(name='taskbarTime',xalign=1)
taskbar_date=Gtk.Label(name='taskbarDate',xalign=1)
taskbar_clock.add(taskbar_time);taskbar_clock.add(taskbar_date)
try:
    if rect.width<=960:
        taskbar_date.set_visible(False)
        taskbar_clock.set_margin_start(ref_px(4))
except Exception:
    pass
clock_event=Gtk.EventBox();clock_event.add(taskbar_clock);clock_event.set_visible_window(False)
tray_row.pack_start(clock_event,False,False,0)
def month_grid(today):
    """Month view as equal-size cells. Gtk.Calendar right-aligns its
    digits and gives no way to centre them, so the cells are labels."""
    import calendar as month_calendar
    weeks_of=month_calendar.Calendar(firstweekday=6).monthdatescalendar  # Sunday first
    outer=Gtk.Box(name='monthView',orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(6))
    head=Gtk.Box(spacing=ref_px(6))
    title=Gtk.Label(name='monthTitle',hexpand=True,xalign=.5)
    back=Gtk.Button(label='‹',name='monthNav');forward=Gtk.Button(label='›',name='monthNav')
    back.get_accessible().set_name('Previous month')
    forward.get_accessible().set_name('Next month')
    today_btn=Gtk.Button(label='Today',name='monthNav')
    def _go_today(_b):
        shown[0],shown[1]=today.year,today.month;fill()
    today_btn.connect('clicked',_go_today)
    head.add(back);head.add(title);head.add(today_btn);head.add(forward);outer.add(head)
    grid=Gtk.Grid(column_homogeneous=True,row_homogeneous=True)
    outer.add(grid)
    shown=[today.year,today.month]
    def cell(text,name,column,row):
        label=Gtk.Label(label=text,name=name,xalign=.5,yalign=.5,
                        halign=Gtk.Align.FILL,valign=Gtk.Align.FILL)
        label.set_size_request(ref_px(36),ref_px(32))
        grid.attach(label,column,row,1,1)
    def fill():
        year,month=shown
        for child in grid.get_children():child.destroy()
        title.set_text(datetime.date(year,month,1).strftime('%B %Y'))
        cell('Wk','monthHead',0,0)
        for column,day in enumerate(('Sun','Mon','Tue','Wed','Thu','Fri','Sat'),1):
            cell(day,'monthHead',column,0)
        for row,week in enumerate(weeks_of(year,month),1):
            # ISO week of that row's Monday.
            cell(str(week[1].isocalendar()[1]),'monthWeek',0,row)
            for column,day in enumerate(week,1):
                name=('monthToday' if day==today else
                      'monthDay' if day.month==month else 'monthOther')
                cell(str(day.day),name,column,row)
        grid.show_all()
    def step(_button,delta):
        index=shown[0]*12+shown[1]-1+delta
        shown[0],shown[1]=index//12,index%12+1
        fill()
    back.connect('clicked',step,-1);forward.connect('clicked',step,1)
    fill()
    return outer
def calendar_popup(_widget=None,_event=None):
    """Taskbar clock par click: calendar popup (defect 13 essentials).
    make_popup ka toggle hi close hai — dobara click band karta hai."""
    now=datetime.datetime.now(_display_zone())
    made=make_popup(taskbar_clock,now.strftime('%A, %d %B %Y'),380)
    if not made:return True
    w,box=made
    box.add(month_grid(now.date()))
    offset=now.strftime('%z')
    pretty=('UTC'+offset[:3]+':'+offset[3:]) if offset else ''
    box.add(Gtk.Label(
        label='%s  ·  %s'%(now.strftime('%H:%M' if ui.options.get('clock_24h') else '%I:%M %p'),pretty),
        name='muted',xalign=0))
    w.show_all();w.present()
    return True
clock_event.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
clock_event.connect('button-press-event',calendar_popup)
# Windows jaisa show-desktop button: taskbar ke bilkul right
# kinare par patli patti. Click par saari windows minimize
# (desktop), dobara click par wapas. Hover peek nahi hai --
# Win11 ki tarah sirf click, taake leave-restore race na ho
# (build 182 peek leave par restore nahi huwa tha).
show_desktop_button=Gtk.Button(name='showDesktopBtn')
show_desktop_button.set_size_request(ref_px(12),-1)
show_desktop_button.set_valign(Gtk.Align.FILL)
show_desktop_button.set_margin_start(ref_px(6))
show_desktop_button.get_accessible().set_name('Show desktop')
show_desktop_button.connect(
    'clicked',lambda _b:globals()['show_desktop_click']())
tray_row.pack_start(show_desktop_button,False,False,0)
def update_taskbar_clock():
    # Minute-precision text: har second set_text dock label ko
    # invalidate karke picom se glass blur dobara karwata tha.
    # Sirf asal tabdeeli par likho; 1s timer sirf format/timezone
    # tabdeeli ko foran pakarne ke liye hai, redraw ke liye nahi.
    now=datetime.datetime.now(_display_zone())
    text=now.strftime('%H:%M' if ui.options.get('clock_24h') else '%I:%M %p')
    if taskbar_time.get_text()!=text:
        taskbar_time.set_text(text)
    date=now.strftime('%d %b %Y')
    if taskbar_date.get_text()!=date:
        taskbar_date.set_text(date)
    return True
update_taskbar_clock()
def _schedule_taskbar_clock():
    # Minute-precision text: har second jagna bekaar hai.  Agli
    # minute boundary (+1s) par aik dafa, phir har 60s.
    now=datetime.datetime.now(_display_zone())
    GLib.timeout_add_seconds(61-now.second,
                             lambda:(update_taskbar_clock(),
                                     GLib.timeout_add_seconds(
                                         60,update_taskbar_clock),
                                     False)[2])
_schedule_taskbar_clock()
# Refresh tray tooltips/status without recreating widgets.
def refresh_tray_status():
    for asset in ('wifi','volume','switches'):
        button=tray_buttons.get(asset)
        if button is not None:
            text=control_tooltip(asset)
            if button.get_tooltip_text()!=text:
                button.set_tooltip_text(text)
    return True
# control_tooltip nmcli/amixer chalata hai: 30s ki jagah 60s kaafi.
GLib.timeout_add_seconds(60,refresh_tray_status)

_weather_failures=[0]
def _weather_log(message):
    try:
        log=Path.home()/'.cache/sadique/weather.log'
        log.parent.mkdir(parents=True,exist_ok=True)
        stamp=datetime.datetime.now().isoformat(timespec='seconds')
        with log.open('a') as fh:fh.write(stamp+' '+message+'\n')
    except OSError:pass
def weather():
    def fetch():
        global forecast
        url='https://api.open-meteo.com/v1/forecast?latitude=30.81&longitude=73.45&current=temperature_2m,apparent_temperature,weather_code,is_day,cloud_cover,visibility,precipitation,snowfall,relative_humidity_2m,wind_speed_10m,wind_direction_10m&hourly=temperature_2m,precipitation_probability&daily=temperature_2m_max,temperature_2m_min,sunrise,sunset&timezone=Asia%2FKarachi&forecast_days=2'
        try:
            req=urllib.request.Request(url,headers={'User-Agent':'SadiqueOS/1.0'})
            with urllib.request.urlopen(req,timeout=10) as response:
                data=json.load(response)
            data['current']['temperature_2m']
            try:
                air_url='https://air-quality-api.open-meteo.com/v1/air-quality?latitude=30.81&longitude=73.45&current=pm2_5,pm10,us_aqi,european_aqi&timezone=Asia%2FKarachi'
                areq=urllib.request.Request(air_url,headers={'User-Agent':'SadiqueOS/1.0'})
                with urllib.request.urlopen(areq,timeout=10) as response:
                    data['air']=json.load(response).get('current',{})
            except (OSError,ValueError,KeyError,TypeError):
                data['air']={}
            forecast=data
            _weather_failures[0]=0
            _weather_log('ok '+str(data.get('current',{}).get('temperature_2m')))
            GLib.idle_add(lambda:(desktop_weather.refresh_weather(),
                                  fit_desktop_weather_width(),False)[2])

        except (OSError,ValueError,KeyError,TypeError) as exc:
            # Dusra source: open-meteo kabhi VM network par nahi khulta
            # halanke Browser online hota hai. wttr.in se wahi card bharo.
            try:
                wreq=urllib.request.Request('https://wttr.in/Okara?format=j1',headers={'User-Agent':'curl/8'})
                with urllib.request.urlopen(wreq,timeout=10) as response:
                    wdata=json.load(response)
                cur=wdata['current_condition'][0];today=wdata['weather'][0]
                code=int(cur.get('weatherCode',113))
                forecast={'current':{'temperature_2m':float(cur['temp_C']),
                    'apparent_temperature':float(cur['FeelsLikeC']),
                    'weather_code':0 if code==113 else 2 if code in (116,119,122) else 61,
                    'is_day':1 if 6<=datetime.datetime.now(zone).hour<18 else 0,
                    'cloud_cover':float(cur.get('cloudcover',0)),
                    'visibility':float(cur.get('visibility',10))*1000,
                    'relative_humidity_2m':float(cur['humidity']),
                    'wind_speed_10m':float(cur['windspeedKmph']),
                    'wind_direction_10m':float(cur.get('winddirDegree',0)),
                    'time':datetime.datetime.now(zone).strftime('%Y-%m-%dT%H:%M')},
                    'air':{},'daily':{'time':[today['date']],
                    'temperature_2m_max':[float(today['maxtempC'])],
                    'temperature_2m_min':[float(today['mintempC'])],
                    'sunrise':[today['date']+'T'+today['astronomy'][0]['sunrise']],
                    'sunset':[today['date']+'T'+today['astronomy'][0]['sunset']]},
                    'hourly':{'time':[],'temperature_2m':[],'precipitation_probability':[]}}
                _weather_failures[0]=0
                _weather_log('ok wttr fallback')
                GLib.idle_add(lambda:(desktop_weather.refresh_weather(),False)[1])
                return
            except Exception as exc2:
                _weather_log('wttr fallback fail %r'%exc2)
            # Khamoshi se nigalna band: wajah timestamp ke saath log,
            # retry main thread se backoff par (20s, 60s, 180s, phir
            # 600s cap) — pehle worker thread timer + 30min cadence
            # ki wajah se QEMU mein hamesha Offline raha. Agar VM
            # mein bahar ka network hi na ho to log yahi saboot hai:
            # har retry ki wajah (DNS/timeout/HTTP) yahan likhi jati
            # hai, card sirf tabhi Offline dikhata hai jab forecast
            # sach mein na aya ho.
            _weather_failures[0]+=1
            _weather_log('fail #%d %r'%(_weather_failures[0],exc))
            delay=(5,15,45,120)[min(_weather_failures[0]-1,3)]
            GLib.idle_add(lambda d=delay:(GLib.timeout_add_seconds(d,retry),False)[1])
    threading.Thread(target=fetch,daemon=True).start()
    return True
def retry():
    if forecast is None:
        weather()
    return False
glass=Gtk.CssProvider()
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),glass,710)
entry_dock_offset=[0]  # entry animation + dock hide/reveal slide offset
entry_running=[False]
dock_slide={'src':None,'target':None}
def _dock_hidden_offset():
    height=dock.get_size()[1]
    if height<10:height=ref_px(60)
    return height+ref_px(dock_bottom_margin)+ref_px(24)
def dock_slide_to(show,done=None):
    # Dock hide/reveal 320ms slow ease-in-out: slide + fade + halka
    # icon scale (0.94<->1) + glow.  Visibility sirf state change par.
    if entry_running[0]:
        if show and not dock.get_visible():dock.show_all();position()
        return False
    if dock_slide['target'] is bool(show) and dock_slide['src']:
        return False  # wahi animation pehle se chal rahi hai
    if dock_slide['target'] is not None and dock_slide['target'] is not bool(show) and dock_slide['src']:
        try:GLib.source_remove(dock_slide['src'])
        except Exception:pass
        dock_slide['src']=None
    if show and dock.get_visible() and entry_dock_offset[0]==0 \
            and dock.get_opacity()>=1:
        dock_slide['target']=True
        if done:done()
        return False
    if not show and not dock.get_visible():
        dock_slide['target']=False
        if done:done()
        return False
    if dock_slide['src']:
        GLib.source_remove(dock_slide['src']);dock_slide['src']=None
    dock_slide['target']=bool(show)
    target_offset=0 if show else _dock_hidden_offset()
    target_opacity=1.0 if show else 0.0
    if show and not dock.get_visible():
        entry_dock_offset[0]=_dock_hidden_offset()
        dock.set_opacity(0);dock.show_all()
    start_offset=entry_dock_offset[0];start_opacity=dock.get_opacity()
    # Halka scale: icons 94% se 100% (reveal) / 100% se 94% (hide).
    try:
        dock_animate_sizes([round(e['base']*(1.0 if show else 0.94))
                            for e in dock_anim],DOCK_SLIDE_MS,
                           [0]*len(dock_anim),[0]*len(dock_anim))
    except Exception:
        pass
    dock.get_style_context().add_class('dockGlow')
    if not ui.options.get('motion',True) or not ui.options.get('effects',True):
        entry_dock_offset[0]=target_offset;position()
        dock.set_opacity(target_opacity)
        dock.get_style_context().remove_class('dockGlow')
        dock_slide['src']=None
        if not show:dock.hide()
        if done:done()
        return True
    import time as _time
    started=_time.monotonic()
    def ease_in_out(t):
        t=max(0.0,min(1.0,t))
        return 4*t**3 if t<.5 else 1-((-2*t+2)**3)/2
    def tick():
        t=min(1.0,(_time.monotonic()-started)*1000/DOCK_SLIDE_MS)
        e=ease_in_out(t)
        entry_dock_offset[0]=round(start_offset+(target_offset-start_offset)*e)
        dock.set_opacity(start_opacity+(target_opacity-start_opacity)*e)
        position()
        if t<1:return True
        entry_dock_offset[0]=target_offset;position()
        dock.set_opacity(target_opacity)
        dock.get_style_context().remove_class('dockGlow')
        dock_slide['src']=None
        if not show:dock.hide()
        if done:done()
        return False
    dock_slide['src']=GLib.timeout_add(16,tick)
    return True
def position(*_):
    _taskbar_h=ref_px(taskbar_height_ref())
    width=rect.width
    # Full-width fixed taskbar spanning the workarea.
    dock.resize(width,_taskbar_h+ref_px(DOCK_HEADROOM))
    # Glass height = taskbar height, always: without this lock the
    # window requisition (content) could allocate taller than the
    # slot position() computed and the bottom/icon row was cut by
    # the screen edge after install (run 223, defect 11).
    if dock_glass.get_size_request()[1]!=_taskbar_h:
        dock_glass.set_size_request(-1,_taskbar_h)
    # Bottom follows the ACTUAL allocated window height, not only
    # the planned one, so the glass bottom + running dot always sit
    # fully on screen at whatever resolution is current now.
    _actual_h=dock.get_size()[1]
    _slot_h=_actual_h if _actual_h>=10 else _taskbar_h+ref_px(DOCK_HEADROOM)
    dock.move(rect.x,
              rect.y+rect.height-_slot_h-ref_px(dock_bottom_margin)
              +entry_dock_offset[0])
    dock_glass.set_margin_top(ref_px(DOCK_HEADROOM))
    dock_glass.set_margin_start(0);dock_glass.set_margin_end(0)
    if dock_glass.get_size_request()[0]!=rect.width:
        dock_glass.set_size_request(rect.width,_taskbar_h)
    # Left spacer tray jitna: app group (S icon समेत) asal centre par.
    try:
        _tray_w=tray_row.get_allocation().width
        if _tray_w>10 and abs(left_spacer.get_size_request()[0]-_tray_w)>2:
            left_spacer.set_size_request(_tray_w,-1)
    except Exception:
        pass
    dock_strut()
# No round_edges(dock): it paints the window background, which would
# fill the transparent magnification headroom with glass.
dock.connect('size-allocate',position)
def _relayout_for_current_monitor(*_):
    """Resolution/monitor change ke baad poori desktop geometry nayi
    screen ke hisab se dobara banao (run 223 defect 11: taskbar
    start-resolution par atka rehti thi aur install ke baad neeche
    kati nazar aati thi). rect global yahan update hota hai; px/
    ref_px isi ko parhtay hain, is liye sizes bhi naye scale par
    dobara lagtay hain."""
    global rect
    try:
        new=Gdk.Display.get_default().get_monitor(0).get_geometry()
    except Exception:
        return False
    if (new.x,new.y,new.width,new.height)==(rect.x,rect.y,rect.width,rect.height):
        position()
        return False
    rect=new
    try:
        desk.resize(rect.width,rect.height)
        desk.move(rect.x,rect.y)
    except Exception:
        pass
    wallpaper()
    # Fixed children ki nayi ghar-jagah (scaled positions).
    for widget,x,y in _brand_clock_homes()+[(desktop_weather,ref_px(37),ref_px(205))]:
        try:fixed.move(widget,x,y)
        except Exception:pass
    fit_desktop_weather_width()
    if install_icon is not None:
        try:fixed.move(install_icon,ref_px(24),ref_px(24))
        except Exception:pass
    for i,button in enumerate(desktop_icon_buttons):
        # Column order sorted state ke saath rakho (sort helper bhi
        # yahi coordinates lagata hai).
        try:fixed.move(button,ref_px(24),_desktop_icon_y(i))
        except Exception:pass
    apply_dock_size(True)
    position()
    refresh_theme(True)
    try:desk.queue_draw();dock.queue_draw()
    except Exception:pass
    return False
try:
    _screen=Gdk.Screen.get_default()
    _screen.connect('monitors-changed',_relayout_for_current_monitor)
    _screen.connect('size-changed',_relayout_for_current_monitor)
except Exception:
    pass
def refresh_theme(force=False):
    before=(ui.options['wallpaper'],ui.options.get('custom_wallpaper',''))
    was_light=desk.get_style_context().has_class('light')
    changed_read=ui.read()
    _alpha_now=ui.glass_alpha()
    _alpha_changed=globals().get('_last_glass_alpha')!=_alpha_now
    globals()['_last_glass_alpha']=_alpha_now
    if changed_read or force or _alpha_changed or was_light!=ui.daylight():
        apply_dock_size()
        if not force:ui.apply()
        if force or before!=(ui.options['wallpaper'],ui.options.get('custom_wallpaper','')) or was_light!=ui.daylight():wallpaper()
        if ui.daylight():dock.get_style_context().add_class('light')
        else:dock.get_style_context().remove_class('light')
        if globals().get('controls'):
            if ui.daylight():controls.get_style_context().add_class('light')
            else:controls.get_style_context().remove_class('light')
        for name,img in dock_icons:
            img.queue_draw()
        # Dock single glass, aik border: dock/launcher/Control/popups
        # sab shared outer glass_alpha (default 0.40), peechay black
        # backing nahi.  Daylight uses the same shared light glass.
        alpha=_alpha('glass_alpha',0.55)
        inner=0.0;entry=0.0
        light=ui.daylight()
        outer_bg=ui.outer_surface(light)
        inner_bg=ui.inner_surface(light)
        entry_bg=ui.entry_surface(light)
        preview_bg=ui.glass_gradient(light,alpha)
        weather_bg=ui.stack_surface(
            'linear-gradient(115deg,rgba(190,240,255,.10),rgba(190,240,255,0) 42%,rgba(120,200,255,.05) 68%,rgba(120,200,255,0))',
            ui.frost_overlay(light,160),inner_bg)
        text='#142651' if light else 'white'
        muted='#435779' if light else '#dceaff'
        border='rgba(120,170,225,.55)' if light else 'rgba(170,248,255,.38)'
        soft_border='rgba(120,170,225,.38)' if light else 'rgba(140,220,255,.35)'
        light_rules=''
        if light:
            light_rules=(
              '#desktop.light, #desktop.light label, #dock.light button '
              '{color:#142651;text-shadow:none;} '
              '#dock.light #tile {background-image:'+inner_bg+
              ';border-color:'+border+';} '
              '#dock.light separator {background:#a9c1e4;} '
              '#panel.light, #panel.light #bar {background-image:'+outer_bg+
              ';color:#142651;border-color:'+border+';} '
              '#panel.light #heading {color:#142651;} '
              '#panel.light button, #panel.light #bar {background-image:'+inner_bg+
              ';color:#142651;border-color:'+soft_border+';} '
              '#panel.light button:checked, #panel.light button#selected '
              '{background-image:linear-gradient(165deg,#35c4ff,#0098ff 42%,#0a5cff 78%,#224aff);'
              'color:white;border-color:rgba(200,250,255,.9);} '
              '#panel.light #weather, #desktop.light #weather {background-image:'+weather_bg+
              ';color:#142651;border-color:'+border+';} '
              '#panel.light #weather label, #desktop.light #weather label '
              '{color:#142651;text-shadow:none;} '
              '#panel.light scale trough {background:#b8cde8;border:1px solid #97b5dc;} '
              '#panel.light scale highlight '
              '{background-image:linear-gradient(180deg,#7ff2ff,#00b7f2 52%,#0066e8);} '
              '#panel.light scale slider '
              '{background:radial-gradient(circle at 35% 28%,#ffffff,#dff6ff 55%,#9fd4f2);'
              'border:1px solid #ffffff;box-shadow:0 1px 6px rgba(50,95,170,.38);} '
              '#panel.light button:disabled, #launcher.light button:disabled {color:#6f7f9e;} '
              '#panel.light #bar label {color:#142651;} '
              '#panel.light #powerBtn, #launcher.light #user, #launcher.light #footerBtn '
              '{background-image:'+inner_bg+';border-color:'+border+';color:#142651;} '
              '#launcher.light #subtle:hover '
              '{background-image:'+inner_bg+';border-color:'+soft_border+';box-shadow:none;} '
            )
        glass.load_from_data((
          '#dock {background:transparent;background-image:none;border:0;box-shadow:none;} '
          '#panel, #commandbar {background-image:'+outer_bg+
          ';border:1px solid '+border+';color:'+text+';} '
          '#launcher {background-image:'+preview_bg+
          ';border:1px solid '+border+';color:'+text+';} '
          '#dockGlass {background-image:'+outer_bg+';border:0;border-top:1px solid '+border+';border-radius:0;color:'+text+';} '
          +light_rules+
          '#dockPreview {background-image:'+preview_bg+
          ';border:1px solid '+border+';} '
          '#desktop, #desktopFixed, #brand, #time, #date '
          '{background:transparent;background-image:none;border:0;box-shadow:none;} '
          '#panel #weather, #desktop #weather {background-image:'+weather_bg+
          ';color:'+text+';border:1px solid '+border+';} '
          '#panel #weather label, #desktop #weather label {color:'+text+';text-shadow:none;} '
          '#weatherDetail {color:'+muted+';} '
          '#weatherHourBox {background-image:'+inner_bg+';border:1px solid '+soft_border+';} '
          '#panel button, #panel #bar, #launcher #filter, #launcher #footerBtn, '
          '#launcher #user, #commandbar #cmdTile, #launcher #recentApp '
          '{background-image:'+inner_bg+';color:'+text+';border:1px solid '+soft_border+';} '
          '#launcher entry, #commandbar entry {background-image:'+entry_bg+
          ';color:'+text+';border:1px solid '+border+';} '
          '#launcher #hint, #commandbar #cmdSub {color:'+muted+';} '
          '#installIcon {background-image:'+inner_bg+';border:1px solid '+border+';} '
          '#installIcon label {color:'+text+';text-shadow:none;} '
          '#desktopIcon {background-image:'+inner_bg+';border:1px solid '+border+';} '
          '#desktopIcon label {color:'+text+';text-shadow:none;}'
          ).encode())
        preview_style.load_from_data(_preview_css().encode())
    return True
apply_dock_size(True)
refresh_theme(True)
apply_dock_size()
dock.show_all()
position()
def entry_animation():
    """Login entry, Nava-inspired but SadiqueOS's own: wallpaper
    fade/drift, name+clock+date slide down, weather card rises, dock
    slides up with icons staggering in, tray last.  ~1.1s ease-out.
    Reduce Motion or effects off: everything is already in place, so
    nothing moves.  Runs once when the shell starts (login); app
    launches never replay it."""
    if not ui.options.get('motion',True) or not ui.options.get('effects',True):
        return
    entry_running[0]=True
    import time as _time
    homes=_brand_clock_homes()
    # Wallpaper: slightly oversized, drifting to rest = gentle zoom-out.
    zoom=None
    current=wallpaper_image.get_pixbuf()
    if current is not None:
        zoom=current.scale_simple(round(rect.width*1.04),
                                  round(rect.height*1.04),2)
        wallpaper_image.set_from_pixbuf(zoom)
    # Wallpaper poori opacity par rehta hai (sirf drift/zoom): fade
    # karne se peechay black backing dikhta tha.  Desktop transparent hai.
    wallpaper_image.set_opacity(1)
    for widget,_,_ in homes:widget.set_opacity(0)
    for widget in desktop_icon_buttons:widget.set_opacity(0)
    if install_icon is not None:install_icon.set_opacity(0)
    icons=list(dock_buttons.values())
    tray=[c for c in tray_row.get_children()]
    for widget in icons+tray:widget.set_opacity(0)
    dock_icon_layer.set_opacity(0)
    dock.set_opacity(0)
    # Offset sirf 36: 90 par glass ka sliver pehle ata tha aur icons
    # screen ke neeche cut thay (khaali bar).  36 par poora glass +
    # icons ikathay neeche se uthte nazar ate hain.
    entry_dock_offset[0]=ref_px(36);position()
    # Clock pehle tick par start: entry_animation() Gtk.main se pehle
    # chalti hai, aur slow startup/main-loop starvation par purana
    # timestamp animation ko darmiyan se jump/freeze kar deta tha
    # (faint dock, weather ghayab wali preview frames).
    started=[None]
    def ease(t):return 1-(1-max(0.0,min(1.0,t)))**3
    def phase(elapsed,delay,duration):
        return ease((elapsed-delay)/duration)
    def tick():
        if started[0] is None:started[0]=_time.monotonic()
        elapsed=(_time.monotonic()-started[0])*1000
        w=phase(elapsed,0,700)
        wallpaper_image.set_opacity(1)
        if zoom is not None:
            fixed.move(wallpaper_image,
                       round(-(zoom.get_width()-rect.width)*w),
                       round(-(zoom.get_height()-rect.height)*w))
        for (widget,x,y),delay,dy in [(homes[0],0,24),(homes[1],40,24),
                                      (homes[2],80,18)]:
            t=phase(elapsed,delay,500)
            widget.set_opacity(t)
            fixed.move(widget,x,y+round(px(dy)*(1-t)))
        # Glass and icons rise TOGETHER: the old timing faded the
        # empty glass bar in at 250ms and the icons at 450ms+, so a
        # faint empty dock bar sat on screen first (run 131).
        # Glass, icon layer aur buttons aik hi phase par: pehle glass
        # border/shadow icons se aage nikal kar khaali faint bar
        # dikhata tha (run 134). Buttons ka stagger bohat halka hai.
        d=phase(elapsed,60,440)
        dock.set_opacity(d)
        entry_dock_offset[0]=round(ref_px(36)*(1-d));position()
        dock_icon_layer.set_opacity(d)
        for i,widget in enumerate(icons):
            widget.set_opacity(phase(elapsed,60+i*14,440))
        for i,widget in enumerate(tray):
            widget.set_opacity(phase(elapsed,60+i*14,440))
        if install_icon is not None:
            install_icon.set_opacity(phase(elapsed,200,450))
        for i,widget in enumerate(desktop_icon_buttons):
            widget.set_opacity(phase(elapsed,180+i*55,460))
        # Bina compositor ke (VM/Xvfb) dock window move honay par
        # peechay icon trails reh jate thay aur dock neeche cut
        # lagta tha: desktop ke woh hisse dobara paint karo jahan
        # branding/weather aur dock harkat kar rahe hain.  Picom
        # honay par yeh sirf wahi band repaint karta hai.
        if not Gdk.Screen.get_default().is_composited():
            desk.queue_draw_area(0,0,ref_px(760),ref_px(460))
            desk.queue_draw_area(rect.width-ref_px(190),0,
                                 ref_px(190),ref_px(640))
            desk.queue_draw_area(0,rect.height-ref_px(280),
                                 rect.width,ref_px(280))
        if elapsed<1250:
            return True
        # Exact final state, no leftover offset/opacity.
        if current is not None:
            wallpaper_image.set_from_pixbuf(current)
        fixed.move(wallpaper_image,0,0);wallpaper_image.set_opacity(1)
        # Zoom pixbuf desk window ko screen se bara kar deta tha
        # (1997x1123 on 1920x1080) aur woh wapas chhota nahi hota
        # tha: show-desktop snapshot mein right safed aur neeche
        # kaali patti aa jati thi (user correction 2026-12-27).
        desk.resize(rect.width,rect.height);desk.move(rect.x,rect.y)
        for widget,x,y in homes:
            fixed.move(widget,x,y);widget.set_opacity(1)
        entry_dock_offset[0]=0;position();dock.set_opacity(1)
        dock_icon_layer.set_opacity(1)
        for widget in icons+tray:widget.set_opacity(1)
        if install_icon is not None:install_icon.set_opacity(1)
        for widget in desktop_icon_buttons:widget.set_opacity(1)
        dock_animate_sizes([e['base'] for e in dock_anim],1,
                           [0]*len(dock_anim),[0]*len(dock_anim))
        entry_running[0]=False
        desk.queue_draw();dock.queue_draw()
        return False
    GLib.timeout_add(16,tick)
entry_animation()
_desktop_covered=[None]
_desktop_icons_shown=[bool(ui.options.get('desktop_icons',True))]  # Settings + right-click, saved
def sync_desktop():
    ui.read()  # Desktop weather toggle applies at once, not in 2s
    active=Gdk.Screen.get_default().get_active_window()
    # POPUP WIDGET FIX: 'popup' (Wi-Fi/Volume/Power make_popup wala)
    # shell-windows mein shamil hai, warna us ke khulne par branding/
    # clock/date/weather hide ho jate thay.
    own=(desk,dock,launcher,controls,preview,popup,switcher_win,shot_win,
         globals().get('annotate_win'),
         globals().get('_clipboard_history_w'),
         globals().get('notification_center_win'),
         globals().get('commandbar_win'),globals().get('show_desktop_hotspot'))
    shell_open=_shell_popup_open() or any(
        win is not None and win.get_visible()
        for win in (preview,switcher_win,shot_win))
    if globals().get('show_desktop_peeking') or shell_open:
        working=False
    elif active:
        working=all(not w or active!=w.get_window() for w in own)
    else:
        working=any(w.get_visible() and w not in own and w.get_window_type()==Gtk.WindowType.TOPLEVEL for w in Gtk.Window.list_toplevels())
    # Branding/time/weather chhoti app ke peeche fixed rehte hain
    # (user correction), lekin maximized/fullscreen app ke peeche
    # nazar nahi anay chahiyein: glass alpha 0.40 par safed time/
    # weather saaf parha jata tha aur app text se takrata tha
    # (user glass check 2026-12-27).  Peek/minimize overlay ke
    # dauran desktop snapshot mein woh chahiyein, is liye overlay
    # maujood ho to visible rakho.  Focus mode apna toggle hai.
    overlay=bool(globals().get('_show_desktop_capturing')
                 or globals().get('show_desktop_peeking')
                 or globals().get('show_desktop_peek_overlay') is not None
                 or globals().get('show_desktop_min_overlay') is not None)
    # Branding rect overlap: bari normal app clock/weather ke oopar
    # aye to widgets hide, warna choti app ke peechay fixed rahen
    # (user correction + run 207 glass takrana).
    # Aik hi EWMH scan: pehle list_windows() ke baad dock_obstructed()
    # doosra poora client-list scan har 500ms chalata tha. Maximized/
    # fullscreen bhi isi list se hai; overlay par scan bilkul nahi.
    overlap=False
    if not overlay:
        try:
            current=_current_desktop()
            for info in list_windows():
                if info.get('minimized'):continue
                if current is not None and info.get('desktop') not in (current,0xFFFFFFFF):
                    continue
                if info.get('fullscreen') or info.get('maximized'):
                    overlap=True;break
                geo=info.get('geometry')
                if not geo:continue
                # Foreign window position (0,0) deta hai, size sahi
                # hai: bari app (width>700 ref) branding lazmi
                # cover karti hai, choti app ke peechay branding rahe.
                if geo[2]>ref_px(700) and geo[3]>ref_px(400):
                    overlap=True;break
        except Exception:
            overlap=False
    covered=overlap and not overlay
    set_visible_if_changed(brand,not covered)
    launcher_open=bool(globals().get('launcher') is not None
                       and globals()['launcher'].get_visible())
    for item in (clock,today):
        set_visible_if_changed(item,not covered and not launcher_open
                               and not active_modes[1])
    set_visible_if_changed(desktop_weather,False)  # desktop weather removed
    if install_icon is not None:
        set_visible_if_changed(install_icon,not covered)
    icon_px=ref_px(max(44,min(84,int(ui.options.get('desktop_icon_size',62)))))
    for widget in desktop_icon_buttons:
        if getattr(widget,'_sadique_icon_px',None)!=icon_px:
            widget._sadique_icon_px=icon_px
            try:widget._sadique_glyph.set_from_pixbuf(ui.centered_pix(widget._sadique_art,icon_px))
            except Exception:pass
            cell_px=icon_px+ref_px(56);widget.set_size_request(cell_px,cell_px)
        set_visible_if_changed(widget,not covered
                               and ui.options.get('desktop_icons',True))
    # Dead desktop capture hata diya: cache kahin parha hi nahi jata
    # tha, lekin har 5s full-screen XGetImage + bina compositor
    # redirect/expose desktop ka damage kharab kar deta tha --
    # Launcher band honay ke baad weather aadha kata aur icons
    # ghayab reh jate thay (run 207), aur CPU bhi yahi khata tha.
    # Transition par zabardasti widget repaint nahi (user
    # 2027-01-02): panel khulay ya band ho, widget ki value wahi
    # rehti hai.  Visibility sirf asal covered state par badalti
    # hai (set_visible_if_changed oopar), aur expose huwa hissa
    # GTK khud sirf utna hi repaint karta hai jitna damaged hai.
    # Poora widget queue_draw flicker + load tha, faida koi nahi.
    _desktop_covered[0]=(covered,shell_open)
    return True
# 750ms ki jagah 1s: covered state itni jaldi nahi badalti, scan
# ka load kam.  list_windows cache bhi isi ke saath hai.
GLib.timeout_add(1000,sync_desktop)
# Safety net sirf hai (taskbar hamesha show): 250ms ki jagah 1s.
GLib.timeout_add(1000,dock_autohide)
night_schedule_check()
GLib.timeout_add_seconds(60,night_schedule_check)
GLib.timeout_add_seconds(2,refresh_theme)
GLib.timeout_add_seconds(1,lambda:(weather(),False)[1])
GLib.timeout_add_seconds(1800,weather)
import signal
def open_menu():
    menu()
    return True
def open_controls():
    control(None)
    return True
GLib.unix_signal_add(GLib.PRIORITY_DEFAULT,signal.SIGUSR1,open_menu)
GLib.unix_signal_add(GLib.PRIORITY_DEFAULT,signal.SIGUSR2,open_controls)
# SIGUSR1/SIGUSR2 are taken (menu/control), so the switchers and screenshot
# use real-time signals, sent by the Openbox keybinds in linux/session:
#   RTMIN+1 Alt+Tab app switcher      RTMIN+4 Alt+Shift+Tab (reverse)
#   RTMIN+2 Super+Tab workspaces      RTMIN+5 Super+Shift+Tab (reverse)
#   RTMIN+3 Print screenshot
#   RTMIN+6 Super+Space command bar   RTMIN+7 Super+T tile windows
#   RTMIN+8 clipboard history         RTMIN+9 notification center
if hasattr(signal,'SIGRTMIN'):
    # GLib.unix_signal_add rejects real-time signals, leaving the default
    # action (terminate): Alt+Tab killed the whole shell.  Python's own
    # handler queues the work onto the GTK loop instead.
    def _on_rt(offset,action):
        def run():
            action()
            return False
        signal.signal(signal.SIGRTMIN+offset,lambda *_:GLib.idle_add(run))
    _on_rt(1,lambda:open_switcher('app',1))
    _on_rt(2,lambda:open_switcher('workspace',1))
    _on_rt(3,take_screenshot)
    _on_rt(4,lambda:open_switcher('app',-1))
    _on_rt(5,lambda:open_switcher('workspace',-1))
    _on_rt(6,open_commandbar)
    _on_rt(7,tile_windows)
    _on_rt(8,lambda:open_clipboard())
    _on_rt(9,lambda:open_notification_center())
# --- Show Desktop corner: hover peek, click minimize-all/restore ---------
# Build 164 tak snapshot-overlay tareeqa VM mein har dafa gira:
# overlay shape ka dock-hole picom GLX mein asar nahi karta tha,
# minimized frame mein dock 0/9, weather kata huwa, ghost kinare.
# Ab asal minimize-all hai: windows asal iconify hoti hain, desktop
# aur dock asal hain (icons click bhi hotay hain), restore asal
# deiconify hai.  Koi overlay, koi snapshot, koi shape race nahi.
# Genie conceal wala purana rasta (142-146) istemal nahi hota --
# sirf saadi iconify, jo Openbox geometry/maximized mehfooz rakhta hai.
show_desktop_peeking=False
show_desktop_timer=0
show_desktop_saved=[]       # click-minimize wali windows (restore ke liye)
show_desktop_peek_saved=[]  # peek wali windows (alag, restore list na bigray)
show_desktop_peek_overlay=None  # purana overlay, ab hamesha None
show_desktop_min_overlay=None   # purana overlay, ab hamesha None
show_desktop_active=0
show_desktop_busy=False
show_desktop_suppress_peek=False  # click ke baad pointer corner se hatnay tak
show_desktop_capturing=False
show_desktop_abort_peek=False

def _show_desktop_visible_windows():
    current=_current_desktop()
    return [dict(info) for info in list_windows()
            if not info['minimized']
            and (current is None or info['desktop'] in (current,0xFFFFFFFF))]
def _iconify_window(xid):
    win=foreign_window(xid)
    if win is not None and hasattr(win,'iconify'):
        try:
            win.iconify();return True
        except Exception:
            pass
    if shutil.which('wmctrl'):
        return subprocess.run(['wmctrl','-i','-r',hex(xid),'-b','add,hidden'],
                              timeout=3).returncode==0
    if shutil.which('xdotool'):
        return subprocess.run(['xdotool','windowminimize',str(xid)],
                              timeout=3).returncode==0
    return False
def _iconify_all(infos):
    # Oopar wali pehle: focus har dafa agli window ko jata hai,
    # aakhir mein desktop reh jata hai, darmiyan mein koi window
    # dobara raise nahi hoti.
    for info in infos:
        _iconify_window(info['xid'])
def _deiconify_window(xid):
    # Asal deiconify WM karta hai _NET_ACTIVE_WINDOW par; xdotool
    # windowmap iconified window par Openbox mein asar nahi karta
    # (local proof).  App ka genie restore phir khud chalta hai.
    if send_client_message(xid,'_NET_ACTIVE_WINDOW',
                           [2,server_time(),active_xid(),0,0]):
        return True
    if shutil.which('wmctrl'):
        return subprocess.run(['wmctrl','-i','-a',hex(xid)],
                              timeout=3).returncode==0
    return False
def _restore_all(infos,active=0):
    # Neeche wali pehle activate karo taake stacking waisi ki
    # waisi wapas aye; jo window pehle active thi woh sab se
    # aakhir mein, focus usi ko mile.
    ordered=[info for info in reversed(infos) if info['xid']!=active]
    if active:
        ordered+= [info for info in infos if info['xid']==active]
    for info in ordered:
        # Sirf _NET_ACTIVE_WINDOW iconified window ko Openbox mein
        # hamesha deiconify nahi karta (local proof: restore white
        # 0 raha).  Pehle map request (show), phir activate.
        _deiconify_window(info['xid'])
    def verify():
        # Aik dafa aur: jo ab bhi hidden hai usay dobara activate
        # karo (WM kabhi pehli request gira deta hai).  Non-maximized
        # window ki save ki hui geometry bhi wapas lagao, warna
        # restore par page kata/khiska rehta tha (run 207).
        hidden=atom_id('_NET_WM_STATE_HIDDEN')
        for info in ordered:
            if hidden in window_states(info['xid']):
                _deiconify_window(info['xid'])
            geo=info.get('geometry')
            if geo and not info.get('maximized'):
                try:
                    move_resize_window(info['xid'],geo)
                except Exception:
                    pass
        return False
    GLib.timeout_add(350,verify)
def _force_dock_visible():
    # Show-desktop minimized/peek mein dock lazmi nazar aye.
    # Build 166: peek par dock 9/9 tha (hover dwell mein autohide
    # poll ko waqt mila), lekin click-minimize par dock slide-down
    # haalat mein atka raha (frame mein sirf oopar wali patti,
    # icons 0/9): maximized Writer ke fresh-obstruction slide-down
    # ke baad iconify huwa aur slide-up VM mein 1.2s ke andar
    # mukammal nahi huwa.  Yahan slide ka intezaar nahi: animation
    # cancel, offset/opacity foran final, dock raise.
    global dock_overlay
    if dock_slide['src']:
        GLib.source_remove(dock_slide['src']);dock_slide['src']=None
    dock_slide['target']=True
    dock_overlay=False;dock_revealed[0]=False
    dock_obstruct_key[0]=None;dock_reveal_armed[0]=True
    entry_dock_offset[0]=0
    dock.set_keep_below(False);dock.set_keep_above(True)
    if not dock.get_visible():dock.show_all()
    dock.set_opacity(1);position()
    win=dock.get_window()
    if win:win.raise_()
    # Build 135 (aakhri green) mein minimize ke baad dock.present()
    # aur desk.present() tha; baad walay overlay/slide raston mein
    # ye gaya aur dock slide-down haalat mein atka raha (#166
    # frame: sirf oopar wali patti, icons 0/9).  Wahi wapas lao.
    try:dock.present()
    except Exception:pass
    try:desk.present()
    except Exception:pass
    hotspot=globals().get('show_desktop_hotspot')
    if hotspot is not None and hotspot.get_window():
        hotspot.get_window().raise_()
    dock_strut()
def _force_dock_visible_soon():
    # Autohide poll iconify se pehle maximized dekh kar dock dobara
    # neeche slide kar sakta hai; jab tak show-desktop haalat hai,
    # do dafa aur pakka karo.
    _force_dock_visible()
    def again():
        if show_desktop_peeking or show_desktop_saved:
            _force_dock_visible()
        return False
    GLib.timeout_add(350,again)
    GLib.timeout_add(900,again)
def _show_desktop_overlay_present():
    return False  # overlay wala tareeqa khatam (build 164)
def show_desktop_peek_start():
    global show_desktop_peeking,show_desktop_timer,show_desktop_peek_saved
    global show_desktop_active
    show_desktop_timer=0
    if show_desktop_peeking or show_desktop_saved:
        return False
    infos=_show_desktop_visible_windows()
    if not infos:return False
    show_desktop_peeking=True
    show_desktop_peek_saved=infos
    show_desktop_active=active_xid()
    _iconify_all(infos)
    _force_dock_visible_soon()
    return False
def show_desktop_peek_end(restore=True):
    global show_desktop_peeking,show_desktop_timer,show_desktop_peek_saved
    if show_desktop_timer:
        GLib.source_remove(show_desktop_timer);show_desktop_timer=0
    if not show_desktop_peeking:return []
    show_desktop_peeking=False
    infos=show_desktop_peek_saved;show_desktop_peek_saved=[]
    if restore and infos:
        _restore_all(infos,show_desktop_active)
    return infos
def show_desktop_overlay_dismiss():
    # Dock click par: saved list saaf karo, windows minimized hi
    # rahein -- dock click apna normal kaam karega (activate/launch).
    global show_desktop_saved,show_desktop_active
    if not show_desktop_saved:return False
    show_desktop_saved=[];show_desktop_active=0
    return True
def show_desktop_click(*_):
    global show_desktop_saved,show_desktop_active,show_desktop_timer
    global show_desktop_suppress_peek
    show_desktop_suppress_peek=True
    if show_desktop_timer:
        GLib.source_remove(show_desktop_timer);show_desktop_timer=0
    if show_desktop_peeking:
        # Peek ke dauran click: windows pehle hi iconify hain,
        # peek list ko minimize list bana do, restore na karo.
        show_desktop_saved=show_desktop_peek_saved
        globals()['show_desktop_peek_saved']=[]
        globals()['show_desktop_peeking']=False
        _force_dock_visible_soon()
        return True
    for name in ('launcher','controls','commandbar_win'):
        win=globals().get(name)
        if win is not None:
            try:win.destroy()
            except Exception:pass
            globals()[name]=None
    close_popup();hide_preview()
    if show_desktop_saved:
        infos,active=show_desktop_saved,show_desktop_active
        show_desktop_saved=[];show_desktop_active=0
        _restore_all(infos,active)
        return True
    infos=_show_desktop_visible_windows()
    if not infos:return True
    show_desktop_saved=infos
    show_desktop_active=active_xid()
    _iconify_all(infos)
    _force_dock_visible_soon()
    return True
# Purana invisible corner hotspot khatam: show-desktop ab
# taskbar ke right kinare wali patti (show_desktop_button) hai.
# --- Window snap (drag to edge) -------------------------------------------
# Poll pointer + active window geometry: while a window is being
# dragged and the pointer touches a screen edge, show the glass snap
# outline; when the drag settles at the edge, animate the window to
# the snap rect in 280ms.  Dragging a snapped window away restores
# its old size.  Folder/icon size never changes -- apps reflow.
_snap={'outline':None,'xid':0,'edge':None,'geom':None,'stable':0,
       'saved':{},'animating':False,'held':False,'dragging':False,
       'pending_unsnap':None}
def _pointer_state():
    """(x, y, button1_held) XQueryPointer se; Gdk seat button
    state nahi deta aur snap ka faisla release par hona chahiye."""
    conn=x11()
    if not conn:return None
    lib,display=conn
    root_ret=ctypes.c_ulong();child=ctypes.c_ulong()
    rx=ctypes.c_int();ry=ctypes.c_int();wx=ctypes.c_int();wy=ctypes.c_int()
    mask=ctypes.c_uint()
    lib.XQueryPointer.restype=ctypes.c_int
    lib.XQueryPointer.argtypes=[ctypes.c_void_p,ctypes.c_ulong,
        ctypes.POINTER(ctypes.c_ulong),ctypes.POINTER(ctypes.c_ulong),
        ctypes.POINTER(ctypes.c_int),ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_int),ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_uint)]
    ok=lib.XQueryPointer(display,lib.XDefaultRootWindow(display),
        ctypes.byref(root_ret),ctypes.byref(child),ctypes.byref(rx),
        ctypes.byref(ry),ctypes.byref(wx),ctypes.byref(wy),
        ctypes.byref(mask))
    if not ok:return None
    return rx.value,ry.value,bool(mask.value & (1<<8))  # Button1Mask
def _snap_rect(edge):
    gap=ref_px(12)
    area=(rect.x+gap,rect.y+gap,rect.width-2*gap,
          dock_top()-rect.y-gap-ref_px(12))
    x,y,w,h=area
    hw,hh=(w-gap)//2,(h-gap)//2
    if edge=='left':return (x,y,hw,h)
    if edge=='right':return (x+hw+gap,y,w-hw-gap,h)
    if edge=='top-left':return (x,y,hw,hh)
    if edge=='top-right':return (x+hw+gap,y,w-hw-gap,hh)
    if edge=='bottom-left':return (x,y+hh+gap,hw,h-hh-gap)
    if edge=='bottom-right':return (x+hw+gap,y+hh+gap,w-hw-gap,h-hh-gap)
    return area  # top = full workarea, dock stays below
def _snap_outline(edge):
    win=_snap['outline']
    if edge is None:
        if win is not None:win.hide()
        _snap['edge']=None;return
    if win is None:
        win=Gtk.Window(type=Gtk.WindowType.POPUP,decorated=False,
                       resizable=False,name='snapOutline')
        win.set_accept_focus(False);win.set_keep_above(True)
        win.set_skip_taskbar_hint(True);win.set_skip_pager_hint(True)
        win.set_wmclass('sadique-ghost','sadique-ghost')
        _screen=win.get_screen()
        _visual=_screen.get_rgba_visual() if _screen else None
        if _visual is not None:win.set_visual(_visual)
        css=Gtk.CssProvider()
        css.load_from_data(b'#snapOutline{background:rgba(0,160,230,.16);'
                           b'border:2px solid rgba(25,246,255,.85);'
                           b'border-radius:18px;}')
        win.get_style_context().add_provider(css,800)
        _snap['outline']=win
    target=_snap_rect(edge)
    if _snap['edge']==edge and win.get_visible():
        return  # wahi outline, har poll par move/resize/present nahi
    win.set_default_size(target[2],target[3])
    win.move(target[0],target[1]);win.resize(target[2],target[3])
    win.show_all();win.present()
    win.move(target[0],target[1]);win.resize(target[2],target[3])
    if ui.options.get('motion',True):
        _snap['edge']=edge
        started=time.monotonic()
        def _fade():
            t=min(1.0,(time.monotonic()-started)*1000/160)
            if _snap['edge'] is None:return False
            win.set_opacity(0.9*(1-(1-t)**3));return t<1
        win.set_opacity(0);GLib.timeout_add(16,_fade)
    else:
        win.set_opacity(1)
    _snap['edge']=edge
def _snap_animate(xid,frm,to,duration=280):
    _snap['animating']=True
    started=time.monotonic()
    def tick():
        t=min(1.0,(time.monotonic()-started)*1000/duration)
        e=4*t**3 if t<.5 else 1-((-2*t+2)**3)/2
        cur=tuple(round(frm[i]+(to[i]-frm[i])*e) for i in range(4))
        move_resize_window(xid,cur)
        if t<1:return True
        _snap['animating']=False
        return False
    if ui.options.get('motion',True):
        GLib.timeout_add(16,tick)
    else:
        move_resize_window(xid,to);_snap['animating']=False
def _snap_poll():
    try:
        if _snap['animating'] or not ui.options.get('tiling',True):
            return True
        pointer=_pointer_state()
        if pointer is None:return True
        px_,py_,held=pointer
        was_held=_snap['held'];_snap['held']=held
        if not held and not was_held:
            # Idle: koi window query nahi (perf).  Outline reh gaya
            # ho to saaf karo.
            if _snap['edge'] is not None:_snap_outline(None)
            _snap['dragging']=False
            return True
        xid=active_xid()
        if not xid or xid in own_xids():
            _snap_outline(None);_snap['dragging']=False;return True
        win=foreign_window(xid)
        if win is None:return True
        x,y=win.get_origin()[-2:];w,h=win.get_width(),win.get_height()
        geom=(x,y,w,h)
        edge=None
        corner_x=ref_px(90);corner_y=ref_px(90)
        if px_<=rect.x+ref_px(6):
            edge='top-left' if py_<=rect.y+corner_y else \
                 'bottom-left' if py_>=rect.y+rect.height-corner_y else 'left'
        elif px_>=rect.x+rect.width-ref_px(6):
            edge='top-right' if py_<=rect.y+corner_y else \
                 'bottom-right' if py_>=rect.y+rect.height-corner_y else 'right'
        elif py_<=rect.y+ref_px(6):edge='top'
        if xid!=_snap['xid']:
            _snap['xid']=xid;_snap['geom']=geom;_snap['dragging']=False
        moved=geom!=_snap['geom']
        if held:
            if moved:
                _snap['dragging']=True
                _snap['geom']=geom
            if not _snap['dragging']:
                return True  # sirf click/selection hai, drag nahi
            # Unsnap pending: snapped window kinare se door drag ho
            # rahi hai.  Drag ke darmiyan animate karna WM se larta
            # tha aur ghost/outline ghayb ho jata tha; faisla
            # release par hoga, outline abhi saaf.
            if xid in _snap['saved'] and edge is None and \
                    px_>rect.x+ref_px(60) and \
                    px_<rect.x+rect.width-ref_px(60):
                _snap['pending_unsnap']=xid
                _snap_outline(None)
            elif edge:
                _snap['pending_unsnap']=None
                _snap_outline(edge)
            else:
                _snap_outline(None)
            return True
        # --- release: ab snap/unsnap ka asal faisla ---
        dragging=_snap['dragging'];_snap['dragging']=False
        _snap_outline(None)
        if not dragging:
            _snap['pending_unsnap']=None;return True
        if _snap['pending_unsnap']==xid and xid in _snap['saved']:
            _snap['pending_unsnap']=None
            saved=_snap['saved'].pop(xid)
            target=(max(rect.x,min(px_-saved[2]//2,
                                    rect.x+rect.width-saved[2])),
                    max(rect.y,py_-ref_px(24)),saved[2],saved[3])
            if geom!=target:
                _snap_animate(xid,geom,target)
                _snap['geom']=target
            return True
        _snap['pending_unsnap']=None
        if edge:
            target=_snap_rect(edge)
            if geom!=target:
                if xid not in _snap['saved']:
                    _snap['saved'][xid]=geom
                _snap_animate(xid,geom,target)
                _snap['geom']=target
    except Exception:
        pass
    return True
# 60ms idle XQueryPointer wakeup mehnga tha; 100ms par snap
# outline/release faisla waisa hi responsive rehta hai.
GLib.timeout_add(100,_snap_poll)

# --- Clipboard history + notification center -------------------------------
_clipboard_history=[]
_clipboard_history_w=None
_clipboard_watcher_last=None
_clipboard_watch_paused=False
clipboard_history_file=Path.home()/'.config/sadique'/'clipboard-history.json'
notifications_file=Path.home()/'.config/sadique'/'notifications.json'

def _write_state_file(path,payload):
    try:
        path.parent.mkdir(parents=True,exist_ok=True)
        tmp=path.with_suffix('.tmp')
        tmp.write_text(json.dumps(payload))
        tmp.replace(path)
    except (OSError,TypeError,ValueError):
        pass

def save_clipboard_history():
    if not ui.options.get('clipboard_history',True):
        try:clipboard_history_file.unlink(missing_ok=True)
        except OSError:pass
        try:clipboard_watch.file_mtime=0
        except Exception:pass
        return
    rows=[]
    for text,source,stamp in _clipboard_history[:20]:
        try:when=stamp.isoformat()
        except AttributeError:when=str(stamp)
        rows.append({'text':text,'source':source,'time':when})
    _write_state_file(clipboard_history_file,rows)
    try:clipboard_watch.file_mtime=clipboard_history_file.stat().st_mtime
    except (OSError,NameError):pass

def load_clipboard_history():
    _clipboard_history[:]=[]
    if not ui.options.get('clipboard_history',True):return
    try:data=json.loads(clipboard_history_file.read_text())
    except (OSError,ValueError,TypeError):return
    if not isinstance(data,list):return
    for row in data[:20]:
        if not isinstance(row,dict):continue
        text=row.get('text')
        if not isinstance(text,str) or not text:continue
        try:
            stamp=datetime.datetime.fromisoformat(str(row.get('time','')))
            if stamp.tzinfo is None:stamp=stamp.replace(tzinfo=zone)
        except (ValueError,TypeError):stamp=datetime.datetime.now(zone)
        _clipboard_history.append((text,str(row.get('source') or 'Clipboard'),stamp))

def load_notifications():
    _notification_history[:]=[]
    if not ui.options.get('notifications_history',True):return
    try:data=json.loads(notifications_file.read_text())
    except (OSError,ValueError,TypeError):return
    if not isinstance(data,list):return
    for row in data[:30]:
        if not isinstance(row,dict):continue
        title=row.get('title')
        if not isinstance(title,str) or not title:continue
        try:
            stamp=datetime.datetime.fromisoformat(str(row.get('time','')))
            if stamp.tzinfo is None:stamp=stamp.replace(tzinfo=zone)
        except (ValueError,TypeError):stamp=datetime.datetime.now(zone)
        _notification_history.append((title,str(row.get('body') or ''),stamp,None))
    try:notifications_watch.file_mtime=notifications_mtime()
    except Exception:pass

def notifications_mtime():
    try:return notifications_file.stat().st_mtime
    except OSError:return 0

def notifications_watch():
    mtime=notifications_mtime()
    changed=False
    if not mtime:
        if _notification_history:
            _notification_history[:]=[];changed=True
        notifications_watch.file_mtime=0
    elif mtime!=getattr(notifications_watch,'file_mtime',0):
        notifications_watch.file_mtime=mtime
        load_notifications();changed=True
    if changed and notification_center_win is not None:
        refresh=getattr(notification_center_win,'_sadique_refresh',None)
        if callable(refresh):
            try:refresh()
            except Exception:pass
    return True

def save_notifications():
    if not ui.options.get('notifications_history',True):
        try:notifications_file.unlink(missing_ok=True)
        except OSError:pass
        notifications_watch.file_mtime=0
        return
    rows=[]
    for title,body,stamp,action in _notification_history[:30]:
        try:when=stamp.isoformat()
        except AttributeError:when=str(stamp)
        rows.append({'title':title,'body':body,'time':when})
    _write_state_file(notifications_file,rows)
    notifications_watch.file_mtime=notifications_mtime()

def clipboard_text():
    try:
        text=Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text()
        return text if text else None
    except Exception:
        return None

def clipboard_add(text,source='Clipboard'):
    global _clipboard_watcher_last
    if not text:return
    if not ui.options.get('clipboard_history',True):
        _clipboard_history[:]=[]
        save_clipboard_history()
        return
    text=text.strip('\n')
    if not text or len(text)>50000:return
    text=text[:50000]
    for i,(old_text,old_source,stamp) in enumerate(list(_clipboard_history)):
        if old_text[:512]==text[:512]:
            _clipboard_history.pop(i)
            break
    now=datetime.datetime.now(zone)
    _clipboard_history.insert(0,(text,source,now))
    cutoff=now-datetime.timedelta(days=7)
    _clipboard_history[:]=[row for row in _clipboard_history[:20] if row[2]>=cutoff]
    _clipboard_watcher_last=text[:512]
    save_clipboard_history()

def clipboard_watch():
    global _clipboard_watcher_last
    changed=False
    if not ui.options.get('clipboard_history',True):
        if _clipboard_history:
            _clipboard_history[:]=[];changed=True
        _clipboard_watcher_last=None
        try:clipboard_history_file.unlink(missing_ok=True)
        except OSError:pass
        clipboard_watch.file_mtime=0
        if changed and _clipboard_history_w is not None:
            refresh=getattr(_clipboard_history_w,'_sadique_refresh',None)
            if callable(refresh):
                try:refresh()
                except Exception:pass
        return True
    try:mtime=clipboard_history_file.stat().st_mtime
    except OSError:mtime=0
    if not mtime:
        if _clipboard_history:
            _clipboard_history[:]=[];changed=True
        clipboard_watch.file_mtime=0
    elif mtime!=getattr(clipboard_watch,'file_mtime',0):
        clipboard_watch.file_mtime=mtime
        load_clipboard_history();changed=True
    if changed and _clipboard_history_w is not None:
        refresh=getattr(_clipboard_history_w,'_sadique_refresh',None)
        if callable(refresh):
            try:refresh()
            except Exception:pass
    # Clipboard text yahan poll nahi hota: wait_for_text() har
    # 700ms synchronous X selection request bhej kar owner app ko
    # jagata tha. Asal tabdeeli owner-change signal se ati hai
    # (neeche); yeh timer sirf history file ki mtime dekhta hai.
    return True

def _clipboard_owner_changed(*_):
    if _clipboard_watch_paused or not ui.options.get('clipboard_history',True):
        return
    text=clipboard_text()
    if text and text[:512]!=_clipboard_watcher_last:
        clipboard_add(text)

if not ui.options.get('clipboard_history',True):
    _clipboard_history[:]=[]
    try:clipboard_history_file.unlink(missing_ok=True)
    except OSError:pass
else:
    load_clipboard_history()
if _clipboard_history:_clipboard_watcher_last=_clipboard_history[0][0][:512]
try:
    Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).connect(
        'owner-change',_clipboard_owner_changed)
except Exception:
    pass
# Login se pehle copy huwa text aik dafa utha lo (purana poll yahi
# karta tha); us ke baad sirf signal.
_clipboard_owner_changed()
GLib.timeout_add(4000,clipboard_watch)  # sirf mtime stat

def open_clipboard():
    global _clipboard_history_w
    if _popup_toggle_state(_clipboard_history_w)=='open':
        request_popup_close(_clipboard_history_w);return True
    _clipboard_history_w=None
    if ui.options.get('clipboard_history',True):
        text=clipboard_text()
        if text and not _clipboard_watch_paused:clipboard_add(text)
    else:
        _clipboard_history[:]=[]
        try:clipboard_history_file.unlink(missing_ok=True)
        except OSError:pass
    w=Gtk.Window(name='clipboardHistory',decorated=False,resizable=False)
    _clipboard_history_w=w
    w.set_wmclass('sadique-shell','sadique-shell')
    w.set_keep_above(True);w.set_skip_taskbar_hint(True)
    w.set_skip_pager_hint(True)
    ui.round_edges(w,px(22))
    popup_transition_200(w,origin=None,direction='up',max_bottom=panel_bottom())
    dismiss_when_unfocused(w)
    body=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(8),border_width=px(14))
    pw=min(ref_px(503),rect.width-px(32))
    # Khaali panel poora 560 ref uncha khulta tha (build 238):
    # height items ke hisab se, khaali par compact.
    ph=min(ref_px(300 if not _clipboard_history else min(560,240+len(_clipboard_history)*92)),rect.height-px(120))
    place_panel(w,pw,ph,rect.x+rect.width-pw-ref_px(PANEL_RIGHT_GAP),panel_bottom()-ph,
                max_bottom=panel_bottom())
    body.set_size_request(pw-px(28),ph-px(28))
    w.add(body)
    head=Gtk.Box(spacing=px(10));head.pack_start(Gtk.Label(label='Clipboard',name='heading',xalign=0),True,True,0)
    pause=Gtk.Button(label='Resume' if _clipboard_watch_paused else 'Pause')
    clear=Gtk.Button(label='Clear')
    head.pack_end(clear,False,False,0);head.pack_end(pause,False,False,0);body.add(head)
    search=Gtk.Entry(placeholder_text='Search clipboard history');body.pack_start(search,False,False,0)
    sc=Gtk.ScrolledWindow();sc.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
    sc.set_overlay_scrolling(False);sc.set_propagate_natural_height(False)
    body.pack_start(sc,True,True,0)
    rows=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(8));sc.add(rows)
    state={'cards':[]}
    def close(*_):
        global _clipboard_history_w
        _clipboard_history_w=None
        popup_close_200(w)
    def remove_item(item,stamp):
        for i,(old_text,old_source,old_stamp) in enumerate(list(_clipboard_history)):
            if old_text==item and old_stamp==stamp:
                _clipboard_history.pop(i);break
        save_clipboard_history();fill()
    def fill(*_):
        for child in rows.get_children():rows.remove(child)
        state['cards']=[]
        clear.set_sensitive(bool(_clipboard_history))
        query=search.get_text().casefold().strip()
        for item,source,stamp in list(_clipboard_history):
            if query and query not in item.casefold():continue
            holder=Gtk.Box(spacing=px(4))
            card=Gtk.Button(name='clipboardCard')
            line=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(4),margin=px(10))
            preview=' '.join(item.replace('\r',' ').replace('\n',' ').split())
            preview=preview[:240]+('…' if len(preview)>240 else '')
            line.add(Gtk.Label(label=preview,xalign=0,wrap=True,max_width_chars=50))
            line.add(Gtk.Label(label=f'{source} · {stamp.strftime("%H:%M")}',name='muted',xalign=0))
            card.add(line)
            def copy(_b,item=item):
                global _clipboard_watcher_last
                Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(item,-1)
                _clipboard_watcher_last=item[:512]
                close()
            card.connect('clicked',copy)
            remove=Gtk.Button(label='×',tooltip_text='Remove from history',name='navbtn')
            remove.set_size_request(ref_px(40),ref_px(40))
            def delete(_b,item=item,stamp=stamp):remove_item(item,stamp)
            remove.connect('clicked',delete)
            holder.pack_start(card,True,True,0);holder.add(remove)
            rows.add(holder);state['cards'].append((card,item,stamp,remove))
        state['rows']=[c for c in rows.get_children()]
        if not state['cards']:
            rows.add(Gtk.Label(label='Clipboard history is empty',name='muted',halign=Gtk.Align.CENTER,margin_top=px(30)))
        if state['cards']:
            state['cards'][0][0].grab_focus()
        rows.show_all()
    def toggle_pause(*_):
        global _clipboard_watch_paused
        _clipboard_watch_paused=not _clipboard_watch_paused
        pause.set_label('Resume' if _clipboard_watch_paused else 'Pause')
    pause.connect('clicked',toggle_pause)
    def clear_all(*_):
        _clipboard_history[:]=[]
        save_clipboard_history();fill()
    clear.connect('clicked',clear_all)
    search.connect('changed',fill)
    def nav_keys(_w,event):
        key=event.keyval
        if key==Gdk.KEY_Escape:close();return True
        if key==Gdk.KEY_Down or key==Gdk.KEY_Up:
            cards=state['cards']
            if not cards:
                return True
            focus=w.get_focus()
            idx=0
            for i,(card,item,stamp,remove) in enumerate(cards):
                if focus in (card,remove):idx=i;break
            idx=(idx+(1 if key==Gdk.KEY_Down else -1))%len(cards)
            cards[idx][0].grab_focus();return True
        if key in (Gdk.KEY_Delete,Gdk.KEY_BackSpace):
            focus=w.get_focus()
            for card,item,stamp,remove in state['cards']:
                if focus in (card,remove):
                    remove_item(item,stamp);return True
        return False
    w._sadique_refresh=fill
    w.connect('destroy',lambda *_:globals().update(_clipboard_history_w=None) if _clipboard_history_w is w else None)
    w.connect('key-press-event',nav_keys)
    fill()
    w.show_all();w.present();search.grab_focus()
    return True

_notification_history=[]
_notifications=[]
notification_center_win=None

def open_notification_center():
    global notification_center_win
    if _popup_toggle_state(notification_center_win)=='open':
        request_popup_close(notification_center_win);return True
    notification_center_win=None
    if not ui.options.get('notifications_history',True):
        if _notification_history:_notification_history[:]=[]
        try:notifications_file.unlink(missing_ok=True)
        except OSError:pass
    w=Gtk.Window(name='notificationCenter',decorated=False,resizable=False)
    notification_center_win=w
    w.set_wmclass('sadique-shell','sadique-shell')
    w.set_keep_above(True);w.set_skip_taskbar_hint(True);w.set_skip_pager_hint(True)
    ui.round_edges(w,px(22))
    popup_transition_200(w,origin=None,direction='up',max_bottom=panel_bottom())
    dismiss_when_unfocused(w)
    body=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(8),border_width=px(14))
    pw=min(ref_px(503),rect.width-px(32))
    ph=min(ref_px(300 if not _notification_history else min(560,240+len(_notification_history)*92)),rect.height-px(120))
    place_panel(w,pw,ph,rect.x+rect.width-pw-ref_px(PANEL_RIGHT_GAP),panel_bottom()-ph,
                max_bottom=panel_bottom())
    body.set_size_request(pw-px(28),ph-px(28))
    w.add(body)
    head=Gtk.Box(spacing=px(10));head.pack_start(Gtk.Label(label='Notifications',name='heading',xalign=0),True,True,0)
    clear=Gtk.Button(label='Clear all');head.pack_end(clear,False,False,0);body.add(head)
    dnd_note=Gtk.Label(label='Do Not Disturb is on — popups are silent',name='muted',xalign=0)
    dnd_note.set_no_show_all(True)
    if ui.options.get('dnd',False):dnd_note.show()
    body.add(dnd_note)
    search=Gtk.Entry(placeholder_text='Search notifications');body.pack_start(search,False,False,0)
    sc=Gtk.ScrolledWindow();sc.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
    sc.set_overlay_scrolling(False);body.pack_start(sc,True,True,0)
    rows=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(8));sc.add(rows)
    state={'cards':[]}
    def close_notification_center(*_):
        global notification_center_win
        notification_center_win=None
        popup_close_200(w)
    def remove_record(record):
        try:_notification_history.remove(record)
        except ValueError:pass
        save_notifications();fill()
    def fill(*_):
        for child in rows.get_children():rows.remove(child)
        state['cards']=[]
        query=search.get_text().casefold().strip()
        for record in list(_notification_history):
            title,body_text,stamp,action=record
            if query and query not in (title+' '+body_text).casefold():continue
            holder=Gtk.Box(spacing=px(4))
            card=Gtk.Button(name='notificationCard')
            line=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(4),margin=px(10))
            line.add(Gtk.Label(label=title,name='heading',xalign=0))
            if body_text:line.add(Gtk.Label(label=body_text,xalign=0,wrap=True,max_width_chars=48))
            line.add(Gtk.Label(label=stamp.strftime('%H:%M'),name='muted',xalign=0))
            card.add(line)
            if callable(action):
                card.connect('clicked',lambda _b,a=action,r=record:(remove_record(r),a(),close_notification_center()))
            else:
                card.connect('clicked',lambda _b,r=record:remove_record(r))
            remove=Gtk.Button(label='×',tooltip_text='Dismiss notification',name='navbtn')
            remove.set_size_request(ref_px(40),ref_px(40))
            remove.connect('clicked',lambda _b,r=record:remove_record(r))
            holder.pack_start(card,True,True,0);holder.add(remove)
            rows.add(holder);state['cards'].append((card,remove,record))
        if not state['cards']:
            rows.add(Gtk.Label(label='No notifications',name='muted',halign=Gtk.Align.CENTER,margin_top=px(30)))
        else:
            state['cards'][0][0].grab_focus()
        rows.show_all()
    def clear_all(*_):
        _notification_history[:]=[]
        save_notifications();fill()
    clear.connect('clicked',clear_all)
    search.connect('changed',fill)
    def nav_keys(_w,event):
        key=event.keyval
        if key==Gdk.KEY_Escape:close_notification_center();return True
        if key in (Gdk.KEY_Down,Gdk.KEY_Up):
            cards=state['cards']
            if not cards:return True
            focus=w.get_focus();idx=0
            for i,(card,remove,record) in enumerate(cards):
                if focus in (card,remove):idx=i;break
            idx=(idx+(1 if key==Gdk.KEY_Down else -1))%len(cards)
            cards[idx][0].grab_focus();return True
        if key in (Gdk.KEY_Delete,Gdk.KEY_BackSpace):
            focus=w.get_focus()
            for card,remove,record in state['cards']:
                if focus in (card,remove):remove_record(record);return True
        return False
    w._sadique_refresh=fill
    w.connect('destroy',lambda *_:globals().update(notification_center_win=None) if notification_center_win is w else None)
    w.connect('key-press-event',nav_keys)
    fill()
    w.show_all();w.present()
    return True

def show_notification(title,body='',action=None):
    # DND: popup suppress hota hai, lekin notification center history
    # mein preserved rehta hai, taake muted alerts missing na hon.
    stamp=datetime.datetime.now(zone)
    if ui.options.get('notifications_history',True):
        for i,row in enumerate(list(_notification_history)):
            if row[0]==title:
                _notification_history.pop(i)
                break
        _notification_history.insert(0,(title,body,stamp,action if callable(action) else None))
        del _notification_history[30:]
        save_notifications()
    else:
        if _notification_history:_notification_history[:]=[]
        try:notifications_file.unlink(missing_ok=True)
        except OSError:pass
    if ui.options.get('dnd',False):return None
    for old in list(_notifications):
        if getattr(old,'_sadique_title',None)==title:
            old._sadique_count=getattr(old,'_sadique_count',1)+1
            label=getattr(old,'_sadique_count_label',None)
            if label is not None:
                label.set_text(f"{title}  ·  {old._sadique_count}")
            return old
    while len(_notifications)>=4:
        _notifications.pop(0).destroy()
    win=Gtk.Window(type=Gtk.WindowType.POPUP,decorated=False,
                   resizable=False,name='panel')
    win.set_accept_focus(False);win.set_keep_above(True)
    win.set_skip_taskbar_hint(True);win.set_skip_pager_hint(True)
    box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(4),
                border_width=ref_px(16))
    title_label=Gtk.Label(label=title,name='heading',xalign=0);box.add(title_label)
    if body:
        body_label=Gtk.Label(label=body,name='muted',xalign=0,wrap=True)
        body_label.set_max_width_chars(42)
        box.add(body_label)
    win.add(box);win.set_default_size(ref_px(380),-1)
    win._sadique_title=title;win._sadique_count=1;win._sadique_count_label=title_label
    _notifications.append(win)
    def place(offset=0):
        top=rect.y+ref_px(170)
        for other in _notifications:
            if other is win:break
            top+=other.get_size()[1]+ref_px(12)
        win.move(rect.x+rect.width-ref_px(404)+offset,top)
    win.show_all();place(ref_px(420))
    started=time.monotonic()
    def slide():
        t=min(1.0,(time.monotonic()-started)*1000/350)
        e=1-(1-t)**3
        place(round(ref_px(420)*(1-e)));win.set_opacity(e)
        return t<1
    if ui.options.get('motion',True):
        win.set_opacity(0);GLib.timeout_add(16,slide)
    else:
        place(0)
    def expire():
        fade_started=time.monotonic()
        def fade():
            t=min(1.0,(time.monotonic()-fade_started)*1000/400)
            win.set_opacity(1-t)
            if t<1:return True
            if win in _notifications:_notifications.remove(win)
            win.destroy()
            # Baqi notifications jhatkay se nahi, 220ms slide se
            # oopar apni nayi jagah par jati hain.
            top=rect.y+ref_px(170);starts=[]
            for other in _notifications:
                starts.append((other,other.get_position()[1],top))
                top+=other.get_size()[1]+ref_px(12)
            if starts and ui.options.get('motion',True):
                rstarted=time.monotonic()
                def reflow():
                    t=min(1.0,(time.monotonic()-rstarted)*1000/220)
                    e=1-(1-t)**3
                    for other,frm,to in starts:
                        other.move(rect.x+rect.width-ref_px(404),
                                   round(frm+(to-frm)*e))
                    return t<1
                GLib.timeout_add(16,reflow)
            return False
        if ui.options.get('motion',True):
            GLib.timeout_add(16,fade)
        else:
            if win in _notifications:_notifications.remove(win)
            win.destroy()
        return False
    GLib.timeout_add_seconds(5,expire)
    return win

if not ui.options.get('notifications_history',True):
    _notification_history[:]=[]
    try:notifications_file.unlink(missing_ok=True)
    except OSError:pass
else:
    load_notifications()
notifications_watch.file_mtime=notifications_mtime()
# Sirf file mtime stat hai; 700ms ki jagah 2s kaafi hai.
GLib.timeout_add(4000,notifications_watch)  # sirf mtime stat

# --- Desktop context menu --------------------------------------------------
def _refresh_desktop(*_):
    """Desktop right-click > Refresh (run 223 defect 13): wallpaper,
    branding/clock, weather card aur icons saaf dobara paint karo.
    Yeh repaint-damage (defect 2) ki reliable recovery bhi hai —
    covered-state dobara lock kar ke sync_desktop poora repaint
    karta hai, aur weather card mojooda forecast se naya banta hai."""
    try:wallpaper()
    except Exception:pass
    for widget,x,y in _brand_clock_homes()+[(desktop_weather,ref_px(37),ref_px(205))]:
        try:fixed.move(widget,x,y)
        except Exception:pass
    try:
        if forecast:desktop_weather.refresh_weather()
        fit_desktop_weather_width()
    except Exception:pass
    _sort_desktop_icons()
    _desktop_covered[0]=None
    sync_desktop()
    try:desk.queue_draw();desk.queue_resize()
    except Exception:pass
    return False
def _sort_desktop_icons(*_):
    """Desktop icons naam ke hisab se pehli column mein lagao."""
    buttons=sorted(desktop_icon_buttons,
                   key=lambda b:(b.get_tooltip_text() or ''))
    for i,button in enumerate(buttons):
        try:fixed.move(button,ref_px(24),_desktop_icon_y(i))
        except Exception:pass
    return False
def _new_desktop_folder(*_):
    """Desktop par asal New Folder banao, phir Files mein kholo."""
    folder=Path.home()/'Desktop'
    try:folder.mkdir(parents=True,exist_ok=True)
    except OSError:pass
    target=folder/'New Folder'
    n=2
    while target.exists():
        target=folder/('New Folder %d'%n);n+=1
    try:target.mkdir()
    except OSError:
        launch('sadique-files',str(folder));return False
    launch('sadique-files',str(target))
    return False
def _toggle_desktop_icons(item):
    _desktop_icons_shown[0]=bool(item.get_active());ui.change('desktop_icons',_desktop_icons_shown[0])
    _desktop_covered[0]=None
    sync_desktop()
    return False
def _desktop_context_menu(event):
    menu=Gtk.Menu(name='desktopMenu');ui.round_edges(menu,ref_px(18))
    refresh_item=Gtk.MenuItem(label='Refresh')
    refresh_item.connect('activate',_refresh_desktop)
    menu.append(refresh_item)
    items=[('New Folder',_new_desktop_folder),
           ('Sort Icons by Name',_sort_desktop_icons),
           ('Open Terminal',lambda:launch('sadique-terminal')),
           ('Change Wallpaper',lambda:launch('sadique-center','Appearance')),
           ('Display Settings',lambda:launch('sadique-center','System')),
           ('About SadiqueOS',lambda:launch('sadique-center','Home'))]
    icons_item=Gtk.CheckMenuItem(label='Show Desktop Icons')
    icons_item.set_active(bool(ui.options.get('desktop_icons',True)))
    icons_item.connect('toggled',_toggle_desktop_icons)
    menu.append(icons_item)
    for label,action in items:
        item=Gtk.MenuItem(label=label)
        item.connect('activate',lambda _i,a=action:a())
        menu.append(item)
    menu.show_all()
    menu.popup_at_pointer(event)
    menu.connect('hide',lambda *_:menu.destroy())
    if ui.options.get('motion',True):
        # Menu 150ms fade-in (Gtk.Menu apna transition nahi deta).
        mwin=menu.get_window()
        if mwin is not None:
            started=time.monotonic()
            def _menu_fade():
                if not menu.get_visible():return False
                t=min(1.0,(time.monotonic()-started)*1000/150)
                try:mwin.set_opacity(1-(1-t)**3)
                except Exception:return False
                return t<1
            mwin.set_opacity(0);GLib.timeout_add(16,_menu_fade)
    return True
def _desk_button(_widget,event):
    if event.button==3:
        return _desktop_context_menu(event)
    return False
desk.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
desk.connect('button-press-event',_desk_button)


Gtk.main()

