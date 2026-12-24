"""Shared Midnight Indigo styling and live session preferences."""
import atexit, json, math, os, re, shutil, subprocess, time, cairo
from functools import lru_cache
from pathlib import Path
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib

assets = Path('/usr/local/share/sadique')
prefs = Path.home()/'.config/sadique/appearance.json'

# The design references are authored on a 1672x941 canvas.  Existing layout
# constants predate that canvas and are expressed in 1280x720 units, so keep
# both coordinate systems explicit: px() preserves the established geometry
# through 1080p and then continues scaling for larger displays, while ref_px()
# accepts measurements taken directly from the 1672x941 reference artwork.
DESIGN_WIDTH = 1672
DESIGN_HEIGHT = 941
LEGACY_WIDTH = 1280
LEGACY_HEIGHT = 720
MAX_UI_SCALE = 2.25

TOKENS = {
    'radius_window': 24,
    'radius_panel': 24,
    'radius_card': 21,
    'radius_control': 16,
    'space_xs': 5,
    'space_sm': 10,
    'space_md': 16,
    'space_lg': 24,
    'border_glass': '#3e82bb',
    'border_soft': '#40588a',
    'surface_dark': '#060d2b',
    'surface_tint': '#10275e',
    'text_primary': '#ffffff',
    'text_muted': '#c3d6f9',
    # One glass intensity for every major surface.  The slider may move
    # this single level a little, but dock/panels/windows/dialogs/cards
    # must never drift back to separate alpha/blur/glow values.
    'glass_alpha': 0.88,
    'glass_blur': 9,
    'glass_border_alpha': 0.55,
    'glass_glow_alpha': 0.16,
}

def _screen_size(width=None, height=None):
    if width is None or height is None:
        rect = Gdk.Display.get_default().get_monitor(0).get_geometry()
        width = rect.width if width is None else width
        height = rect.height if height is None else height
    return width, height

def ui_scale(width=None, height=None):
    """Scale for the established 1280x720 layout units.

    The old 1.5 cap made 1440p and 4K use exactly the 1080p control size.
    Continue proportionally on larger displays, with a conservative cap so
    content windows still gain usable workspace instead of becoming posters.
    """
    width, height = _screen_size(width, height)
    return max(.45, min(MAX_UI_SCALE, width / LEGACY_WIDTH, height / LEGACY_HEIGHT))

def reference_scale(width=None, height=None):
    """Scale for measurements taken directly from the 1672x941 references."""
    width, height = _screen_size(width, height)
    return max(.35, min(MAX_UI_SCALE * LEGACY_WIDTH / DESIGN_WIDTH,
                         width / DESIGN_WIDTH, height / DESIGN_HEIGHT))

def px(value, width=None, height=None):
    return round(value * ui_scale(width, height))

def ref_px(value, width=None, height=None):
    return round(value * reference_scale(width, height))

def token_px(name, width=None, height=None):
    return ref_px(TOKENS[name], width, height)

def glass_alpha():
    """The single readable glass alpha used by every major surface.

    The Appearance slider moves the whole desktop together inside a
    narrow readable band; it no longer makes one panel clear and
    another nearly opaque.  Default 70 -> 0.88.
    """
    value=max(30,min(95,options.get('glass',defaults['glass'])))
    return round(0.84+(value-30)*0.08/65,3)

def glass_gradient(light=False):
    alpha=glass_alpha()
    if options.get('contrast'):
        return 'linear-gradient(128deg,#060816,#000000,#060816)'
    if light:
        return ('linear-gradient(128deg,rgba(233,243,255,%.3f),'
                'rgba(215,227,255,%.3f),rgba(202,218,250,%.3f))'
                % (alpha,alpha,alpha))
    return ('linear-gradient(128deg,rgba(24,58,118,%.3f),'
            'rgba(7,14,48,%.3f),rgba(24,34,92,%.3f))'
            % (alpha,alpha,alpha))

def glass_css():
    """Final shared-glass layer, loaded above app-local CSS.

    App files still own layout and accent states; this layer only
    normalizes surface intensity so the dock, launcher, Control
    Center, popups, app windows/headers, Settings/Store/Tasks, Files,
    Writer/Sheets, Installer, Browser, Terminal and dialogs read as
    one material instead of several transparency levels.
    """
    alpha=glass_alpha()
    border=TOKENS['glass_border_alpha']
    glow=TOKENS['glass_glow_alpha']
    light=daylight()
    surface=glass_gradient(light)
    text='#142651' if light else 'white'
    css=f'''
    window, #panel, #launcher, #dock, #commandbar, #switcher,
    #shotPreview, #weather, headerbar,
    #side, #card, #bar, #drive, #transport, #office, #browserWindow,
    #filesWindow, #suite, #suite headerbar, #suite #ribbon,
    #suite #formula, #suite #tabs, #suite #foot, #terminalWindow,
    #installerWindow, #greeterCard, #loginCard, dialog, messagedialog,
    filechooser, popover, menu, tooltip, combobox window,
    #sadiqueDialog, #dialogHeader {{
      background-image:{surface};
      border-color:rgba(69,200,242,{border});
      box-shadow:inset 0 1px 0 rgba(190,240,255,.28),
        inset 0 -10px 18px rgba(0,8,36,.28),
        0 10px 28px rgba(0,8,36,.38),0 0 12px rgba(0,174,255,{glow});
    }}
    #panel button, #launcher #filter, #launcher #app:hover,
    #launcher entry, #commandbar entry, #switcher #card, button, entry,
    #dialogBtn {{
      background-image:{surface};
      border-color:rgba(92,140,205,{border});
      box-shadow:inset 0 1px 0 rgba(190,240,255,.24),
        inset 0 -8px 14px rgba(0,8,36,.26),
        0 5px 14px rgba(0,8,36,.32),0 0 9px rgba(0,174,255,{glow});
    }}
    #side button, #dock button, #app, #subtle, headerbar button.titlebutton {{
      box-shadow:none;
    }}
    #selected, #side button#selected, #save, button:checked,
    switch:checked, button.suggested-action, button.default,
    #dialogBtnPrimary {{
      background-image:linear-gradient(130deg,rgba(0,119,200,{alpha}),rgba(0,169,221,{alpha}),rgba(18,198,238,{alpha}));
      border-color:rgba(127,244,255,.72);color:white;
    }}
    #dialogBtnDanger, button.destructive-action {{
      background-image:linear-gradient(130deg,rgba(165,31,77,{alpha}),rgba(232,62,107,{alpha}));
    }}
    #sadiqueGhost {{background:transparent;background-image:none;border:0;box-shadow:none;}}
    /* Reference resting state: dock/launcher icons are plain on the
       shared glass. No individual tile/border until hover/selected. */
    #dock button, #dock button:focus, #dock button:active,
    #launcher #app, #dock #dockCell, #dock #trayCell {{
      background:transparent;background-image:none;
      border-color:transparent;box-shadow:none;padding:0;
    }}
    #dock button:hover {{
      background-image:radial-gradient(circle at 50% 50%,rgba(0,220,255,.20),rgba(0,120,220,.08) 62%,transparent 78%);
      border-color:rgba(127,244,255,.42);
      box-shadow:0 0 14px rgba(0,205,255,.25);padding:0;
    }}
    #showDesktopHotspot {{background:transparent;background-image:none;border:0;box-shadow:none;}}
    #showDesktopHotspot:hover {{background:rgba(0,220,255,.35);}}
    #panel #plainPower {{background:transparent;background-image:none;border-color:transparent;box-shadow:none;padding:0;}}
    #panel #plainPower:hover {{background:rgba(0,190,255,.16);border-color:rgba(127,244,255,.45);}}
    '''
    if light:
        css += f'''
        #panel, #launcher, #commandbar, #switcher, #shotPreview {{
          color:{text};
        }}
        #panel #heading, #panel #hero, #launcher #heading {{color:{text};}}
        '''
    return css
colors = ['#00def8','#588bff','#7262ff','#aa7aff','#ff76cf','#ff687e','#ff8a3d','#ffd23d','#8fe33d','#2ee66b','#12d8c8']
defaults = dict(accent=0, glass=70, glass_blur=9, size=16, motion=True, contrast=False,
                pointer=24, wallpaper=0, dock=44, theme=0, sticky=False, effects=True,
                tiling=True, keyboard='us', paper='oficio', margins='narrow',
                desktop_weather=True)
options = defaults.copy()

