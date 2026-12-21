"""Shared Midnight Indigo styling and live session preferences."""
import json
from pathlib import Path
from gi.repository import Gtk, Gdk, GdkPixbuf

assets = Path('/usr/local/share/sadique')
prefs = Path.home()/'.config/sadique/appearance.json'
colors = ['#00def8', '#588bff', '#aa7aff', '#ff76cf', '#42e5c3']
defaults = dict(accent=0, glass=68, size=16, motion=True, contrast=False,
                pointer=24, wallpaper=0, dock=44)
options = defaults.copy()
provider = Gtk.CssProvider()
stamp = None

def icon(name, size):
    return Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(
        str(assets/(name+'.svg')), size, size, True))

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

def apply():
    accent = colors[options['accent'] % len(colors)]
    surface = '#000000' if options['contrast'] else '#0b1735'
    tint = '#060816' if options['contrast'] else '#182c60'
    size = max(13, min(options['size'], 21))
    css = """
    window, #panel, #launcher, headerbar, #side {
      background:linear-gradient(128deg,TINT,SURFACE,SURFACE,#141942);
      color:white; font-family:Lato; font-size:SIZEpx;
    }
    headerbar {padding:8px; border-bottom:1px solid #384d82;}
    headerbar .title, #heading {color:white; font-weight:bold;}
    #heading {font-size:23px;}
    #panel, #launcher, #dock {border:1px solid ACCENT; border-radius:20px;}
    #dock button, #app {background:transparent; border:1px solid transparent;}
    button, #panel button, entry, #drive, #card {
      background:linear-gradient(115deg,#21396c,#101e40);
      color:white; border:1px solid #40588a; border-radius:12px;
      padding:8px 13px; box-shadow:none; text-shadow:none;
    }
    #card {padding:15px;}
    button:hover, #panel button:hover, #dock button:hover, #app:hover {
      background:#293f86; border-color:ACCENT;
    }
    button:focus, entry:focus {border-color:ACCENT;}
    #side button#selected, #selected, #save, button:checked, switch:checked {
      background:linear-gradient(125deg,#086999,#3543ad); border:1px solid ACCENT; color:white;
    }
    scale trough, progressbar trough {background:#314878;min-height:9px;border-radius:8px;}
    scale highlight, progressbar progress {background:ACCENT;min-height:9px;border-radius:8px;}
    scale slider {background:white;min-width:16px;min-height:16px;}
    #muted {color:#c3d6f9;}
    #danger {color:#ff8997;}
    treeview.view, textview text {background:white;color:#101e42;border-color:#d3def1;}
    treeview.view:selected, textview text selection {background:#3543ad;color:white;}
    """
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
