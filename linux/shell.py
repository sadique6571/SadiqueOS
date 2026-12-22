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
#dock button {{padding:{px(4)}px;border-radius:{px(12)}px;}}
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
#dock #tile {{background:linear-gradient(145deg,#25396c,#060c2c,#1a2553);border:1px solid #32467c;}}
#launcher, #panel {{background:linear-gradient(125deg,rgba(5,47,98,.54),rgba(8,13,46,.74),rgba(42,23,104,.55)),url("{(base/'panel.jpg').as_uri()}");background-size:cover;}}
#panel button {{border-radius:{px(12)}px;padding:5px;}}
#panel #bar {{border:1px solid #314675; padding:4px {px(16)}px;}}
#panel scale trough, #panel scale highlight {{min-height:{px(13)}px;border-radius:{px(8)}px;}}
#panel scale slider {{min-width:{px(20)}px;min-height:{px(20)}px;}}
#panel #heading {{font-size:{px(27)}px;}}
#panel #hero {{font-weight:normal;font-size:{px(43)}px;}}
#panel button:checked, #panel #selected {{background:linear-gradient(135deg,#014ca0,#0096b5,#0073c1);border-color:#64efff;}}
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
row=Gtk.Box(spacing=px(13),border_width=px(6))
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
    h.set_decoration_layout(':minimize,maximize,close')
    w.set_titlebar(h)
    w.set_position(Gtk.WindowPosition.CENTER)
    box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=16,border_width=28)
    w.add(box)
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
    for button,asset in [(pinned,'starred'),(all_apps,'view-grid')]:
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
            col.add(ui.icon(n,px(54)))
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
    w.connect('size-allocate',lambda win,a:win.move((rect.width-a.width)//2,max(0,rect.height-px(130)-a.height)))
    w.show_all()
    w.present()
    pinned.grab_focus()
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
    box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6,border_width=px(8))
    card.add(box)
    header=Gtk.Box(spacing=9)
    header.add(ui.icon('folder',px(24)))
    header.add(Gtk.Label(label='Files'))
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
    box.add(Gtk.Label(label='Files',name='badge',halign=Gtk.Align.CENTER))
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
for name,title,action in apps:
    button=Gtk.Button(tooltip_text=title,name='tile' if name=='logo' else 'appicon')
    pix=ui.pix(name,px(44))
    button.set_size_request(px(61),px(59))
    icon=Gtk.Image.new_from_pixbuf(pix)
    dock_icons.append((name,icon))
    def resize(_,event,n=name,image=icon):
        size=px(ui.options['dock']+(6 if event.type==Gdk.EventType.ENTER_NOTIFY else 0))
        if ui.options['motion']:image.set_from_pixbuf(ui.pix(n,min(px(56),size)))
        return False
    button.connect('enter-notify-event',resize)
    button.connect('leave-notify-event',resize)
    if title=='Files':
        files_button=button
        button.set_has_tooltip(False)
        button.connect('enter-notify-event',schedule_preview)
        button.connect('leave-notify-event',hide_preview)
    button.add(icon)
    button.connect('clicked',lambda _,f=action:(hide_preview(),f()))
    row.add(button)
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
    power=Gtk.Button(tooltip_text='Power')
    power.add(ui.symbol('system-shutdown',px(21)))
    power.connect('clicked',lambda _:launch('sadique-center','Power'))
    hdr.add(power)
    b.add(hdr)
    controls=w
    w.connect('destroy',lambda *_:globals().update(controls=None))
    w.set_name('panel')
    if ui.daylight():w.get_style_context().add_class('light')
    w.set_position(Gtk.WindowPosition.NONE)
    w.set_default_size(ref_px(503),ref_px(661))
    w.connect('size-allocate',lambda obj,a:obj.move(rect.width-a.width-ref_px(12),max(ref_px(16),(rect.height-a.height)//2)))
    b.set_border_width(px(14))
    b.set_spacing(px(12))
    def pair():
        line=Gtk.Box(spacing=px(9),homogeneous=True)
        b.add(line)
        return line
    current=forecast and forecast.get('current')
    code=current['weather_code'] if current else -1
    summary='Offline' if not current else ('Clear' if code==0 else 'Cloudy' if code<=3 else 'Fog' if code<=48 else 'Rain' if code<=67 else 'Snow' if code<=77 else 'Showers' if code<95 else 'Storm')
    temp=str(round(current['temperature_2m']))+'°C' if current else '—°C'
    weatherbar=Gtk.Box(name='weather',spacing=px(16))
    daytime=6<=datetime.datetime.now(zone).hour<18
    source=None if daytime else GdkPixbuf.Pixbuf.new_from_file_at_scale(
        str(base/'nasa/moon0.jpg'),px(103),px(103),True)
    weathericon=Gtk.DrawingArea()
    weathericon.set_size_request(px(168),px(121))
    def paint_sky(widget,cr):
        import cairo,math
        width,height=widget.get_allocated_width(),widget.get_allocated_height()
        x,y=width/2,height/2
        radius=min(width,height)*.34
        if daytime:
            # Draw the sun as vector artwork at the widget's final size.  The
            # previous NASA/SDO texture looked like a dull orange ball; this
            # version has a white-hot centre, warm rim, rays and outer glow
            # and remains sharp at every display resolution.
            glow=cairo.RadialGradient(x,y,radius*.25,x,y,radius*1.85)
            glow.add_color_stop_rgba(0,1,.91,.48,.72)
            glow.add_color_stop_rgba(.42,1,.68,.16,.38)
            glow.add_color_stop_rgba(1,1,.48,.05,0)
            cr.set_source(glow)
            cr.paint()
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            for index in range(12):
                angle=index*math.pi/6
                inner=radius*1.13
                outer=radius*(1.48 if index%2==0 else 1.34)
                cr.set_source_rgba(1,.76,.25,.82 if index%2==0 else .58)
                cr.set_line_width(max(2,radius*.075))
                cr.move_to(x+math.cos(angle)*inner,y+math.sin(angle)*inner)
                cr.line_to(x+math.cos(angle)*outer,y+math.sin(angle)*outer)
                cr.stroke()
            core=cairo.RadialGradient(x-radius*.28,y-radius*.32,radius*.08,x,y,radius)
            core.add_color_stop_rgb(0,1,1,.96)
            core.add_color_stop_rgb(.34,1,.94,.58)
            core.add_color_stop_rgb(.72,1,.72,.16)
            core.add_color_stop_rgb(1,.98,.43,.05)
            cr.set_source(core)
            cr.arc(x,y,radius,0,2*math.pi)
            cr.fill_preserve()
            cr.set_source_rgba(1,.88,.42,.9)
            cr.set_line_width(max(1.5,radius*.035))
            cr.stroke()
            highlight=cairo.RadialGradient(x-radius*.34,y-radius*.38,0,
                                           x-radius*.34,y-radius*.38,radius*.62)
            highlight.add_color_stop_rgba(0,1,1,1,.78)
            highlight.add_color_stop_rgba(1,1,1,1,0)
            cr.set_source(highlight)
            cr.arc(x,y,radius,0,2*math.pi)
            cr.fill()
        else:
            radius=min(source.get_width(),source.get_height())*.46
            shadow=cairo.RadialGradient(x,y,0,x,y,radius*1.4)
            shadow.add_color_stop_rgba(.4,.62,.74,1,.62)
            shadow.add_color_stop_rgba(1,.2,.25,.7,0)
            cr.set_source(shadow)
            cr.paint()
            cr.save()
            cr.arc(x,y,radius,0,2*math.pi)
            cr.clip()
            Gdk.cairo_set_source_pixbuf(cr,source,x-source.get_width()/2,y-source.get_height()/2)
            cr.paint()
            cr.restore()
        if code>0:
            for dx,dy,r in [(-.58,.62,.25),(-.1,.58,.42),(.33,.68,.28),(.76,.76,.18)]:
                mist=cairo.RadialGradient(x+radius*dx,y+radius*dy,0,x+radius*dx,y+radius*dy,radius*r*1.8)
                mist.add_color_stop_rgba(0,.92,.97,1,.88)
                mist.add_color_stop_rgba(1,.59,.79,1,0)
                cr.set_source(mist)
                cr.paint()
    weathericon.connect('draw',paint_sky)
    weatherbar.add(weathericon)
    weatherbar.pack_start(Gtk.Box(),True,True,0)
    report=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=2,valign=Gtk.Align.CENTER)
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
        line=Gtk.Box(spacing=12,name='bar')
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
                if not value:label.set_text('N/A');return
                n=int(value[1])
            else:
                monitor[0]=next((l.split()[0] for l in raw.splitlines() if ' connected ' in l),None)
                if not monitor[0]:label.set_text('N/A');return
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
        url='https://api.open-meteo.com/v1/forecast?latitude=30.81&longitude=73.45&current=temperature_2m,weather_code&timezone=Asia%2FKarachi&forecast_days=2'
        try:
            with urllib.request.urlopen(url,timeout=10) as response:
                data=json.load(response)
            data['current']['temperature_2m']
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