# Printer default: Oficio page, narrow margins (user hidayat 2026-12-24).
PAPER_MM = {'oficio': (216.0, 340.0), 'a4': (210.0, 297.0),
            'legal': (215.9, 355.6), 'letter': (215.9, 279.4)}
MARGIN_IN = {'narrow': 0.5, 'normal': 1.0, 'wide': 1.5}

def paper_mm():
    return PAPER_MM.get(str(options.get('paper', 'oficio')).lower(), PAPER_MM['oficio'])

def margin_inches():
    return MARGIN_IN.get(str(options.get('margins', 'narrow')).lower(), 0.5)

def print_page_setup(landscape=False):
    """Gtk.PageSetup: default paper (Oficio) + narrow margins."""
    w, h = paper_mm()
    if landscape:
        w, h = h, w
    name = str(options.get('paper', 'oficio')).capitalize()
    setup = Gtk.PageSetup()
    setup.set_paper_size(Gtk.PaperSize.new_custom(name, name, w, h, Gtk.Unit.MM))
    setup.set_orientation(Gtk.PageOrientation.LANDSCAPE if landscape
                          else Gtk.PageOrientation.PORTRAIT)
    m = margin_inches() * 25.4
    setup.set_top_margin(m, Gtk.Unit.MM)
    setup.set_bottom_margin(m, Gtk.Unit.MM)
    setup.set_left_margin(m, Gtk.Unit.MM)
    setup.set_right_margin(m, Gtk.Unit.MM)
    return setup

def print_settings():
    settings = Gtk.PrintSettings()
    settings.set_paper_size(print_page_setup().get_paper_size())
    return settings
provider = Gtk.CssProvider()
glass_provider = Gtk.CssProvider()
stamp = None

# Icon provenance: Colloid (GPLv3) ya SadiqueOS ke apne vector SVG.
# Default icons OpenHarmony nahi hain; unknown atlas istemal nahi hota.
@lru_cache(maxsize=100)
def pix(name,size):
    return GdkPixbuf.Pixbuf.new_from_file_at_scale(
        str(assets/(name+'.svg')),size,size,True)

