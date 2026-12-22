"""Shared Midnight Indigo styling and live session preferences."""
import json, math, cairo
from functools import lru_cache
from pathlib import Path
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib

assets = Path('/usr/local/share/sadique')
prefs = Path.home()/'.config/sadique/appearance.json'
colors = ['#00def8','#588bff','#7262ff','#aa7aff','#ff76cf','#ff687e','#ffb954','#a5ef60','#42e5c3']
defaults = dict(accent=0, glass=62, size=16, motion=True, contrast=False,
                pointer=24, wallpaper=0, dock=44, theme=0)
options = defaults.copy()
provider = Gtk.CssProvider()
stamp = None

# Individually clipped icons from the S menu and Store reference artwork.
indigo=('folder','browser','photos','store','dock_control','dock_writer','dock_sheets',
        'video','mail','calculator','firefox','vlc','gimp','libreoffice')
@lru_cache(maxsize=1)
def atlas():
    return GdkPixbuf.Pixbuf.new_from_file(str(assets/'indigo-icons.png'))

@lru_cache(maxsize=100)
def pix(name,size):
    if name in indigo:
        i=indigo.index(name)
        if i<10:
            tile=atlas().new_subpixbuf(i*72,0,72,72)
            width=size
        else:
            tile=atlas().new_subpixbuf((i-10)*144,72,144,112)
            width=round(size*144/112)
        return tile.scale_simple(width,size,GdkPixbuf.InterpType.BILINEAR)
    return GdkPixbuf.Pixbuf.new_from_file_at_scale(str(assets/(name+'.svg')),size,size,True)

def icon(name,size):
    return Gtk.Image.new_from_pixbuf(pix(name,size))

def round_edges(win,radius=18):
    last=None
    def allocated(w,*_):
        nonlocal last
        window=w.get_window()
        if window is None:return
        width,height=window.get_width(),window.get_height()
        if min(width,height)<radius*2 or (width,height)==last:return
        last=width,height
        shape=cairo.Region(cairo.RectangleInt(0,radius,width,height-2*radius))
        for y in range(radius):
            inset=round(radius-math.sqrt(radius**2-(radius-1-y)**2))
            for v in (y,height-y-1):
                shape.union(cairo.RectangleInt(inset,v,width-inset*2,1))
        window.shape_combine_region(shape,0,0)
    win.connect('size-allocate',allocated)
    win.connect('map',allocated)


def read():
    global stamp
    try:
        current = prefs.stat().st_mtime_ns
        if stamp == current:
            return False
        data = json.loads(prefs.read_text())
        for k, default in defaults.items():
            v = data.get(k)
            if type(v) is type(default) and 0 <= v <= 100:
                options[k] = v
        stamp = current
    except (OSError, ValueError, AttributeError):
        return False
    return True

def daylight():
    import time
    return not options['contrast'] and (options['theme']==1 or
        options['theme']==2 and 7<=time.localtime().tm_hour<18)

