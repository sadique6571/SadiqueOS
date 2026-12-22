#!/usr/bin/python3
import getpass, re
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
zone=ZoneInfo('Asia/Karachi')
desk=Gtk.Window(decorated=False,name='desktop')
desk.set_type_hint(Gdk.WindowTypeHint.DESKTOP)
desk.set_accept_focus(False)
desk.set_keep_below(True)
desk.set_skip_taskbar_hint(True)
desk.set_skip_pager_hint(True)
desk.stick()
desk.move(rect.x,rect.y)
desk.set_default_size(rect.width,rect.height)
fixed=Gtk.Fixed()
desk.add(fixed)
background=Gtk.Image()
fixed.put(background,0,0)
brand=Gtk.Box(spacing=px(6))
brand.add(ui.icon('logo',px(48)))
brand.add(Gtk.Label(label='SadiqueOS',name='brand'))
fixed.put(brand,px(27),px(25))
clock=Gtk.Label(name='time')
today=Gtk.Label(name='date')
fixed.put(clock,px(34),px(87))
fixed.put(today,px(38),px(163))
def tick():
    now=datetime.datetime.now(zone)
    clock.set_text(now.strftime('%I:%M %p'))
    today.set_text(now.strftime('%A, %d %B'))
    GLib.timeout_add_seconds(60-now.second,tick)
    return False
tick()
style=Gtk.CssProvider()
style.load_from_data(f"""
#desktop {{background:#020528;border:0;}}
#desktop.light, #desktop.light label, #dock.light button {{color:#08162f;}}
#dock.light #tile {{background:linear-gradient(145deg,#effaff,#bdd8ff);border-color:white;}}
#dock.light separator {{background:#aac8ed;}}
#brand {{font-size:{px(30)}px;font-weight:600;}}
#time {{font-family:Lato;font-weight:300;font-size:{px(67)}px;}}
#date {{font-size:{px(23)}px;}}
#dock {{border-color:#26a2db;border-radius:{px(22)}px;}}
#dock separator {{background:#527399;min-width:1px;}}
#dock button {{padding:{px(4)}px;border-radius:{px(12)}px;}} #runDot {{color:#19f6ff;font-size:10px;text-shadow:0 0 6px #19f6ff;}} #dock button:hover {{background:radial-gradient(circle at 50% 78%,rgba(255,190,60,.55),rgba(0,220,255,.28) 55%,transparent 78%);border-color:#ffd27a;box-shadow:0 6px 22px rgba(255,170,0,.55),0 0 18px rgba(0,220,255,.45),inset 0 1px 8px rgba(255,255,255,.5);}}
#launcher, #panel {{background:linear-gradient(135deg,#112755,#071131,#141747);}}
#app {{padding:7px;}}
#launcher #app:hover {{background:rgba(37,92,154,.32);border-color:#298fd4;}}
#launcher #subtle {{padding:2px 5px;}}
#launcher #subtle image {{margin-right:{px(10)}px;}}
#launcher #subtle:hover {{background:rgba(39,103,188,.4);}}
#launcher #filter image, #launcher #selected image {{margin-right:9px;}}
#launcher #app label {{font-size:{px(15)}px;}}
#launcher separator {{background:#354b76;}}
#launcher #selected {{background:linear-gradient(130deg,#005baf,#00acc7,#077bbb);}}
#panel #weather {{background:linear-gradient(130deg,#071848,#154479,#0a2357);color:white;border-radius:{ref_px(24)}px;padding:{ref_px(10)}px;}}
#panel #weather label {{color:white;}}
#panel.light {{background:linear-gradient(135deg,#cae5ff,#ddecff,#becff7);color:#081935;border-color:white;}}
#panel.light #heading {{color:#091737;}}
#panel.light button, #panel.light #bar {{background:linear-gradient(135deg,#e4f4ff,#b6d4ff);color:#12244d;border-color:#effbff;}}
#panel.light button:checked, #panel.light button#selected {{background:linear-gradient(135deg,#0098ff,#224aff);color:white;}}
#panel.light #weather {{background:linear-gradient(145deg,#0e5aa4,#113774,#072954);box-shadow:inset 0 0 16px #199bfc;}}
#panel.light scale trough {{background:#91a9cd;}}
#panel.light scale highlight {{background:linear-gradient(90deg,#054bff,#0499ff);}}
#panel.light scale slider {{background:white;box-shadow:0 1px 5px #6788c4;}}
#panel.light button:disabled {{color:#435377;}}
#panel button image {{margin-right:{px(8)}px;}}
#panel.light #bar label {{color:#112451;}}
#dock #tile {{background:linear-gradient(145deg,#2b4a8f,#101d4d,#2a1d63);border:1px solid #4d76b8;box-shadow:inset 0 1px 7px rgba(120,220,255,.35);}} #launcher #app:focus {{border-color:transparent;box-shadow:none;outline:none;}}
#launcher, #panel {{background:linear-gradient(125deg,rgba(5,47,98,.54),rgba(8,13,46,.74),rgba(42,23,104,.55)),url("{(base/'panel.jpg').as_uri()}");background-size:cover;}}
#panel button {{border-radius:{px(12)}px;padding:5px;}}
#panel #bar {{border:1px solid #314675; padding:4px {px(16)}px;}}
#panel scale trough, #panel scale highlight {{min-height:{px(13)}px;border-radius:{px(8)}px;}}
#panel scale slider {{min-width:{ref_px(26)}px;min-height:{ref_px(26)}px;}}
#panel #heading {{font-size:{px(27)}px;}}
#panel #hero {{font-weight:normal;font-size:{px(43)}px;}}
#panel button:checked, #panel #selected {{background:linear-gradient(135deg,#0098ff,#0a5cff,#224aff);border-color:#64efff;color:white;box-shadow:inset 0 1px 0 rgba(220,250,255,.6),0 0 18px rgba(0,140,255,.55);}}
#launcher entry {{background:linear-gradient(115deg,#213963,#162047);color:white;border-color:#385784;padding:{px(9)}px;border-radius:{px(14)}px;}}
#launcher #filter, #launcher #selected {{padding:{px(9)}px;}}
#launcher #user {{padding:{px(8)}px;border-radius:50%;background:#192e57;}}
""".encode())
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),style,690)
def wallpaper():
    mode=ui.options['wallpaper']
    light=ui.daylight()
    if light:desk.get_style_context().add_class('light')
    else:desk.get_style_context().remove_class('light')
    filename='crystal.jpg' if light else 'violet.jpg' if mode==2 else 'wall.jpg'
    photo=GdkPixbuf.Pixbuf.new_from_file_at_scale(str(base/filename),rect.width,rect.height,False)
    background.set_from_pixbuf(photo.flip(True) if mode==1 and not light else photo)