def trim_center_pixbuf(source,size):
    """Trim transparent padding, fit artwork inside size x size, and paste
    it on a transparent square canvas at the exact center.  Icon artwork
    (notably the S logo) carries uneven transparent margins, so centering
    the untrimmed pixbuf leaves the visible glyph off-center in its box."""
    if not source.get_has_alpha():
        return source.scale_simple(size,size,GdkPixbuf.InterpType.HYPER)
    width,height=source.get_width(),source.get_height()
    data=source.get_pixels();stride=source.get_rowstride();channels=source.get_n_channels()
    min_x,min_y,max_x,max_y=width,height,-1,-1
    for y in range(height):
        row=y*stride
        for x in range(width):
            if data[row+x*channels+3]>10:
                if x<min_x:min_x=x
                if x>max_x:max_x=x
                if y<min_y:min_y=y
                if y>max_y:max_y=y
    if max_x<0:
        return source.scale_simple(size,size,GdkPixbuf.InterpType.HYPER)
    crop=source.new_subpixbuf(min_x,min_y,max_x-min_x+1,max_y-min_y+1)
    scale=min(size/crop.get_width(),size/crop.get_height())
    fitted_w=max(1,round(crop.get_width()*scale));fitted_h=max(1,round(crop.get_height()*scale))
    fitted=crop.scale_simple(fitted_w,fitted_h,GdkPixbuf.InterpType.HYPER)
    canvas=GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB,True,8,size,size)
    canvas.fill(0)
    fitted.composite(canvas,(size-fitted_w)//2,(size-fitted_h)//2,fitted_w,fitted_h,
                     (size-fitted_w)//2,(size-fitted_h)//2,1,1,GdkPixbuf.InterpType.NEAREST,255)
    return canvas

@lru_cache(maxsize=100)
def centered_pix(name,size):
    return trim_center_pixbuf(pix(name,size*2),size)

def icon(name,size):
    # Render vector artwork at the monitor's device scale, then present it at
    # the requested logical size.  This keeps SVG icons sharp at 125-200%
    # display scaling instead of letting GTK upscale a 100% pixbuf.
    try:
        factor = max(1, Gdk.Display.get_default().get_monitor(0).get_scale_factor())
    except (AttributeError, GLib.Error):
        factor = 1
    image = Gtk.Image.new_from_pixbuf(pix(name, round(size * factor)))
    image.set_pixel_size(size)
    return image

def round_edges(win,radius=None):
    if radius is None:radius=token_px('radius_window')
    # A hard X11 shape alone leaves black wedges between the shape and the
    # CSS rounded background.  Use an RGBA visual and clear the backing store
    # to transparent so wallpaper shows outside the glass rim.
    screen=win.get_screen()
    visual=screen.get_rgba_visual() if screen else None
    if visual is not None and screen.is_composited():
        win.set_visual(visual)
        win.set_app_paintable(True)
        def clear_backing(widget,cr):
            cr.save()
            cr.set_operator(cairo.OPERATOR_SOURCE)
            cr.set_source_rgba(0,0,0,0)
            cr.paint()
            cr.restore()
            return False
        win.connect('draw',clear_backing)
    last=None
    def allocated(w,*_):
        nonlocal last
        window=w.get_window()
        if window is None:return
        width,height=window.get_width(),window.get_height()
        maximized=bool(getattr(w,'is_maximized',lambda:False)())
        try:
            state=window.get_state()
            fullscreen=bool(state & Gdk.WindowState.FULLSCREEN)
        except Exception:
            fullscreen=False
        key=(width,height,maximized,fullscreen)
        if min(width,height)<8 or key==last:return
        last=key
        if maximized or fullscreen or min(width,height)<radius*2:
            # A stale rounded X shape on a maximized window leaves black
            # wedges and can clip the first repaint.  Maximized means a
            # plain rectangle; restore reapplies the rounded shape.
            window.shape_combine_region(
                cairo.Region(cairo.RectangleInt(0,0,width,height)),0,0)
            return
        shape=cairo.Region(cairo.RectangleInt(0,radius,width,height-2*radius))
        for y in range(radius):
            inset=round(radius-math.sqrt(radius**2-(radius-1-y)**2))
            for v in (y,height-y-1):
                shape.union(cairo.RectangleInt(inset,v,width-inset*2,1))
        window.shape_combine_region(shape,0,0)
    win.connect('size-allocate',allocated)
    win.connect('map',allocated)
    win.connect('window-state-event',lambda *_:(allocated(win),False)[1])
    win.connect('configure-event',lambda *_:(allocated(win),False)[1])


def read():
    global stamp
    try:
        current = prefs.stat().st_mtime_ns
        if stamp == current:
            return False
        data = json.loads(prefs.read_text())
        for k, default in defaults.items():
            v = data.get(k)
            if type(v) is type(default) and (isinstance(v,bool) or not isinstance(v,(int,float)) or 0 <= v <= 100):
                options[k] = v
        stamp = current
    except (OSError, ValueError, AttributeError):
        return False
    return True

def pointer_size(value=None):
    if value is None:
        value = options.get('pointer', defaults['pointer'])
    return max(16, min(64, int(value)))

def _replace_config_line(path, pattern, line, header=None):
    try:
        text = path.read_text()
    except OSError:
        text = ''
    if re.search(pattern, text, flags=re.M):
        text = re.sub(pattern, line, text, count=1, flags=re.M)
    else:
        if header and header not in text:
            text = (text.rstrip() + '\n' if text.strip() else '') + header + '\n'
        text = text.rstrip() + ('\n' if text.strip() else '') + line + '\n'
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(text)
    tmp.replace(path)

def apply_pointer_external(value=None):
    """Publish the pointer size outside this GTK process.

    Gtk.Settings alone only affects the current app.  Xcursor.size covers
    Xlib/Xcursor clients and newly-created cursors, xsettingsd broadcasts
    Gtk/CursorThemeSize to running GTK apps, the user GTK settings file and
    GNOME interface key cover newly-started apps, and xsetroot refreshes
    the desktop/root pointer immediately.
    """
    size = pointer_size(value)
    home = Path.home()
    xresources = home/'.Xresources'
    _replace_config_line(xresources, r'^Xcursor\.size:.*$',
                         'Xcursor.size: %d' % size)
    _replace_config_line(home/'.config/gtk-3.0/settings.ini',
                         r'^gtk-cursor-theme-size=.*$',
                         'gtk-cursor-theme-size=%d' % size,
                         header='[Settings]')
    _replace_config_line(home/'.xsettingsd',
                         r'^Gtk/CursorThemeSize\s+.*$',
                         'Gtk/CursorThemeSize %d' % size)
    commands = []
    if shutil.which('xrdb'):
        commands.append(['xrdb', '-merge', str(xresources)])
    if shutil.which('gsettings'):
        commands.append(['gsettings', 'set', 'org.gnome.desktop.interface',
                         'cursor-size', str(size)])
    if shutil.which('xsetroot'):
        commands.append(['xsetroot', '-cursor_name', 'left_ptr'])
    if shutil.which('pkill'):
        # Reload xsettingsd so running GTK apps receive the new size live.
        commands.append(['pkill', '-HUP', '-x', 'xsettingsd'])
    for command in commands:
        try:
            subprocess.run(command, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=2, check=False)
        except (OSError, subprocess.TimeoutExpired):
            pass
    return size

_pointer_timer = None
_pointer_pending = None

def _flush_pointer():
    global _pointer_timer, _pointer_pending
    _pointer_timer = None
    if _pointer_pending is not None:
        size = _pointer_pending
        _pointer_pending = None
        apply_pointer_external(size)
    return False

def _schedule_pointer(value):
    # A drag emits many value-changed events.  The preview and this app's
    # cursor update immediately in apply(); debounce only the external
    # file/process publication, while atexit guarantees the final size.
    global _pointer_timer, _pointer_pending
    _pointer_pending = pointer_size(value)
    if _pointer_timer is not None:
        GLib.source_remove(_pointer_timer)
    _pointer_timer = GLib.timeout_add(90, _flush_pointer)

atexit.register(_flush_pointer)

def daylight(now=None):
    # Auto theme follows approximate sunrise/sunset for Pakistan by month
    # (no network/location lookup); the shell re-checks every 2 seconds and
    # swaps wallpaper + glass live when the boundary is crossed.
    import datetime
    if options['contrast']:return False
    if options['theme']==1:return True
    if options['theme']!=2:return False
    now=now or datetime.datetime.now()
    sunrise=(7.15,6.9,6.4,5.8,5.35,5.15,5.3,5.65,6.05,6.45,6.85,7.15)
    sunset=(17.6,18.05,18.45,18.8,19.15,19.35,19.3,19.05,18.55,18.05,17.65,17.55)
    hour=now.hour+now.minute/60
    return sunrise[now.month-1]<=hour<sunset[now.month-1]

def apply():
    accent = colors[options['accent'] % len(colors)]
    surface = '#000000' if options['contrast'] else '#060d2b'
    tint = '#060816' if options['contrast'] else '#10275e'
    # Preserve the established text size at 1672x941 and 1920x1080, then let
    # type continue growing gently on 1440p/4K instead of stopping at 1080p.
    size = round(max(13, min(options['size'], 21)) *
                 max(.68, min(1.9, reference_scale() * DESIGN_WIDTH / LEGACY_WIDTH)))
    radius_window=token_px('radius_window')
    radius_panel=token_px('radius_panel')
    radius_card=token_px('radius_card')
    radius_control=token_px('radius_control')
    pad_sm=token_px('space_sm')
    pad_md=token_px('space_md')
    css = """
    window, #panel, #launcher, headerbar, #side {
      background:linear-gradient(128deg,TINT,SURFACE,SURFACE,#131748);
      color:white; font-family:Lato; font-size:SIZEpx;
    }
    window {border:1px solid #45c8f2;border-top:2px solid #7ff4ff; border-radius:__RADIUS_WINDOW__px;box-shadow:inset 0 1px 10px rgba(69,200,242,.38),inset 0 0 0 1px rgba(120,220,255,.10),0 0 18px rgba(0,174,255,.16);}
    #sadiqueGhost {background:transparent;background-image:none;border:0;border-radius:0;box-shadow:none;}
    decoration {margin:0; padding:0; box-shadow:none; border:0; border-radius:__RADIUS_WINDOW__px; background:transparent;} window > box, window > scrolledwindow {border-radius:0 0 __RADIUS_WINDOW__px __RADIUS_WINDOW__px;}
    headerbar {margin:0;padding:__PAD_SM__px __PAD_MD__px;background:linear-gradient(132deg,rgba(28,64,124,.58),rgba(8,18,58,.52),rgba(28,42,102,.54));border:0;border-bottom:1px solid rgba(69,200,242,.10);border-radius:__RADIUS_WINDOW__px __RADIUS_WINDOW__px 0 0;box-shadow:inset 0 2px 0 rgba(120,240,255,.85),inset 0 1px 14px rgba(69,200,242,.45),0 1px 0 rgba(0,220,255,.25);} #windowShell {border-radius:__RADIUS_WINDOW__px;}
    headerbar button.titlebutton {min-width:__REF_48__px;min-height:__REF_40__px;padding:0;margin-left:__REF_8__px;border-radius:__REF_11__px;background:linear-gradient(145deg,rgba(32,58,112,.88),rgba(13,27,70,.92));border:1px solid rgba(90,140,200,.45);box-shadow:inset 0 1px 5px rgba(130,210,255,.14);} headerbar button.titlebutton:hover {background:linear-gradient(145deg,#24569a,#17366f);border-color:#62d8ff;} headerbar button.titlebutton.close:hover {background:linear-gradient(145deg,#b33868,#7d1f4c);border-color:#ff8fab;}

    #side {padding:__PAD_SM__px; border:1px solid #273c69;border-radius:__RADIUS_CARD__px;background:linear-gradient(145deg,rgba(13,28,66,.8),rgba(5,9,32,.76));}
    #side button {background:transparent;border:0;box-shadow:none;padding:8px;}
    #side button:hover {background:rgba(21,73,158,.8);}
    #side button image {margin-right:10px;}
    scrolledwindow, viewport {background:transparent;}
    list, #process.view {background:#091436;color:#ecf2ff;}
    list row:selected, #process.view:selected {background:#164f8c;}
    #bar {background:rgba(13,25,65,.9);padding:__PAD_SM__px;border-radius:__RADIUS_CONTROL__px;}
    #transport {background:rgba(10,20,58,.86);border:1px solid #396294;padding:__PAD_SM__px;border-radius:__RADIUS_CARD__px;}
    #transport button {border-radius:999px;min-width:__REF_48__px;min-height:__REF_48__px;padding:0;}
    #transport #play {min-width:__REF_68__px;min-height:__REF_68__px;border-radius:50%;padding:0;background:radial-gradient(circle at 35% 30%,#65f2ff,#00b7e8 48%,#0077d8);border:1px solid #7ff4ff;box-shadow:0 0 18px rgba(0,205,255,.55),inset 0 1px 8px rgba(255,255,255,.55);}
    #song button {border-radius:50%;padding:0;min-width:__REF_58__px;min-height:__REF_58__px;}
    #song #play {min-width:__REF_80__px;min-height:__REF_80__px;background:radial-gradient(circle at 35% 30%,#65f2ff,#00b7e8 48%,#0077d8);border:1px solid #7ff4ff;box-shadow:0 0 20px rgba(0,205,255,.55),inset 0 1px 9px rgba(255,255,255,.55);}
    #song button:not(#play) {margin-top:__REF_11__px;margin-bottom:__REF_11__px;}
    #song button:checked {background:#0468c1;border-color:ACCENT;}
    #warning {background:rgba(167,101,15,.21);color:#ffe4a0;border:1px solid #bb7e22;border-radius:12px;padding:9px;}
    headerbar .title, #heading {color:white; font-weight:bold;}
    #heading {font-size:1.36em;}
    #monitor {padding:5px;background:#020416;border:2px solid #7f8ecb;border-radius:9px;}
    #office {padding:7px;background:rgba(16,26,66,.8);border-radius:10px;}\n    #office button {min-width:18px;padding:7px 11px;}\n    #caption {font-size:1.17em; margin-left:6px;}
    #mini {font-size:.85em;}
    #side button#selected {padding:8px;}
    #side button {font-size:1.03em;}
    entry placeholder {color:#c9dcfa;opacity:1;}
    #brandline {font-size:1.5em;}
    #hero {font-weight:500;font-size:1.94em;}
    #rail {padding:9px 12px;color:#bcd2f1;}
    #side label#selected, #side label#rail {font-size:1.14em;}
    button:disabled, #save:disabled {background:rgba(70,86,132,.27);border-color:#425277;color:#909bb3;box-shadow:none;}
    #selected {padding:__PAD_SM__px;border-radius:__RADIUS_CONTROL__px;}
    #subtle {background:transparent;border:0;padding:5px;}
    #badge {padding:2px 7px;border-radius:999px;color:white;background:linear-gradient(130deg,#008fd2,#20d8f2);font-weight:bold;}
    #tag {font-size:.85em;color:#bdccf0;}
    #card, #drive, #bar {box-shadow:inset 0 1px 0 rgba(190,240,255,.35),inset 0 -8px 16px rgba(0,10,40,.35),inset 0 8px 16px rgba(90,170,255,.12),0 6px 18px rgba(0,8,36,.45),0 0 12px rgba(0,180,255,.10);}
    #panel, #launcher, #dock {border:1px solid #45b9e8; border-radius:__RADIUS_PANEL__px;box-shadow:inset 0 1px 8px rgba(45,220,255,.34);}
    #dock button, #app {background:transparent; border:1px solid transparent; box-shadow:none;} #dock button {padding:0;} #dock #tile {background:linear-gradient(145deg,rgba(43,74,143,.45),rgba(16,29,77,.35),rgba(42,29,99,.4));border:1px solid rgba(90,140,205,.55);} button label, button image {margin:0;padding:0;}
    button, #panel button, entry, #drive, #card {
      background:linear-gradient(115deg,rgba(34,59,113,.77),rgba(12,23,57,.78));
      color:white; border:1px solid #40588a; border-radius:__RADIUS_CONTROL__px;
      padding:__REF_10__px __REF_17__px; box-shadow:inset 0 1px 0 rgba(190,240,255,.28),inset 0 -6px 12px rgba(0,10,40,.28),0 4px 12px rgba(0,8,36,.35); text-shadow:none;
    }
    #card {padding:__PAD_MD__px;border-radius:__RADIUS_CARD__px;} #side button image {margin-right:10px;} #dock, #launcher, #panel {box-shadow:inset 0 1px 6px rgba(16,200,255,.26);}
    button:hover, #panel button:hover, #app:hover {
      background:linear-gradient(135deg,rgba(70,140,230,.55),rgba(20,50,130,.65)); border-color:ACCENT; box-shadow:inset 0 1px 0 rgba(210,250,255,.5),inset 0 -8px 16px rgba(0,20,70,.3),0 0 16px rgba(0,205,255,.35);
    }
    button:focus, entry:focus, check:focus, radio:focus, switch:focus,
    scale:focus, combobox:focus, spinbutton:focus, searchentry:focus {
      border-color:ACCENT; outline:2px solid ACCENT; outline-offset:2px;
    }
    #side button:focus, #dock button:focus, #panel button:focus,
    headerbar button.titlebutton:focus, menuitem:focus,
    popover modelbutton:focus, list row:focus {
      border-color:ACCENT; outline:2px solid ACCENT; outline-offset:-2px;
    }
    #side button#selected, #selected, #save, button:checked, switch:checked {
      background:linear-gradient(130deg,#0077c8,#00a9dd,#12c6ee);box-shadow:inset 0 1px 12px rgba(180,250,255,.55),0 0 12px rgba(0,205,255,.28); border:1px solid #62dcff; color:white;
    }
    scale trough, progressbar trough {background:#2b4476;min-height:__REF_13__px;border-radius:999px;border:1px solid rgba(98,160,220,.35);}
    scale highlight, progressbar progress {background:linear-gradient(105deg,#008bff,#00d8f2);min-height:__REF_13__px;border-radius:999px;}
    #diskbar trough, #diskbar progress {min-height:14px;border-radius:9px;}
    scale slider {background:white;min-width:__REF_26__px;min-height:__REF_26__px;border-radius:50%;border:2px solid #bdefff;box-shadow:0 0 10px rgba(0,216,242,.75);margin:-7px;} switch {background:#2b4476;border:1px solid #5277ad;border-radius:999px;min-width:52px;min-height:28px;} switch slider {background:white;border-radius:50%;min-width:24px;min-height:24px;margin:1px;box-shadow:0 1px 5px rgba(0,0,0,.35);} switch:checked {background:linear-gradient(120deg,#008bff,#00c8ec);}
    #muted {color:#c3d6f9;}
    #danger {color:#ff8997;}
    treeview.view, textview text {background:white;color:#101e42;border-color:#d3def1;}
    dialog, messagedialog, filechooser, popover, menu, tooltip, combobox window {
      background:linear-gradient(135deg,rgba(16,39,94,.88),rgba(6,13,43,.90) 58%,rgba(19,23,72,.88));color:white;
      border:1px solid #45d9f5;border-radius:__RADIUS_PANEL__px;
      box-shadow:inset 0 1px 8px rgba(45,220,255,.34),0 18px 48px rgba(0,0,0,.48);
    }
    popover, menu, tooltip {padding:__PAD_SM__px;}
    menuitem, popover modelbutton {border-radius:__RADIUS_CONTROL__px;padding:__PAD_SM__px __PAD_MD__px;color:white;}
    menuitem:hover, menuitem:selected, popover modelbutton:hover, popover modelbutton:selected {
      background:linear-gradient(130deg,#008fd2,#00c8ec,#20d8f2);color:white;
    }
    dialog .dialog-action-area, messagedialog .dialog-action-area {
      background:rgba(6,13,43,.72);border-top:1px solid #2d487b;padding:__PAD_MD__px;
    }
    /* Custom confirm dialog (themed_dialog): undecorated, so no old
       window-manager title/status bar ever appears on it.  Halka
       whole-perimeter glow + embossed glass, like the installer. */
    #sadiqueDialog {border:1px solid rgba(69,200,242,.65);border-top:1px solid rgba(127,244,255,.9);
      border-radius:__RADIUS_PANEL__px;
      box-shadow:inset 0 1px 0 rgba(190,240,255,.35),inset 0 14px 26px rgba(69,200,242,.08),
        inset 0 -20px 30px rgba(0,8,36,.38),0 14px 34px rgba(0,8,36,.5),0 0 16px rgba(0,174,255,.16);}
    #dialogHeader {padding:__PAD_MD__px;background:linear-gradient(118deg,rgba(30,68,132,.55),rgba(9,20,62,.5),rgba(30,44,108,.5));
      border-bottom:1px solid rgba(69,200,242,.28);border-radius:__RADIUS_PANEL__px __RADIUS_PANEL__px 0 0;
      box-shadow:inset 0 1px 0 rgba(190,240,255,.4),inset 0 -10px 18px rgba(0,10,40,.35);}
    #dialogTitle {font-size:1.32em;font-weight:bold;color:white;}
    #dialogBody {color:#e8f1ff;}
    #dialogBtn, #dialogBtnPrimary, #dialogBtnDanger {padding:0;font-size:1.05em;
      border-radius:__RADIUS_CONTROL__px;
      box-shadow:inset 0 1px 0 rgba(190,240,255,.35),inset 0 -10px 16px rgba(0,10,40,.4),
        0 5px 14px rgba(0,8,36,.4),0 0 9px rgba(0,180,255,.1);}
    #dialogBtn {background:linear-gradient(145deg,rgba(38,66,124,.88),rgba(14,28,72,.92));
      border:1px solid rgba(92,140,205,.6);color:white;}
    #dialogBtn:hover {border-color:rgba(38,234,255,.9);}
    #dialogBtnPrimary {background:linear-gradient(130deg,rgba(0,119,200,.94),rgba(0,169,221,.92),rgba(18,198,238,.9));
      border:1px solid rgba(127,244,255,.8);color:white;}
    #dialogBtnDanger {background:linear-gradient(130deg,rgba(165,31,77,.94),rgba(232,62,107,.92));
      border:1px solid rgba(255,154,171,.8);color:white;}
    button.suggested-action, button.default {
      background:linear-gradient(130deg,#008fd2,#00c8ec,#20d8f2);border:1px solid #7ff4ff;color:white;
      box-shadow:inset 0 1px 14px rgba(180,250,255,.72),0 0 14px rgba(0,205,255,.34);
    }
    button.destructive-action {background:linear-gradient(130deg,#a51f4d,#e83e6b);border-color:#ff9aab;color:white;}
    scrollbar {background:transparent;border:0;}
    scrollbar slider {background:rgba(91,139,205,.72);border:1px solid rgba(127,244,255,.42);border-radius:999px;min-width:9px;min-height:9px;}
    scrollbar slider:hover {background:rgba(32,216,242,.86);}
    check, radio {background:#10275e;border:1px solid #5b7db5;color:white;min-width:18px;min-height:18px;}
    check {border-radius:6px;} radio {border-radius:50%;}
    check:checked, radio:checked {background:linear-gradient(135deg,#00c8ec,#20d8f2);border-color:#7ff4ff;color:#04203a;}

    treeview.view:selected, textview text selection {background:#3543ad;color:white;}
    """
    css += '\n#creative {border:1px solid #4663ac;border-radius:18px;padding:24px;background-image:url("'+(assets/'creative.jpg').as_uri()+'");background-size:cover;background-position:center;}'
    if not options['contrast']:
        # Frosted glass: translucent tint only, NO opaque panel.jpg under it.
        # The image used to cover the window fully, so picom blur behind
        # the window was invisible and the glass looked clear/sharp.
        # Alpha ~0.80 keeps text readable even with effects off, while
        # blurred wallpaper still glows through on GLX.
        alpha=glass_alpha()
        css += ('\nwindow, #panel, #launcher, #commandbar, #dock { background-image:'
                +glass_gradient(False)+'; }')
    if not options['contrast']:
        css += """
        headerbar {background:linear-gradient(118deg,rgba(30,68,132,.72),rgba(9,20,62,.68),rgba(30,44,108,.68));border:0;border-bottom:1px solid rgba(69,200,242,.10);border-radius:__RADIUS_WINDOW__px __RADIUS_WINDOW__px 0 0;}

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
    for token,value in [('__RADIUS_WINDOW__',radius_window),('__RADIUS_PANEL__',radius_panel),
                        ('__RADIUS_CARD__',radius_card),('__RADIUS_CONTROL__',radius_control),
                        ('__PAD_SM__',pad_sm),('__PAD_MD__',pad_md),('__REF_48__',ref_px(48)),('__REF_80__',ref_px(80)),('__REF_58__',ref_px(58)),('__REF_68__',ref_px(68)),('__REF_40__',ref_px(40)),('__REF_11__',ref_px(11)),('__REF_8__',ref_px(8)),
                        ('__REF_4__',ref_px(4)),('__REF_10__',ref_px(10)),('__REF_13__',ref_px(13)),('__REF_17__',ref_px(17)),('__REF_26__',ref_px(26))]:
        css=css.replace(token,str(value))
    provider.load_from_data(css.replace('TINT',tint).replace('SURFACE',surface)
                           .replace('SIZE',str(size)).replace('ACCENT',accent).encode())
    glass_provider.load_from_data(glass_css().encode())
    settings = Gtk.Settings.get_default()
    settings.set_property('gtk-enable-animations', options['motion'])
    settings.set_property('gtk-cursor-theme-size', pointer_size())
    # Existing GdkWindows keep their already-created cursor when the GTK
    # setting changes, so recreate the default cursor at the new size and
    # put it on the root window and this process's realized toplevels.
    try:
        display = Gdk.Display.get_default()
        cursor = Gdk.Cursor.new_from_name(display, 'default')
        if cursor is None:
            cursor = Gdk.Cursor.new_for_display(display, Gdk.CursorType.LEFT_PTR)
        root = display.get_default_screen().get_root_window()
        if root is not None:
            root.set_cursor(cursor)
        for window in Gtk.Window.list_toplevels():
            gdk_window = window.get_window()
            if gdk_window is not None:
                gdk_window.set_cursor(cursor)
    except (AttributeError, GLib.Error):
        pass

def change(key, value):
    options[key] = value
    prefs.parent.mkdir(parents=True, exist_ok=True)
    tmp = prefs.with_suffix('.tmp')
    tmp.write_text(json.dumps(options))
    tmp.replace(prefs)
    apply()
    if key == 'pointer':
        _schedule_pointer(value)
    if key in ('effects','motion','glass_blur'):
        # Live-apply compositor effects; debounce blur-slider drags so picom
        # restarts once with the final strength, not on every tick.
        global _effects_timer
        try:
            if globals().get('_effects_timer'):
                GLib.source_remove(_effects_timer)
        except Exception:
            pass
        def restart_effects():
            globals()['_effects_timer']=None
            try:
                subprocess.Popen(['sadique-effects','restart'],
                                 stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            except Exception:
                pass
            return False
        _effects_timer=GLib.timeout_add(350,restart_effects)

def install():
    read()
    apply()
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),provider,650)
    # Above app-local layout CSS (<=720): only surface intensity is
    # normalized here, so every app keeps its layout/accent states.
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),glass_provider,730)

def window_controls(header,win,glyph=22):
    """Demo-sized custom minimize/maximize/close buttons with large SVG glyphs."""
    header.set_show_close_button(False)
    buttons={}
    def make(name,tooltip,callback):
        button=Gtk.Button(name='titlebutton',tooltip_text=tooltip,valign=Gtk.Align.CENTER)
        button.get_style_context().add_class('titlebutton')
        if name=='close':button.get_style_context().add_class('close')
        button.set_size_request(ref_px(48),ref_px(40))
        image=icon(name,ref_px(glyph));image.set_halign(Gtk.Align.CENTER);image.set_valign(Gtk.Align.CENTER);button.add(image)
        button.connect('clicked',lambda *_:callback())
        header.pack_end(button)
        buttons[name]=button
        return button
    install_transitions(win)
    make('close','Close',lambda:animate_close(win))
    maximize=make('maximize','Maximize',lambda:animate_toggle_maximize(win))
    make('minimize','Minimize',lambda:animate_minimize(win))
    def state_changed(*_):
        image=maximize.get_child()
        if image:image.destroy()
        image=icon('restore' if win.is_maximized() else 'maximize',ref_px(glyph));image.set_halign(Gtk.Align.CENTER);image.set_valign(Gtk.Align.CENTER);maximize.add(image)
        maximize.show_all()
        return False
    win.connect('window-state-event',state_changed)
    return buttons

def integrate_header(win,header):
    """Put the header inside the rounded window instead of GTK titlebar space.

    A separate Gtk titlebar creates a black slab, a hard seam and a second
    rounded body below it.  One shell keeps the demo's continuous glass rim.
    """
    child=win.get_child()
    if child is None:return header
    win.remove(child)
    shell=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,name='windowShell')
    shell.add(header)
    shell.pack_start(child,True,True,0)
    win.add(shell)
    win.set_decorated(False)
    def drag(widget,event):
        if event.button==1 and not isinstance(event.get_event_widget(),Gtk.Button):
            win.begin_move_drag(event.button,int(event.x_root),int(event.y_root),event.time)
            return True
        return False
    header.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
    header.connect('button-press-event',drag)
    return shell

def place(win,width=.73,height=.76,mid=.435,header=False):
    """Reserve the lower edge for the dock and keep smaller X11 screens usable."""
    rect=Gdk.Display.get_default().get_monitor(0).get_geometry()
    win.set_position(Gtk.WindowPosition.NONE)
    win.set_default_size(round(rect.width*width)+(ref_px(8,rect.width,rect.height) if header else 0),max(340,round(rect.height*height)-56+(ref_px(header if isinstance(header,(int,float)) and not isinstance(header,bool) else 62,rect.width,rect.height) if header else 0)))
    def center():
        if not win.get_visible():return False
        w,h=win.get_size()
        win.move(rect.x+max(0,(rect.width-w)//2),rect.y+max(0,round(rect.height*mid-h/2)))
        return False
    win.connect('map',lambda *_:GLib.idle_add(center,priority=GLib.PRIORITY_HIGH_IDLE))

# --- Window transitions ---------------------------------------------------
# Openbox has no genie/zoom animation, so every SadiqueOS app animates
# itself: a snapshot "ghost" of the window grows out of its dock icon on
# open, shrinks back into the icon on minimize, shrinks+fades on close and
# stretches smoothly on maximize/restore.  The real window hides during
# the ~0.3s ghost so content never reflows or jerks.  Reduce motion or
# Visual effects off = instant, exactly as before.
_transitions={}

def _motion_on():
    return bool(options.get('motion',True)) and bool(options.get('effects',True)) \
        and not os.environ.get('SADIQUE_NO_TRANSITIONS')

def origin_rect():
    """Dock-icon rect this app was launched from (shell passes it in env)."""
    raw=os.environ.get('SADIQUE_ORIGIN','')
    try:
        x,y,w,h=(int(v) for v in raw.split(','))
        if w>8 and h>8:return (x,y,w,h)
    except ValueError:
        pass
    rect=Gdk.Display.get_default().get_monitor(0).get_geometry()
    size=ref_px(76,rect.width,rect.height)
    return (rect.x+(rect.width-size)//2,rect.y+rect.height-ref_px(118,rect.width,rect.height),size,size)

def _win_rect(win):
    x,y=win.get_position();w,h=win.get_size()
    return (x,y,w,h)

def pixbuf_is_usable(pixbuf):
    """Reject black/transparent/not-yet-painted snapshots.

    A newly mapped Launcher, Control Center or Writer can return a
    perfectly sized pixbuf whose backing store is still black.  Using
    it as the transition ghost was the live+installed black rectangle:
    the real window hid and only that black snapshot remained.  Dark
    Midnight surfaces are navy/cyan/text, not near-black everywhere,
    so a sampled near-black/transparent/flat frame is not usable.
    """
    if pixbuf is None:return False
    try:
        width,height=pixbuf.get_width(),pixbuf.get_height()
        if width<40 or height<40:return False
        channels=pixbuf.get_n_channels();stride=pixbuf.get_rowstride()
        data=pixbuf.get_pixels()
        samples=black=transparent=0;colors=set()
        for gy in range(16):
            y=min(height-1,round((gy+.5)*height/16))
            for gx in range(24):
                x=min(width-1,round((gx+.5)*width/24))
                i=y*stride+x*channels
                r,g,b=data[i],data[i+1],data[i+2]
                a=data[i+3] if channels>3 else 255
                samples+=1
                if a<24:transparent+=1
                if r<9 and g<9 and b<9:black+=1
                colors.add((r>>4,g>>4,b>>4,a>>5))
        return (black/samples<.92 and transparent/samples<.70
                and len(colors)>=8)
    except (TypeError,ValueError,GLib.Error,AttributeError,IndexError):
        return False

def _snapshot(win):
    try:
        gdk=win.get_window()
        if gdk is None:return None
        w,h=gdk.get_width(),gdk.get_height()
        if w<40 or h<40:return None
        pixbuf=Gdk.pixbuf_get_from_window(gdk,0,0,w,h)
        return pixbuf if pixbuf_is_usable(pixbuf) else None
    except (TypeError,ValueError,GLib.Error,AttributeError):
        return None

def _ease(p,kind):
    p=max(0.0,min(1.0,p))
    if kind=='linear':return p
    if kind=='in':return p*p*p
    if kind=='inout':return 4*p*p*p if p<.5 else 1-((-2*p+2)**3)/2
    if kind=='quint':return 1-(1-p)**5
    if kind=='quart':return 1-(1-p)**4
    if kind=='sine':return math.sin(p*math.pi/2)
    if kind=='back':  # gentle overshoot, settles like UKUI/KWin scale
        c=1.2;return 1+(c+1)*(p-1)**3+c*(p-1)**2
    return 1-(1-p)**3  # ease-out: fast start, soft landing

def _lerp(a,b,e):return a+(b-a)*e

def _lamp_strips(frm,to,e,mode):
    """Magic-lamp row geometry (UKUI/KWin model, own implementation).

    Returns [(src_t0,src_t1,dest_x,dest_y,dest_w,dest_h)] row bands.
    Row count adapts to window height (28-40): 56 fixed strips cost a
    full scaled paint each and dropped frames on modest GPUs.
    Minimize ('lamp-down'): bump up first, then the bottom rows are sucked
    into the dock icon ahead of the top rows (funnel/neck), finally the
    whole window squashes into the icon.  Open ('lamp-up') is the exact
    reverse: the window pours out of the icon, top edge rising first
    while the neck stays pinned to the icon, then settles with a tiny
    overshoot.  Plain modes interpolate every row together.
    """
    fx,fy,fw,fh=frm;tx,ty,tw,th=to
    rows=max(28,min(40,round(max(fh,th)/26))) if mode!='plain' else 1
    out=[]
    bump=0.0
    if mode=='lamp-down':
        # Stage 1 bump: lift ~14px in the first 12% (KWin MaxBumpDistance).
        bump=-14*math.sin(min(1.0,e/0.12)*math.pi/2) if e<0.12 else -14*(1-(e-0.12)/0.2) if e<0.32 else 0.0
    for i in range(rows):
        t0=i/rows;t1=(i+1)/rows;t=(t0+t1)/2
        if mode=='lamp-down':
            # Bottom rows lead, top rows lag: sine shape curve.
            lead=0.45+0.95*(t**1.6)
            er=max(0.0,min(1.0,e*lead))
            er=_ease(er,'sine')
        elif mode=='lamp-up':
            lead=1.35-0.85*(t**1.4)
            er=max(0.0,min(1.0,e*lead))
            er=_ease(er,'sine')
        else:
            er=e
        # Width/centre follow the row progress; height follows overall e
        # so the neck stretches vertically instead of just shrinking.
        w=_lerp(fw,tw,er)
        cx=_lerp(fx+fw/2,tx+tw/2,er)
        y0=_lerp(fy+t0*fh,ty+t0*th,e)+bump*(1-t*0.4)
        y1=_lerp(fy+t1*fh,ty+t1*th,e)+bump*(1-t*0.4)
        out.append((t0,t1,cx-w/2,y0,max(1.0,w),max(1.0,y1-y0+1)))
    return out

def ghost_transition(pixbuf,frm,to,duration_ms=420,op_from=1.0,op_to=1.0,
                     ease='out',done=None,mode='lamp-up',ready=None):
    """Animate a window snapshot frm->to, UKUI/KWin style.

    One fixed union-sized popup, redrawn on the frame clock: the old
    move()/resize() per frame went through the WM and jerked.  Rows are
    warped (magic-lamp funnel) instead of a plain rectangular stretch.
    """
    if pixbuf is None or not pixbuf_is_usable(pixbuf) or not _motion_on():
        if done:done()
        return False
    ux=min(frm[0],to[0])-24;uy=min(frm[1],to[1])-32
    uw=max(frm[0]+frm[2],to[0]+to[2])-ux+24
    uh=max(frm[1]+frm[3],to[1]+to[3])-uy+24
    popup=Gtk.Window(type=Gtk.WindowType.POPUP,decorated=False,resizable=False,
                     name='sadiqueGhost')
    popup.set_accept_focus(False);popup.set_keep_above(True)
    popup.set_wmclass('sadique-ghost','sadique-ghost')  # picom: no blur/shadow/fade on the ghost
    popup.set_skip_taskbar_hint(True);popup.set_skip_pager_hint(True)
    screen=popup.get_screen();visual=screen.get_rgba_visual() if screen else None
    composited=bool(visual is not None and screen.is_composited())
    # Always app-paintable with a transparent background (#sadiqueGhost in
    # the CSS): the themed `window` background is a dark translucent
    # gradient, and it showed as a black rectangle around the ghost.
    popup.set_app_paintable(True)
    try:
        popup.override_background_color(Gtk.StateFlags.NORMAL,Gdk.RGBA(0,0,0,0))
    except (AttributeError,TypeError):
        pass
    if composited:
        popup.set_visual(visual)
    else:
        # No compositor/RGBA: a shaped alpha ghost can still expose a
        # black backing store.  Instant geometry is better than a
        # black rectangle; the caller has not hidden the real window.
        popup.destroy()
        if done:done()
        return False
    # Cache the snapshot as one cairo surface, downscaled once: motion
    # hides the softness, and per-strip paints stop re-uploading /
    # re-scaling a full-resolution pixbuf 40x per frame (the old stall).
    pw0,ph0=pixbuf.get_width(),pixbuf.get_height()
    scale=min(1.0,1024.0/max(pw0,ph0))
    if scale<1.0:
        pixbuf=pixbuf.scale_simple(max(1,round(pw0*scale)),max(1,round(ph0*scale)),
                                   GdkPixbuf.InterpType.BILINEAR)
    surface=Gdk.cairo_surface_create_from_pixbuf(pixbuf,1,None)
    pattern=cairo.SurfacePattern(surface)
    pattern.set_filter(cairo.FILTER_BILINEAR)
    pattern.set_extend(cairo.EXTEND_PAD)
    state={'e':0.0,'opacity':op_from,'painted':False,'ready':False}
    pw,ph=pixbuf.get_width(),pixbuf.get_height()
    def apply_shape(e):
        # Clip the union-sized popup to the warped strips themselves.
        # Without this the transparent corners still showed as a dark
        # rectangle (themed window background / no-compositor backing
        # store), flashing on every open/close.
        region=cairo.Region()
        for _t0,_t1,x,y,w,h in _lamp_strips(frm,to,e,mode):
            region.union(cairo.RectangleInt(
                max(0,math.floor(x-ux)),max(0,math.floor(y-uy)),
                max(1,math.ceil(w)+1),max(1,math.ceil(h)+1)))
        gdk=popup.get_window()
        if gdk is not None:
            gdk.shape_combine_region(region,0,0)
    def draw(_widget,cr):
        state['painted']=True
        cr.save();cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0,0,0,0);cr.paint();cr.restore()
        e=state['e'];op=max(0.0,min(1.0,state['opacity']))
        for t0,t1,x,y,w,h in _lamp_strips(frm,to,e,mode):
            cr.save()
            cr.rectangle(x-ux,y-uy,w,h);cr.clip()
            # Map this source row-band onto the warped destination band.
            cr.translate(x-ux,y-uy)
            cr.scale(w/pw,h/max(1.0,(t1-t0)*ph))
            cr.translate(0,-t0*ph)
            cr.set_source(pattern)
            cr.paint_with_alpha(op)
            cr.restore()
        return False
    # Draw on the popup itself, not a child DrawingArea: a double-buffered
    # child composites its transparent clear OVER the window background,
    # so the dark themed background survived as a black rectangle.
    popup.connect('draw',draw)
    popup.move(ux,uy);popup.resize(uw,uh);popup.set_size_request(uw,uh)
    popup.realize();apply_shape(0.0)
    # Stay invisible until the first ghost frame has actually painted.
    # Callers hide the real window from ready(), never before this, so
    # there is no frame where neither window nor ghost is on screen.
    popup.set_opacity(0)
    popup.show_all();popup.queue_draw()
    started={'v':None};finished={'v':False};waited={'v':0}
    def finish():
        if finished['v']:return False
        finished['v']=True
        # Show/apply the real final state underneath the last ghost
        # frame, then hold that frame briefly while GTK/Openbox paints
        # the resized window.  Destroying the ghost first exposed the
        # black backing store on Writer maximize/restore.
        if done:done()
        if op_to>0.05:
            GLib.timeout_add(120,lambda:(popup.destroy(),False)[1])
        else:
            popup.destroy()
        return False
    def step(_widget,_clock):
        if finished['v']:return False
        if not state['ready']:
            waited['v']+=1
            if state['painted']:
                state['ready']=True
                popup.set_opacity(1);popup.queue_draw()
                if ready:ready()
            elif waited['v']>18:
                # Ghost never painted: abandon it without ever hiding
                # the real window, then apply the final state directly.
                return finish()
            else:
                popup.queue_draw()
                return True
        # Drive progress from the frame clock (vsync-aligned), not wall
        # time sampled whenever the callback happens to run.
        now=_clock.get_frame_time() if _clock is not None else None
        if now is None:now=time.monotonic()*1000000
        if started['v'] is None:started['v']=now
        p=min(1.0,(now-started['v'])/1000.0/duration_ms)
        state['e']=_ease(p,ease)
        state['opacity']=op_from+(op_to-op_from)*_ease(p,'out')
        apply_shape(state['e'])
        popup.queue_draw()
        if p<1:return True
        return finish()
    try:
        popup.add_tick_callback(step)
    except (AttributeError,TypeError):
        GLib.timeout_add(8,lambda:step(popup,None))
    return True

def _tstate(win):
    state=_transitions.get(id(win))
    if state is None:
        state={'win':win,'busy':False,'opened':False,'iconified':False,
               'normal':None,'closing':False,'origin':None}
        _transitions[id(win)]=state
    return state

def transition_closing(win):
    state=_transitions.get(id(win))
    return bool(state and state['closing'])

def _show_again(win,rect=None):
    if rect:win.move(rect[0],rect[1]);win.resize(rect[2],rect[3])
    win.set_opacity(1);win.show();win.queue_draw();win.present()

def _open_transition(win,attempt=0):
    state=_tstate(win)
    if state['busy'] or not win.get_visible():return False
    if not _motion_on():
        win.set_opacity(1);return False
    final=_win_rect(win)
    if final[2]<60 or final[3]<60:return False
    pixbuf=_snapshot(win)
    origin=state['origin'] or origin_rect()
    if pixbuf is None:
        # Content has not painted yet (the black Launcher/Control/
        # Writer snapshot).  Keep the real window visible and retry;
        # never fade it out or replace it with an invalid ghost.
        if attempt<12:
            GLib.timeout_add(50,lambda:_open_transition(win,attempt+1))
        else:
            win.set_opacity(1);win.queue_draw()
        return False
    state['busy']=True
    def done():
        state['busy']=False;_show_again(win,final)
    if state.get('popup'):
        # Slide + fade + slight scale: Control rises from the dock,
        # Command Bar drops from the top edge (direction='down').
        w,h=round(final[2]*.97),round(final[3]*.97)
        drop=-ref_px(72) if state.get('popup_direction')=='down' else ref_px(72)
        frm=(final[0]+(final[2]-w)//2,final[1]+(final[3]-h)//2+drop,w,h)
        ghost_transition(pixbuf,frm,final,280,0.0,1.0,'out',done,mode='plain',ready=win.hide)
    else:
        ghost_transition(pixbuf,origin,final,400,0.15,1.0,'linear',done,mode='lamp-up',ready=win.hide)
    return False

def install_transitions(win,origin=None,open_anim=True):
    """Give a window dock-genie open/minimize, shrink close, smooth
    maximize/restore and Alt+F4 close animation.  Safe to call twice."""
    if id(win) in _transitions:
        if origin:_transitions[id(win)]['origin']=origin
        return win
    state=_tstate(win);state['origin']=origin
    def on_map(*_):
        # First map = launch (grow from dock icon); a map after iconify =
        # restore (grow back out of the dock icon).
        if open_anim and (not state['opened'] or state['iconified']):
            state['opened']=True;state['iconified']=False
            GLib.timeout_add(90,lambda:_open_transition(win))
        return False
    def on_state(_win,event):
        mask=Gdk.WindowState.ICONIFIED
        if event.new_window_state & mask:state['iconified']=True
        return False
    def on_configure(*_):
        if not state['busy'] and not win.is_maximized() and win.get_visible():
            rect=_win_rect(win)
            if rect[2]>120 and rect[3]>80:state['normal']=rect
        return False
    def on_delete(*_):
        # Alt+F4 / native titlebar close: animate, but let the app's own
        # delete handler (unsaved-changes confirm) decide first via the
        # re-emit inside animate_close.  Returning True stops this pass.
        if state['closing']:return False
        animate_close(win)
        return True
    win.connect('map',on_map)
    win.connect('window-state-event',on_state)
    win.connect('configure-event',on_configure)
    win.connect('delete-event',on_delete)
    win.connect('destroy',lambda *_:_transitions.pop(id(win),None))
    return win

def animate_open(win,duration_ms=320):
    """Arm the dock-genie open transition (call before show_all())."""
    install_transitions(win)
    return _motion_on()

def animate_minimize(win):
    state=_tstate(win)
    if state['busy']:return
    if not _motion_on() or not win.get_visible():
        win.iconify();return
    rect=_win_rect(win);state['normal']=rect
    pixbuf=_snapshot(win)
    if pixbuf is None:
        win.iconify();return
    state['busy']=True
    def done():
        state['busy']=False;state['iconified']=True
        win.iconify()
        # Iconify on a hidden window is a no-op in some WMs; if it did not
        # take, show at zero opacity and iconify for real so the dock can
        # restore it later.
        def check():
            if win.get_visible():
                win.set_opacity(0);win.show();win.iconify()
                GLib.timeout_add(120,lambda:(win.set_opacity(1),False)[1])
            return False
        GLib.timeout_add(60,check)
    ghost_transition(pixbuf,rect,state['origin'] or origin_rect(),
                     450,1.0,0.9,'linear',done,mode='lamp-down',ready=win.hide)

def animate_close(win):
    state=_tstate(win)
    if state['busy'] or state['closing']:return False
    state['closing']=True
    try:
        event=Gdk.Event.new(Gdk.EventType.DELETE)
        vetoed=win.emit('delete-event',event)
    except (TypeError,GLib.Error):
        vetoed=False
    if vetoed:
        state['closing']=False;return False
    if not _motion_on() or not win.get_visible():
        win.destroy();return True
    rect=_win_rect(win);pixbuf=_snapshot(win)
    if pixbuf is None:
        win.destroy();return True
    w,h=round(rect[2]*.92),round(rect[3]*.92)
    target=(rect[0]+(rect[2]-w)//2,rect[1]+(rect[3]-h)//2+ref_px(18),w,h)
    state['busy']=True
    ghost_transition(pixbuf,rect,target,230,1.0,0.0,'in',
                     lambda:win.destroy(),mode='plain',ready=win.hide)
    return True

def animate_toggle_maximize(win):
    state=_tstate(win)
    if state['busy']:return
    if not _motion_on() or not win.get_visible():
        win.unmaximize() if win.is_maximized() else win.maximize();return
    rect=_win_rect(win);pixbuf=_snapshot(win)
    if pixbuf is None:
        win.unmaximize() if win.is_maximized() else win.maximize();return
    monitor=Gdk.Display.get_default().get_monitor(0)
    work=monitor.get_workarea() if hasattr(monitor,'get_workarea') else monitor.get_geometry()
    if win.is_maximized():
        target=state['normal']
        if not target:
            w,h=round(work.width*.8),round(work.height*.8)
            target=(work.x+(work.width-w)//2,work.y+(work.height-h)//2,w,h)
        def done():
            state['busy']=False;win.unmaximize();_show_again(win,target)
    else:
        state['normal']=rect
        target=(work.x,work.y,work.width,work.height)
        def done():
            state['busy']=False;win.maximize();_show_again(win)
    state['busy']=True
    ghost_transition(pixbuf,rect,target,340,1.0,1.0,'inout',done,mode='plain',ready=win.hide)

def popup_transition(win,origin=None,direction='up'):
    """Popup slide+fade: direction='up' rises from the dock (Launcher,
    Control Center), direction='down' drops from the top (Command Bar).
    Close reverses the same slide via popup_close."""
    install_transitions(win,origin=origin)
    state=_tstate(win);state['popup']=True;state['popup_direction']=direction
    return win

def popup_close(win):
    state=_tstate(win)
    if state['busy']:return
    if not _motion_on() or not win.get_visible():
        win.destroy();return
    rect=_win_rect(win);pixbuf=_snapshot(win)
    if pixbuf is None:
        win.destroy();return
    # Slide back the way it came (dock = down, command bar = up) + fade.
    w,h=round(rect[2]*.97),round(rect[3]*.97)
    drop=-ref_px(72) if state.get('popup_direction')=='down' else ref_px(72)
    target=(rect[0]+(rect[2]-w)//2,rect[1]+(rect[3]-h)//2+drop,w,h)
    state['busy']=True
    ghost_transition(pixbuf,rect,target,220,1.0,0.0,'in',
                     lambda:win.destroy(),mode='plain',ready=win.hide)

def drive_image(width,name='drive'):
    # drive.svg is an 80x80 glyph whose SSD occupies y=14..63; crop the
    # transparent bands so the drive renders at the requested visual width
    # instead of shrinking inside a square allocation.
    full=pix(name,width)
    return Gtk.Image.new_from_pixbuf(full.new_subpixbuf(0,round(width*14/80),width,round(width*49/80)))

def symbol(name,size=23):
    img=Gtk.Image.new_from_icon_name(name+'-symbolic',Gtk.IconSize.BUTTON)
    img.set_pixel_size(size)
    return img

def title(header,caption):
    header.set_custom_title(Gtk.Label())
    header.pack_start(Gtk.Label(label=caption,xalign=0,name='caption'))

def _warning_mark(size):
    """Amber outline triangle with a centred bang, drawn vectorially
    (same mark as the installer's warning card, no asset needed)."""
    mark=Gtk.DrawingArea()
    mark.set_size_request(size,size)
    mark.set_valign(Gtk.Align.CENTER);mark.set_halign(Gtk.Align.CENTER)
    def draw(widget,cr):
        width,height=widget.get_allocated_width(),widget.get_allocated_height()
        cx,top=width/2,ref_px(4)
        cr.set_source_rgba(1,.72,.12,.18)
        cr.move_to(cx,top-ref_px(3));cr.line_to(width-ref_px(1),height-ref_px(1))
        cr.line_to(ref_px(1),height-ref_px(1));cr.close_path();cr.fill()
        cr.set_source_rgb(1,.74,.14);cr.set_line_width(max(2,ref_px(3)))
        cr.set_line_join(1);cr.set_line_cap(1)
        cr.move_to(cx,top);cr.line_to(width-ref_px(4),height-ref_px(5))
        cr.line_to(ref_px(4),height-ref_px(5));cr.close_path();cr.stroke()
        cr.move_to(cx,height*.42);cr.line_to(cx,height*.68);cr.stroke()
        cr.arc(cx,height*.82,max(2,ref_px(2)),0,6.2832);cr.fill()
        return False
    mark.connect('draw',draw)
    return mark

def themed_dialog(parent,title_text,body,actions,default=None,warning=False):
    """Modal OK/confirm dialog in the Midnight Indigo glass style.

    Gtk.MessageDialog gets the window manager's own title/status bar,
    which looks old beside the undecorated installer.  This dialog is
    undecorated with its own glass header, halka whole-perimeter glow
    and equal square glass buttons with centred labels, so it matches
    the theme exactly.  actions=[(label,response,kind)] with kind
    ''|'primary'|'danger'; labels may carry a _mnemonic.  Escape (and
    closing) returns the default response.  Returns the response,
    blocking like Gtk.Dialog.run().
    """
    dialog=Gtk.Window(title=title_text,name='sadiqueDialog',modal=True,
                      decorated=False,resizable=False)
    if parent is not None:
        dialog.set_transient_for(parent)
        dialog.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
    else:
        dialog.set_position(Gtk.WindowPosition.CENTER)
    round_edges(dialog)
    rect=Gdk.Display.get_default().get_monitor(0).get_geometry()
    dialog.set_default_size(min(ref_px(760),rect.width-ref_px(80)),-1)
    shell=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    dialog.add(shell)
    header=Gtk.Box(name='dialogHeader',spacing=ref_px(16))
    if warning:
        header.add(_warning_mark(ref_px(52)))
    else:
        try:
            logo=icon('logo',ref_px(48));logo.set_valign(Gtk.Align.CENTER)
            header.add(logo)
        except Exception:
            header.add(_warning_mark(ref_px(52)))
    heading=Gtk.Label(name='dialogTitle',label=title_text,xalign=0,
                      valign=Gtk.Align.CENTER,wrap=True)
    header.pack_start(heading,True,True,0)
    shell.add(header)
    text=Gtk.Label(name='dialogBody',label=body,xalign=0,wrap=True,
                   margin_left=ref_px(24),margin_right=ref_px(24),
                   margin_top=ref_px(22),margin_bottom=ref_px(6))
    shell.add(text)
    row=Gtk.Box(spacing=ref_px(14),border_width=ref_px(20),margin_top=0)
    row.set_halign(Gtk.Align.END)
    shell.add(row)
    result={'response':default}
    loop=GLib.MainLoop()
    def answer(response):
        result['response']=response
        dialog.destroy()
        if loop.is_running():loop.quit()
    buttons={}
    for label,response,kind in actions:
        name={'primary':'dialogBtnPrimary','danger':'dialogBtnDanger'}.get(
            kind,'dialogBtn')
        button=Gtk.Button(name=name,label=label,use_underline=True)
        # Equal square glass buttons, label centred (never long/wide).
        button.set_size_request(ref_px(200),ref_px(62))
        button.connect('clicked',lambda _b,r=response:answer(r))
        row.add(button)
        buttons[response]=button
    def keys(_widget,event):
        if event.keyval==Gdk.KEY_Escape:
            answer(default);return True
        return False
    dialog.connect('destroy',lambda *_:loop.quit() if loop.is_running() else None)
    dialog.connect('key-press-event',keys)
    dialog.connect('delete-event',lambda *_:(answer(default),True)[1])
    # Drag by the glass header, like the other undecorated windows.
    def drag(_widget,event):
        if event.button==1 and not isinstance(event.get_event_widget(),Gtk.Button):
            dialog.begin_move_drag(event.button,int(event.x_root),
                                   int(event.y_root),event.time)
            return True
        return False
    header.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
    header.connect('button-press-event',drag)
    dialog.show_all()
    if default in buttons:
        buttons[default].grab_focus()
    loop.run()
    return result['response']