def apply():
    accent = colors[options['accent'] % len(colors)]
    surface = '#000000' if options['contrast'] else '#060d2b'
    tint = '#060816' if options['contrast'] else '#10275e'
    size = round(max(13, min(options['size'], 21))*min(1.31,max(1,Gdk.Screen.height()/820)))
    css = """
    window, #panel, #launcher, headerbar, #side {
      background:linear-gradient(128deg,TINT,SURFACE,SURFACE,#131748);
      color:white; font-family:Lato; font-size:SIZEpx;
    }
    window {border:1px solid #269bd0; border-radius:18px;box-shadow:inset 0 1px 6px rgba(22,195,255,.26);}
    decoration {box-shadow:none; border:0; background:transparent;}
    headerbar {padding:9px 14px;background:linear-gradient(132deg,rgba(20,48,100,.8),rgba(5,10,42,.74),rgba(19,28,84,.77));border:1px solid #2b73ae;border-radius:16px 16px 0 0;}
    headerbar button.titlebutton {min-width:26px;min-height:26px;padding:3px;border-radius:8px;}
    headerbar button.close:hover {background:#b33868;}
    #side {padding:10px; border:1px solid #273c69;border-radius:17px;background:linear-gradient(145deg,rgba(13,28,66,.8),rgba(5,9,32,.76));}
    #side button {background:transparent;border-color:transparent;padding:8px;}
    #side button:hover {background:rgba(21,73,158,.8);}
    #side button image {margin-right:10px;}
    scrolledwindow, viewport {background:transparent;}
    list, #process.view {background:#091436;color:#ecf2ff;}
    list row:selected, #process.view:selected {background:#164f8c;}
    #bar {background:rgba(13,25,65,.9);padding:9px;border-radius:14px;}
    #transport {background:rgba(10,20,58,.86);border:1px solid #396294;padding:9px;border-radius:19px;}
    #transport button {border-radius:22px;min-width:24px;min-height:24px;padding:9px;}
    #transport #play {border-radius:36px;padding:12px; background:linear-gradient(120deg,#00dffb,#026bdc);}
    #song button {border-radius:50%;padding:0;min-width:2.9em;min-height:2.9em;}
    #song #play {min-width:3.8em;min-height:3.8em; background:linear-gradient(135deg,#007fff,#04e4fa,#0081fa);border:1px solid #53eeff;box-shadow:0 0 16px rgba(0,153,255,.52);}
    #song button:not(#play) {margin-top:.45em;margin-bottom:.45em;}
    #song button:checked {background:#0468c1;border-color:ACCENT;}
    #warning {background:rgba(167,101,15,.21);color:#ffe4a0;border:1px solid #bb7e22;border-radius:12px;padding:9px;}
    headerbar .title, #heading {color:white; font-weight:bold;}
    #heading {font-size:1.36em;}
    #monitor {padding:5px;background:#020416;border:2px solid #7f8ecb;border-radius:9px;}
    #office {padding:7px;background:rgba(16,26,66,.8);border-radius:10px;}\n    #office button {min-width:18px;padding:7px 11px;}\n    #caption {font-size:1.17em; margin-left:6px;}
    #mini {font-size:.85em;}
    #side button#selected {padding:8px;}
    #side button {font-size:1.03em;}
    entry placeholder {color:#bac9e8;}
    #brandline {font-size:1.5em;}
    #hero {font-weight:500;font-size:1.94em;}
    #rail {padding:9px 12px;color:#bcd2f1;}
    #side label#selected, #side label#rail {font-size:1.14em;}
    button:disabled, #save:disabled {background:rgba(70,86,132,.27);border-color:#425277;color:#909bb3;box-shadow:none;}
    #selected {padding:9px;border-radius:12px;}
    #subtle {background:transparent;border:0;padding:5px;}
    #badge {padding:6px;border-radius:10px;color:ACCENT;background:rgba(0,159,255,.12);}
    #tag {font-size:.85em;color:#bdccf0;}
    #card, #drive, #bar {box-shadow:inset 0 1px 2px rgba(117,174,255,.16);}
    #panel, #launcher, #dock {border:1px solid #3e82bb; border-radius:20px;}
    #dock button, #app {background:transparent; border:1px solid transparent;}
    button, #panel button, entry, #drive, #card {
      background:linear-gradient(115deg,rgba(34,59,113,.77),rgba(12,23,57,.78));
      color:white; border:1px solid #40588a; border-radius:12px;
      padding:8px 13px; box-shadow:none; text-shadow:none;
    }
    #card {padding:13px;border-radius:16px;} #side button image {margin-right:14px;} #dock, #launcher, #panel {box-shadow:inset 0 1px 6px rgba(16,200,255,.26);}
    button:hover, #panel button:hover, #dock button:hover, #app:hover {
      background:#293f86; border-color:ACCENT;
    }
    button:focus, entry:focus {border-color:ACCENT;}
    #side button#selected, #selected, #save, button:checked, switch:checked {
      background:linear-gradient(130deg,#054684,#007eab,#075ca7);box-shadow:inset 0 1px 12px rgba(24,243,255,.55); border:1px solid ACCENT; color:white;
    }
    scale trough, progressbar trough {background:#314878;min-height:9px;border-radius:8px;}
    scale highlight, progressbar progress {background:linear-gradient(105deg,#008bff,ACCENT);min-height:9px;border-radius:8px;}
    #diskbar trough, #diskbar progress {min-height:14px;border-radius:9px;}
    scale slider {background:white;min-width:16px;min-height:16px;}
    #muted {color:#c3d6f9;}
    #danger {color:#ff8997;}
    treeview.view, textview text {background:white;color:#101e42;border-color:#d3def1;}
    treeview.view:selected, textview text selection {background:#3543ad;color:white;}
    """
    css += '\n#creative {border:1px solid #4663ac;border-radius:18px;padding:24px;background-image:url("'+(assets/'creative.jpg').as_uri()+'");background-size:cover;background-position:center;}'
    if not options['contrast']:
        css += '\nwindow { background-image:url("'+(assets/'panel.jpg').as_uri()+'"); background-size:cover; }'
    if not options['contrast']:
        css += """
        headerbar {background:linear-gradient(118deg,rgba(24,52,106,.62),rgba(7,12,38,.64),rgba(24,36,86,.54));border:0;border-bottom:1px solid #2d487b;}
        headerbar button.titlebutton {min-width:30px;min-height:30px;border-radius:9px;}
        #side {background:rgba(6,14,44,.32);border:0;border-right:1px solid #253e6b;border-radius:0;}
        #side button {font-size:1.12em;}
        #card {border-color:#36527c;box-shadow:inset 0 2px 8px rgba(70,150,234,.14);}
        """
    if daylight():
        css +=  '''
        window, headerbar, #side {background:linear-gradient(125deg,#e9f3ff,#d7e3ff);color:#142651;}
        button, entry, #card, #bar, #drive {background:#f5faff;color:#142651;border-color:#afc2ea;}
        entry placeholder {color:#445574;}
        #heading, #muted, #rail, #tag, #hero, headerbar .title {color:#213a6c;}
        button:hover, #side button:hover {background:#c3e3ff;}
        #panel, #launcher, #creative, #desktop, #market, #suite headerbar, #suite #ribbon, #suite #formula {color:white;}
        #panel #heading, #panel #hero, #creative #hero, #launcher #heading {color:white;}
        '''
    provider.load_from_data(css.replace('TINT',tint).replace('SURFACE',surface)
                           .replace('SIZE',str(size)).replace('ACCENT',accent).encode())
    settings = Gtk.Settings.get_default()
    settings.set_property('gtk-enable-animations', options['motion'])
    settings.set_property('gtk-cursor-theme-size', max(16,min(options['pointer'],64)))