wallpaper()
desk.show_all()
dock=Gtk.Window(name="dock",decorated=False,resizable=False)
dock.set_type_hint(Gdk.WindowTypeHint.DOCK)
dock.set_keep_above(True)
dock.stick()
row=Gtk.Box(spacing=ref_px(24),border_width=ref_px(14))
dock.add(row)
def launch(*args):
    subprocess.Popen(args)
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
def dismiss_when_unfocused(w):
    # Some X servers send a transient FocusOut while mapping the search field.
    def armed():
        if w.get_visible():
            def leave(*_):
                def after_focus_change():
                    if w.get_visible() and not w.is_active():w.destroy()
                    return False
                GLib.timeout_add(90,after_focus_change)
                return False
            w.connect('focus-out-event',leave)
            def other_window():
                if not w.get_visible():return False
                active=Gdk.Screen.get_default().get_active_window()
                if active and active!=w.get_window() and not w.is_active():
                    w.destroy()
                    return False
                return True
            GLib.timeout_add(280,other_window)
        return False
    GLib.timeout_add(360,armed)
launcher=None
def menu():
    global launcher
    if launcher:
        launcher.destroy()
        return
    w=Gtk.Window(name='launcher',decorated=False,resizable=False)
    launcher=w
    ui.round_edges(w)
    def clear(*_):
        global launcher
        launcher=None
    w.connect('destroy',clear)
    w.set_keep_above(True)
    w.set_skip_taskbar_hint(True)
    dismiss_when_unfocused(w)
    w.connect('key-press-event',lambda _,e:w.destroy() if e.keyval==Gdk.KEY_Escape else False)
    body=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(14),border_width=px(18))
    w.add(body)
    head=Gtk.Box(spacing=px(15))
    body.add(head)
    search=Gtk.SearchEntry(placeholder_text='Search apps and files')
    head.pack_start(search,True,True,0)
    body.set_size_request(px(524),min(px(524),rect.height-px(180)))
    search.connect('stop-search',lambda *_:w.destroy())
    shortcuts=[apps[i] for i in (1,2,3,4,7,5)]+[
        ('dock_sheets','Sheets',lambda:launch('sadique-office','sheets')),
        apps[6],('mail','Mail',lambda:optional_app('thunderbird')),
        ('calculator','Calculator',lambda:optional_app('galculator')),
        ('dock_pdf','PDF',lambda:pick('PDF')),
        ('drive','Tasks',lambda:launch('sadique-center','Tasks')),
        ('drive','Install',lambda:launch('sadique-installer')),
        ('page','Notepad',lambda:launch('sadique-notepad')),('switches','Controls',lambda:control(None)),('drive','Terminal',lambda:launch('xterm')),('folder','Documents',lambda:launch('sadique-files',str(Path.home()/'Documents')))]
    filters=Gtk.Box(spacing=px(20),homogeneous=True)
    body.add(filters)
    pinned=Gtk.Button(label='Pinned',name='selected')
    all_apps=Gtk.Button(label='All apps',name='filter')
    for button,asset in [(pinned,'pin'),(all_apps,'view-app-grid')]:
        button.set_image(ui.symbol(asset,px(19)))
        button.set_always_show_image(True)
    filters.add(pinned)
    filters.add(all_apps)
    grid=Gtk.Grid(column_spacing=px(5),row_spacing=px(18),column_homogeneous=True)
    scroll=Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
    scroll.set_min_content_height(px(185))
    scroll.set_max_content_height(px(238))
    scroll.set_propagate_natural_height(True)
    scroll.add(grid)
    body.add(scroll)
    def run(fn):
        w.destroy()
        fn()
    def fill(*_):
        for item in grid.get_children():grid.remove(item)
        query=search.get_text().casefold().strip()
        visible=[a for a in shortcuts if query in a[1].casefold()]
        for item in entries:
            if query and query in item.get_display_name().casefold():
                visible.append(('page',item.get_display_name()[:12],lambda v=item:launch('sadique-files',v.get_uri_display())))
        visible.sort(key=lambda a:a[1]=='Install' and not Path('/cdrom/casper').exists())
        if not query and pinned.get_name()=='selected':visible=visible[:10]
        for i,(n,title,fn) in enumerate(visible):
            button=Gtk.Button(name='app')
            col=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(6))
            col.add(ui.icon(n,ref_px(64)))
            col.add(Gtk.Label(label=title))
            button.add(col)
            button.connect('clicked',lambda _,f=fn:run(f))
            grid.attach(button,i%5,i//5,1,1)
        if not visible:grid.attach(Gtk.Label(label='No matching applications'),0,0,4,1)
        grid.show_all()
    def switch(button):
        for b in (pinned,all_apps):b.set_name('selected' if b==button else 'filter')
        fill()
    for b in (pinned,all_apps):b.connect('clicked',switch)
    body.add(Gtk.Separator())
    recent=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(7))
    body.pack_start(recent,True,True,0)
    entries=[item for item in Gtk.RecentManager.get_default().get_items() if item.is_local() and item.exists()][:2]
    fill()
    recent.add(Gtk.Label(label='Recent' if entries else 'Recent   ·   No files yet',xalign=0,name='muted'))
    for item in entries:
        btn=Gtk.Button(label=item.get_display_name()[:40],name='subtle')
        asset={'.docx':'dock_writer','.xlsx':'dock_sheets','.pdf':'dock_pdf'}.get(Path(item.get_display_name()).suffix.lower(),'page')
        btn.set_image(ui.icon(asset,px(28)))
        btn.set_always_show_image(True)
        btn.set_alignment(0,.5)
        btn.connect('clicked',lambda _,v=item:run(lambda:launch('sadique-files',v.get_uri_display())))
        recent.add(btn)
    # Enter must launch the current result even during SearchEntry's debounce.
    search.connect('changed',fill)
    search.connect('activate',lambda _:next((b.clicked() for b in reversed(grid.get_children()) if isinstance(b,Gtk.Button)),None))
    bottom=Gtk.Box(spacing=px(12))
    body.add(Gtk.Separator())
    body.add(bottom)
    user=ui.symbol('avatar-default',px(20))
    user.set_name('user')
    bottom.add(user)
    bottom.pack_start(Gtk.Label(label=getpass.getuser().title(),xalign=0),True,True,0)
    if 'boot=casper' not in Path('/proc/cmdline').read_text():
        lock=Gtk.Button(tooltip_text='Lock')
        lock.get_accessible().set_name('Lock')
        lock.add(ui.symbol('system-lock-screen',px(21)))
        lock.connect('clicked',lambda _:run(lambda:launch('dm-tool','lock')))
        bottom.add(lock)
    power=Gtk.Button(tooltip_text='Power')
    power.get_accessible().set_name('Power')
    power.add(ui.symbol('system-shutdown',px(21)))
    power.connect('clicked',lambda _:run(lambda:launch('sadique-center','Power')))
    bottom.add(power)
    w.connect('size-allocate',lambda win,a:win.move((rect.width-a.width)//2,max(0,rect.height-px(118)-a.height)))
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
    ('browser','Browser',lambda:launch(shutil.which('netsurf-gtk') or 'netsurf',(base/'start.html').as_uri())),
    ('video','Player',lambda:launch('sadique-player')),('dock_control','Settings',settings)]
apps=[apps[i] for i in (0,1,5,4,3,2,6,7)]
preview=None
hover_source=None
def hide_preview(*_):
    global hover_source,preview
    if hover_source:
        GLib.source_remove(hover_source)
        hover_source=None
    if preview:
        preview.destroy()
        preview=None
    return False

def file_preview(button):
    global preview,hover_source
    hover_source=None
    card=Gtk.Window(type=Gtk.WindowType.POPUP,name='panel',decorated=False,resizable=False)
    card.set_accept_focus(False)
    ui.round_edges(card,px(16))
    box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(6),border_width=px(8))
    card.add(box)
    header=Gtk.Box(spacing=px(9))
    header.add(ui.icon('folder',px(24)))
    header.pack_start(Gtk.Label(label='Files',xalign=0),True,True,0)
    for glyph in ('−','□','×'):header.add(Gtk.Label(label=glyph,name='tag'))
    box.add(header)
    box.add(Gtk.Separator())
    # Use the focused file manager only. Never save a picture of an open window.
    capture=None
    try:
        front=Gdk.Screen.get_default().get_active_window()
        if front:
            ok,kind,bits,title=Gdk.property_get(front,Gdk.Atom.intern('_NET_WM_NAME',False),Gdk.Atom.intern('UTF8_STRING',False),0,256,0)
            if ok and bytes(title).rstrip(b'\x00') in (b'Sadique Files',b'Files'):
                img=Gdk.pixbuf_get_from_window(front,0,0,front.get_width(),front.get_height())
                if img:capture=img.scale_simple(px(247),px(131),GdkPixbuf.InterpType.BILINEAR)
    except (TypeError,ValueError,GLib.Error,AttributeError):pass
    if capture:box.add(Gtk.Image.new_from_pixbuf(capture))
    else:
        grid=Gtk.Grid(column_spacing=px(8),row_spacing=px(6),column_homogeneous=True)
        i=0
        for folder,art in [('Documents','documents'),('Downloads','downloads'),('Pictures','images'),('Music','audio'),('Videos','movies'),('Games','games')]:
            if not (Path.home()/folder).is_dir():continue
            tile=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            tile.add(ui.icon(art,px(36)))
            tile.add(Gtk.Label(label=folder,name='tag'))
            grid.attach(tile,i%3,i//3,1,1)
            i+=1
        box.add(grid)
    tip=Gtk.Label(label='Files',name='badge',halign=Gtk.Align.CENTER)
    tip.set_size_request(ref_px(150),ref_px(48))
    box.add(tip)
    box.add(Gtk.Label(label='▼',name='tag',halign=Gtk.Align.CENTER))
    def locate(w,a):
        x,y=dock.get_position()
        btn=button.get_allocation()
        w.move(x+btn.x+(btn.width-a.width)//2,y-a.height-px(13))
    card.connect('size-allocate',locate)
    preview=card
    card.show_all()
    return False

def schedule_preview(button,event):
    global hover_source
    hide_preview()
    hover_source=GLib.timeout_add(430,file_preview,button)
    return False

dock_icons=[]
dock_dots={}
for name,title,action in apps:
    button=Gtk.Button(tooltip_text=title,name='tile' if name=='logo' else 'appicon')
    pix=ui.pix(name,ref_px(58))
    button.set_size_request(ref_px(76),ref_px(80))
    icon=Gtk.Image.new_from_pixbuf(pix)
    dock_icons.append((name,icon))
    def resize(btn,event,n=name,image=icon):
        hover=event.type==Gdk.EventType.ENTER_NOTIFY
        if ui.options['motion']:
            image.set_from_pixbuf(ui.pix(n,ref_px(68 if hover else 58)))
        return False
    button.connect('enter-notify-event',resize)
    button.connect('leave-notify-event',resize)
    if title=='Files':
        files_button=button
        button.set_has_tooltip(False)
        button.connect('enter-notify-event',schedule_preview)
        button.connect('leave-notify-event',hide_preview)
    cell=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=0)
    cell.add(icon)
    dot=Gtk.Label(label='●',name='runDot')
    dot.set_size_request(-1,ref_px(12));dot.set_opacity(0)
    cell.add(dot)
    dock_dots[title]=dot
    button.add(cell)
    button.connect('clicked',lambda _,f=action:(hide_preview(),f()))
    row.add(button)
def refresh_dots():
    cmds=[]
    for proc in Path('/proc').glob('[0-9]*/cmdline'):
        try:cmds.append(proc.read_bytes().replace(b'\0',b' ').decode(errors='ignore'))
        except OSError:pass
    joined='\n'.join(cmds)
    checks={'Files':'sadique-files','Browser':'netsurf','Store':'sadique-center Store','Photos':'sadique-viewer','Writer':'sadique-office writer','Player':'sadique-player','Settings':'sadique-center Home'}
    for title,needle in checks.items():
        if title in dock_dots:dock_dots[title].set_opacity(1 if needle in joined else 0)
    return True
refresh_dots();GLib.timeout_add(2000,refresh_dots)
controls=None
active_modes=[False,False]
def control(_):
    global controls
    if controls and controls.get_visible():
        controls.destroy()
        return
    w=Gtk.Window(title='Control Center',decorated=False,resizable=False)
    ui.round_edges(w,px(22))
    w.set_keep_above(True)
    w.set_skip_taskbar_hint(True)
    w.connect('key-press-event',lambda _,e:w.destroy() if e.keyval==Gdk.KEY_Escape else False)
    dismiss_when_unfocused(w)
    b=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    w.add(b)
    hdr=Gtk.Box(spacing=px(12),margin_start=px(9))
    hdr.pack_start(Gtk.Label(label='Control Center',name='heading',xalign=0),True,True,0)
    power=Gtk.Button(tooltip_text='Power',name='subtle')
    power.add(ui.symbol('system-shutdown',px(26)))
    power.connect('clicked',lambda _:launch('sadique-center','Power'))
    hdr.add(power)
    b.add(hdr)
    controls=w
    w.connect('destroy',lambda *_:globals().update(controls=None))
    w.set_name('panel')
    if ui.daylight():w.get_style_context().add_class('light')
    w.set_position(Gtk.WindowPosition.NONE)
    w.set_default_size(ref_px(503),ref_px(661))
    w.connect('size-allocate',lambda obj,a:obj.move(rect.width-a.width-ref_px(16),ref_px(132)))
    b.set_border_width(px(14))
    b.set_spacing(px(12))
    def pair():
        line=Gtk.Box(spacing=px(9),homogeneous=True)
        b.add(line)
        return line
    current=forecast and forecast.get('current')
    air=forecast and forecast.get('air') or {}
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
    if aqi is not None:summary+=f'  ·  AQI {round(aqi)}'
    temp=str(round(current['temperature_2m']))+'°C' if current else '—°C'
    weatherbar=Gtk.Box(name='weather',spacing=px(16))
    daytime=bool(current.get('is_day',1)) if current else 6<=datetime.datetime.now(zone).hour<18
    # Original NASA artwork: yellow SDO sun by day, real moon phase by night.
    if daytime:
        artwork='sun.jpg'
    else:
        known_new=datetime.datetime(2000,1,6,18,14,tzinfo=datetime.timezone.utc)
        age=(datetime.datetime.now(datetime.timezone.utc)-known_new).total_seconds()/86400
        phase=(age%29.53058867)/29.53058867
        artwork=f"moon{(4+round(phase*8))%8}.jpg"
    source=GdkPixbuf.Pixbuf.new_from_file_at_scale(str(base/'nasa'/artwork),px(150),px(150),True)
    weathericon=Gtk.DrawingArea()
    weathericon.set_size_request(px(168),px(121))
    frame=[0]
    def paint_sky(widget,cr):
        import cairo,math
        width,height=widget.get_allocated_width(),widget.get_allocated_height()
        x,y=width/2,height/2
        radius=min(width,height)*.36
        t=frame[0]/20.0
        pulse=.5+.5*math.sin(t*1.7)
        # Sky glow: warm for the NASA sun, cool for the moon.
        glow=cairo.RadialGradient(x,y,radius*.2,x,y,radius*(1.9+.12*pulse))
        if daytime:
            glow.add_color_stop_rgba(0,1,.82,.25,.62)
            glow.add_color_stop_rgba(.48,1,.58,.08,.34)
            glow.add_color_stop_rgba(1,1,.42,.02,0)
        else:
            glow.add_color_stop_rgba(0,.78,.88,1,.48)
            glow.add_color_stop_rgba(.55,.42,.58,1,.22)
            glow.add_color_stop_rgba(1,.25,.35,.9,0)
            for i in range(26):
                sx=(i*47)%max(1,int(width));sy=(i*29)%max(1,int(height))
                tw=.35+.65*abs(math.sin(t*1.3+i))
                cr.set_source_rgba(1,1,1,.55*tw)
                cr.arc(sx,sy,1.15,0,2*math.pi);cr.fill()
        cr.set_source(glow);cr.paint()
        if daytime:
            # Slowly rotating corona rays around the original NASA sun.
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            for index in range(16):
                angle=index*math.pi/8+t*.12
                inner=radius*1.04
                outer=radius*(1.34+.10*math.sin(t*2+index) if index%2==0 else 1.22)
                cr.set_source_rgba(1,.72,.16,.72 if index%2==0 else .42)
                cr.set_line_width(max(2,radius*.055))
                cr.move_to(x+math.cos(angle)*inner,y+math.sin(angle)*inner)
                cr.line_to(x+math.cos(angle)*outer,y+math.sin(angle)*outer)
                cr.stroke()
        # Clip the square NASA image to the disc; never replace its texture.
        cr.save();cr.arc(x,y,radius,0,2*math.pi);cr.clip()
        scale=(radius*2)/min(source.get_width(),source.get_height())
        cr.translate(x,y);cr.scale(scale,scale)
        Gdk.cairo_set_source_pixbuf(cr,source,-source.get_width()/2,-source.get_height()/2)
        cr.paint();cr.restore()
        cr.set_source_rgba(1,.78,.25,.85) if daytime else cr.set_source_rgba(.82,.90,1,.75)
        cr.set_line_width(max(1.5,radius*.028));cr.arc(x,y,radius,0,2*math.pi);cr.stroke()
        def cloud(cx,cy,scale,alpha,tone=(.93,.97,1)):
            for dx,dy,r in [(-.62,.10,.42),(-.25,-.12,.58),(.18,-.16,.66),(.58,.08,.46),(0,.16,.72)]:
                grad=cairo.RadialGradient(cx+dx*radius*scale,cy+dy*radius*scale,0,cx+dx*radius*scale,cy+dy*radius*scale,r*radius*scale)
                grad.add_color_stop_rgba(0,*tone,alpha)
                grad.add_color_stop_rgba(1,*tone,0)
                cr.set_source(grad);cr.paint()
        cloudy=code in (1,2,3) or cloud_cover>=35 or code>=51
        if cloudy and not fog and not smog:
            drift=((t*9)%(width+radius*2))-radius
            cloud(drift,y+radius*.48,1.05,.82)
            cloud(width-drift*.72,y+radius*.68,.78,.58)
        if fog or smog:
            tone=(.72,.64,.52) if smog else (.88,.93,1)
            for row in range(5):
                yy=y-radius*.25+row*radius*.34
                offset=math.sin(t*.8+row*1.7)*radius*.28
                for cx in (x-radius*.85+offset,x+offset,x+radius*.85-offset):
                    cloud(cx,yy,1.15,.62 if smog else .72,tone)
            if smog:
                for i in range(42):
                    px_=(i*37+t*(12+i%5)*3)%max(1,int(width))
                    py_=(i*23+math.sin(t+i)*5)%max(1,int(height))
                    cr.set_source_rgba(.86,.72,.48,.38)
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
    weathericon.connect('draw',paint_sky)
    if ui.options['motion']:
        def animate():
            if not weathericon.get_visible():return False
            frame[0]+=1;weathericon.queue_draw();return True
        GLib.timeout_add(50,animate)
    weatherbar.add(weathericon)
    weatherbar.pack_start(Gtk.Box(),True,True,0)
    report=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(2),valign=Gtk.Align.CENTER)
    for line,style in [('Okara','normal'),(temp,'hero'),(summary,'muted')]:
        report.add(Gtk.Label(label=line,name=style,xalign=0))
    report.set_margin_end(px(28))
    weatherbar.add(report)
    b.add(weatherbar)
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
        btn=Gtk.Button(label=title)
        btn.set_image(ui.symbol('network-wireless-signal-excellent' if kind=='wlan' else 'bluetooth',px(30)))
        btn.set_always_show_image(True)
        def toggle(button,kind=kind,title=title,change=True):
            button.set_sensitive(False)
            def query():
                state=output('rfkill','-n','-o','SOFT','list',kind)
                if change and state:
                    output('rfkill','unblock' if state.startswith('blocked') else 'block',kind)
                    state=output('rfkill','-n','-o','SOFT','list',kind)
                return state
            def display(state):
                button.set_tooltip_text('Unavailable' if not state else ('Off' if state.startswith('blocked') else 'On'))
                button.set_sensitive(bool(state))
                button.set_name('selected' if state.startswith('unblocked') else 'radio')
            background_job(query,display)
        toggle(btn,change=False)
        btn.connect('clicked',toggle)
        radios.add(btn)
    monitor=[None]
    def brightness(n):
        if monitor[0]:launch('xrandr','--output',monitor[0],'--brightness',str(max(n,20)/100))
    def audio(n):launch('amixer','-q','sset','Master',str(n)+'%')
    def make_slider(name,icon,callback):
        line=Gtk.Box(spacing=px(12),name='bar')
        line.set_size_request(-1,ref_px(75))
        b.add(line)
        line.add(ui.symbol('display-brightness' if name=='light' else 'audio-volume-high',px(27)))
        slider=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,0,100,1)
        slider.set_name(name)
        slider.set_draw_value(False)
        label=Gtk.Label(label='…')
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
                if not value:label.hide();return
                n=int(value[1])
            else:
                monitor[0]=next((l.split()[0] for l in raw.splitlines() if ' connected ' in l),None)
                if not monitor[0]:label.hide();return
                match=re.search(r'Brightness: ([0-9.]+)',raw)
                n=round(float(match[1])*100) if match else 100
            slider.set_value(n)
            label.set_text(str(n)+'%')
            slider.connect('value-changed',adjust)
            slider.set_sensitive(True)
        line.pack_start(slider,True,True,0)
        line.add(label)
        background_job(lambda:output('amixer','sget','Master') if name=='audio' else output('xrandr','--verbose'),ready)
    buttons=pair()
    night=Gtk.ToggleButton(label='Night Light')
    night.set_image(ui.symbol('display-brightness',px(30)))
    night.set_always_show_image(True)
    def tint(button):
        if monitor[0]:launch('xrandr','--output',monitor[0],'--gamma','1:0.85:0.68' if button.get_active() else '1:1:1')
    night.set_active(active_modes[0])
    night.connect('toggled',lambda btn:(active_modes.__setitem__(0,btn.get_active()),tint(btn)))
    buttons.add(night)
    focus=Gtk.ToggleButton(label='Focus',tooltip_text='Hide the clock and date while working')
    focus.set_image(ui.symbol('find-location',px(29)))
    focus.set_always_show_image(True)
    focus.set_active(active_modes[1])
    def focus_mode(btn):
        active_modes[1]=btn.get_active()
        for target in (clock,today):target.set_visible(not btn.get_active())
    focus.connect('toggled',focus_mode)
    buttons.add(focus)
    for line in (buttons,radios):
        for item in line.get_children():item.set_size_request(-1,px(63))
    make_slider('light','sunlight',brightness)
    make_slider('audio','volume',audio)
    w.show_all()
    w.present()
    return w
row.add(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL,margin=px(7.3)))
for asset in ('wifi','volume','switches'):
    button=Gtk.Button(tooltip_text='Control Center')
    button.add(ui.symbol({'wifi':'network-wireless-signal-excellent','volume':'audio-volume-high','switches':'preferences-system'}[asset],px(23)) if asset!='switches' else ui.icon(asset,px(23)))
    button.connect('clicked',control)
    row.add(button)
forecast=None
def weather():
    def fetch():
        global forecast
        url='https://api.open-meteo.com/v1/forecast?latitude=30.81&longitude=73.45&current=temperature_2m,weather_code,is_day,cloud_cover,visibility,precipitation,snowfall,relative_humidity_2m,wind_speed_10m&timezone=Asia%2FKarachi&forecast_days=2'
        try:
            with urllib.request.urlopen(url,timeout=10) as response:
                data=json.load(response)
            data['current']['temperature_2m']
            try:
                air_url='https://air-quality-api.open-meteo.com/v1/air-quality?latitude=30.81&longitude=73.45&current=pm2_5,pm10,us_aqi,european_aqi&timezone=Asia%2FKarachi'
                with urllib.request.urlopen(air_url,timeout=10) as response:
                    data['air']=json.load(response).get('current',{})
            except (OSError,ValueError,KeyError,TypeError):
                data['air']={}
            forecast=data

        except (OSError,ValueError,KeyError,TypeError):
            GLib.timeout_add_seconds(60, retry)
    threading.Thread(target=fetch,daemon=True).start()
    return True