def change(key, value):
    options[key] = value
    prefs.parent.mkdir(parents=True, exist_ok=True)
    tmp = prefs.with_suffix('.tmp')
    tmp.write_text(json.dumps(options))
    tmp.replace(prefs)
    apply()

def install():
    read()
    apply()
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),provider,650)

def place(win,width=.73,height=.76,mid=.435):
    """Reserve the lower edge for the dock and keep smaller X11 screens usable."""
    rect=Gdk.Display.get_default().get_monitor(0).get_geometry()
    win.set_position(Gtk.WindowPosition.NONE)
    win.set_default_size(round(rect.width*width),max(340,round(rect.height*height)-56))
    def center():
        if not win.get_visible():return False
        w,h=win.get_size()
        win.move(rect.x+max(0,(rect.width-w)//2),rect.y+max(0,round(rect.height*mid-h/2)))
        return False
    win.connect('map',lambda *_:GLib.idle_add(center,priority=GLib.PRIORITY_HIGH_IDLE))

def symbol(name,size=23):
    img=Gtk.Image.new_from_icon_name(name+'-symbolic',Gtk.IconSize.BUTTON)
    img.set_pixel_size(size)
    return img

def title(header,caption):
    header.set_custom_title(Gtk.Label())
    header.pack_start(Gtk.Label(label=caption,xalign=0,name='caption'))