def retry():
    if forecast is None:
        weather()
    return False
glass=Gtk.CssProvider()
dock.get_style_context().add_provider(glass,700)
def position(*_):
    width,height=dock.get_size()
    dock.move(rect.x+(rect.width-width)//2,rect.y+rect.height-height-px(24))
ui.round_edges(dock,px(22))
dock.connect('size-allocate',position)
def refresh_theme(force=False):
    before=ui.options['wallpaper']
    was_light=desk.get_style_context().has_class('light')
    if ui.read() or force or was_light!=ui.daylight():
        if not force:ui.apply()
        if force or before!=ui.options['wallpaper'] or was_light!=ui.daylight():wallpaper()
        if ui.daylight():dock.get_style_context().add_class('light')
        else:dock.get_style_context().remove_class('light')
        for name,img in dock_icons:
            img.set_from_pixbuf(ui.pix(name,px(max(32,min(52,ui.options['dock'])))))
        alpha=ui.options['glass']/100
        if ui.daylight():
            glass.load_from_data(b'#dock {background:linear-gradient(125deg,#d3eaff,#b3d3fc,#b9c9fb);border-color:white;}')
            return True
        glass.load_from_data(('#dock {background:linear-gradient(115deg,rgba(0,94,205,.44),rgba(8,15,48,'+str(alpha)+'),#101639),url("'+(base/'panel.jpg').as_uri()+'");background-size:cover;}').encode())
    return True
refresh_theme(True)
dock.show_all()
position()
def sync_desktop():
    active=Gdk.Screen.get_default().get_active_window()
    own=(desk,dock,launcher,controls,preview)
    if active:
        working=all(not w or active!=w.get_window() for w in own)
    else:
        working=any(w.get_visible() and w not in own and w.get_window_type()==Gtk.WindowType.TOPLEVEL for w in Gtk.Window.list_toplevels())
    brand.set_visible(not working)
    for item in (clock,today):item.set_visible(not working and not active_modes[1])
    return True
GLib.timeout_add(240,sync_desktop)
GLib.timeout_add_seconds(2,refresh_theme)
GLib.timeout_add_seconds(6,lambda:(weather(),False)[1])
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
Gtk.main()
