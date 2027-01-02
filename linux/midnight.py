"""Shared Midnight Indigo styling and live session preferences."""
import atexit, json, math, os, re, shutil, subprocess, tempfile, time, cairo
from functools import lru_cache
from pathlib import Path
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib

assets = Path('/usr/local/share/sadique')

def os_version():
    """Ek hi version source: linux/version.txt (ISO mein
    /usr/local/share/sadique/version.txt).  Settings/Installer/
    GRUB/os-release sab yahi parhte hain, alag alag number nahi."""
    for candidate in (assets/'version.txt',
                      Path(__file__).resolve().parent/'version.txt'):
        try:
            value = candidate.read_text(encoding='utf-8').strip()
        except OSError:
            continue
        if value:
            return value
    return '0.0.1-beta'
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
    'text_muted': '#e6f0ff',
    # EK HI transparency, EK HI color (user 2027-01-02: 'Pore os pr
    # 1 hi transparency 1 hi color lgao, hr cheez ka alg se set hi
    # na krna pre'). Poori OS ka sirf yahi aik alpha hai: shell,
    # taskbar, Launcher, Control Center, panels, menus, tooltips,
    # saari apps, installer, login, Annotate, AI pill, dialogs,
    # maximized -- sab isi value par. Andar walay cards/entries/
    # sidebar/header apni alag layer nahi lagatay (transparent),
    # warna do layer stack ho kar transparency badal jati. Color
    # bhi aik hi central theme_palette()/accent se aata hai.
    'glass_alpha': 0.55,
    'glass_blur': 17,
    'glass_border_alpha': 0.30,
    'glass_glow_alpha': 0.08,
    'glass_highlight_alpha': 0.22,
}

_debounce_sources = {}

def debounce(key, delay_ms, fn):
    """Slider/search apply debounce (80-120ms): label foran,
    mehnga apply sirf aakhri value par.  Key par purana pending
    cancel ho jata hai, final value kabhi nahi khota."""
    old = _debounce_sources.pop(key, None)
    if old:
        try: GLib.source_remove(old)
        except Exception: pass
    def fire():
        _debounce_sources.pop(key, None)
        fn()
        return False
    _debounce_sources[key] = GLib.timeout_add(delay_ms, fire)

def shape_popup(win, radius=None):
    """Menu/popover shaping ek hi central helper se: panel
    radius, gol konay, kaala dabba nahi."""
    round_edges(win, TOKENS['radius_panel'] if radius is None else radius)
    return win

def cairo_tokens(light=None):
    """Cairo sheen/glow/border central token se (palette +
    TOKENS alpha), har app apna rang na banaye."""
    pal = theme_palette(daylight() if light is None else light)
    border = _hex_rgb(pal['border'])
    return {
        'sheen': (1.0, 1.0, 1.0, TOKENS['glass_highlight_alpha']),
        'glow': tuple(border) + (TOKENS['glass_glow_alpha'],),
        'border': tuple(border) + (TOKENS['glass_border_alpha'],),
        'ink': pal['ink'],
    }

def ink_rgb(light=None):
    ink = theme_palette(daylight() if light is None else light)['ink']
    return _hex_rgb(ink)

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

def _glass_slider():
    return max(30,min(95,options.get('glass',defaults['glass'])))

def glass_alpha():
    """OUTER glass alpha: windows, panels, dock, launcher, popups.

    Appearance slider 30-95 maps piecewise so the frosted points all
    hold exactly: 30 -> 0.35, default 70 -> 0.55, 95 -> 0.75.  Even
    the top of the slider stays translucent, never a solid slab.
    """
    value=_glass_slider()
    if value<=70:
        return round(0.35+(value-30)*0.20/40,3)
    return round(0.55+(value-70)*0.20/25,3)

def _layer_alpha(token=None):
    """Ek hi transparency: har surface ka alpha glass_alpha() hi hai."""
    return glass_alpha()

def inner_alpha(): return glass_alpha()
def entry_alpha(): return glass_alpha()
def sidebar_alpha(): return glass_alpha()
def header_alpha(): return glass_alpha()
def login_alpha(): return glass_alpha()
def frost_alpha(): return 0.0

def accent_alpha():
    """Selected/accent surfaces: wahi ek transparency."""
    return glass_alpha()

def dialog_alpha():
    """Dialog/menu/popover surfaces: wahi ek transparency."""
    return glass_alpha()

def dialog_button_alpha():
    """Buttons inside third-party dialogs/menus (0.85)."""
    return glass_alpha()

def glass_gradient(light=False,alpha=None):
    if alpha is None:alpha=glass_alpha()
    if options.get('contrast'):
        return 'linear-gradient(128deg,#060816,#000000,#060816)'
    stops=theme_palette(light)['stops']
    return ('linear-gradient(128deg,rgba(%d,%d,%d,%.3f),'
            'rgba(%d,%d,%d,%.3f),rgba(%d,%d,%d,%.3f))'
            % (stops[0]+(alpha,)+stops[1]+(alpha,)+stops[2]+(alpha,)))

def selected_gradient():
    # Selected/accent satah ka rang bhi ek hi central accent se.
    # Pehle glass/surface/daylight layers mein cyan gradient
    # hard-coded tha aur surface layer (748) theme layer (745) se
    # oopar thi, is liye seed/adaptive rang kuch bhi ho selected
    # hamesha cyan rehta tha -- ek hi settings ke bawajood rang
    # alag honay ki aik wajah yahi thi.
    accent=accent_color();alpha=accent_alpha()
    return ('linear-gradient(130deg,%s,%s,%s)'%(
        _rgba(_shade(accent,0.72),alpha),_rgba(accent,alpha),
        _rgba(_shade(accent,1.18),alpha)))

def inner_gradient(light=False):
    return 'none'  # ek hi glass layer; andar alag layer nahi

def entry_gradient(light=False):
    return 'none'  # ek hi glass layer; andar alag layer nahi

def sidebar_gradient(light=False):
    return 'none'  # ek hi glass layer; andar alag layer nahi

def header_gradient(light=False):
    return 'none'  # ek hi glass layer; andar alag layer nahi

def login_gradient(light=False):
    return glass_gradient(light,glass_alpha())

def frost_overlay(light=False,angle=145):
    """Extra frost layer khatam: ek hi transparency, doosri layer nahi."""
    return ''

def stack_surface(*layers):
    """Join CSS background-image layers, skipping empty contrast layers."""
    return ','.join(layer for layer in layers if layer)

def _light_mode(light):
    """Resolve None to the live theme so app CSS launched in daylight is
    light from its very first frame (live switches are handled by the
    reloaded 750 daylight provider)."""
    return daylight() if light is None else bool(light)

def outer_surface(light=None):
    return glass_gradient(_light_mode(light),glass_alpha())

def inner_surface(light=None):
    return 'none'

def entry_surface(light=None):
    return 'none'

def header_surface(light=None,angle=145):
    return 'none'

def sidebar_surface(light=None,angle=145):
    return 'none'

def maximized_surface(light=None):
    if options.get('contrast'):return '#000000'
    pal=theme_palette(_light_mode(light))['stops'][1]
    return 'rgba(%d,%d,%d,%.3f)'%(pal+(glass_alpha(),))

def glass_css():
    """Final shared-glass layer, loaded above app-local CSS.

    Approved alpha split, applied in one place so no app drifts:
    outer windows/panels/dock/launcher at glass_alpha(), cards/tiles
    at inner_alpha(), search/entries at entry_alpha(), the sidebar a
    flush sidebar_alpha() wash with no border/corner of its own (no
    internal corner or double frame), headers at header_alpha(),
    login card at login_alpha(), selected/accent at 0.92 and
    third-party dialog/menu at 0.92 with 0.85 buttons.  Resting
    dock/launcher/sidebar buttons are transparent on the single
    outer glass; the dock is one glass with one border.
    """
    alpha=glass_alpha();inner=inner_alpha();entry=entry_alpha()
    side=sidebar_alpha();head=header_alpha();login=login_alpha()
    accent=accent_alpha();dialog=dialog_alpha();dlg_btn=dialog_button_alpha()
    border=TOKENS['glass_border_alpha']
    glow=TOKENS['glass_glow_alpha']
    highlight=TOKENS['glass_highlight_alpha']
    light=daylight()
    outer=glass_gradient(light,alpha)
    inner_s='none'
    entry_s='none'
    # Text zones (sidebar/header) par extra frost: peeche branding/
    # time/weather ka text in zones se takrata tha.  Token alpha wahi,
    # frost layer bhi slider ke saath scale hoti hai (default .42).
    _frost=frost_overlay(light,145)
    side_s='none'
    head_s='none'
    login_s=glass_gradient(light,login)
    dialog_s=glass_gradient(light,dialog)
    dlg_btn_s=glass_gradient(light,dlg_btn)
    text='#142651' if light else 'white'
    muted='#334a73' if light else '#e6f0ff'
    placeholder='#425b84' if light else '#ffffff'
    label_shadow='none' if light else '0 1px 5px rgba(0,4,28,.72)'
    css=f'''
    /* OUTER: windows and free-standing panels. */
    window, #panel, #launcher, #dockGlass, #commandbar, #switcher,
    #shotPreview, #shotAnnotate, #browserWindow, #filesWindow, #suite,
    #terminalWindow, #installerWindow, #sadiqueDialog {{
      background-image:{outer};
      border-color:rgba(69,200,242,{border});
      box-shadow:inset 0 1px 0 rgba(190,240,255,{highlight}),
        inset 0 -10px 18px rgba(0,8,36,.20),
        0 10px 28px rgba(0,8,36,.34),0 0 12px rgba(0,174,255,{glow});
    }}
    /* The dock is ONE glass with ONE border; its cells add neither.
       Glass lives on #dockGlass; the dock window itself is transparent
       above it (magnification headroom for 2.0x icons). */
    #launcher {{background-image:{glass_gradient(light,alpha)};}}
    #dock {{background:transparent;background-image:none;border:0;box-shadow:none;}}
    #dockGlass {{border:0;border-top:1px solid rgba(69,200,242,{border});border-radius:0;}}
    #dock #dockCell, #dock #trayCell, #launcher box {{
      background:transparent;background-image:none;
      border:0;box-shadow:none;
    }}
    /* HEADER: halka wash over the outer glass, top corners only. */
    headerbar, #suite headerbar, #dialogHeader {{
      background-image:{head_s};
      border:0;border-bottom:1px solid rgba(69,200,242,.14);
      box-shadow:inset 0 1px 0 rgba(190,240,255,{highlight});
    }}
    /* SIDEBAR: flush inner wash -- no own border, corner or shadow,
       so it never draws an internal corner/double frame inside the
       outer window rim. */
    #side, filechooser placessidebar {{
      background-image:{side_s};
      border:0;border-radius:0;box-shadow:none;
    }}
    /* INNER: cards and tiles resting on the outer glass. */
    #card, #bar, #drive, #transport, #office, #switcher #card,
    #weather, #panel button, #suite #ribbon, #suite #formula,
    #suite #tabs, #suite #foot, button {{
      background-image:{inner_s};
      /* Inner double border kam: halki border, koi bhari drop shadow
         nahi, warna har tile doosra frame lagta tha. */
      border-color:rgba(140,205,255,.20);
      box-shadow:inset 0 1px 0 rgba(210,245,255,{highlight});
    }}
    /* ENTRY/SEARCH: a step stronger than a card so text sits well. */
    entry, searchentry, spinbutton, #launcher entry, #commandbar entry,
    #launcher #filter {{
      background-image:{entry_s};
      border-color:rgba(92,140,205,{border});
      box-shadow:inset 0 1px 0 rgba(190,240,255,{highlight}),
        inset 0 -6px 12px rgba(0,8,36,.16);
    }}
    /* LOGIN card: just under the outer level. */
    #greeterCard, #loginCard {{
      background-image:{login_s};
      border-color:rgba(69,200,242,{border});
      box-shadow:inset 0 1px 0 rgba(190,240,255,{highlight}),
        0 10px 28px rgba(0,8,36,.34),0 0 12px rgba(0,174,255,{glow});
    }}
    /* THIRD-PARTY dialog/menu/popover: near-opaque for readability,
       with slightly lighter buttons. */
    dialog, messagedialog, filechooser, popover, menu, tooltip,
    combobox window {{
      background-image:{dialog_s};
      background-color:transparent;
      border-radius:{TOKENS['radius_panel']}px;
      border-color:rgba(69,200,242,{border});
      box-shadow:inset 0 1px 0 rgba(190,240,255,{highlight}),
        0 14px 36px rgba(0,8,36,.40),0 0 12px rgba(0,174,255,{glow});
    }}
    tooltip, tooltip.background {{
      background-image:{dialog_s};background-color:transparent;
      border-color:{_rgba(theme_palette(light)['border'],0.72)};
      box-shadow:inset 0 1px 0 rgba(190,240,255,{highlight});
    }}
    tooltip label {{background:transparent;background-image:none;box-shadow:none;}}
    dialog button, messagedialog button, filechooser button,
    popover button, menuitem, popover modelbutton {{
      background-image:none;
      border-color:rgba(92,140,205,{border});
    }}
    /* Resting dock/launcher/sidebar buttons: plain on the glass, no
       tile/border until hover or selected. */
    #dock button, #dock button:focus, #dock button:active,
    #launcher #app, #launcher #app:focus, #side button,
    #side button:focus, #subtle {{
      background:transparent;background-image:none;
      border-color:transparent;box-shadow:none;
    }}
    #dock button, #launcher #app {{padding:0;}}
    #dock button:hover, #launcher #app:hover, #side button:hover {{
      background-image:radial-gradient(circle at 50% 50%,{_rgba(accent_color(),0.20)},{_rgba(accent_color(),0.08)} 62%,transparent 78%);
      border-color:rgba(127,244,255,{border});
      box-shadow:0 0 14px rgba(0,205,255,.22);
    }}
    headerbar button.titlebutton {{
      background-image:{inner_s};
      border-color:rgba(92,140,205,{border});
    }}
    #dialogBtn {{
      background-image:none;
      border-color:rgba(92,140,205,{border});
    }}
    /* SELECTED/ACCENT: near-opaque so the active item always reads. */
    #selected, #side button#selected, #save, button:checked,
    switch:checked, button.suggested-action, button.default,
    #dialogBtnPrimary, menuitem:hover, menuitem:selected,
    popover modelbutton:hover, popover modelbutton:selected,
    list row:selected {{
      background-image:{selected_gradient()};
      border-color:rgba(127,244,255,.72);color:white;
    }}
    #dialogBtnDanger, button.destructive-action {{
      background-image:linear-gradient(130deg,rgba(165,31,77,{accent}),rgba(232,62,107,{accent}));
    }}
    /* Bari window ka text pheeka na ho: plain labels hamesha poori
       opacity par safed/gehrre ink mein, muted bhi near-white.
       Pehle sirf panel/launcher ko shadow milta tha aur app-local
       muted rang glass par dhul jata tha (build 236 proof). */
    window label, window button label, headerbar label,
    #side label, #card label, #panel label, #launcher label,
    #dockGlass label, #weather label, dialog label,
    messagedialog label, popover label, menu label,
    #filesWindow label, #browserWindow label, #suite label,
    #playerWin label, #terminalWindow label, #installerWindow label {{
      color:{text};opacity:1;text-shadow:{label_shadow};
    }}
    window #muted, window .dim-label, window label:disabled,
    window #hint, window #subtle, window #tag, window #rail,
    window #fieldHint, window #strengthLabel, #suite #muted,
    #suite .dim-label, #suite label:disabled,
    #playerWin #muted, #playerWin .dim-label,
    #playerWin label:disabled {{
      color:{muted};opacity:1;text-shadow:{label_shadow};
    }}
    window entry placeholder, window searchentry placeholder {{
      color:{placeholder};opacity:1;font-weight:600;
      text-shadow:0 1px 4px rgba(0,4,28,.85);
    }}
    window button:disabled, window button:disabled label {{
      color:{muted};opacity:1;
    }}
    /* Focus rectangle nahi (volume/launcher/dock): sirf halka glow. */
    #dock button:focus, #launcher #app:focus, #panel scale:focus,
    #panel button:focus {{
      outline:none;outline-offset:0;
      box-shadow:0 0 0 1px rgba(127,244,255,.45),0 0 12px rgba(0,205,255,.30);
    }}
    #sadiqueGhost {{background:transparent;background-image:none;border:0;box-shadow:none;}}
    #showDesktopHotspot {{background:transparent;background-image:none;border:0;box-shadow:none;}}
    #showDesktopHotspot:hover {{background:rgba(0,220,255,.35);}}
    #panel #plainPower {{background:transparent;background-image:none;border-color:transparent;box-shadow:none;padding:0;}}
    #panel #plainPower:hover {{background:rgba(0,190,255,.16);border-color:rgba(127,244,255,{border});}}
    '''
    if light:
        css += f'''
        #panel, #panel label, #panel button, #dockGlass, #dockGlass label,
        #launcher, #launcher label, #launcher #hint, #launcher #subtle,
        #commandbar, #commandbar label, #commandbar #cmdSub,
        #switcher, #switcher label, #switcher #cardSub, #shotPreview,
        #shotPreview label, #shotAnnotate, #shotAnnotate label, #dockPreview, #dockPreview label,
        #dockPreview #previewTitle, #dockPreview #previewText,
        #panel #heading, #panel #hero, #launcher #heading,
        #panel #weather, #panel #weather label,
        #desktop #weather, #desktop #weather label,
        #weatherDetail, #weatherHour, tooltip, tooltip label {{
          color:{text};
          text-shadow:none;
        }}
        #panel #selected, #panel button:checked, #launcher #selected,
        #launcher #selected label, #commandbar #cmdRow:hover,
        #commandbar #cmdRow.selected, #commandbar #cmdRow.selected label,
        #switcher #cardSelected, #switcher #card.selected,
        #switcher #cardSelected label, #switcher #card.selected label {{
          color:#ffffff;
        }}
        '''
    return css

def surface_css():
    """748 layer: EK hi transparency asal mein laagu karne wali parat.

    App-local 740 CSS launch par jam jati hai (alpha usi waqt ki
    value embed hoti hai), is liye slider badalnay par khuli apps
    purani transparency par reh jati theen. Yeh parat app-local se
    oopar hai lekin sirf surface background chhooti hai: outer/
    dialog/menu/tooltip/panel/launcher/Annotate/AI pill sab
    glass_alpha() par, andar walay card/entry/header/sidebar
    transparent (doosri layer stack nahi hoti). Daylight (750) aur
    contrast (760) is se oopar rehtay hain.
    """
    light=daylight()
    outer=glass_gradient(light,glass_alpha())
    dialog=glass_gradient(light,dialog_alpha())
    accent=accent_alpha()
    return f"""
    window#panel, #launcher, #dockGlass, #commandbar, #switcher,
    #shotPreview, #shotAnnotate, #dockPreview, window#aibar,
    #greeterCard, #loginCard, #loginbox {{
      background-image:{outer};background-color:transparent;
    }}
    dialog, messagedialog, filechooser, popover, menu, tooltip,
    tooltip.background, combobox window, #sadiqueDialog {{
      background-image:{dialog};background-color:transparent;
    }}
    headerbar, #side, filechooser placessidebar, #card, #bar,
    #drive, #driveSelected, #detailsCard, #partScroll, #weather,
    #weatherHourBox, #bubble, #bubbleAI, #approval,
    #suite #ribbon, #suite #formula, #suite #tabs, #suite #foot,
    entry, searchentry, spinbutton {{
      background-image:none;background-color:transparent;
    }}
    dialog button, messagedialog button, filechooser button,
    popover button, menuitem, popover modelbutton, #dialogBtn {{
      background-image:none;background-color:transparent;
    }}
    #selected, #side button#selected, #save, button:checked,
    switch:checked, button.suggested-action, button.default,
    #dialogBtnPrimary, menuitem:hover, menuitem:selected,
    popover modelbutton:hover, popover modelbutton:selected,
    list row:selected {{
      background-image:{selected_gradient()};
    }}
    /* Disabled primary button selected gradient nahi lega:
       warna band Next bhi cyan enabled lagta hai aur tour ka
       nav pixel proof jhoota ho jata hai (build 243). */
    #save:disabled, #navBack:disabled, button.suggested-action:disabled,
    button.default:disabled, #dialogBtnPrimary:disabled {{
      background-image:linear-gradient(145deg,rgba(52,66,104,.55),rgba(30,40,72,.60));
      background-color:rgba(52,66,104,.55);color:#8d9cb8;
      border-color:rgba(92,110,155,.45);box-shadow:none;
    }}
    window.maximized, window.fullscreen {{
      background-image:none;background-color:{maximized_surface()};
      border:0;border-radius:0;box-shadow:none;
    }}
    #installerWindow {{border:0;border-radius:0;box-shadow:none;}}
    """

def daylight_css():
    """Reloaded light-theme override at 750, above app-local 740 CSS.

    App-local providers are installed once at launch.  This layer is
    reloaded by apply(), so switching day/night live repaints every
    open app with the shared light glass, dark ink and matching frost,
    including cards/queues/ribbons that hardcode dark accents locally.
    """
    if not daylight():
        return '/* daylight off */'
    css = """
    /* Daylight: shared light glass above app-local 740 CSS. */
    window, window#playerWin, #filesWindow, #browserWindow, #suite,
    #playerWin, #terminalWindow, #installerWindow, #pmWindow,
    #panel, #panel.light, #launcher, #launcher.light, #dockGlass,
    #commandbar, #switcher, #shotPreview, #shotAnnotate
    {
      background-image: __OUTER__;
      background-color: transparent;
      color: __INK__;
      border-color: rgba(120,170,225,.55);
      box-shadow: inset 0 1px 0 rgba(255,255,255,.85),
                  0 12px 34px rgba(30,60,120,.26);
    }
    #sadiqueDialog {
      background-image: __DIALOG__;
      border-color: rgba(120,170,225,.62);
      box-shadow: inset 0 1px 0 rgba(255,255,255,.88),
                  0 16px 40px rgba(30,60,120,.32);
    }
    headerbar, #header, #filesWindow headerbar, #browserWindow headerbar,
    #suite headerbar, #playerWin headerbar, #dialogHeader {
      background-image: __HEAD__;
      background-color: transparent;
      color: __INK__;
      border-color: rgba(110,155,215,.26);
      box-shadow: inset 0 1px 0 rgba(255,255,255,.88);
    }
    #dialogHeader {
      border-bottom: 1px solid rgba(110,155,215,.26);
    }
    #side, #side.tasks, #queue,
    #filesWindow #side, #installerWindow #side {
      background-image: __SIDE__;
      background-color: transparent;
      color: __INK__;
      border-color: rgba(110,155,215,.28);
      box-shadow: none;
    }
    #card, #homeCard, #tasktable, #market, #segmented, #pointerPreview,
    #drive, #driveSelected, #detailsCard, #partScroll, #partTable,
    #queue list row, #transport, #queueEmpty, #ribbon, #formula, #tabs,
    #foot, #bodyWrap, #searchbar, #chip, #tab, #movieBack, #fullscreenBar,
    #toolbox button, #navBack, #navbtn, #shortcut, #bookmark, #tools button,
    #choosePic, #ruler, #suite #ruler, #suite #formula button,
    button.sqbtn, #suite #ribbon combobox button, #suite #ribbon #style,
    #suite #formula #cellpill, #suite #formula #seg,
    #suite #ribbon #aligned, #suite #ribbon #styleactive {
      background-image: __INNER_RAW__;
      background-color: transparent;
      color: __INK__;
      border-color: rgba(130,168,225,.38);
      box-shadow: inset 0 1px 0 rgba(255,255,255,.82),
                  0 4px 14px rgba(40,75,140,.14);
    }
    #creative {
      background-image: linear-gradient(100deg,rgba(244,249,255,.80),
        rgba(226,239,255,.58) 55%,rgba(214,231,255,.32)), __CREATIVE_IMAGE__;
      background-size: cover;
      background-position: center 20%;
      border-color: rgba(130,168,225,.55);
      box-shadow: inset 0 1px 0 rgba(255,255,255,.85),
                  0 8px 22px rgba(40,75,140,.20);
    }
    #paper { border-color: rgba(120,158,215,.35); }
    #filesWindow label, #browserWindow label, #suite label,
    #playerWin label { text-shadow: none; }
    #suite #formula #cellpill entry {
      background: transparent;
      border: 0;
      box-shadow: none;
      color: __INK__;
    }
    #tools button#save {
      background-image: linear-gradient(110deg,#385ce2,#7933d4);
      color: #ffffff;
      border-color: rgba(150,170,255,.72);
      box-shadow: inset 0 1px 0 rgba(210,225,255,.60),
                  0 6px 14px rgba(40,30,130,.28);
    }
    #process, #process.view {
      background: transparent;
      background-image: none;
      color: __INK__;
    }
    #process header button {
      background: transparent;
      background-image: none;
      color: __INK__;
      border-color: rgba(110,155,215,.28);
    }
    #nowPlaying {
      background-image: radial-gradient(ellipse at 38% 42%,
        rgba(255,255,255,.42) 0%, rgba(226,238,255,.20) 52%,
        rgba(226,238,255,0) 78%);
      color: __INK__;
      border: 0;
      box-shadow: none;
    }
    #movieCaption {
      background-image: radial-gradient(ellipse at 30% 50%,
        rgba(255,255,255,.40) 0%, rgba(255,255,255,0) 75%);
      color: __INK__;
      border: 0;
      box-shadow: none;
    }
    entry, spinbutton, combobox button, searchentry, #side entry,
    headerbar entry, #path, #filesWindow entry, #browserWindow entry,
    #address, #ntpSearch, #searchbar entry, #formula entry, #suite #formula entry,
    #formula #cellpill, #formula #seg, #commandbar entry, #launcher entry {
      background-image: __ENTRY__;
      background-color: transparent;
      color: __INK__;
      border-color: rgba(120,158,215,.44);
      box-shadow: inset 0 1px 0 rgba(255,255,255,.88);
    }
    entry placeholder, #side entry placeholder, #launcher entry placeholder,
    #filesWindow entry placeholder, #browserWindow entry placeholder,
    headerbar entry placeholder, #address placeholder,
    #ntpSearch entry placeholder, #suite #formula entry placeholder {
      color: #51627f;
      opacity: 1;
    }
    label { text-shadow: none; }
    #title, #chipText, #chipGlyph, #ntpTitle, #ntpSub, #muted, .dim-label,
    label:disabled, #statusText, #statusKeys, #zoomLabel, #tablabel,
    #tabdot, #fieldHint, #strengthLabel, #accessSub, #accessSampleLabel,
    #diskWarnLabel, #diskFullLabel, #movieTitle, #movieCaption,
    #tasklabel, #filesview, #market #tag, #side #rail, #side #done,
    #partTable, #partTable header button, #partTable header button label,
    #suite #muted, #suite .dim-label, #suite label:disabled,
    #playerWin #muted, #playerWin .dim-label, #playerWin label:disabled,
    #suite #formula entry, #suite #ribbon combobox button,
    #suite #ribbon #style, #suite #ribbon button, #suite #tabs button,
    #suite #foot button, #suite headerbar button, #suite headerbar label,
    #suite #ribbon label, #tools, headerbar label.title,
    headerbar label.subtitle, #status, #brand, #dialogTitle, #dialogBody {
      color: __INK__;
      text-shadow: none;
    }
    #side button, #side label, #side button label, #queue label,
    #queue list row label, #tools button, #toolbox button, #navBack,
    #navbtn, #tab, #navbtn label, #fullscreenBar button { color: __INK__; }
    #diskWarnLabel { color: #8a5200; }
    #diskFullLabel, #fieldError { color: #a12a3d; }
    #tabActive, #side button#selected, #side.tasks button#selected,
    #side #selected, #selected,
    #suite #tabs #selected, #suite #foot #selected, #suite #ribbon #aligned,
    #suite #ribbon #styleactive, #queue list row:selected,
    #suite #tabs #selected:hover, #suite #foot #selected:hover,
    #filesview:selected, #segmented button#selected,
    #market #save, #creative #save, #endtask, #tools button#save,
    #transport #play, #song #play, #fullscreenBar #play,
    #commandbar #cmdRow.selected, #commandbar #cmdRow:hover {
      background-image: __SELECTED__;
      color: #ffffff;
      border-color: rgba(60,160,230,.65);
      box-shadow: inset 0 1px 0 rgba(255,255,255,.55);
    }
    #transport #play, #song #play, #fullscreenBar #play {
      background-image: __SELECTED__;
      border: 1px solid rgba(255,255,255,.85);
      color: #ffffff;
      box-shadow: 0 0 16px rgba(0,150,230,.38),
                  inset 0 1px 0 rgba(255,255,255,.65);
    }
    #partTable.view:selected, #partTable:selected {
      color: #ffffff;
      border-color: rgba(60,160,230,.65);
    }
    #tabActive label, #side button#selected label, #side #selected label,
    #side.tasks button#selected label,
    #suite #tabs #selected label, #suite #foot #selected label,
    #suite #ribbon #aligned label, #suite #ribbon #styleactive label,
    #queue list row:selected label, #segmented button#selected label,
    #partTable.view:selected label, #partTable:selected label,
    #filesview:selected label, #save label, #dialogBtnPrimary label,
    button.suggested-action label, button.default label,
    #tools button#save label, #market #save label, #creative #save label,
    #endtask label, #fullscreenBar #play label,
    #checkbadge, #accentbtn#selected { color: #ffffff; }
    #accentbtn { color: #041132; }
    #suite #ribbon button:hover, #suite #tabs button:hover,
    #suite #foot button:hover, #suite headerbar button:hover,
    #drive:hover, #navbtn:hover, #navBack:hover, #choosePic:hover,
    button.sqbtn:hover, #fullscreenBar button:hover,
    #panel button:hover, #panel button:active, #launcher #subtle:hover,
    #launcher #recentApp:hover, #side button:hover,
    #side.tasks button:hover, #action:hover, #cancel:hover,
    #tab:hover, #bookmark:hover, #shortcut:hover, #tabClose:hover,
    #toolbox button:hover, #process header button:hover,
    button:hover {
      background-image: __ENTRY__;
      background-color: transparent;
      border-color: rgba(80,150,230,.58);
      color: __INK__;
      box-shadow: inset 0 1px 0 rgba(255,255,255,.88);
    }
    #market #save:hover, #creative #save:hover, #endtask:hover {
      background-image: __SELECTED__;
      color: #ffffff;
      border-color: rgba(60,160,230,.75);
      box-shadow: inset 0 1px 0 rgba(255,255,255,.62);
    }
    #tools button#save:hover {
      background-image: linear-gradient(110deg,#4a6ef0,#8a48e6);
      color: #ffffff;
      border-color: rgba(150,170,255,.78);
      box-shadow: inset 0 1px 0 rgba(210,225,255,.65);
    }
    #fullscreenBar button, #fullscreenBar button:hover {
      background: transparent;
      background-image: none;
      border: 0;
      box-shadow: none;
      color: __INK__;
    }
    #fullscreenBar button:hover {
      background-color: rgba(80,150,230,.14);
      border: 1px solid rgba(80,150,230,.45);
    }
    #fullscreenBar #play, #fullscreenBar #play:hover {
      background-color: transparent;
      background-image: __SELECTED__;
      border: 1px solid rgba(255,255,255,.85);
      box-shadow: 0 0 16px rgba(0,150,230,.38),
                  inset 0 1px 0 rgba(255,255,255,.65);
      color: #ffffff;
    }
    button.sqbtn.closebtn:hover, #tabClose:hover {
      background-image: linear-gradient(145deg,#e45a86,#a93567);
      border-color: #d85a80;
      color: #ffffff;
    }
    #transport button, #song button {
      box-shadow: inset 0 1px 0 rgba(255,255,255,.75),
                  0 4px 12px rgba(40,75,140,.16);
    }
    /* Local editor/terminal/table text stays legible on light glass. */
    textview, textview text {
      background-image: none;
      background-color: rgba(250,253,255,.78);
      color: __INK__;
      caret-color: #0b63b8;
      text-shadow: none;
    }
    textview#term, textview#term text {
      background-color: transparent;
      color: __INK__;
    }
    textview text selection { background-color: #6f7fe8; color: #ffffff; }
    #queue list row, #queue list row label { color: __INK__; }
    #queue list row:selected, #queue list row:selected label { color: #ffffff; }
    #warning, #warningCompact {
      background-image: linear-gradient(100deg,rgba(255,236,179,.82),
                        rgba(255,247,214,.66) 60%,rgba(255,250,232,.60));
      color: #6b4a00;
      border-color: #c9972e;
    }
    #warning label, #warningCompact label { color: #6b4a00; }
    #save:disabled, #navBack:disabled, #suite button:disabled,
    #market #save:disabled, #creative #save:disabled, #navbtn:disabled {
      background-image: __INNER_RAW__;
      color: #7d8ba6;
      border-color: rgba(150,170,205,.42);
      box-shadow: none;
    }
    dialog, messagedialog, filechooser, popover, menu, tooltip,
    combobox window {
      background-image: __DIALOG__;
      background-color: transparent;
      color: __INK__;
      border-color: rgba(120,158,215,.55);
      box-shadow: inset 0 1px 0 rgba(255,255,255,.85),
                  0 16px 38px rgba(30,60,120,.28);
    }
    tooltip { box-shadow: inset 0 1px 0 rgba(255,255,255,.85); }
    dialog label, messagedialog label, popover label, menu label,
    menuitem, popover modelbutton, tooltip label { color: __INK__; }
    menuitem:hover, menuitem:selected, popover modelbutton:hover,
    popover modelbutton:selected { color: #ffffff; }
    .dim-label, label:disabled { color: #4c5f80; }
    scale trough, progressbar trough, #diskbar trough, #accessScale trough,
    switch { background-color: #c7d8f2; border-color: #9db9df; }
    scale highlight, progressbar progress, #diskbar progress {
      background-image: linear-gradient(105deg,#007ecc,#00b7e8);
    }
    scrollbar slider {
      background: rgba(105,145,205,.78);
      border-color: rgba(255,255,255,.66);
    }
    check, radio { background: #f4f8ff; border-color: #7f9dcc; color: __INK__; }
    check:checked, radio:checked {
      background-image: linear-gradient(135deg,#00a8e0,#00c8ec);
      border-color: #3e8fc4; color: #04203a;
    }
    #partTable header button {
      background-image: __ENTRY__;
      border-bottom: 1px solid rgba(110,155,215,.45);
    }
    #suite treeview.view { background: #ffffff; color: #131d44; }
    #suite treeview header button, #suite treeview header button#colhead {
      background: #eef1fc; color: #1a2450; border-color: #d2d8eb;
    }
    #suite treeview header button label { color: #1a2450; }
    #suite treeview header button#colsel {
      background: #c9ecf7; color: #0b2a4a; border-bottom: 2px solid #0bbcd8;
    }
    #suite treeview header button#colsel label { color: #0b2a4a; }
    #launcher { background-image: __LAUNCHER__; }
    window.maximized, window.fullscreen,
    window#playerWin.maximized, window#playerWin.fullscreen,
    #filesWindow.maximized, #filesWindow.fullscreen,
    #browserWindow.maximized, #browserWindow.fullscreen,
    #suite.maximized, #suite.fullscreen,
    #playerWin.maximized, #playerWin.fullscreen {
      background-image: none;
      background-color: __MAXB__;
      border: 0;
      border-radius: 0;
      box-shadow: none;
    }
    """
    for token, value in (
        ('__OUTER__', outer_surface(True)),
        ('__LAUNCHER__', glass_gradient(True, glass_alpha())),
        ('__INNER_RAW__', inner_surface(True)),
        ('__ENTRY__', entry_surface(True)),
        ('__HEAD__', header_surface(True, 145)),
        ('__SIDE__', sidebar_surface(True, 145)),
        ('__DIALOG__', glass_gradient(True, dialog_alpha())),
        ('__MAXB__', maximized_surface(True)),
        ('__SELECTED__', selected_gradient()),
        ('__INK__', theme_palette(True)['ink']),
        ('__CREATIVE_IMAGE__',
         'url("%s")' % (assets / 'creative.jpg').as_uri()),
    ):
        css = css.replace(token, value)
    return css

def contrast_css():
    """High-contrast override loaded above app-local glass (740) and
    daylight (750).  Every glass surface becomes solid black with a
    white rim, text/icons become white and selections become bright
    yellow with black text, so contrast mode stays readable in every
    app, including windows already open when it is toggled."""
    if not options.get('contrast'):
        return '/* high contrast off */'
    surfaces='''
    window, window#playerWin, window.maximized, window.fullscreen,
    #filesWindow, #filesWindow.maximized, #filesWindow.fullscreen,
    #browserWindow, #browserWindow.maximized, #browserWindow.fullscreen,
    #suite, #suite.maximized, #suite.fullscreen,
    #terminalWindow, #installerWindow, #pmWindow, #playerWin,
    window#playerWin.maximized, window#playerWin.fullscreen,
    #sadiqueDialog, #login, #loginbox, #dockGlass, #panelWindow,
    #panel_window, #panel, #panel.light, #launcher, #commandbar,
    #switcher, #shotPreview, #shotAnnotate, #dockPreview, #dialogHeader, #powerWin,
    #side, #side.tasks, #queue, #bodyWrap, #searchbar, #header,
    #tools, #statusbar, #toolbar, #tabs, #foot, #ribbon, #formula,
    #card, #homeCard, #tasktable, #market, #segmented, #pointerPreview,
    #drive, #driveSelected, #detailsCard, #partScroll, #partTable,
    #queueEmpty, #transport, #nowPlaying, #movieBack, #movieCaption,
    #fullscreenBar, #process, #process.view, #filesview,
    #ruler, #suite #ruler, #suite #plot, #creative,
    #chip, #tab, #navbtn, #path, #address, #ntpSearch,
    #bookmark, #shortcut, #toolbox, filechooser placessidebar,
    #suite #ribbon combobox button, #suite #ribbon #style,
    #suite #formula #cellpill, #suite #formula #seg,
    #queue list row, #panel #weather, #desktop #weather,
    #panel #bar, #weatherHourBox, #launcher #filter, #launcher #app,
    #launcher #recentApp, #commandbar #cmdTile, #switcher #card,
    #installIcon, #shell, #windowShell {
      background-image: none;
      background-color: #000000;
      border-color: #ffffff;
      box-shadow: none;
      color: #ffffff;
      text-shadow: none;
    }
    window.maximized, window.fullscreen,
    #filesWindow.maximized, #filesWindow.fullscreen,
    #browserWindow.maximized, #browserWindow.fullscreen,
    #suite.maximized, #suite.fullscreen,
    #playerWin.maximized, #playerWin.fullscreen {
      background-image: none;
      background-color: #000000;
      border: 0;
      border-radius: 0;
      box-shadow: none;
    }
    headerbar, #header, #suite headerbar, #playerWin headerbar,
    dialog headerbar, messagedialog headerbar, #filesWindow headerbar,
    #browserWindow headerbar, #dialogHeader {
      background-image: none;
      background-color: #000000;
      border-color: #ffffff;
      box-shadow: none;
      color: #ffffff;
    }
    #side, #queue, filechooser placessidebar, #side.tasks {
      background-image: none;
      background-color: #000000;
      border-color: #ffffff;
      box-shadow: none;
    }
    entry, spinbutton, combobox button, searchentry, #passrow,
    #side entry, headerbar entry, #address, #ntpSearch, #searchbar,
    #searchbar entry, #path, #formula, #suite #formula entry,
    #formula #cellpill, #formula #seg,
    #commandbar entry, #launcher entry {
      background-image: none;
      background-color: #000000;
      border-color: #ffffff;
      box-shadow: none;
      color: #ffffff;
    }
    entry placeholder, #side entry placeholder, #launcher entry placeholder,
    #filesWindow entry placeholder, #browserWindow entry placeholder,
    headerbar entry placeholder {
      color: #ffffff;
      opacity: 1;
    }
    button, button.sqbtn, button.sqbtn:hover, #panel button,
    #launcher #app, #launcher #filter, #toolbox button, #navBack,
    #action, #cancel, #endtask, #tools button, #process header button,
    #choosePic, #suite #ribbon button,
    #suite #tabs button, #suite #foot button, #suite headerbar button,
    #suite #ribbon combobox button, #suite #ribbon #style,
    #suite #formula button, #movieBack, #queue list row,
    #launcher #recentApp, #commandbar #cmdTile, #installIcon,
    #panel #powerBtn, #panel #plainPower, #launcher #footerBtn,
    #filesWindow headerbar button.titlebutton,
    #browserWindow headerbar button.titlebutton, button.sqbtn,
    button.tabclose, #fullscreenBar button, #transport button,
    #song button, #side #selected {
      background-image: none;
      background-color: #000000;
      border: 2px solid #ffffff;
      box-shadow: none;
      color: #ffffff;
      text-shadow: none;
    }
    button:hover, #navbtn:hover, #navBack:hover, #choosePic:hover,
    #drive:hover, #tab:hover, #bookmark:hover, #tabClose:hover,
    #shortcut:hover, #side button:hover, #side.tasks button:hover,
    #action:hover, #cancel:hover, button.tabclose:hover,
    #suite #ribbon button:hover, #suite #tabs button:hover,
    #suite #foot button:hover, #suite headerbar button:hover,
    button.sqbtn:hover, button.sqbtn.closebtn:hover,
    #toolbox button:hover, #process header button:hover,
    #fullscreenBar button:hover, #panel button:hover,
    #launcher #subtle:hover, #launcher #recentApp:hover {
      background-image: none;
      background-color: #1a1a1a;
      border-color: #ffe600;
      color: #ffe600;
      box-shadow: none;
      text-shadow: none;
    }
    #side button#selected, #side.tasks button#selected, #side #selected,
    #tabActive, #selected,
    button.suggested-action, button.default, #dialogBtnPrimary, #save,
    #tools button#save, #tools button#save:hover,
    #market #save, #market #save:hover, #market #save:active,
    #creative #save, #creative #save:hover, #creative #save:active,
    #endtask, #endtask:hover,
    #suite #tabs #selected, #suite #foot #selected,
    #suite #tabs #selected:hover, #suite #foot #selected:hover,
    #suite #ribbon #aligned, #suite #ribbon #styleactive,
    #queue list row:selected, #partTable.view:selected, #partTable:selected,
    #filesview:selected, #segmented button#selected, #checkbadge,
    #accentbtn#selected, #transport #play, #song #play,
    #fullscreenBar #play, #market #save:disabled,
    switch:checked, check:checked, radio:checked,
    menuitem:hover, menuitem:selected, popover modelbutton:hover,
    popover modelbutton:selected, #panel button:checked,
    #panel #selected, #dockPreview #playerDisc,
    #commandbar #cmdRow:hover, #commandbar #cmdRow.selected {
      background-image: linear-gradient(130deg,#ffe600,#ffe600);
      background-color: #ffe600;
      color: #000000;
      border-color: #ffffff;
      box-shadow: none;
      text-shadow: none;
    }
    #panel button:checked label, #panel #selected label,
    #side button#selected label, #side.tasks button#selected label,
    #side #selected label, #tabActive label,
    button:checked label, button.suggested-action label,
    button.default label, #dialogBtnPrimary label, #save label,
    #tools button#save label, #market #save label, #creative #save label,
    #endtask label, #transport #play label, #song #play label,
    #fullscreenBar #play label,
    #suite #tabs #selected label, #suite #foot #selected label,
    #suite #ribbon #aligned label, #suite #ribbon #styleactive label,
    #queue list row:selected label, #partTable.view:selected label,
    #partTable:selected label, #filesview:selected label,
    #segmented button#selected label,
    #checkbadge, #commandbar #cmdRow.selected label,
    menuitem:hover label, menuitem:selected label { color: #000000; }
    label, #title, #chipText, #chipGlyph, #ntpTitle, #ntpSub, #muted,
    .dim-label, label:disabled, #statusText, #statusKeys, #zoomLabel,
    #tablabel, #tabdot, #tabdotActive, #fieldHint, #strengthLabel,
    #accessSub, #accessSampleLabel, #diskWarnLabel, #diskFullLabel,
    #tasklabel, #filesview, #market #tag, #side #rail, #side #done,
    #movieTitle, #movieCaption, #partTable, #partTable header button,
    #partTable header button label, #suite #muted, #suite .dim-label,
    #suite label:disabled, #playerWin #muted, #playerWin .dim-label,
    #playerWin label:disabled, #suite #formula entry,
    #suite #ribbon combobox button, #suite #ribbon #style,
    #suite #ribbon button, #suite #tabs button, #suite #foot button,
    #suite headerbar button, #suite headerbar label, #suite #ribbon label,
    headerbar label.title, headerbar label.subtitle, #status, #brand,
    #dialogTitle, #dialogBody, #side button, #side label, #queue label,
    #queue list row label, #tab, #navbtn, #tools button,
    #panel label, #panel button label, #launcher label,
    #dockPreview label, #dockPreview #previewTitle,
    #dockPreview #previewText, #switcher label, #commandbar label,
    #desktop label, #desk label {
      color: #ffffff;
      text-shadow: none;
    }
    #warning, #warningCompact {
      background-image: none;
      background-color: #000000;
      color: #ffe600;
      border: 2px solid #ffe600;
      box-shadow: none;
    }
    #warning label, #warningCompact label { color: #ffe600; }
    #save:disabled, #navBack:disabled, button:disabled,
    #market #save:disabled, #creative #save:disabled, #navbtn:disabled {
      background-image: none;
      background-color: #000000;
      color: #a0a0a0;
      border-color: #777777;
      box-shadow: none;
    }
    #transport button, #song button, #fullscreenBar button {
      box-shadow: none;
    }
    #paneActive { border-color: #ffe600; box-shadow: none; }
    button:focus, entry:focus, check:focus, radio:focus, switch:focus,
    scale:focus, combobox:focus, spinbutton:focus, searchentry:focus,
    #searchbar entry:focus { border-color: #ffe600; }
    scrollbar slider:hover { background: #ffe600; border-color: #ffe600; }
    dialog, messagedialog, filechooser, popover, menu, tooltip,
    combobox window {
      background-image: none;
      background-color: #000000;
      color: #ffffff;
      border: 2px solid #ffffff;
      box-shadow: none;
    }
    dialog label, messagedialog label, popover label, menu label,
    menuitem, popover modelbutton, tooltip label { color: #ffffff; }
    textview, textview text, textview#term, textview#term text {
      background-image: none;
      background-color: #000000;
      color: #ffffff;
      caret-color: #ffe600;
      text-shadow: none;
    }
    textview text selection { background-color: #ffe600; color: #000000; }
    #suite treeview.view, #suite treeview header button,
    #suite treeview header button#colhead,
    #suite treeview header button#colsel {
      background-image: none;
      background-color: #000000;
      color: #ffffff;
      border-color: #ffffff;
    }
    #suite treeview header button label,
    #suite treeview header button#colsel label { color: #ffffff; }
    scale trough, progressbar trough, #diskbar trough, #accessScale trough {
      background-color: #000000;
      border-color: #ffffff;
    }
    scale highlight, progressbar progress, #diskbar progress,
    #diskbar.violet progress {
      background-image: none;
      background-color: #ffe600;
    }
    check, radio { background: #000000; border: 2px solid #ffffff; color: #fff; }
    switch { background: #000000; border: 2px solid #ffffff; }
    scrollbar slider {
      background: #ffffff;
      border-color: #ffffff;
    }
    #desktop { background-image: none; background-color: #000000; }
    #dock { background: transparent; background-image: none; border: 0; box-shadow: none; }
    #desktop.light, #dock.light, #panel.light, #panel.light label,
    #dock.light label { color: #ffffff; }
    '''
    return surfaces

colors = ['#00def8','#588bff','#7262ff','#aa7aff','#ff76cf','#ff687e','#ff8a3d','#ffd23d','#8fe33d','#2ee66b','#12d8c8']
defaults = dict(accent=0, custom_accent='', glass=70, glass_blur=17, glass_blur_v=1, size=16, motion=True, contrast=False,
                pointer=24, wallpaper=0, dock=44, theme=0, sticky=False, effects=True,
                timezone='Asia/Karachi',
                tiling=True, keyboard='us', paper='oficio', margins='narrow',
                desktop_weather=True, desktop_icons=True, desktop_icon_size=62, clock_24h=False, custom_wallpaper='', adaptive_accent=False, theme_color=-1, custom_theme_color='', adaptive_theme=False,ai_apps=True,ai_files=True,ai_settings=False, dnd=False, auto_updates=False, clipboard_history=True, notifications_history=True, system_sounds=True, system_sound_volume=70)
options = defaults.copy()

SYSTEM_SOUNDS = ('login', 'logout', 'device-connected',
                 'device-disconnected', 'notification', 'error',
                 'screenshot')

def play_sound(name):
    """Central system sound (user 2027-01-02): login/logout/device/
    notification/error. Ek hi on/off aur ek hi volume Settings se.
    Sound file ya player na mile to khamoshi, kabhi rukawat nahi."""
    if name not in SYSTEM_SOUNDS:return False
    if not options.get('system_sounds', True):return False
    if name == 'notification' and options.get('dnd', False):return False
    volume = max(0, min(100, int(options.get('system_sound_volume', 70))))
    if volume == 0:return False
    for candidate in (assets/'sounds'/(name + '.wav'),
                      Path(__file__).resolve().parent/'sounds'/(name + '.wav')):
        if candidate.is_file():
            path = str(candidate); break
    else:
        return False
    for argv in (['pw-play', '--volume=%.2f' % (volume / 100.0), path],
                 ['paplay', '--volume=%d' % int(65536 * volume / 100), path],
                 ['aplay', '-q', path]):
        if shutil.which(argv[0]):
            try:
                subprocess.Popen(argv, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
                return True
            except OSError:
                return False
    return False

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
surface_provider = Gtk.CssProvider()
theme_provider = Gtk.CssProvider()
accent_provider = Gtk.CssProvider()
daylight_provider = Gtk.CssProvider()
contrast_provider = Gtk.CssProvider()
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

def show_password_button(entry,what='password'):
    # Har password field ke saath aankh wala show/hide button
    # (user 2027-01-02: "Show password nahi hai").  Ek hi central
    # helper: installer, AI approval, jahan bhi password field ho
    # wahi theme-matching button.  Default hidden, dabao to dikhe,
    # dobara dabao to chhup jaye.  Password kahin save/log nahi
    # hota, sirf entry ki visibility badalti hai.
    entry.set_visibility(False)
    entry.set_invisible_char('•')
    btn=Gtk.Button(name='showPassword',valign=Gtk.Align.CENTER,
                   tooltip_text='Show '+what)
    btn.set_size_request(ref_px(42),ref_px(42))
    img=icon('login-eye',ref_px(24))
    img.set_halign(Gtk.Align.CENTER);img.set_valign(Gtk.Align.CENTER)
    btn.add(img)
    btn.get_accessible().set_name('Show '+what)
    def toggle(_btn):
        pos=entry.get_position()
        entry.set_visibility(not entry.get_visibility())
        label=('Hide ' if entry.get_visibility() else 'Show ')+what
        _btn.set_tooltip_text(label)
        _btn.get_accessible().set_name(label)
        entry.grab_focus()
        entry.set_position(pos)
    btn.connect('clicked',toggle)
    return btn

def password_row(entry,what='password'):
    # Entry + aankh button aik row mein, entry poori chauraai le.
    row=Gtk.Box(spacing=ref_px(8))
    row.pack_start(entry,True,True,0)
    row.add(show_password_button(entry,what))
    return row

def _is_transparent_window(win):
    """Windows that must stay fully transparent: the transition ghost,
    the show-desktop hotspot and the desktop itself.  Painting outer
    glass on any of these would resurrect the black/dark rectangle
    the ghost work removed."""
    name=(win.get_name() or '').lower()
    if name in ('sadiqueghost','showdesktophotspot','desktop'):
        return True
    if 'ghost' in name or 'hotspot' in name:
        return True
    try:
        wmclass=win.get_wmclass()
    except (AttributeError,TypeError):
        wmclass=None
    if wmclass and any('ghost' in str(part).lower() or
                       'hotspot' in str(part).lower()
                       for part in wmclass if part):
        return True
    return False

def _outer_paint_alpha(win):
    name=(win.get_name() or '').lower()
    if name in ('greetercard','logincard','login','greeter'):
        return login_alpha()
    if name=='sadiquedialog' or isinstance(win,(Gtk.Dialog,Gtk.FileChooserDialog)):
        # Confirmation dialog ke peechay installer ka footer dikhta
        # tha (double footer, run 207): dialog taqreeban opaque.
        return glass_alpha()
    return glass_alpha()

def _rounded_rect_path(cr,x,y,width,height,radius):
    radius=max(0.0,min(radius,width/2,height/2))
    if radius<=0:
        cr.rectangle(x,y,width,height);return
    cr.new_sub_path()
    cr.arc(x+width-radius,y+radius,radius,-math.pi/2,0)
    cr.arc(x+width-radius,y+height-radius,radius,0,math.pi/2)
    cr.arc(x+radius,y+height-radius,radius,math.pi/2,math.pi)
    cr.arc(x+radius,y+radius,radius,math.pi,3*math.pi/2)
    cr.close_path()

_backdrop_cache={}
_backdrop_surface_cache={}
def _is_composited(widget=None):
    try:
        screen=widget.get_screen() if widget is not None else Gdk.Screen.get_default()
        return bool(screen is not None and screen.is_composited())
    except Exception:
        return False

def _wallpaper_candidates():
    custom=str(options.get('custom_wallpaper','') or '')
    mode=options.get('wallpaper',0)
    names=[]
    if daylight():names.append('crystal.jpg')
    elif mode==2:names.append('violet.jpg')
    names += ['wall.jpg','midnight.jpg','hunza.jpg','crystal.jpg']
    paths=[]
    if custom and Path(custom).is_file():paths.append(Path(custom))
    for name in names:
        path=assets/name
        try:
            if path.is_file() and path not in paths:paths.append(path)
        except OSError:
            pass
    return paths

def _wallpaper_file():
    candidates=_wallpaper_candidates()
    return candidates[0] if candidates else None

def _blurred_wallpaper(width,height):
    """Wallpaper at screen size, blurred by down/up scaling.

    Frosted backdrop fallback: compositor (picom) ho to asal blur
    peeche se aata hai aur alpha glass streak dikhata hai.  Compositor
    na ho (VM/Xvfb) to translucent window kaale backing par blend hokar
    solid navy slab ban jata tha aur peeche kuch nazar nahi ata tha.
    Us surat mein window ke peeche wali wallpaper ka blurred hissa
    khud paint karte hain, screen position se aligned, taake streak
    halki blurred nazar aye.  Cache: aik blurred pixbuf per size/file.
    """
    path=_wallpaper_file()
    if path is None or width<8 or height<8:return None
    flip=options.get('wallpaper',0)==1 and not daylight()
    try:
        key=(str(path),path.stat().st_mtime_ns,width,height,flip)
    except OSError:
        return None
    if key in _backdrop_cache:return _backdrop_cache[key]
    try:
        full=GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path),width,height,False)
        if flip:full=full.flip(True)
        small_w=max(8,width//18);small_h=max(8,height//18)  # frost, streak halki nazar aye
        blurred=full.scale_simple(small_w,small_h,GdkPixbuf.InterpType.BILINEAR)\
                    .scale_simple(width,height,GdkPixbuf.InterpType.BILINEAR)
    except (GLib.Error,OSError,ValueError):
        return None
    _backdrop_cache.clear();_backdrop_cache[key]=blurred
    return blurred

_wallpaper_cache={}
def _paint_wallpaper_aligned(cr,origin_x,origin_y,width,height):
    """Sharp wallpaper at screen alignment (desktop peeche jaisa hai
    waisa), clipped by caller.  Show-desktop ghost ke liye."""
    rect=Gdk.Display.get_default().get_monitor(0).get_geometry()
    path=_wallpaper_file()
    if path is None:return False
    flip=options.get('wallpaper',0)==1 and not daylight()
    key=(str(path),rect.width,rect.height,flip)
    pix=_wallpaper_cache.get(key)
    if pix is None:
        try:
            pix=GdkPixbuf.Pixbuf.new_from_file_at_scale(
                str(path),rect.width,rect.height,False)
            if flip:pix=pix.flip(True)
        except (GLib.Error,OSError,ValueError):
            return False
        _wallpaper_cache.clear();_wallpaper_cache[key]=pix
    cr.save()
    cr.translate(rect.x-origin_x,rect.y-origin_y)
    Gdk.cairo_set_source_pixbuf(cr,pix,0,0);cr.paint()
    cr.restore()
    return True

def paint_frosted_backdrop(cr,origin_x,origin_y,width,height,radius):
    """Paint blurred wallpaper aligned to the screen, clipped to the
    rounded rect at (0,0,width,height).  origin is the widget's screen
    position.  Returns True if painted.  Caller paints the translucent
    gradient over it.  No-op with a compositor: picom blur + alpha do
    the real thing there, and a painted backdrop would hide windows
    behind this one."""
    if _is_composited():return False
    rect=Gdk.Display.get_default().get_monitor(0).get_geometry()
    blurred=_blurred_wallpaper(rect.width,rect.height)
    if blurred is None:return False
    # Cache the cairo surface/pattern: cairo_set_source_pixbuf rebuilt
    # a full-screen surface on every ghost frame (transition stutter).
    key=id(blurred)
    pattern=_backdrop_surface_cache.get(key)
    if pattern is None:
        surface=Gdk.cairo_surface_create_from_pixbuf(blurred,1,None)
        pattern=cairo.SurfacePattern(surface)
        pattern.set_filter(cairo.FILTER_BILINEAR)
        pattern.set_extend(cairo.EXTEND_PAD)
        _backdrop_surface_cache.clear();_backdrop_surface_cache[key]=pattern
    cr.save()
    _rounded_rect_path(cr,0,0,width,height,radius)
    cr.clip()
    cr.translate(rect.x-origin_x,rect.y-origin_y)
    cr.set_source(pattern)
    cr.paint()
    cr.restore()
    return True

def _paint_outer_glass(widget,cr,radius):
    """Paint the rounded OUTER glass gradient as the window backing.

    Root cause of the disappearing outer panel: an app-paintable RGBA
    window does not get its CSS `window` background painted by GTK --
    the app owns the backing store.  The old clear handler only
    cleared to transparent, so the outer glass never appeared and
    only inner cards/children showed.  Clear the corners to
    transparent, then paint the same gradient glass_css() describes
    (same colours, same glass_alpha()) inside the rounded rim.
    Children still draw over this in the normal draw propagation.
    """
    width=widget.get_allocated_width();height=widget.get_allocated_height()
    cr.save()
    cr.set_operator(cairo.OPERATOR_SOURCE)
    cr.set_source_rgba(0,0,0,0)
    cr.paint()
    cr.restore()
    if width<2 or height<2 or _is_transparent_window(widget):
        return
    try:
        maximized=bool(widget.is_maximized())
    except (AttributeError,TypeError):
        maximized=False
    gdk=widget.get_window()
    fullscreen=False
    if gdk is not None:
        try:
            fullscreen=bool(gdk.get_state() & Gdk.WindowState.FULLSCREEN)
        except Exception:
            fullscreen=False
    rim=0 if (maximized or fullscreen) else radius
    alpha=glass_alpha()  # ek hi transparency: koi floor/exception nahi
    if options.get('contrast'):
        stops=((0.0,(6,8,24,1.0)),(0.58,(0,0,0,1.0)),(1.0,(6,8,24,1.0)))
    else:
        pal=theme_palette(daylight())['stops']
        stops=((0.0,pal[0]+(alpha,)),(0.58,pal[1]+(alpha,)),
               (1.0,pal[2]+(alpha,)))
    # 128deg-ish diagonal, matching the CSS gradient direction.
    gradient=cairo.LinearGradient(0,0,width*0.78,height)
    for offset,(r,g,b,a) in stops:
        gradient.add_color_stop_rgba(offset,r/255,g/255,b/255,a)
    # Bina compositor blurred wallpaper backdrop pehle, phir halka
    # gradient us par: streak halki blurred nazar ati hai, slab nahi.
    try:
        origin_x,origin_y=widget.get_position()
    except Exception:
        origin_x,origin_y=0,0
    paint_frosted_backdrop(cr,origin_x,origin_y,width,height,rim)
    cr.save()
    _rounded_rect_path(cr,0.5,0.5,width-1,height-1,rim)
    cr.set_source(gradient)
    cr.fill_preserve()
    # Glass sheen: shell CSS ki corner radial glow glass_css layer ke
    # neeche dab jati thi aur app-paintable window par CSS background
    # paint hi nahi hota, is liye panel flat solid lagta tha.  Halki
    # diagonal sheen + top-corner roshni yahin paint karo; alpha
    # approved .40 hi rehta hai, sirf roshni ka ehsaas ata hai.
    if not options.get('contrast'):
        cr.clip_preserve()
        sheen=cairo.LinearGradient(0,0,width*0.9,height*0.55)
        sheen.add_color_stop_rgba(0.0,190/255,240/255,255/255,0.10)
        sheen.add_color_stop_rgba(0.38,190/255,240/255,255/255,0.0)
        sheen.add_color_stop_rgba(1.0,190/255,240/255,255/255,0.0)
        cr.set_source(sheen);cr.paint()
        for cx in (0,width):
            glow=cairo.RadialGradient(cx,0,0,cx,0,max(width,height)*0.42)
            glow.add_color_stop_rgba(0.0,220/255,255/255,255/255,0.10)
            glow.add_color_stop_rgba(1.0,220/255,255/255,255/255,0.0)
            cr.set_source(glow);cr.paint()
        cr.reset_clip()
        _rounded_rect_path(cr,0.5,0.5,width-1,height-1,rim)
    # One rim border at the approved border alpha; the CSS layer adds
    # the inset highlight/glow, so do not stack a second glow here.
    cr.set_source_rgba(*cairo_tokens()['border'])
    cr.set_line_width(1.0)
    cr.stroke()
    cr.restore()

def round_edges(win,radius=None):
    if radius is None:radius=token_px('radius_window')
    # Connecting the paint handler twice would stack the translucent
    # gradient on itself and darken the glass; remember the radius
    # and keep exactly one handler/shape watcher per window.
    if getattr(win,'_sadique_round_edges',False):
        win._sadique_corner_radius=radius
        win.queue_draw()
        return
    win._sadique_round_edges=True
    win._sadique_corner_radius=radius
    # Apni windows ko aik pehchan do taake picom animation presets
    # sirf external apps par lagen; apni genie ghost ke saath picom
    # appear/disappear double-open feel dega.  Shell/ghost apni
    # class pehle se set karte hain, unhein mat chhero.
    try:
        if not win.get_wmclass() or not any(win.get_wmclass()):
            win.set_wmclass('sadique-app','sadique-app')
    except Exception:
        pass
    # A hard X11 shape alone leaves black wedges between the shape and the
    # CSS rounded background.  Use an RGBA visual and paint the rounded
    # outer glass ourselves (see _paint_outer_glass) so wallpaper shows
    # outside the rim and the panel itself is actually present.
    screen=win.get_screen()
    visual=screen.get_rgba_visual() if screen else None
    if visual is not None and screen.is_composited():
        win.set_visual(visual)
    # Paint handler hamesha: bina compositor bhi frosted backdrop +
    # halka gradient paint hoga, warna CSS alpha kaale backing par
    # solid navy slab ban jata tha aur streak nazar nahi ati thi.
    win.set_app_paintable(True)
    def paint_backing(widget,cr):
        _paint_outer_glass(widget,cr,
                           getattr(widget,'_sadique_corner_radius',radius))
        return False
    win.connect('draw',paint_backing)
    last=None
    def allocated(w,*_):
        nonlocal last
        window=w.get_window()
        if window is None:return
        # Opening window concealed hai (empty shape): map/configure
        # par rounded shape wapas lagana hi run #135 ka full-size
        # blur-rectangle flash tha.  Genie khatam honay par
        # _reveal_after_open shape khud wapas lagata hai.
        tstate=globals().get('_transitions',{}).get(id(w))
        if tstate is not None and tstate.get('open_anim',True) \
                and _motion_on() and (tstate.get('opening')
                or tstate.get('iconified')
                or not tstate.get('opened')):
            window.shape_combine_region(cairo.Region(),0,0)
            last=None
            return
        width,height=window.get_width(),window.get_height()
        maximized=bool(getattr(w,'is_maximized',lambda:False)())
        try:
            state=window.get_state()
            fullscreen=bool(state & Gdk.WindowState.FULLSCREEN)
        except Exception:
            fullscreen=False
        key=(width,height,maximized,fullscreen)
        if min(width,height)<8 or key==last:return
        _state_changed=last is not None and last[2:]!=key[2:]
        last=key
        if _state_changed:
            # Maximize/restore par poora repaint: Writer page kaala
            # rectangle / ghost columns damage kho janay se thay.
            def _full_repaint():
                def _walk(widget):
                    widget.queue_draw()
                    if isinstance(widget,Gtk.Container):
                        for child in widget.get_children():_walk(child)
                _walk(w);return False
            GLib.idle_add(_full_repaint)
        # Maximized/fullscreen par glass alpha badalta hai
        # (_paint_outer_glass 0.82): repaint lazmi hai, warna
        # purana halka paint reh jata tha aur peeche ki
        # branding/time saaf parha jata tha.
        w.queue_draw()
        if _is_transparent_window(w):
            window.shape_combine_region(None,0,0)
            return
        rim=getattr(w,'_sadique_corner_radius',radius)
        if maximized or fullscreen or min(width,height)<rim*2:
            # A stale rounded X shape on a maximized window leaves black
            # wedges and can clip the first repaint.  Maximized means a
            # plain rectangle; restore reapplies the rounded shape.
            window.shape_combine_region(
                cairo.Region(cairo.RectangleInt(0,0,width,height)),0,0)
            return
        shape=cairo.Region(cairo.RectangleInt(0,rim,width,height-2*rim))
        for y in range(rim):
            inset=round(rim-math.sqrt(rim**2-(rim-1-y)**2))
            for v in (y,height-y-1):
                shape.union(cairo.RectangleInt(inset,v,width-inset*2,1))
        window.shape_combine_region(shape,0,0)
    win.connect('size-allocate',allocated)
    win.connect('map',allocated)
    if not _is_composited(win):
        # Frosted backdrop screen-aligned hai; window move ho to
        # backdrop dobara align karne ke liye repaint.
        win.connect('configure-event',lambda w,*_:(w.queue_draw(),False)[1])
    win.connect('window-state-event',lambda *_:(allocated(win),False)[1])
    # Duplicate configure-event allocated hata diya: maximize par
    # shape baar baar badalta tha aur picom damage kho deta tha.

_prefs_snapshot = None

def _valid_pref(key, value):
    """Saved value ko saaf type/range mein badlo, warna None.

    Pehle type bilkul match na ho to value khamoshi se ignore ho
    jati thi: adaptive_theme agar 1 (int) save ho jaye to adaptive
    band rehta aur purana saved preset rang (masalan green) chal
    jata tha.  Aur accent=20 jaisi range se bahir value modulo se
    green ban jati thi.  Ab 0/1 bool ban jata hai, index range se
    bahir ho to default par girta hai, purana rang nahi banta."""
    default = defaults[key]
    if isinstance(default, bool):
        if isinstance(value, bool):
            return value
        if isinstance(value, int) and value in (0, 1):
            return bool(value)
        return None
    if isinstance(default, int):
        if isinstance(value, bool):
            return None
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        if not isinstance(value, int):
            return None
        ranges = {'accent': (0, len(colors)), 'theme_color': (-1, len(colors)),
                  'wallpaper': (0, 2), 'theme': (0, 2)}
        low, high = ranges.get(key, (0, 100))
        return value if low <= value <= high else None
    if isinstance(default, str):
        return value if isinstance(value, str) else None
    return value if type(value) is type(default) else None

def _merge_saved_prefs():
    """Doosri app ki nayi saved values le lo, apni pending tabdeeli
    rakho.  change()/write() poori options file likhte hain; purani
    process (masalan pehle se khuli AI app) agar apni stale copy
    likh de to Settings mein on kiya gaya adaptive band ho jata aur
    purana preset rang wapas aa jata tha.  Snapshot se pata chalta
    hai kaun si value is process ne khud badli hai: woh rakho, baqi
    file wali nayi value lo."""
    global _prefs_snapshot
    try:
        data = json.loads(prefs.read_text())
    except (OSError, ValueError, AttributeError):
        return
    if not isinstance(data, dict):
        return
    snap = _prefs_snapshot or {}
    for k in defaults:
        if k not in data:
            continue
        v = _valid_pref(k, data[k])
        if v is None:
            continue
        if options.get(k) == snap.get(k, defaults[k]):
            options[k] = v

def read():
    global stamp, _prefs_snapshot
    try:
        current = prefs.stat().st_mtime_ns
    except OSError:
        # File ghayb: defaults par wapas, purani value chipki na rahe.
        if stamp is None and all(options.get(k) == defaults[k]
                                 for k in defaults):
            return False
        for k in defaults:
            options[k] = defaults[k]
        stamp = None
        _prefs_snapshot = dict(options)
        return True
    try:
        if stamp == current:
            return False
        data = json.loads(prefs.read_text())
        if not isinstance(data, dict):
            raise ValueError('prefs dict nahi hai')
        # Purana default (14/18/20) save ho to naya 17 do; user ki
        # apni slider value (marker maujood) kabhi nahi badalti.
        if 'glass_blur_v' not in data and data.get('glass_blur') in (9,12,14,18,20):
            data['glass_blur']=17
        for k in defaults:
            # Missing/invalid key = default, purani value nahi.
            v = _valid_pref(k, data[k]) if k in data else None
            options[k] = defaults[k] if v is None else v
        stamp = current
        _prefs_snapshot = dict(options)
    except (OSError, ValueError, AttributeError):
        # Corrupt prefs: defaults + stamp yaad, taake har poll par
        # dobara parh kar CPU na khaye; file badle to phir parhega.
        for k in defaults:
            options[k] = defaults[k]
        stamp = current
        _prefs_snapshot = dict(options)
        return True
    return True

def _atomic_write(path, text):
    """Unique tmp + replace: do process aik saath likhein to
    aik hi .tmp par takra kar file kharab na karein."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent),
                               prefix=path.name + '.', suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        try: os.unlink(tmp)
        except OSError: pass
        raise

def write():
    """Appearance options save karo (DND / Reduce Motion waghera).

    Atomic tmp+replace: do apps aik saath likhein ya process beech
    mein mar jaye to prefs aadhi file ban kar hamesha ke liye
    kharab nahi hoti.  Stamp bhi update, taake apni hi file dobara
    na parhi jaye."""
    global stamp, _prefs_snapshot
    try:
        _merge_saved_prefs()
        _atomic_write(prefs, json.dumps(options,indent=2))
        _prefs_snapshot = dict(options)
        try:stamp=prefs.stat().st_mtime_ns
        except OSError:pass
        return True
    except OSError:
        return False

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
    _atomic_write(path, text)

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

def _hex_rgb(value):
    return tuple(int(value[i:i+2],16)/255 for i in (1,3,5))

def _shade(value,factor):
    return '#%02x%02x%02x'%tuple(max(0,min(255,round(c*255*factor)))
                                  for c in _hex_rgb(value))

_adaptive_cache={}
def _adaptive_from_file(path):
    import colorsys
    pix=GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path),72,72,True)
    data=pix.get_pixels();stride=pix.get_rowstride();channels=pix.get_n_channels()
    # Pehle numaya saturated rang; wallpaper pheeka ho to dusri
    # koshish halki hadd par, taake adaptive khaali na reh jaye.
    for min_sat,min_val in ((0.35,0.25),(0.15,0.12)):
        buckets={}
        for y in range(pix.get_height()):
            for x in range(pix.get_width()):
                i=y*stride+x*channels
                r,g,b=data[i]/255,data[i+1]/255,data[i+2]/255
                h,sv,v=colorsys.rgb_to_hsv(r,g,b)
                if sv<min_sat or v<min_val:continue
                bucket=int(h*24)%24
                weight=sv*v
                acc=buckets.setdefault(bucket,[0,0,0,0])
                acc[0]+=r*weight;acc[1]+=g*weight;acc[2]+=b*weight;acc[3]+=weight
        if buckets:
            r,g,b,w=max(buckets.values(),key=lambda a:a[3])
            h,sv,v=colorsys.rgb_to_hsv(r/w,g/w,b/w)
            r,g,b=colorsys.hsv_to_rgb(h,min(1.0,max(0.75,sv)),min(1.0,max(0.85,v)))
            return '#%02x%02x%02x'%(round(r*255),round(g*255),round(b*255))
    return None

def adaptive_accent_color():
    """Wallpaper matching adaptive coloring: wallpaper ke sab se
    numaya saturated rang se accent banao (hue bucket weighted),
    phir saturation/brightness boost taake accent saaf dikhe.
    Custom wallpaper kharab/unreadable ho to shell ki tarah theme
    wallpaper par gir jao: pehle wahan None milta tha aur purana
    saved preset rang (green) adaptive ke bawajood wapas aa jata
    tha, jabke screen par theme wallpaper hi dikh raha hota tha."""
    candidates=_wallpaper_candidates()
    if not candidates:return None
    try:
        key=tuple((str(path),path.stat().st_mtime_ns) for path in candidates)
    except OSError:
        return None
    if key in _adaptive_cache:return _adaptive_cache[key]
    result=None
    for path in candidates:
        try:
            result=_adaptive_from_file(path)
        except Exception:
            result=None
        if result:break
    _adaptive_cache.clear();_adaptive_cache[key]=result
    return result

def theme_seed():
    """Poori theme ka seed rang: adaptive AI wallpaper se, warna
    chuna hua preset/custom theme color.  None = asal Midnight Indigo."""
    if options.get('adaptive_theme') or options.get('adaptive_accent'):
        # Adaptive ON ho to rang sirf wallpaper se.  Derived na mile
        # to None (asal Midnight Indigo), purana saved preset/custom
        # rang kabhi nahi: wahi raasta tha jis se green adaptive ke
        # bawajood wapas aa jata tha.
        return adaptive_accent_color()
    custom=str(options.get('custom_theme_color','') or '')
    if options.get('theme_color')==len(colors) and re.fullmatch(r'#[0-9a-fA-F]{6}',custom):
        return custom.lower()
    index=options.get('theme_color',-1)
    if isinstance(index,int) and 0<=index<len(colors):
        return colors[index]
    return None

def _rgba(value,alpha):
    r,g,b=_hex_rgb(value)
    return 'rgba(%d,%d,%d,%.3f)'%(round(r*255),round(g*255),round(b*255),alpha)

def _rel_luminance(rgb):
    def channel(c):
        return c/12.92 if c<=0.03928 else ((c+0.055)/1.055)**2.4
    r,g,b=(channel(c) for c in rgb)
    return 0.2126*r+0.7152*g+0.0722*b

def _contrast(first,second):
    hi,lo=sorted((_rel_luminance(first),_rel_luminance(second)),reverse=True)
    return (hi+0.05)/(lo+0.05)

def _readable_label(backgrounds,hue,light=False):
    """Adaptive label ink: theme hue ki halki/gehrri tint mein se woh
    rang chuno jis ka sab se kamzor background par bhi contrast sab
    se zyada ho.  Peela/hara/cyan selected par safed label dhul jata
    tha aur kuch muted labels glass mein ghayab ho jate thay."""
    import colorsys
    candidates=[]
    for sat,val in ((0.0,1.0),(0.06,1.0),(0.14,0.98),(0.30,0.94),
                    (0.55,0.20),(0.72,0.13),(0.85,0.07),(0.0,0.0)):
        candidates.append(colorsys.hsv_to_rgb(hue%1.0,sat,val))
    def score(rgb):
        return min(_contrast(rgb,bg) for bg in backgrounds)
    best=max(candidates,key=score)
    # Muted label bhi readable rahe: border tint ko ink ki taraf
    # barhao jab tak har background par kam az kam 4.5:1 na ho jaye.
    tint=colorsys.hsv_to_rgb(hue%1.0,0.55,0.96 if not light else 0.42)
    muted=tint
    for step in range(21):
        mix=step/20
        muted=tuple(tint[i]*(1-mix)+best[i]*mix for i in range(3))
        if score(muted)>=4.5:
            break
    def hx(rgb):
        return '#%02x%02x%02x'%tuple(round(c*255) for c in rgb)
    return hx(best),hx(muted)

def theme_palette(light=False):
    seed=theme_seed()
    if seed is None:
        if light:
            stops=((233,243,255),(215,227,255),(202,218,250))
            label,muted=_readable_label(
                [tuple(c/255 for c in stop) for stop in stops],0.54,True)
            return dict(seed='#00c8ec',stops=stops,
                        frost=((233,243,255),(215,227,255)),border='#45c8f2',
                        tooltip='#eaf3ff',maximized=(226,237,255),ink=label,
                        label=label,muted=muted,selected_ink='#10203a')
        stops=((52,96,190),(30,58,140),(52,66,160))
        # Glass asal mein wallpaper ke oopar alpha parat hai; label
        # contrast usi mili hui satah par napo, khaali stop par nahi.
        label,muted=_readable_label(
            [tuple((c*0.40+base*0.60)/255 for c,base in
                   zip(stop,(6,13,43))) for stop in stops],0.54)
        return dict(seed='#00c8ec',stops=stops,
                    frost=((16,34,84),(10,22,60)),border='#45d9f5',
                    tooltip='#0a1a42',maximized=(7,14,48),ink=label,
                    label=label,muted=muted,selected_ink='#10203a')
    import colorsys
    r,g,b=_hex_rgb(seed); h,sv,v=colorsys.rgb_to_hsv(r,g,b)
    def rgb(hh,ss,vv):
        rr,gg,bb=colorsys.hsv_to_rgb(hh%1.0,max(0.0,min(1.0,ss)),max(0.0,min(1.0,vv)))
        return (round(rr*255),round(gg*255),round(bb*255))
    def hx(t):return '#%02x%02x%02x'%t
    sat=max(0.45,min(0.78,sv))
    # Transparency mehsoos bhi waisi rahe: peela/hara/cyan rang neelay
    # ke muqable mein alpha wahi honay par bhi zyada solid lagta hai,
    # is liye roshan hue ki value luminance ke hisaab se kam karo taake
    # glass ki parat indigo jitni hi halki lage, rang phir bhi wahi.
    lum=sum(c*w for c,w in zip((r,g,b),(0.299,0.587,0.114)))
    dim=max(0.52,min(1.0,0.46/max(lum,0.05)))
    selected_bg=[_hex_rgb(_shade(seed,factor)) for factor in (0.72,1.0,1.18)]
    selected_ink,_=_readable_label(selected_bg,h,light)
    if light:
        stops=(rgb(h,0.10,0.98),rgb(h,0.17,0.94),rgb(h,0.24,0.89))
        label,muted=_readable_label(
            [tuple(c/255 for c in stop) for stop in stops],h,True)
        return dict(seed=seed,stops=stops,
                    frost=(rgb(h,0.08,0.99),rgb(h,0.14,0.95)),border=hx(rgb(h,sat,0.72)),
                    tooltip=hx(rgb(h,0.12,0.97)),maximized=rgb(h,0.16,0.95),
                    ink=label,label=label,muted=muted,
                    selected_ink=selected_ink)
    stops=(rgb(h,sat,0.50*dim),rgb(h+0.012,sat+0.08,0.34*dim),
           rgb(h-0.025,sat,0.43*dim))
    label,muted=_readable_label(
        [tuple((c*0.40+base*0.60)/255 for c,base in
               zip(stop,(6,13,43))) for stop in stops],h)
    return dict(seed=seed,stops=stops,
                frost=(rgb(h,sat+0.05,0.23*dim),rgb(h,sat+0.10,0.15*dim)),border=hx(rgb(h,max(0.65,sat),0.96)),
                tooltip=hx(rgb(h,sat+0.08,0.19*dim)),maximized=rgb(h,sat+0.08,0.17*dim),
                ink=label,label=label,muted=muted,selected_ink=selected_ink)

def accent_color():
    seed=theme_seed()
    if seed:return seed
    if options.get('adaptive_theme') or options.get('adaptive_accent'):
        return colors[0]
    custom=str(options.get('custom_accent','') or '')
    if options.get('accent')==len(colors) and re.fullmatch(r'#[0-9a-fA-F]{6}',custom):
        return custom.lower()
    index=options.get('accent',0)
    return colors[index] if isinstance(index,int) and 0<=index<len(colors) else colors[0]

def accent_css():
    """Chalti apps ke startup par bake huwa accent central rang se
    badlo.  AI app/pill (755) aur Browser tab apna accent CSS mein
    process start par likh lete hain; prefs watcher central
    providers to reload kar deta tha lekin woh bake huwa rang
    (masalan purana green) app band honay tak rehta tha, adaptive
    ON karne ke baad bhi.  Yeh choti layer (757) sirf unhi
    selectors ko har apply() par asal central accent se rangti hai;
    high contrast (760) phir bhi oopar hai."""
    if options.get('contrast'):
        return '/* contrast */'
    accent=accent_color()
    grad=('linear-gradient(130deg,%s,%s 55%%,%s)'%(
        _rgba(_shade(accent,0.82),accent_alpha()),
        _rgba(accent,accent_alpha()),
        _rgba(_shade(accent,1.18),accent_alpha())))
    return ('#bubbleUser, button#approve, button#send, #endtask, '
            '#dockChoice#selected, #market #save, #creative #save, '
            '#transport #play, #song #play, #fullscreenBar #play, '
            '#suite #ribbon #styleactive, #suite #ribbon #aligned, '
            '#suite #tabs #selected, #suite #foot #selected, '
            '#diskbar progress, scale highlight, progressbar progress '
            '{background-image:%s;}'
            '#checkbadge {background:%s;}'
            '#approval {border-color:%s;}'
            '#tabActive {border-bottom-color:%s;}'
            'window#aiWindow, window#aibar {background-image:%s;}'
            # Shell selected/hover/focused bhi central accent se:
            # launcher selected, panel checked, dock focused
            # border aur run-dot puranay cyan par atke na rahein.
            '#launcher button#selected, #panel button:checked,'
            ' #panel button#selected {background-image:%s;}'
            '#dock button.focused {border-color:%s;}'
            '#runDot {background-color:%s;}'
            '#launcher button:hover, #panel button:hover'
            ' {border-color:%s;}'
            '#market #save:disabled, #creative #save:disabled '
            '{background-image:linear-gradient(145deg,'
            'rgba(52,66,104,.55),rgba(30,40,72,.60));'
            'color:#8d9cb8;box-shadow:none;}'
            % (grad,accent,accent,accent,
               glass_gradient(daylight(),glass_alpha()),
               grad,accent,accent,accent))

def theme_css():
    """745 layer: chuna/adaptive theme rang poori UI par live lagta hai,
    app-local 740 surfaces ke oopar.  Default Indigo par khaali hai
    taake asal demo coloring bilkul waisi rahe."""
    if theme_seed() is None or options.get('contrast'):
        return '/* default Midnight Indigo */'
    light=daylight(); pal=theme_palette(light); seed=pal['seed']; ink=pal['ink']
    outer=glass_gradient(light,glass_alpha()); inner='none'
    entry='none'; side=sidebar_surface(light)
    head=header_surface(light); dialog=glass_gradient(light,dialog_alpha())
    dlg_btn='none'; accent=accent_alpha()  # dialog button andar alag layer nahi
    border=_rgba(pal['border'],0.55); soft=_rgba(pal['border'],0.28)
    selected_ink=pal['selected_ink']
    css="""
    window, #panel, #launcher, #dockGlass, #commandbar, #switcher,
    #browserWindow, #filesWindow, #suite, #terminalWindow,
    #installerWindow, #sadiqueDialog, #shotPreview, #shotAnnotate {
      background-image:__OUTER__;color:__INK__;border-color:__BORDER__;
      box-shadow:inset 0 1px 0 __B35__,0 10px 28px rgba(0,0,0,.30),0 0 12px __SEED28__;}
    headerbar, #suite headerbar, #dialogHeader {
      background-image:__HEAD__;color:__INK__;border-bottom:1px solid __SOFT__;}
    #side, filechooser placessidebar {
      background-image:__SIDE__;color:__INK__;border-right:1px solid __SOFT__;}
    #card, #homeCard, #bar, #drive, #transport, #office, #weather,
    #segmented, #pointerPreview, #tasktable, button {
      background-image:__INNER__;color:__INK__;border-color:__SOFT__;}
    entry, searchentry, spinbutton, #launcher entry, #commandbar entry {
      background-image:__ENTRY__;color:__INK__;border-color:__BORDER__;}
    #showPassword {background-image:__INNER__;color:__INK__;
      border:1px solid __SOFT__;border-radius:12px;padding:0;
      box-shadow:inset 0 1px 0 __B35__;}
    #showPassword:hover {border-color:__BORDER__;}
    dialog, messagedialog, filechooser, popover, menu, combobox window {
      background-image:__DIALOG__;color:__INK__;border-color:__BORDER__;}
    tooltip, tooltip.background {
      background-image:__DIALOG__;background-color:transparent;
      color:__INK__;border:1px solid __B72__;
      box-shadow:inset 0 1px 0 __B35__;}
    tooltip label {color:__INK__;background:transparent;}
    dialog button, messagedialog button, filechooser button,
    popover button, menuitem, popover modelbutton, #dialogBtn {
      background-image:__DLGBTN__;color:__INK__;border-color:__SOFT__;}
    #dock button, #launcher #app, #side button, #subtle {
      background:transparent;background-image:none;border-color:transparent;box-shadow:none;color:__INK__;}
    #dock button:hover, #launcher #app:hover, #side button:hover {
      background-image:radial-gradient(circle at 50% 50%,__SEED24__,__SEED08__ 62%,transparent 78%);
      border-color:__BORDER__;}
    #selected, #side button#selected, #save, button:checked,
    switch:checked, button.suggested-action, button.default,
    #dialogBtnPrimary, #segmented button#selected, #dockChoice#selected,
    menuitem:hover, menuitem:selected, popover modelbutton:hover,
    popover modelbutton:selected, list row:selected {
      background-image:linear-gradient(130deg,__SEL1__,__SEL2__ 55%,__SEL3__);
      border-color:__B80__;color:__SELINK__;}
    scale trough, progressbar trough {background:__TROUGH__;border-color:__SOFT__;}
    scale highlight, progressbar progress {
      background-image:linear-gradient(105deg,__SEED82__,__SEED__);}
    scale slider {border-color:__BCOLOR__;box-shadow:0 0 10px __SEED65__;}
    scrollbar slider {background:__SEED55__;}
    switch {background:__TROUGH__;border-color:__SOFT__;}
    #checkbadge {background:__SEED__;color:__SELINK__;}
    button#selected.wallthumb {border-color:__SEED__;box-shadow:0 0 16px __SEED55__;}
    #approval {background-image:__INNER__;color:__INK__;
      border:1.5px solid __B72__;
      box-shadow:inset 0 1px 0 __B35__,0 8px 20px rgba(0,0,0,.34),
       0 0 16px __SEED28__;}
    #bubbleUser label {color:__SELINK__;text-shadow:none;}
    button#approve, button#send {color:__SELINK__;}
    #approval label {color:__INK__;}
    #approval #tag {color:__MUTED__;}
    /* Labels adaptive coloring: har theme rang par contrast nap kar
       chuna gaya ink, muted bhi kam az kam 4.5:1 readable. */
    label, button label, #title, #heading, #hero, #brand, #status,
    #dialogTitle, #dialogBody, #side label, #side button label,
    #panel label, #panel button label, #launcher label,
    #launcher #app label, #dockGlass label, #desktop label,
    #weather label, #weatherDetail, #weatherHour, menuitem label,
    popover label, dialog label, messagedialog label,
    headerbar label, headerbar label.title, headerbar label.subtitle,
    #queue label, #queue list row label, #tablabel, #tasklabel,
    #filesview, #suite label, #playerWin label {
      color:__INK__;}
    #muted, .dim-label, label:disabled, #hint, #subtle, #cmdSub,
    #cardSub, #previewText, #statusText, #fieldHint, #strengthLabel,
    #suite #muted, #suite .dim-label, #suite label:disabled,
    #playerWin #muted, #playerWin .dim-label,
    #playerWin label:disabled {color:__MUTED__;}
    #selected label, #side button#selected label, #save label,
    button:checked label, button.suggested-action label,
    button.default label, #dialogBtnPrimary label,
    #segmented button#selected label, #dockChoice#selected label,
    menuitem:hover label, menuitem:selected label,
    popover modelbutton:hover label,
    popover modelbutton:selected label,
    list row:selected label {color:__SELINK__;}
    /* Desktop/ghost/pointer transparent rehne chahiyein — upar wala
       window selector inhein bhi rang deta tha. */
    #desktop, #desktopFixed, #dock, #sadiqueGhost, #sadiquePointer,
    #panel #plainPower,
    #showDesktopHotspot {
      background:transparent;background-image:none;border:0;
      box-shadow:none;}
    """
    values=dict(__OUTER__=outer,__INNER__=inner,__ENTRY__=entry,__SIDE__=side,
        __HEAD__=head,__DIALOG__=dialog,__DLGBTN__=dlg_btn,__INK__=ink,
        __BORDER__=border,__SOFT__=soft,__TOOLTIP__=pal['tooltip'],
        __B35__=_rgba(pal['border'],0.35),__B72__=_rgba(pal['border'],0.72),
        __B80__=_rgba(pal['border'],0.80),__BCOLOR__=pal['border'],
        __SEED__=seed,__SEED28__=_rgba(seed,0.28),__SEED24__=_rgba(seed,0.24),
        __SEED08__=_rgba(seed,0.08),__SEED65__=_rgba(seed,0.65),
        __SEED55__=_rgba(seed,0.55),__SEED82__=_shade(seed,0.82),
        # Selected parat label ink ke hisaab se: gehra ink ho to
        # parat roshan rakho, safed ink ho to gehri, warna gradient
        # ke ek kinare par label dhul jata tha.
        __SEL1__=_rgba(_shade(seed,1.0 if _rel_luminance(
            _hex_rgb(selected_ink))<0.2 else 0.52),accent),
        __SEL2__=_rgba(_shade(seed,1.08 if _rel_luminance(
            _hex_rgb(selected_ink))<0.2 else 0.62),accent),
        __SEL3__=_rgba(_shade(seed,1.18 if _rel_luminance(
            _hex_rgb(selected_ink))<0.2 else 0.72),accent),
        __SELINK__=selected_ink,
        __TROUGH__=_rgba(_shade(seed,0.45),0.55),
        __MUTED__=pal['muted'])
    for token,value in values.items():css=css.replace(token,value)
    return css

def apply():
    accent = accent_color()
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
    # Same approved split as glass_css(); placeholders below are
    # substituted with these so base CSS and the glass layer agree.
    a_outer='%.3f'%glass_alpha();a_inner='0.000'
    a_entry='0.000';a_side='0.000'
    a_head='0.000';a_login='%.3f'%glass_alpha()
    a_accent='%.3f'%accent_alpha();a_dialog='%.3f'%dialog_alpha()
    a_dlg_btn='%.3f'%dialog_button_alpha()
    a_frost='0.000'
    a_border='%.3f'%TOKENS['glass_border_alpha']
    a_glow='%.3f'%TOKENS['glass_glow_alpha']
    a_highlight='%.3f'%TOKENS['glass_highlight_alpha']
    css = """
    window, #panel, #launcher {
      background:linear-gradient(128deg,rgba(42,78,170,__A_OUTER__),rgba(20,43,112,__A_OUTER__),rgba(35,38,118,__A_OUTER__));
      color:white; font-family:Lato; font-size:SIZEpx;
    }
    window {border:1px solid rgba(69,200,242,__A_BORDER__);border-radius:__RADIUS_WINDOW__px;box-shadow:inset 0 1px 0 rgba(190,240,255,__A_HIGHLIGHT__),0 0 12px rgba(0,174,255,__A_GLOW__);}
    #sadiqueGhost {background:transparent;background-image:none;border:0;border-radius:0;box-shadow:none;}
    decoration {margin:0; padding:0; box-shadow:none; border:0; border-radius:__RADIUS_WINDOW__px; background:transparent;} window > box, window > scrolledwindow {border-radius:0 0 __RADIUS_WINDOW__px __RADIUS_WINDOW__px;}
    headerbar {margin:0;padding:__PAD_SM__px __PAD_MD__px;background:linear-gradient(132deg,rgba(16,34,84,__A_FROST__),rgba(10,22,60,__A_FROST__)),linear-gradient(132deg,rgba(28,64,124,__A_HEAD__),rgba(8,18,58,__A_HEAD__),rgba(28,42,102,__A_HEAD__));border:0;border-bottom:1px solid rgba(69,200,242,.14);border-radius:__RADIUS_WINDOW__px __RADIUS_WINDOW__px 0 0;box-shadow:inset 0 1px 0 rgba(190,240,255,__A_HIGHLIGHT__);} #windowShell {border-radius:__RADIUS_WINDOW__px;}
    headerbar button.titlebutton {min-width:__REF_48__px;min-height:__REF_40__px;padding:0;margin-left:__REF_8__px;border-radius:__REF_11__px;background:linear-gradient(145deg,rgba(32,58,112,__A_INNER__),rgba(13,27,70,__A_INNER__));border:1px solid rgba(90,140,200,__A_BORDER__);box-shadow:inset 0 1px 0 rgba(190,240,255,__A_HIGHLIGHT__);} headerbar button.titlebutton:hover {background:linear-gradient(145deg,#24569a,#17366f);border-color:#62d8ff;} headerbar button.titlebutton.close:hover {background:linear-gradient(145deg,#b33868,#7d1f4c);border-color:#ff8fab;}

    #side {padding:__PAD_SM__px; border:0;border-radius:0;box-shadow:none;background:linear-gradient(145deg,rgba(16,34,84,0),rgba(10,22,60,0)),linear-gradient(145deg,rgba(44,90,158,__A_SIDE__),rgba(24,48,110,__A_SIDE__));}
    #side button {background:transparent;border:0;box-shadow:none;padding:8px;}
    #side button:hover {background:rgba(21,73,158,__A_INNER__);}
    #side button image {margin-right:10px;}
    scrolledwindow, viewport {background:transparent;}
    list, #process.view {background:transparent;color:#ecf2ff;}
    list row {border-radius:13px;margin:3px 6px;}
    list row:selected {background:linear-gradient(130deg,__ACCENT_DARK__,ACCENT);
      border-radius:13px;color:white;}
    #process.view:selected {background:transparent;color:white;}
    flowboxchild {border-radius:14px;margin:3px;}
    flowboxchild:selected {background:linear-gradient(130deg,__ACCENT_DARK__,ACCENT);
      border-radius:14px;color:white;}
    iconview:selected {background:linear-gradient(130deg,__ACCENT_DARK__,ACCENT);
      border-radius:14px;color:white;}
    calendar:selected {background:linear-gradient(130deg,__ACCENT_DARK__,ACCENT);
      border-radius:50%;color:white;}
    notebook > header tab {border-radius:12px 12px 0 0;margin:2px;}
    notebook > header tab:checked {background:linear-gradient(130deg,__ACCENT_DARK__,ACCENT);
      border-radius:12px 12px 0 0;color:white;}
    #bar {background:rgba(13,25,65,__A_INNER__);padding:__PAD_SM__px;border-radius:__RADIUS_CONTROL__px;}
    #transport {background:rgba(10,20,58,__A_INNER__);border:1px solid rgba(57,98,148,__A_BORDER__);padding:__PAD_SM__px;border-radius:__RADIUS_CARD__px;}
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
    #office {padding:7px;background:rgba(16,26,66,__A_INNER__);border-radius:10px;}\n    #office button {min-width:18px;padding:7px 11px;}\n    #caption {font-size:1.17em; margin-left:6px;}
    #mini {font-size:.85em;}
    #side button#selected {padding:8px;}
    #side button {font-size:1.03em;}
    entry placeholder {color:#ffffff;opacity:1;text-shadow:0 1px 4px rgba(0,4,28,.85);}
    #brandline {font-size:1.5em;}
    #hero {font-weight:500;font-size:1.94em;}
    #rail {padding:9px 12px;color:#bcd2f1;}
    #side label#selected, #side label#rail {font-size:1.14em;}
    button:disabled, #save:disabled {background:rgba(70,86,132,.27);border-color:#425277;color:#909bb3;box-shadow:none;}
    #selected {padding:__PAD_SM__px;border-radius:__RADIUS_CONTROL__px;}
    #subtle {background:transparent;border:0;padding:5px;}
    #badge {padding:2px 7px;border-radius:999px;color:white;background:linear-gradient(130deg,#008fd2,#20d8f2);font-weight:bold;}
    #tag {font-size:.85em;color:#bdccf0;}
    #card, #drive, #bar {box-shadow:inset 0 1px 0 rgba(190,240,255,__A_HIGHLIGHT__),inset 0 -8px 16px rgba(0,10,40,.20),0 6px 18px rgba(0,8,36,.30),0 0 12px rgba(0,180,255,__A_GLOW__);}
    #panel, #launcher {border:1px solid rgba(69,185,232,__A_BORDER__); border-radius:__RADIUS_PANEL__px;box-shadow:inset 0 1px 0 rgba(190,240,255,__A_HIGHLIGHT__),0 0 12px rgba(0,174,255,__A_GLOW__);}
    #dockGlass {border:0;border-top:1px solid rgba(69,185,232,__A_BORDER__);border-radius:0;}
    #dock button, #app {background:transparent; border:1px solid transparent; box-shadow:none;} #dock button {padding:0;} #dock #tile {background:transparent;border:0;box-shadow:none;} button label, button image {margin:0;padding:0;}
    button, #panel button, #drive, #card {
      background:linear-gradient(115deg,rgba(34,59,113,__A_INNER__),rgba(12,23,57,__A_INNER__));
      color:white; border:1px solid rgba(64,88,138,__A_BORDER__); border-radius:__RADIUS_CONTROL__px;
      padding:__REF_10__px __REF_17__px; box-shadow:inset 0 1px 0 rgba(190,240,255,__A_HIGHLIGHT__),inset 0 -6px 12px rgba(0,10,40,.18),0 4px 12px rgba(0,8,36,.28); text-shadow:none;
    }
    entry, searchentry, spinbutton {
      background:linear-gradient(115deg,rgba(34,59,113,__A_ENTRY__),rgba(12,23,57,__A_ENTRY__));
      color:white; border:1px solid rgba(64,88,138,__A_BORDER__); border-radius:__RADIUS_CONTROL__px;
      padding:__REF_10__px __REF_17__px; box-shadow:inset 0 1px 0 rgba(190,240,255,__A_HIGHLIGHT__);
    }
    #greeterCard, #loginCard {
      background:linear-gradient(128deg,rgba(52,96,190,__A_LOGIN__),rgba(30,58,140,__A_LOGIN__),rgba(52,66,160,__A_LOGIN__));
      border:1px solid rgba(69,200,242,__A_BORDER__);border-radius:__RADIUS_PANEL__px;
    }
    #card {padding:__PAD_MD__px;border-radius:__RADIUS_CARD__px;} #side button image {margin-right:10px;}
    button:hover, #panel button:hover, #app:hover {
      background:linear-gradient(135deg,rgba(70,140,230,__A_ACCENT__),rgba(20,50,130,__A_ACCENT__)); border-color:ACCENT; box-shadow:inset 0 1px 0 rgba(210,250,255,.5),inset 0 -8px 16px rgba(0,20,70,.3),0 0 16px rgba(0,205,255,.35);
    }
    button:focus, entry:focus, check:focus, radio:focus, switch:focus,
    scale:focus, combobox:focus, spinbutton:focus, searchentry:focus {
      border-color:ACCENT; outline:none; box-shadow:0 0 0 2px rgba(25,246,255,.55),0 0 14px rgba(25,246,255,.40);
    }
    #side button:focus, #dock button:focus, #panel button:focus,
    headerbar button.titlebutton:focus, menuitem:focus,
    popover modelbutton:focus, list row:focus {
      /* GTK outline gol kinaron par nahi banti, chaukor nishan ata
         tha (minimize button, pictures check).  Gol glow wahi
         focus dikhata hai, kinare ke saath. */
      border-color:ACCENT; outline:none;
      box-shadow:0 0 0 1px rgba(25,246,255,.55),0 0 14px rgba(25,246,255,.40),inset 0 1px 0 rgba(190,240,255,.35);
    }
    #side button#selected, #selected, #save, button:checked, switch:checked {
      background:__SELECTED_GRAD__;box-shadow:inset 0 1px 0 rgba(190,240,255,__A_HIGHLIGHT__),0 0 12px rgba(0,205,255,__A_GLOW__); border:1px solid rgba(98,220,255,__A_BORDER__); color:white;
    }
    /* Micro-effects: hover glow, press, toggle slide, menu hover.
       GTK transitions animate background/border/shadow; switch and
       scale sliders slide/grow via their own state changes. */
    button, menuitem, popover modelbutton, #app, #card, entry {
      transition:background-image 160ms ease-out,border-color 160ms ease-out,
        box-shadow 160ms ease-out,opacity 160ms ease-out;}
    button:active {box-shadow:inset 0 2px 10px rgba(0,8,36,.45),0 0 18px rgba(0,205,255,.45);}
    menuitem:hover, popover modelbutton:hover {
      background-image:linear-gradient(130deg,rgba(0,143,210,__A_ACCENT__),rgba(0,200,236,__A_ACCENT__));
      box-shadow:0 0 14px rgba(0,205,255,.40);}
    switch {transition:background-image 280ms ease-in-out,border-color 280ms ease-in-out;}
    switch slider {transition:all 280ms ease-in-out;}
    scale slider {transition:all 160ms ease-out;}
    scale slider:hover, scale slider:active {
      min-width:__REF_34__px;min-height:__REF_34__px;
      box-shadow:0 0 18px rgba(0,216,242,.95);}
    popover, menu {transition:opacity 180ms ease-out;}
    scale trough, progressbar trough {background:#2b4476;min-height:__REF_13__px;border-radius:999px;border:1px solid rgba(98,160,220,.35);}
    scale highlight, progressbar progress {background:linear-gradient(105deg,#008bff,#00d8f2);min-height:__REF_13__px;border-radius:999px;}
    #diskbar trough, #diskbar progress {min-height:14px;border-radius:9px;}
    scale slider {background:white;min-width:__REF_26__px;min-height:__REF_26__px;border-radius:50%;border:2px solid #bdefff;box-shadow:0 0 10px rgba(0,216,242,.75);margin:-7px;} switch {background:#2b4476;border:1px solid #5277ad;border-radius:999px;min-width:52px;min-height:28px;} switch slider {background:white;border-radius:50%;min-width:24px;min-height:24px;margin:1px;box-shadow:0 1px 5px rgba(0,0,0,.35);} switch:checked {background:linear-gradient(120deg,#008bff,#00c8ec);}
    #muted {color:#e6f0ff;opacity:1;}
    #danger {color:#ff8997;}
    treeview.view, textview text {background:white;color:#101e42;border-color:#d3def1;}
    dialog, messagedialog, filechooser, popover, menu, tooltip, combobox window {
      background:linear-gradient(135deg,rgba(16,39,94,__A_DIALOG__),rgba(6,13,43,__A_DIALOG__) 58%,rgba(19,23,72,__A_DIALOG__));color:white;
      border:1px solid rgba(69,217,245,__A_BORDER__);border-radius:__RADIUS_PANEL__px;
      box-shadow:inset 0 1px 0 rgba(190,240,255,__A_HIGHLIGHT__),0 18px 48px rgba(0,0,0,.42),0 0 12px rgba(0,174,255,__A_GLOW__);
    }
    dialog button, messagedialog button, filechooser button, popover button {
      background:linear-gradient(115deg,rgba(34,59,113,__A_DLG_BTN__),rgba(12,23,57,__A_DLG_BTN__));
    }
    popover, menu {padding:__PAD_SM__px;}
    /* Tooltip chhoti window hai: bara outer shadow gol corners ke
       bahir kaala bhar deta tha (Appearance preview). Sirf inset
       highlight, background transparent, radius control wala. */
    tooltip, tooltip.background, #sadiqueTooltip {padding:__PAD_SM__px __PAD_MD__px;margin:0;
      background-image:linear-gradient(135deg,rgba(16,39,94,__A_DIALOG__),rgba(6,13,43,__A_DIALOG__) 58%,rgba(19,23,72,__A_DIALOG__));
      background-color:#0a1a42;
      border:1px solid rgba(69,217,245,.72);
      border-radius:__RADIUS_CONTROL__px;color:white;
      box-shadow:inset 0 1px 0 rgba(190,240,255,__A_HIGHLIGHT__);}
    tooltip label {padding:0;background:transparent;background-image:none;border:0;box-shadow:none;}
    /* Color chooser theme matching: swatches gol, safed slab nahi. */
    colorchooser, colorchooser box, colorchooser grid {background:transparent;}
    colorchooser colorswatch {border-radius:10px;border:1px solid rgba(140,205,255,.35);}
    colorchooser colorswatch:selected {border:2px solid #7ff4ff;box-shadow:0 0 10px rgba(0,205,255,.55);}
    colorchooser button {border-radius:12px;}
    colorchooser button:not(colorswatch) {background-image:linear-gradient(115deg,rgba(34,59,113,.85),rgba(12,23,57,.85));color:white;border:1px solid rgba(140,205,255,.35);}
    colorchooser label {color:white;}
    menuitem, popover modelbutton {border-radius:__RADIUS_CONTROL__px;padding:__PAD_SM__px __PAD_MD__px;color:white;}
    menuitem:hover, menuitem:selected, popover modelbutton:hover, popover modelbutton:selected {
      background:linear-gradient(130deg,rgba(0,143,210,__A_ACCENT__),rgba(0,200,236,__A_ACCENT__),rgba(32,216,242,__A_ACCENT__));color:white;
    }
    dialog .dialog-action-area, messagedialog .dialog-action-area {
      background:rgba(6,13,43,__A_INNER__);border-top:1px solid rgba(45,72,123,__A_BORDER__);padding:__PAD_MD__px;
    }
    /* Custom confirm dialog (themed_dialog): undecorated, so no old
       window-manager title/status bar ever appears on it.  Halka
       whole-perimeter glow + embossed glass, like the installer. */
    #sadiqueDialog {border:1px solid rgba(69,200,242,__A_BORDER__);
      border-radius:__RADIUS_PANEL__px;
      box-shadow:inset 0 1px 0 rgba(190,240,255,__A_HIGHLIGHT__),
        inset 0 -20px 30px rgba(0,8,36,.24),0 14px 34px rgba(0,8,36,.42),0 0 12px rgba(0,174,255,__A_GLOW__);}
    #dialogHeader {padding:__PAD_MD__px;background:linear-gradient(118deg,rgba(30,68,132,__A_HEAD__),rgba(9,20,62,__A_HEAD__),rgba(30,44,108,__A_HEAD__));
      border-bottom:1px solid rgba(69,200,242,.14);border-radius:__RADIUS_PANEL__px __RADIUS_PANEL__px 0 0;
      box-shadow:inset 0 1px 0 rgba(190,240,255,__A_HIGHLIGHT__);}
    #dialogTitle {font-size:1.32em;font-weight:bold;color:white;}
    #dialogBody {color:#e8f1ff;}
    #dialogBtn, #dialogBtnPrimary, #dialogBtnDanger {padding:0 16px;font-size:1.05em;
      border-radius:__RADIUS_CONTROL__px;
      box-shadow:inset 0 1px 0 rgba(190,240,255,__A_HIGHLIGHT__),inset 0 -10px 16px rgba(0,10,40,.24),
        0 5px 14px rgba(0,8,36,.34),0 0 9px rgba(0,180,255,__A_GLOW__);}
    #dialogBtn {background:linear-gradient(145deg,rgba(38,66,124,__A_DLG_BTN__),rgba(14,28,72,__A_DLG_BTN__));
      border:1px solid rgba(92,140,205,__A_BORDER__);color:white;}
    #dialogBtn:hover {border-color:rgba(38,234,255,.9);}
    #dialogBtnPrimary {background:__SELECTED_GRAD__;
      border:1px solid rgba(127,244,255,__A_BORDER__);color:white;}
    #dialogBtnDanger {background:linear-gradient(130deg,rgba(165,31,77,__A_ACCENT__),rgba(232,62,107,__A_ACCENT__));
      border:1px solid rgba(255,154,171,__A_BORDER__);color:white;}
    button.suggested-action, button.default {
      background:linear-gradient(130deg,rgba(0,143,210,__A_ACCENT__),rgba(0,200,236,__A_ACCENT__),rgba(32,216,242,__A_ACCENT__));border:1px solid rgba(127,244,255,__A_BORDER__);color:white;
      box-shadow:inset 0 1px 0 rgba(190,240,255,__A_HIGHLIGHT__),0 0 12px rgba(0,205,255,__A_GLOW__);
    }
    button.destructive-action {background:linear-gradient(130deg,rgba(165,31,77,__A_ACCENT__),rgba(232,62,107,__A_ACCENT__));border-color:rgba(255,154,171,__A_BORDER__);color:white;}
    scrollbar {background:transparent;border:0;}
    scrollbar slider {background:rgba(91,139,205,.72);border:1px solid rgba(127,244,255,.42);border-radius:999px;min-width:9px;min-height:9px;}
    scrollbar slider:hover {background:rgba(32,216,242,.86);}
    check, radio {background:#10275e;border:1px solid #5b7db5;color:white;min-width:18px;min-height:18px;}
    check {border-radius:6px;} radio {border-radius:50%;}
    check:checked, radio:checked {background:linear-gradient(135deg,#00c8ec,#20d8f2);border-color:#7ff4ff;color:#04203a;}

    /* TreeView selection square band nahi: rounded pill
       rounded_tree_selection() draw karta hai. */
    treeview.view:selected {background:transparent;background-image:none;color:white;}
    textview text selection {background:#3543ad;color:white;}
    list row {border-radius:13px;margin:3px 6px;}
    list row:selected {border-radius:13px;}
    flowboxchild, iconview:selected {border-radius:14px;}
    menuitem, popover modelbutton {margin:2px 4px;}
    """
    css += '\n#creative {border:1px solid #4663ac;border-radius:18px;padding:24px;background-image:url("'+(assets/'creative.jpg').as_uri()+'");background-size:cover;background-position:center;}'
    if not options['contrast']:
        # Frosted glass: translucent tint only, NO opaque panel.jpg under
        # it.  Outer alpha 0.40 by default over picom blur 17; inner
        # layers are split in glass_css() above this base layer.
        # #dock is list mein NAHI: dock window transparent hai, glass
        # sirf #dockGlass par hai, warna magnification headroom poori
        # kaali/glass patti ban jata tha.
        css += ('\nwindow, #panel, #launcher, #commandbar { background-image:'
                +glass_gradient(daylight())+'; }'
                '\n#dock {background:transparent;background-image:none;'
                'border:0;box-shadow:none;}')
    if not options['contrast']:
        css += """
        headerbar {background:linear-gradient(118deg,rgba(16,34,84,__A_FROST__),rgba(10,22,60,__A_FROST__)),linear-gradient(118deg,rgba(30,68,132,__A_HEAD__),rgba(9,20,62,__A_HEAD__),rgba(30,44,108,__A_HEAD__));border:0;border-bottom:1px solid rgba(69,200,242,.14);border-radius:__RADIUS_WINDOW__px __RADIUS_WINDOW__px 0 0;}
        #side {background:linear-gradient(145deg,rgba(44,90,158,__A_SIDE__),rgba(24,48,110,__A_SIDE__));border:0;border-radius:0;box-shadow:none;}
        #side button {font-size:1.12em;}
        #card {border-color:rgba(54,82,124,__A_BORDER__);}
        """
    if daylight():
        _pal=theme_palette(True); _st=_pal['stops']; _ink=_pal['ink']
        def _rgba_stop(stop,alpha_token):
            return 'rgba(%d,%d,%d,%s)'%(stop[0],stop[1],stop[2],alpha_token)
        css +=  '''
        window {background:linear-gradient(128deg,__S0__,__S1__,__S2__);color:__INK__;}
        headerbar {background:linear-gradient(118deg,__S0__,__S1__);color:__INK__;}
        #side {background:linear-gradient(145deg,__S0__,__S1__);color:__INK__;}
        button, #card, #bar, #drive {background:linear-gradient(115deg,rgba(245,250,255,__A_INNER__),rgba(231,240,255,__A_INNER__));color:__INK__;border-color:rgba(175,194,234,__A_BORDER__);}
        entry, searchentry {background:linear-gradient(115deg,rgba(245,250,255,__A_ENTRY__),rgba(231,240,255,__A_ENTRY__));color:__INK__;}'''.replace(
            '__S0__',_rgba_stop(_st[0],'__A_OUTER__')).replace(
            '__S1__',_rgba_stop(_st[1],'__A_OUTER__')).replace(
            '__S2__',_rgba_stop(_st[2],'__A_OUTER__')).replace(
            '__INK__',_ink) + '''
        entry placeholder {color:#445574;}
        #heading, #muted, #rail, #tag, #hero, headerbar .title {color:#213a6c;}
        button:hover, #side button:hover {background:#c3e3ff;}
        #panel, #launcher, #creative, #desktop, #market, #suite headerbar, #suite #ribbon, #suite #formula {color:white;}
        #panel #heading, #panel #hero, #creative #hero, #launcher #heading {color:white;}
        '''
    for token,value in [('__RADIUS_WINDOW__',radius_window),('__RADIUS_PANEL__',radius_panel),
                        ('__RADIUS_CARD__',radius_card),('__RADIUS_CONTROL__',radius_control),
                        ('__PAD_SM__',pad_sm),('__PAD_MD__',pad_md),('__REF_48__',ref_px(48)),('__REF_80__',ref_px(80)),('__REF_58__',ref_px(58)),('__REF_68__',ref_px(68)),('__REF_40__',ref_px(40)),('__REF_11__',ref_px(11)),('__REF_8__',ref_px(8)),
                        ('__REF_4__',ref_px(4)),('__REF_10__',ref_px(10)),('__REF_13__',ref_px(13)),('__REF_17__',ref_px(17)),('__REF_26__',ref_px(26)),('__REF_34__',ref_px(34)),
                        ('__A_OUTER__',a_outer),('__A_INNER__',a_inner),('__A_ENTRY__',a_entry),
                        ('__A_SIDE__',a_side),('__A_HEAD__',a_head),('__A_LOGIN__',a_login),
                        ('__A_ACCENT__',a_accent),('__A_DIALOG__',a_dialog),('__A_DLG_BTN__',a_dlg_btn),
                        ('__A_FROST__',a_frost),
                        ('__A_BORDER__',a_border),('__A_GLOW__',a_glow),('__A_HIGHLIGHT__',a_highlight)]:
        css=css.replace(token,str(value))
    # Safety net: a forgotten __REF_N__ placeholder once reached GTK
    # verbatim and killed apply() with "not a number" (build 113).
    # Resolve any remaining one generically instead of trusting the
    # explicit list above to stay complete.
    css=re.sub(r'__REF_(\d+)__',lambda m:str(ref_px(int(m.group(1)))),css)
    if not options.get('motion',True):
        import re as _re_motion
        css=_re_motion.sub(r'transition\s*:[^;}]+;', '', css)
    css=css.replace('__ACCENT_DARK__',_shade(accent,0.72)).replace('__ACCENT_LIGHT__',_shade(accent,1.18))
    css=css.replace('__SELECTED_GRAD__',selected_gradient())
    provider.load_from_data(css.replace('TINT',tint).replace('SURFACE',surface)
                           .replace('SIZE',str(size)).replace('ACCENT',accent).encode())
    glass_provider.load_from_data(glass_css().encode())
    surface_provider.load_from_data(surface_css().encode())
    theme_provider.load_from_data(theme_css().encode())
    accent_provider.load_from_data(accent_css().encode())
    daylight_provider.load_from_data(daylight_css().encode())
    contrast_provider.load_from_data(contrast_css().encode())
    write_external_gtk_theme()
    save_accent_token()
    # The outer glass of app-paintable windows is painted in cairo
    # (round_edges), not CSS, so a slider/theme change must repaint
    # every toplevel or the old alpha stays on screen.
    for _win in Gtk.Window.list_toplevels():
        _win.queue_draw()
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

_EXTERNAL_BEGIN = '/* SadiqueOS central theme: shuru (khud badalta hai) */'
_EXTERNAL_END = '/* SadiqueOS central theme: khatam */'

def external_gtk_css():
    """External GTK apps ke liye central palette/alpha se bana
    hua CSS: slider/accent/adaptive badle to bahir wali apps bhi
    wahi rang/transparency follow karein, static file par atki
    na rahein."""
    pal = theme_palette(daylight())
    stops = pal['stops']
    alpha = glass_alpha()
    def rgba(stop, a):
        return 'rgba(%d,%d,%d,%.3f)' % (stop[0], stop[1], stop[2], a)
    return (
        'window, dialog, messagedialog, filechooser, popover, menu,'
        ' tooltip { background-image: linear-gradient(128deg,%s,%s 58%%,%s);'
        ' color: %s; border: 1px solid %s; border-radius: %dpx; }\n'
        'headerbar { background-image: linear-gradient(118deg,%s,%s);'
        ' color: %s; }\n'
        'button, entry, searchentry { border-color: %s; }\n'
        'selection, *:selected { background-color: %s; color: %s; }\n'
        % (rgba(stops[0], alpha), rgba(stops[1], alpha),
           rgba(stops[2], alpha), pal['ink'],
           _rgba(pal['border'], TOKENS['glass_border_alpha']),
           TOKENS['radius_window'],
           rgba(stops[0], alpha), rgba(stops[1], alpha), pal['ink'],
           _rgba(pal['border'], TOKENS['glass_border_alpha']),
           _rgba(accent_color(), alpha), pal['selected_ink']))

def write_external_gtk_theme():
    """~/.config/gtk-3.0/gtk.css mein sirf apna marked block
    badlo; user ka apna CSS block ke bahir mehfooz rahe."""
    path = Path.home() / '.config/gtk-3.0/gtk.css'
    block = (_EXTERNAL_BEGIN + '\n' + external_gtk_css()
             + _EXTERNAL_END + '\n')
    try:
        old = path.read_text(encoding='utf-8')
    except OSError:
        old = ''
    if _EXTERNAL_BEGIN in old and _EXTERNAL_END in old:
        head = old.split(_EXTERNAL_BEGIN)[0]
        tail = old.split(_EXTERNAL_END, 1)[1].lstrip('\n')
        new = head + block + tail
    else:
        new = (old.rstrip() + '\n' if old.strip() else '') + block
    if new == old:
        return False
    try:
        _atomic_write(path, new)
        return True
    except OSError:
        return False

def save_accent_token():
    """Accent token alag chhoti file mein: greeter (jo user prefs
    hamesha nahi parh sakta) jahan parh sakay wahan wahi rang
    lagaye.  Sirf rang hai, koi secret nahi."""
    try:
        _atomic_write(prefs.parent / 'accent-token.txt',
                      accent_color() + '\n')
    except OSError:
        pass

def change(key, value):
    global stamp, _prefs_snapshot
    _merge_saved_prefs()
    options[key] = value
    _atomic_write(prefs, json.dumps(options))
    _prefs_snapshot = dict(options)
    try:stamp=prefs.stat().st_mtime_ns
    except OSError:pass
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

def rounded_tree_selection(view):
    """TreeView selected row par rounded pill (square band nahi).

    TreeView ka bin window widget draw ko dhak deta hai, is liye
    pill aik transparent overlay par banta hai jo mouse ko pass
    karta hai.  Button gol hain to selection bhi gol.
    """
    if getattr(view,'_sadique_round_selection',False):return view
    view._sadique_round_selection=True
    overlay=Gtk.Overlay()
    layer=Gtk.DrawingArea()
    layer.set_can_focus(False);layer.set_no_show_all(False)
    def draw(widget,cr):
        try:
            model,it=view.get_selection().get_selected()
            if it is None:return False
            # get_cell_area(path,None) width 0 deta hai; pehle aur
            # aakhri column se poori row ki chaudai lo.
            cols=view.get_columns()
            if not cols:return False
            area=view.get_cell_area(model.get_path(it),cols[0])
            last=view.get_cell_area(model.get_path(it),cols[-1])
            area.width=max(0,last.x+last.width-area.x)
            if area.width<10 or area.height<6:return False
            x,y=view.convert_bin_window_to_widget_coords(area.x,area.y)
            # Overlay aur view aik hi jagah hain; header ki unchai
            # convert mein shamil hai.
            inset=4;radius=13
            x+=inset;y+=2;width=area.width-2*inset;height=area.height-4
            if y+height<0 or y>widget.get_allocated_height():return False
            cr.save();cr.new_sub_path()
            cr.arc(x+width-radius,y+radius,radius,-1.5708,0)
            cr.arc(x+width-radius,y+height-radius,radius,0,1.5708)
            cr.arc(x+radius,y+height-radius,radius,1.5708,3.1416)
            cr.arc(x+radius,y+radius,radius,3.1416,4.7124)
            cr.close_path()
            grad=cairo.LinearGradient(x,y,x+width,y)
            grad.add_color_stop_rgba(0,0,.55,.82,glass_alpha())
            grad.add_color_stop_rgba(1,0,.75,.92,glass_alpha())
            cr.set_source(grad);cr.fill_preserve()
            cr.set_source_rgba(*cairo_tokens()['border'][:3],0.95)
            cr.set_line_width(1.6)
            cr.stroke();cr.restore()
        except Exception as exc:
            if os.environ.get('SADIQUE_DEBUG'):print('rounded selection',exc)
        return False
    layer.connect('draw',draw)
    def refresh(*_args):
        layer.show();layer.queue_draw();return False
    view.get_selection().connect('changed',refresh)
    view.connect_after('draw',refresh)
    def attach():
        parent=view.get_parent()
        if parent is None or isinstance(parent,Gtk.Overlay):
            return False
        # ScrolledWindow/viewport se view nikaal kar overlay lagao;
        # baqi packing waisi ki waisi rehti hai.
        if isinstance(parent,Gtk.ScrolledWindow):
            parent.remove(view);overlay.add(view);overlay.add_overlay(layer)
            overlay.set_overlay_pass_through(layer,True)
            parent.add(overlay);overlay.show_all()
            adj=parent.get_vadjustment()
            if adj is not None:adj.connect('value-changed',refresh)
        elif isinstance(parent,Gtk.Viewport):
            grand=parent.get_parent()
            if isinstance(grand,Gtk.ScrolledWindow):
                parent.remove(view);overlay.add(view)
                overlay.add_overlay(layer)
                overlay.set_overlay_pass_through(layer,True)
                parent.add(overlay);overlay.show_all()
                adj=grand.get_vadjustment()
                if adj is not None:adj.connect('value-changed',refresh)
        else:
            # Aam box: view ki jagah overlay, wahi packing.
            packing=parent.query_child_packing(view) \
                if isinstance(parent,Gtk.Box) else None
            parent.remove(view);overlay.add(view);overlay.add_overlay(layer)
            overlay.set_overlay_pass_through(layer,True)
            if packing is not None:
                parent.pack_start(overlay,*packing[:3])
                parent.reorder_child(overlay,0)
            else:
                parent.add(overlay)
            overlay.show_all()
        refresh()
        return False
    GLib.idle_add(attach)
    return view


_tooltip_watcher=None
def _shape_tooltip(win):
    """GTK tooltip window ka backing kaala hota hai; CSS radius ke
    bahir corners kaale reh jate thay (Appearance preview). Window
    ki X shape hi gol kar do taake corner exist hi na kare."""
    if getattr(win,'_sadique_tooltip_shaped',False):return
    win._sadique_tooltip_shaped=True
    def shape(w,*_):
        gdk=w.get_window()
        if gdk is None:return False
        width,height=gdk.get_width(),gdk.get_height()
        if min(width,height)<8:return False
        rim=max(6,min(token_px('radius_control'),width//2,height//2))
        # Shape ko CSS rounded border se aik pixel andar rakho.
        # Purani round() wali shape border se bahir nikalti thi aur
        # GTK ka kaala backing bottom-right samet har kinare par
        # kaale daant ki tarah dikhta tha.
        region=cairo.Region(cairo.RectangleInt(1,rim,width-2,height-2*rim))
        for y in range(rim):
            inset=math.ceil(rim-math.sqrt(max(0,rim**2-(rim-y-.5)**2)))+1
            for v in (y,height-y-1):
                region.union(cairo.RectangleInt(inset,v,width-inset*2,1))
        gdk.shape_combine_region(region,0,0)
        return False
    win.connect('map',shape)
    win.connect('size-allocate',shape)
    shape(win)

def _watch_tooltips():
    global _tooltip_watcher
    if _tooltip_watcher is not None:return
    def scan():
        for win in Gtk.Window.list_toplevels():
            try:
                if win.get_type_hint()==Gdk.WindowTypeHint.TOOLTIP:
                    _shape_tooltip(win)
            except Exception:
                pass
        return True
    _tooltip_watcher=GLib.timeout_add(1000,scan)

def above_tooltip(widget,text):
    """Tooltip hamesha widget ke UPAR, mouse pointer ke neeche nahi.

    GTK ka apna tooltip pointer ke neeche khulta hai aur pointer ko
    chupa deta hai (custom theme swatch par user ne pakra). Yeh chota
    glass popup widget ke top se gap rakh kar upar khulta hai, is liye
    pointer aur swatch dono saaf nazar aate hain. Text baad mein
    widget._sadique_tip_text badal kar update ho sakta hai.
    """
    widget.set_has_tooltip(False)
    widget._sadique_tip_text=text
    state={'win':None,'timer':None}
    def hide(*_):
        if state['timer']:
            GLib.source_remove(state['timer']);state['timer']=None
        if state['win'] is not None:
            state['win'].destroy();state['win']=None
        return False
    def show():
        state['timer']=None
        if state['win'] is not None or not widget.get_mapped():
            return False
        win=Gtk.Window(type=Gtk.WindowType.POPUP,name='sadiqueTooltip')
        win.set_type_hint(Gdk.WindowTypeHint.TOOLTIP)
        label=Gtk.Label(label=widget._sadique_tip_text)
        label.set_margin_start(14);label.set_margin_end(14)
        label.set_margin_top(8);label.set_margin_bottom(8)
        win.add(label)
        win.show_all()
        _shape_tooltip(win)
        alloc=widget.get_allocation()
        origin=widget.get_window().get_origin()
        wx,wy=origin.x+alloc.x,origin.y+alloc.y
        req=win.get_preferred_size()[1]
        tw,th=max(req.width,win.get_size()[0]),max(req.height,win.get_size()[1])
        win.resize(tw,th)
        screen=Gdk.Display.get_default().get_monitor(0).get_geometry()
        x=wx+(alloc.width-tw)//2
        x=max(screen.x+8,min(x,screen.x+screen.width-tw-8))
        y=wy-th-10  # widget ke upar, pointer se door
        if y<screen.y+8:
            y=wy+alloc.height+10
        win.move(x,y)
        state['win']=win
        return False
    def enter(*_):
        hide()
        state['timer']=GLib.timeout_add(350,show)
        return False
    widget.connect('enter-notify-event',enter)
    widget.connect('leave-notify-event',hide)
    widget.connect('button-press-event',hide)
    widget.connect('destroy',hide)
    return widget


_prefs_watcher=None
def _watch_prefs():
    # Slider/colour Settings mein badlay to sirf wahi process
    # apply() karta tha; baqi khuli apps purani transparency par
    # reh jati theen (ek hi transparency wala usool tootta tha).
    # Har app 1s par sirf prefs mtime stat karta hai (CPU na honay
    # ke barabar); badla ho to central providers reload + repaint.
    global _prefs_watcher
    if _prefs_watcher is not None:return
    def scan():
        try:
            if read():
                apply()
                for win in Gtk.Window.list_toplevels():
                    win.queue_draw()
        except Exception:
            pass
        return True
    _prefs_watcher=GLib.timeout_add(1000,scan)

def install():
    read()
    apply()
    _watch_tooltips()
    _watch_prefs()
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),provider,650)
    # Above app-local layout CSS (<=720): only surface intensity is
    # normalized here, so every app keeps its layout/accent states.
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),glass_provider,730)
    # 748: central surface (ek hi transparency) app-local 740 se oopar.
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),surface_provider,748)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),theme_provider,745)
    # 757: bake huwa app accent (AI 755) central rang se badle;
    # high contrast (760) phir bhi jeet-ta hai.
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),accent_provider,757)
    # Above app-local glass (740), below high contrast (760): reloaded
    # light-theme glass so live day/night switches repaint open apps.
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),daylight_provider,750)
    # Above app-local glass (740): high-contrast switch replaces surfaces
    # in already-open apps too, not only newly launched ones.
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),contrast_provider,760)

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

# --- Theme-matched windows for any (new) app --------------------------------
# Nayi app ko Midnight Indigo look dene ka aik hi rasta: themed_window().
# Yeh undecorated rounded glass, apna headerbar (title + close, drag se
# move), neeche status bar, Esc/close par destroy, aur work area ke andar
# centred + clamped size khud sambhalta hai.  App sirf body box mein apna
# content dalay aur set_status() se neeche wali patti update karay:
#
#     ui.install()
#     win=Gtk.Window(name='myApp')
#     parts=ui.themed_window(win,'My App',subtitle='…',status='Ready',
#                             default_size=(720,520))
#     parts['body'].add(my_content)
#     parts['set_status']('Saved')
#     win.show_all();win.present()
#
# theme_window.py isi ka re-export hai (future apps wahan se bhi le sakti
# hain); asal code yahan hai taake ISO ki explicit install list
# (ci.sh: midnight.py) se helper lazmi ship ho.

def clamp_window_size(width,height,work_width,work_height,margin=16):
    """Requested size ko work area ke andar rakho (margin dono taraf)."""
    # 120px floor sirf tab jab work area us se bara ho; 100px wali
    # jagah mein 120 ki window clamp ka matlab hi khatam kar deti thi.
    max_w=min(max(120,int(work_width)-2*max(0,int(margin))),
              max(1,int(work_width)))
    max_h=min(max(120,int(work_height)-2*max(0,int(margin))),
              max(1,int(work_height)))
    return (max(1,min(int(width),max_w)) if max_w<120
            else max(120,min(int(width),max_w)),
            max(1,min(int(height),max_h)) if max_h<120
            else max(120,min(int(height),max_h)))

def centered_position(width,height,work_x,work_y,work_width,work_height):
    """Work area ke centre par position, kinaron se bahir kabhi nahi."""
    x=int(work_x)+max(0,(int(work_width)-int(width))//2)
    y=int(work_y)+max(0,(int(work_height)-int(height))//2)
    x=min(x,int(work_x)+max(0,int(work_width)-int(width)))
    y=min(y,int(work_y)+max(0,int(work_height)-int(height)))
    return (x,y)

def normalize_rect(x1,y1,x2,y2):
    """Drag ke do konay -> (x,y,w,h) positive size ke saath."""
    return (min(x1,x2),min(y1,y2),abs(x2-x1),abs(y2-y1))

def arrow_head_points(x1,y1,x2,y2,size):
    """Arrow tip (x2,y2) ke do head points; zero-length par khaali."""
    dx,dy=x2-x1,y2-y1
    length=math.hypot(dx,dy)
    if length<1 or size<=0:
        return []
    ux,uy=dx/length,dy/length
    spread=0.42
    points=[]
    for sign in (1,-1):
        cos_a=math.cos(spread*sign);sin_a=math.sin(spread*sign)
        bx=-(ux*cos_a-uy*sin_a);by=-(ux*sin_a+uy*cos_a)
        points.append((x2+bx*size,y2+by*size))
    return points

def image_stats(pixels,width,height,channels=3,rowstride=None,
                sample_step=None):
    """Offline image analysis ke asal numbers (koi model/network nahi).

    pixels: bytes/memoryview RGB(A), rowstride bytes per row.
    Dominant rang 32-step buckets se, brightness/saturation shares ke
    saath.  Yeh 'AI describe' ka imaandar local hissa hai: rang, roshni
    aur size asal hain, scene ki pehchan ka dawa nahi.
    """
    width=max(0,int(width));height=max(0,int(height))
    channels=max(1,int(channels))
    if rowstride is None:
        rowstride=width*channels
    if not width or not height or pixels is None or channels<3:
        return {'width':width,'height':height,'brightness':0.0,
                'dominant':[],'dark_share':0.0,'bright_share':0.0,
                'saturated_share':0.0,'samples':0}
    if sample_step is None:
        sample_step=max(1,int(math.sqrt(width*height/4096)) or 1)
    buckets={};total=0;lum_sum=0.0;dark=bright=saturated=0
    for y in range(0,height,sample_step):
        row=y*rowstride
        for x in range(0,width,sample_step):
            i=row+x*channels
            if i+2>=len(pixels):
                continue
            r,g,b=pixels[i],pixels[i+1],pixels[i+2]
            lum=(0.2126*r+0.7152*g+0.0722*b)/255.0
            lum_sum+=lum;total+=1
            if lum<0.25:dark+=1
            if lum>0.75:bright+=1
            if max(r,g,b)-min(r,g,b)>90:saturated+=1
            key=(r//32*32+16,g//32*32+16,b//32*32+16)
            buckets[key]=buckets.get(key,0)+1
    if not total:
        return {'width':width,'height':height,'brightness':0.0,
                'dominant':[],'dark_share':0.0,'bright_share':0.0,
                'saturated_share':0.0,'samples':0}
    dominant=[(r,g,b,count/total) for (r,g,b),count in
              sorted(buckets.items(),key=lambda kv:-kv[1])[:4]]
    return {'width':width,'height':height,
            'brightness':lum_sum/total,'dominant':dominant,
            'dark_share':dark/total,'bright_share':bright/total,
            'saturated_share':saturated/total,'samples':total}

def _color_name(r,g,b):
    if max(r,g,b)-min(r,g,b)<28:
        return 'white/grey' if r>170 else ('black/dark grey' if r<70
                                            else 'grey')
    hue=math.degrees(math.atan2(math.sqrt(3)*(g-b),2*r-g-b))%360
    names=[(15,'red'),(45,'orange'),(75,'yellow'),(160,'green'),
           (200,'cyan'),(260,'blue'),(320,'purple'),(361,'pink/red')]
    return next(name for limit,name in names if hue<limit)

def describe_image(stats,ocr_text=None,ocr_available=False):
    """image_stats (+ optional OCR text) ko imaandar lines mein badlo."""
    w,h=stats.get('width',0),stats.get('height',0)
    bright=stats.get('brightness',0.0)
    mood=('bright' if bright>0.62 else
          'dark' if bright<0.32 else 'mid-tone')
    lines=[f'Offline image analysis (local only, no download, '
           f'not a vision model): {w}×{h} px, {mood} image '
           f'(average brightness {bright:.0%}).']
    dominant=stats.get('dominant') or []
    if dominant:
        parts=[f'{_color_name(r,g,b)} #{r:02x}{g:02x}{b:02x} '
               f'({share:.0%})' for r,g,b,share in dominant]
        lines.append('Dominant colours: '+', '.join(parts)+'.')
    lines.append(f'Dark areas {stats.get("dark_share",0):.0%}, '
                 f'bright areas {stats.get("bright_share",0):.0%}, '
                 f'vivid colour {stats.get("saturated_share",0):.0%}.')
    text=(ocr_text or '').strip()
    if text:
        lines.append('Text found by OCR: '+text[:400])
    elif ocr_available:
        lines.append('OCR found no readable text in this image.')
    else:
        lines.append('OCR (tesseract) is not available, so text in '
                     'the image was not read.')
    return lines

_themed_css_installed=False
def _install_themed_css():
    global _themed_css_installed
    if _themed_css_installed:
        return
    _themed_css_installed=True
    radius=token_px('radius_window')
    css=f'''
    #themeHeader {{background-image:{header_surface()};
      border:0;border-bottom:1px solid rgba(69,200,242,.18);
      border-radius:{radius}px {radius}px 0 0;
      padding:{ref_px(10)}px {ref_px(16)}px;}}
    #themeStatus {{background-image:{inner_surface()};
      border:0;border-top:1px solid rgba(69,200,242,.18);
      border-radius:0 0 {radius}px {radius}px;
      padding:{ref_px(7)}px {ref_px(16)}px;}}
    #themeBody {{background:transparent;background-image:none;
      border:0;box-shadow:none;}}
    #themeHeader label, #themeStatus label {{color:white;
      text-shadow:0 1px 6px rgba(0,4,28,.65);}}
    button.sadique-tool {{border-radius:{ref_px(12)}px;
      padding:{ref_px(6)}px {ref_px(12)}px;}}
    button.sadique-tool:checked {{
      background-image:{selected_gradient()};
      border:1px solid rgba(127,244,255,.85);color:white;}}
    button.sadique-swatch {{border-radius:{ref_px(12)}px;
      padding:{ref_px(4)}px {ref_px(8)}px;
      border:2px solid rgba(190,225,255,.35);}}
    button.sadique-swatch.sadique-selected {{
      border:2px solid #ffffff;
      box-shadow:0 0 0 2px rgba(25,246,255,.75),
        0 0 14px rgba(0,205,255,.55);}}
    '''
    provider=Gtk.CssProvider()
    try:
        provider.load_from_data(css.encode())
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(),provider,735)
    except Exception:
        pass

def themed_window(win,title,subtitle='',status='',work_area=None,
                  default_size=None,radius=None,close_on_escape=True):
    """Kisi bhi Gtk.Window ko Midnight Indigo theme-matched banao.

    Undecorated rounded glass (round_edges), apna headerbar (title,
    subtitle, close button, drag-to-move), neeche status bar, Esc par
    destroy, aur size work area mein clamp + centred.  Mojooda child
    body mein wrap ho jata hai; warna khaali body milta hai.
    Returns dict: header/body/status_label/title_label/close_button/
    set_status(text).  Dobara call par wahi parts wapas (idempotent).
    """
    existing=getattr(win,'_sadique_themed',None)
    if existing is not None:
        return existing
    _install_themed_css()
    if radius is None:
        radius=token_px('radius_window')
    win.set_title(title)
    win.set_decorated(False)
    win.set_resizable(False)
    round_edges(win,radius)
    child=win.get_child()
    if child is not None:
        win.remove(child)
    shell=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,name='windowShell')
    header=Gtk.Box(spacing=ref_px(10),name='themeHeader')
    titles=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=0)
    title_label=Gtk.Label(label=title,name='heading',xalign=0)
    titles.pack_start(title_label,False,False,0)
    if subtitle:
        titles.pack_start(Gtk.Label(label=subtitle,name='muted',
                                    xalign=0,ellipsize=3),False,False,0)
    header.pack_start(titles,True,True,0)
    close_button=Gtk.Button(name='titlebutton',tooltip_text='Close',
                            valign=Gtk.Align.CENTER)
    close_button.get_style_context().add_class('titlebutton')
    close_button.get_style_context().add_class('close')
    close_button.set_size_request(ref_px(48),ref_px(40))
    try:
        glyph=icon('close',ref_px(20))
    except Exception:
        glyph=Gtk.Label(label='✕')
    glyph.set_halign(Gtk.Align.CENTER);glyph.set_valign(Gtk.Align.CENTER)
    close_button.add(glyph)
    close_button.connect('clicked',lambda *_:win.destroy())
    header.pack_end(close_button,False,False,0)
    def _drag(_widget,event):
        if event.button==1 and not isinstance(
                event.get_event_widget(),Gtk.Button):
            win.begin_move_drag(event.button,int(event.x_root),
                                int(event.y_root),event.time)
            return True
        return False
    header.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
    header.connect('button-press-event',_drag)
    shell.pack_start(header,False,False,0)
    body=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,name='themeBody')
    if child is not None:
        body.pack_start(child,True,True,0)
    shell.pack_start(body,True,True,0)
    status_bar=Gtk.Box(name='themeStatus')
    status_label=Gtk.Label(label=status,name='muted',xalign=0,
                           ellipsize=3)
    status_bar.pack_start(status_label,True,True,0)
    shell.pack_start(status_bar,False,False,0)
    win.add(shell)
    if close_on_escape:
        win.connect('key-press-event',
                    lambda _w,e:win.destroy()
                    if e.keyval==Gdk.KEY_Escape else False)
    # Work area: caller dock reserve de sakta hai (x,y,w,h); warna
    # poora monitor.  Size clamp + centred, phir har allocation par
    # position screen ke andar (drag ke baad bhi poori window dikhe
    # jab tak size fit ho).
    if work_area is None:
        geo=Gdk.Display.get_default().get_monitor(0).get_geometry()
        work_area=(geo.x,geo.y,geo.width,geo.height)
    wx,wy,ww,wh=(int(v) for v in work_area)
    if default_size is not None:
        size=clamp_window_size(default_size[0],default_size[1],ww,wh,
                               margin=ref_px(14))
        win.set_default_size(*size)
        win.move(*centered_position(size[0],size[1],wx,wy,ww,wh))
    def _keep_on_screen(_win,alloc):
        if alloc.width>ww or alloc.height>wh:
            return
        x,y=win.get_position()
        nx=min(max(x,wx),wx+ww-alloc.width)
        ny=min(max(y,wy),wy+wh-alloc.height)
        if (nx,ny)!=(x,y):
            win.move(nx,ny)
    win.connect('size-allocate',_keep_on_screen)
    _centered=[False]
    def _center_on_map(*_):
        # Sirf pehli dafa: user window hata kar minimize/restore
        # karay to woh wapas centre par na kuday.
        if _centered[0]:
            return False
        _centered[0]=True
        w,h=win.get_size()
        if w>1 and h>1:
            win.move(*centered_position(w,h,wx,wy,ww,wh))
        return False
    # Allocation toolbar waghera se badal sakti hai: map ke 500ms
    # baad asal size par dobara centre, warna window oopar chipak
    # jati thi (Annotate proof y=0).
    win.connect('map',lambda *_:GLib.timeout_add(500,_center_on_map))
    parts={'header':header,'body':body,'status_bar':status_bar,
           'status_label':status_label,'title_label':title_label,
           'close_button':close_button,
           'set_status':lambda text:status_label.set_text(str(text))}
    win._sadique_themed=parts
    return parts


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
                # Quantize at >>3, not >>4: the approved outer glass
                # (alpha 0.40 over a dark backing) is a smooth navy
                # gradient whose sampled colours collapse to ~6 coarse
                # (>>4) buckets, so a perfectly painted empty window
                # was rejected as "not usable" and dock thumbnails /
                # ghosts fell back.  At >>3 the same gradient yields
                # ~12 buckets while a black or flat backing store
                # still yields 1, so the guard keeps its teeth.
                colors.add((r>>3,g>>3,b>>3,a>>5))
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

def _snapshot_has_content(pixbuf):
    """True when the snapshot holds painted content, not bare glass.

    Run #135 double-open: the first snapshot was often just the
    outer glass gradient (children not painted yet), which passed
    pixbuf_is_usable, so the genie animated a wallpaper funnel and
    only then did the real app pop in full-size -- app do dafa
    khulti feel hoti thi.  A smooth gradient has ~0 strong edges
    on a coarse grid; any real app (folders, page, cards, text)
    has hundreds.  Require a modest edge count before ghosting.
    """
    if not pixbuf_is_usable(pixbuf):return False
    try:
        width,height=pixbuf.get_width(),pixbuf.get_height()
        channels=pixbuf.get_n_channels();stride=pixbuf.get_rowstride()
        data=pixbuf.get_pixels();grid=[]
        for gy in range(24):
            row=[]
            for gx in range(32):
                x=min(width-1,round((gx+.5)*width/32))
                y=min(height-1,round((gy+.5)*height/24))
                i=y*stride+x*channels
                row.append((data[i],data[i+1],data[i+2]))
            grid.append(row)
        edges=0
        for gy in range(24):
            for gx in range(32):
                for dx,dy in ((1,0),(0,1)):
                    if gx+dx<32 and gy+dy<24:
                        a=grid[gy][gx];b=grid[gy+dy][gx+dx]
                        if sum(abs(a[i]-b[i]) for i in range(3))>72:
                            edges+=1
        # Bare glass/blurred backdrop = 0 edges measured; sparse
        # real content (Power/Volume/harness grid) = ~20.  12 sits
        # safely between, gradient ghost kabhi pass nahi hoga.
        if edges<12:
            return False
        # Wallpaper-inside-window guard (run 223 Writer frames): the
        # toolbar/panel painted but the page area was still fully
        # transparent (child allocated/painted later), so the ghost
        # showed the desktop wallpaper inside the window frame.  A
        # painted Midnight window is opaque glass almost everywhere;
        # a large transparent interior means "not painted yet".
        if channels>3:
            inner=clear=0
            for gy in range(4,20):
                y=min(height-1,round((gy+.5)*height/24))
                for gx in range(4,28):
                    x=min(width-1,round((gx+.5)*width/32))
                    inner+=1
                    if data[y*stride+x*channels+3]<24:clear+=1
            if inner and clear/inner>0.35:
                return False
        return True
    except (TypeError,ValueError,GLib.Error,AttributeError,IndexError):
        return False

def _snapshot_draw(win):
    """Snapshot by drawing the widget tree offscreen.

    The opening window is concealed with an empty X shape (see
    _conceal_for_open), so pixbuf_get_from_window returns an
    unpainted backing store.  win.draw() paints the same tree
    into a cairo surface regardless of shape/opacity, which is
    exactly the frame the genie should animate -- one open, no
    full-size flash first.
    """
    try:
        w,h=win.get_size()
        if w<40 or h<40:return None
        surface=cairo.ImageSurface(cairo.FORMAT_ARGB32,w,h)
        win.draw(cairo.Context(surface));surface.flush()
        pixbuf=Gdk.pixbuf_get_from_surface(surface,0,0,w,h)
        return pixbuf if _snapshot_has_content(pixbuf) else None
    except (TypeError,ValueError,GLib.Error,AttributeError):
        return None

def _conceal_for_open(win):
    """Hide the real window completely until its genie finishes.

    Opacity 0 alone was the run #135 double-open: picom still
    blurred/shadowed the mapped full-size window (dark frosted
    rectangle), the content flashed, then the genie ran, then the
    app appeared again.  An empty X shape removes the window from
    the screen entirely -- no blur rect, no shadow, no flash --
    while _snapshot_draw can still paint it offscreen.
    """
    win._sadique_concealed=True
    try:win.set_opacity(0)
    except Exception:pass
    gdk=win.get_window() if hasattr(win,'get_window') else None
    if gdk is not None:
        try:gdk.shape_combine_region(cairo.Region(),0,0)
        except Exception:pass

def _reveal_after_open(win):
    """Undo _conceal_for_open: restore shape + opacity.

    Every fallback path must come through here, warna shape-empty
    window hamesha ke liye ghayb reh jati.
    """
    gdk=win.get_window() if hasattr(win,'get_window') else None
    if gdk is not None:
        try:
            if getattr(win,'_sadique_round_edges',False) \
                    and not _is_transparent_window(win):
                width,height=gdk.get_width(),gdk.get_height()
                rim=getattr(win,'_sadique_corner_radius',
                            token_px('radius_window'))
                maximized=bool(getattr(win,'is_maximized',lambda:False)())
                fullscreen=bool(gdk.get_state() &
                                Gdk.WindowState.FULLSCREEN)
                if maximized or fullscreen or min(width,height)<rim*2:
                    gdk.shape_combine_region(cairo.Region(
                        cairo.RectangleInt(0,0,width,height)),0,0)
                else:
                    shape=cairo.Region(cairo.RectangleInt(
                        0,rim,width,height-2*rim))
                    for y in range(rim):
                        inset=round(rim-math.sqrt(
                            rim**2-(rim-1-y)**2))
                        for v in (y,height-y-1):
                            shape.union(cairo.RectangleInt(
                                inset,v,width-inset*2,1))
                    gdk.shape_combine_region(shape,0,0)
            else:
                gdk.shape_combine_region(None,0,0)
        except Exception:
            pass
    try:win.set_opacity(1)
    except Exception:pass
    win._sadique_concealed=False
    # The shape above was computed from the allocation at reveal
    # time; the WM's final configure can land right after, leaving
    # the old (strip) shape on the full window. A resize cycle on
    # idle re-runs round_edges' size-allocate shape with the final
    # size, then repaints the whole window once.
    def _reshape():
        try:win.queue_resize();win.queue_draw()
        except Exception:pass
        return False
    try:GLib.idle_add(_reshape)
    except Exception:pass

def _ease(p,kind):
    p=max(0.0,min(1.0,p))
    if kind=='linear':return p
    if kind=='in':return p*p*p
    if kind=='inout':return 4*p*p*p if p<.5 else 1-((-2*p+2)**3)/2
    if kind=='quint':return 1-(1-p)**5
    if kind=='quart':return 1-(1-p)**4
    if kind=='sine':return math.sin(p*math.pi/2)
    if kind=='sine-inout':return -(math.cos(math.pi*p)-1)/2
    if kind=='back':  # gentle overshoot, settles like UKUI/KWin scale
        c=1.2;return 1+(c+1)*(p-1)**3+c*(p-1)**2
    return 1-(1-p)**3  # ease-out: fast start, soft landing

def _lerp(a,b,e):return a+(b-a)*e

def _smoothstep(p):
    p=max(0.0,min(1.0,p))
    return p*p*(3-2*p)

def _lamp_strips(frm,to,e,mode):
    """Magic-lamp row geometry: a proper funnel, not a tilted slab.

    Returns [(src_t0,src_t1,dest_x,dest_y,dest_w,dest_h)] row bands.
    One unified funnel parameter q (0 = full window, 1 = dock icon):
    minimize drives q 0->1, open drives q 1->0, so open is the exact
    reverse of minimize at the same easing.  Bottom rows lead and top
    rows lag with a strong t^2 curve: at mid-flight the top is still
    wide, the sides sweep inwards in a curve and the neck is pinched
    narrow at the icon -- wide at the top, tang (narrow) at the
    bottom.  Centre and width use different lead exponents so the
    sides curve instead of forming one straight tilted edge, and row
    edges are computed once and shared between bands so there are no
    transparent gaps between strips.  Plain modes interpolate the
    whole rectangle together (popup/maximize).
    """
    fx,fy,fw,fh=frm;tx,ty,tw,th=to
    if mode=='plain':
        # Plain = poora rect frm se to tak lerp (maximize/restore/
        # popup).  Pehle frm hi wapas ata tha, ghost static khara
        # rehta aur aakhir mein jump lagta tha -- transition gayab.
        return [(0.0,1.0,_lerp(fx,tx,e),_lerp(fy,ty,e),
                 max(1.0,_lerp(fw,tw,e)),max(1.0,_lerp(fh,th,e)))]
    # Window rect vs icon rect, whichever direction we are travelling.
    if mode=='lamp-down':
        wx,wy,ww,wh=fx,fy,fw,fh;ix,iy,iw,ih=tx,ty,tw,th;q=e
    else:  # lamp-up
        wx,wy,ww,wh=tx,ty,tw,th;ix,iy,iw,ih=fx,fy,fw,fh;q=1.0-e
    q=max(0.0,min(1.0,q))
    # 48-72 strips + smooth clip path: kinara curve rehta hai aur
    # har frame 120 strip paints ka bojh bhi nahi parta (stutter).
    rows=max(84,min(120,round(max(wh,ih)/6)))
    # Stage 1 bump on minimize only: lift a little before the funnel
    # takes hold (KWin MaxBumpDistance), fading out as q grows.
    bump=0.0
    if mode=='lamp-down' and 0<q<0.32:
        bump=-12*math.sin(min(1.0,q/0.12)*math.pi/2) if q<0.12 else -12*(1-(q-0.12)/0.2)
    # Per-row time warp: bottom rows start at q=0 and finish early,
    # top rows start late and finish at q=1.  A plain lead multiplier
    # never let the top row reach the icon (final frame still wide,
    # then an abrupt jump); this warp is exact at both endpoints
    # while keeping the funnel lead/lag in between.
    def warp(q,t,start_max,end_min,exp):
        lag=1-t**exp
        start=start_max*lag
        end=end_min+(1-end_min)*lag
        return _smoothstep((q-start)/(end-start))
    # Shared row edges: edge i is source fraction i/rows.  Vertical
    # progress leads at the bottom (rows are sucked down first) but
    # lags enough at the top that the neck stretches vertically.
    edges=[]
    for i in range(rows+1):
        t=i/rows
        ev=warp(q,t,0.30,0.70,1.5)
        y=_lerp(wy+t*wh,iy+t*ih,ev)+bump*(1-t*0.4)
        edges.append(y)
    out=[]
    for i in range(rows):
        t0=i/rows;t1=(i+1)/rows;t=(t0+t1)/2
        # Width: bottom rows narrow first plus an extra mid-flight
        # pinch low in the funnel; exact at q=0 and q=1.
        ew=warp(q,t,0.38,0.62,1.8)
        w=_lerp(ww,iw,ew)
        w*=1-0.12*math.sin(math.pi*q)*(t**3)
        w=max(1.0,w)
        # Centre: even stronger lag, so the bottom aligns with the
        # icon while the top still sits over the window -- this
        # difference from the width curve is what bends the sides.
        ec=warp(q,t,0.40,0.60,1.9)
        cx=_lerp(wx+ww/2,ix+iw/2,ec)
        y0,y1=edges[i],edges[i+1]
        out.append((t0,t1,cx-w/2,y0,w,max(1.0,y1-y0+0.75)))
    return out

def ghost_transition(pixbuf,frm,to,duration_ms=450,op_from=1.0,op_to=1.0,
                     ease='out',done=None,mode='lamp-up',ready=None,hold_ms=90):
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
    # No compositor (VM): do NOT bail to an instant full-size window --
    # that was the build #112 hard pop (genie/popup first frame full).
    # The shape region clips the popup to the warped strips, so the
    # funnel/slide itself is visible; semi-transparent paint blends
    # over the dark backing inside the shape only, which reads as a
    # fade-in rather than a flash.  Approved effect, degraded alpha.
    # Cache the snapshot as one cairo surface, downscaled once: motion
    # hides the softness, and per-strip paints stop re-uploading /
    # re-scaling a full-resolution pixbuf 40x per frame (the old stall).
    pw0,ph0=pixbuf.get_width(),pixbuf.get_height()
    scale=min(1.0,900.0/max(pw0,ph0))
    if scale<1.0:
        pixbuf=pixbuf.scale_simple(max(1,round(pw0*scale)),max(1,round(ph0*scale)),
                                   GdkPixbuf.InterpType.BILINEAR)
    surface=Gdk.cairo_surface_create_from_pixbuf(pixbuf,1,None)
    pattern=cairo.SurfacePattern(surface)
    pattern.set_filter(cairo.FILTER_BILINEAR)
    pattern.set_extend(cairo.EXTEND_PAD)
    state={'e':0.0,'opacity':op_from,'painted':False,'ready':False,
           'strips':None,'last_step':0.0,'step_times':[],'draw_times':[]}
    pw,ph=pixbuf.get_width(),pixbuf.get_height()
    def _corner_radius(strip_w):
        # Snapshot ke square corners mein kaala backing hota hai; ghost
        # ko window ke rounded rim par clip karna lazmi hai warna har
        # transition par black square corners dikhte hain.
        base=to[2] if mode=='lamp-up' else frm[2]
        r=token_px('radius_window')*1.3*strip_w/max(1.0,base)+2
        return max(0.0,min(r,strip_w/2))
    def _inset_for(y,edge,radius):
        d=abs(y-edge)
        if radius<=0 or d>=radius:return 0.0
        return radius-math.sqrt(max(0.0,radius*radius-(radius-d)**2))
    def apply_shape(strips):
        # Clip the union-sized popup to the warped strips themselves,
        # with the top/bottom corners rounded like the real window.
        # Without this the transparent corners still showed as a dark
        # rectangle (themed window background / no-compositor backing
        # store), flashing on every open/close.
        if composited:
            return  # alpha + rounded clip in draw() is enough; X shape
            # updates every frame only cost server round-trips.
        region=cairo.Region()
        if mode=='plain':
            # Aik hi strip hai: us ke centre se inset hamesha 0 banta
            # tha, shape rectangle rehta aur rounded clip ke bahar
            # kaale wedges paint hotay thay.  Poora rounded region banao.
            _t0,_t1,x,y,w,h=strips[0]
            r=int(round(_corner_radius(w)))
            x,y,w,h=int(math.floor(x-ux)),int(math.floor(y-uy)),int(math.ceil(w)),int(math.ceil(h))
            if r<=0 or h<=2*r:
                region.union(cairo.RectangleInt(x,y,w,h))
            else:
                region.union(cairo.RectangleInt(x,y+r,w,h-2*r))
                for yy in range(r):
                    inset=round(r-math.sqrt(max(0,r*r-(r-1-yy)**2)))
                    for v in (y+yy,y+h-yy-1):
                        region.union(cairo.RectangleInt(x+inset,v,w-inset*2,1))
            gdk=popup.get_window()
            if gdk is not None:
                gdk.shape_combine_region(region,0,0)
            return
        top=strips[0];bottom=strips[-1]
        r_top=_corner_radius(top[4]);r_bot=_corner_radius(bottom[4])
        for _t0,_t1,x,y,w,h in strips:
            inset=max(_inset_for(y+h/2,top[3],r_top),
                      _inset_for(y+h/2,bottom[3]+bottom[5],r_bot))
            region.union(cairo.RectangleInt(
                max(0,math.floor(x+inset-ux)),max(0,math.floor(y-uy)),
                max(1,math.ceil(w-2*inset)),max(1,math.ceil(h))))
        gdk=popup.get_window()
        if gdk is not None:
            gdk.shape_combine_region(region,0,0)
    def draw(_widget,cr):
        _t_draw=time.monotonic()
        state['painted']=True
        cr.save();cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0,0,0,0);cr.paint();cr.restore()
        e=state['e'];op=max(0.0,min(1.0,state['opacity']))
        strips=state['strips']
        if strips is None:
            strips=_lamp_strips(frm,to,e,mode);state['strips']=strips
        if not composited and strips:
            # Bina compositor snapshot ke translucent hisse (glass,
            # rounded corners) kaale backing par blend hokar maximize/
            # restore/minimize ke peeche kaala box banate thay.  Pehle
            # screen-aligned blurred wallpaper paint karo sirf current
            # rect par: peeche wallpaper nazar aye, kaala frame nahi.
            bx=min(st[2] for st in strips);by=min(st[3] for st in strips)
            bw=max(st[2]+st[4] for st in strips)-bx
            bh=max(st[3]+st[5] for st in strips)-by
            cr.save();cr.translate(bx-ux,by-uy)
            paint_frosted_backdrop(cr,bx,by,bw,bh,0)
            cr.restore()
        cr.save()
        if mode=='plain':
            st=strips[0]
            _rounded_rect_path(cr,st[2]-ux,st[3]-uy,st[4],st[5],
                               _corner_radius(st[4]));cr.clip()
        elif len(strips)>2:
            # Aik hi funnel path rounded top/bottom corners ke saath.
            # Alag alag clip() intersect hotay hain (union nahi), is
            # liye top+bottom rounded clip lagane se poora ghost khali
            # reh jata tha aur shape ka kaala funnel dikhta tha.
            top,bottom=strips[0],strips[-1]
            r_top=min(_corner_radius(top[4]),top[4]/2)
            r_bot=min(_corner_radius(bottom[4]),bottom[4]/2)
            tx,ty,tw=top[2]-ux,top[3]-uy,top[4]
            bx,by,bw,bh=(bottom[2]-ux,bottom[3]-uy,bottom[4],bottom[5])
            cr.move_to(tx+r_top,ty)
            cr.line_to(tx+tw-r_top,ty)
            cr.arc(tx+tw-r_top,ty+r_top,r_top,-math.pi/2,0)
            for _t0,_t1,x,y,w,h in strips[1:]:
                cr.line_to(x+w-ux,y-uy)
            cr.line_to(bx+bw,by+bh-r_bot)
            cr.arc(bx+bw-r_bot,by+bh-r_bot,r_bot,0,math.pi/2)
            cr.line_to(bx+r_bot,by+bh)
            cr.arc(bx+r_bot,by+bh-r_bot,r_bot,math.pi/2,math.pi)
            for _t0,_t1,x,y,w,h in reversed(strips[:-1]):
                cr.line_to(x-ux,y-uy)
            cr.line_to(tx,ty+r_top)
            cr.arc(tx+r_top,ty+r_top,r_top,math.pi,3*math.pi/2)
            cr.close_path();cr.clip()
        for t0,t1,x,y,w,h in strips:
            cr.save()
            cr.rectangle(x-ux,y-uy,w,h);cr.clip()
            # Map this source row-band onto the warped destination band.
            cr.translate(x-ux,y-uy)
            cr.scale(w/pw,h/max(1.0,(t1-t0)*ph))
            cr.translate(0,-t0*ph)
            cr.set_source(pattern)
            cr.paint_with_alpha(op)
            cr.restore()
        cr.restore()
        state['draw_times'].append(time.monotonic()-_t_draw)
        return False
    # Draw on the popup itself, not a child DrawingArea: a double-buffered
    # child composites its transparent clear OVER the window background,
    # so the dark themed background survived as a black rectangle.
    popup.connect('draw',draw)
    popup.move(ux,uy);popup.resize(uw,uh);popup.set_size_request(uw,uh)
    state['strips']=_lamp_strips(frm,to,0.0,mode)
    popup.realize()
    # Ghost sirf tasveer hai, input kabhi nahi: union-sized keep-above
    # popup bina input-shape ke asal window ke oopar click rok leta tha
    # (run 123 dual installer Next/sidebar click kahin nahi gaya).
    # Input shape khali = click seedha neeche wali window par.
    if popup.get_window() is not None:
        popup.get_window().input_shape_combine_region(cairo.Region(),0,0)
    apply_shape(state['strips'])
    # Stay invisible until the first ghost frame has actually painted.
    # Callers hide the real window from ready(), never before this, so
    # there is no frame where neither window nor ghost is on screen.
    popup.set_opacity(0)
    popup.show_all();popup.queue_draw()
    started={'v':None};finished={'v':False};waited={'v':0}
    def finish():
        if finished['v']:return False
        finished['v']=True
        if os.environ.get('SADIQUE_TRANSITION_STATS'):
            ts=state['step_times'];ds=sorted(state['draw_times'])
            iv=sorted(b-a for a,b in zip(ts,ts[1:]))
            def q(v,f):return v[min(len(v)-1,int(f*len(v)))]*1000 if v else 0
            span=(ts[-1]-ts[0]) if len(ts)>1 else 0
            print(f"TRANSITION mode={mode} dur={duration_ms} frames={len(ts)} "
                  f"span_ms={span*1000:.0f} fps={(len(ts)-1)/span if span else 0:.1f} "
                  f"interval_med_ms={q(iv,.5):.1f} interval_p95_ms={q(iv,.95):.1f} "
                  f"interval_max_ms={q(iv,1):.1f} draw_med_ms={q(ds,.5):.1f} "
                  f"draw_p95_ms={q(ds,.95):.1f}",flush=True)
        # Show/apply the real final state underneath the last ghost
        # frame, then hold that frame briefly while GTK/Openbox paints
        # the resized window.  Destroying the ghost first exposed the
        # black backing store on Writer maximize/restore.
        if done:done()
        if hold_ms>0 and op_to>0.05:
            # Hold the final ghost frame while the real window paints
            # underneath it (maximize/restore white/black strip fix:
            # the strip was the half-repainted real window showing
            # beside/through a ghost that vanished too early).
            GLib.timeout_add(hold_ms,lambda:(popup.set_opacity(0),popup.hide(),GLib.timeout_add(60,lambda:(popup.destroy(),False)[1]),False)[-1])
        else:
            popup.set_opacity(0);popup.hide();GLib.timeout_add(60,lambda:(popup.destroy(),False)[1])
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
        # Strips aik dafa per frame: pehle apply_shape aur draw dono
        # alag compute karte thay.
        strips=_lamp_strips(frm,to,state['e'],mode)
        state['strips']=strips
        apply_shape(strips)
        bx=int(min(st[2] for st in strips))-ux-2
        by=int(min(st[3] for st in strips))-uy-2
        bw=int(max(st[2]+st[4] for st in strips))-ux-bx+4
        bh=int(max(st[3]+st[5] for st in strips))-uy-by+4
        popup.queue_draw_area(max(0,bx),max(0,by),bw,bh)
        state['last_step']=time.monotonic()
        state['step_times'].append(state['last_step'])
        if p<1:return True
        return finish()
    # Timeout driver bhi: shell ke mahol mein frame-clock tick kabhi
    # nahi chalta (Xvfb/openbox, ghost opacity 0 par atka, asal window
    # chhupa reh gaya -- genie open ghayb).  Dono driver aik hi step
    # chalate hain, progress waqt se banta hai is liye double call se
    # animation tez nahi hoti.  Watchdog: kuch bhi ho, asal window
    # hamesha wapas aye ga.
    # Frame clock primary driver hai (vsync-aligned, drift nahi).
    # Sirf timeout_add(16) har callback ke baad dobara arm hota tha,
    # is liye asal period 16ms + draw time ban jata tha (stutter).
    # Timeout ab sirf fallback hai jab tick ruk jaye (Xvfb/shell mein
    # kabhi tick nahi chalta tha); tick chal raha ho to woh step
    # skip kar deta hai, double draw nahi hota.
    popup.add_tick_callback(step)
    def _fallback():
        if finished['v']:return False
        if time.monotonic()-state['last_step']>0.024:
            return step(popup,None)
        return True
    GLib.timeout_add(16,_fallback)
    GLib.timeout_add(duration_ms+1200,finish)
    return True

def _tstate(win):
    state=_transitions.get(id(win))
    if state is None:
        state={'win':win,'busy':False,'opening':False,'opened':False,
               'iconified':False,'normal':None,'closing':False,
               'origin':None,'popup':False,'popup_direction':'up',
               'suppress_open':False,'open_anim':True,'gen':0}
        _transitions[id(win)]=state
    return state

def transition_closing(win):
    state=_transitions.get(id(win))
    return bool(state and state['closing'])

def _show_again(win,rect=None):
    if rect:win.move(rect[0],rect[1]);win.resize(rect[2],rect[3])
    _reveal_after_open(win)
    win.show();win.queue_resize();win.queue_draw();win.present()

def _reveal_now(win,state):
    """Deiconify restore: genie/conceal se alag, foran asal reveal.

    Build 165: peek restore par genie ghost adhoora atka, Writer
    ~45% opacity par reh gaya (restored white 0.006, 6s poll ke
    baad bhi).  Restore par ab koi ghost nahi: flags pehle saaf
    (warna round_edges allocated() shape dobara khaali kar deta
    hai), phir shape+opacity pakka wapas, phir asal window show.
    Peek, click-restore, dock click aur Alt+Tab sab deiconify se
    aate hain, is liye sab ka yehi pakka rasta hai.  Genie sirf
    pehli launch aur minimize-down par rehta hai.
    """
    state['gen']=state.get('gen',0)+1
    state['iconified']=False;state['opened']=True
    state['opening']=False;state['_open_started']=False
    state['busy']=False;state['suppress_open']=False
    _reveal_after_open(win)
    win.show();win.queue_resize();win.queue_draw()
    GLib.idle_add(lambda:(win.queue_resize(),win.queue_draw(),False)[2])
    def _watchdog():
        # Asal haalat check karo, flag par bharosa nahi: window
        # visible hai, iconified nahi, lekin opacity/conceal atka
        # hai to zabardasti reveal.  User ne dobara minimize kiya
        # ho (iconified/hidden) to haath mat lagao.
        if state.get('iconified') or not win.get_visible():
            return False
        try:opacity=win.get_opacity()
        except Exception:opacity=1
        if opacity<0.99 or getattr(win,'_sadique_concealed',False):
            _reveal_after_open(win);win.show();win.queue_draw()
        return False
    GLib.timeout_add(350,_watchdog)
    GLib.timeout_add(1000,_watchdog)

def _popup_offset_rect(rect,direction,max_bottom=None):
    """Popup first/last frame: scale 0.94, shifted 18px towards the
    edge it comes from (dock popups start 18px low, command bar
    18px high), centred horizontally on the final rect.  max_bottom
    ho to slide frame ka bottom us se neechay kabhi nahi jata
    (taskbar se gap slide ke darmiyan bhi barqarar, run 207)."""
    w,h=round(rect[2]*.94),round(rect[3]*.94)
    drop=-ref_px(18) if direction=='down' else ref_px(18)
    y=rect[1]+(rect[3]-h)//2+drop
    if max_bottom is not None:
        y=min(y,max_bottom-h)
    return (rect[0]+(rect[2]-w)//2,y,w,h)

def _open_transition(win,attempt=0):
    state=_tstate(win)
    # Double-start guard: on_map, animate_open and a restore map can
    # all fire for one launch; only the first may start the ghost,
    # retries of that same start carry attempt>0.
    if state['busy']:return False
    if not win.get_visible():
        # Window retry ke darmiyan hide/iconify ho gayi (peek
        # restore ke baad foran dobara minimize): opening atka na
        # rahe, warna agli restore par window concealed ghayb
        # reh jati hai (build 142 peek-restore khaali desktop).
        if attempt>0 or state.get('opening'):
            # Conceal barqarar rakho (restore map par flash na ho),
            # sirf atke huway flags saaf karo taake agli map par
            # genie dobara chal sakay.
            state['opening']=False;state['_open_started']=False
            state['iconified']=True
        return False
    if attempt==0 and state.get('_open_started'):return False
    state['_open_started']=True
    if not _motion_on():
        state['opening']=False;state['_open_started']=False
        _reveal_after_open(win);return False
    # Asal window poori tarah chhupi rahe jab tak ghost khatam na ho:
    # sirf opacity 0 par picom blur/shadow ka full-size rectangle
    # flash karta tha aur app double open feel hoti thi.
    _conceal_for_open(win)
    # Allocation-stability guard (run 223 Launcher/installer thin
    # strip): at first map the WM may not have applied the default/
    # locked size yet, so win.get_size() can still be the transient
    # requisition (search strip only). Snapshotting/shaping that
    # size froze the strip forever. Wait until the allocation is
    # stable across two polls (and matches the panel's expected
    # size when place_panel locked one) before taking the snapshot.
    expected=getattr(win,'_sadique_expected_size',None)
    if expected:
        ew,eh=expected
        cw,ch=win.get_size()
        if abs(cw-ew)>2 or abs(ch-eh)>2:
            try:win.resize(ew,eh)
            except Exception:pass
            if attempt<30:
                GLib.timeout_add(40,lambda:_open_transition(win,attempt+1))
            else:
                state['opening']=False;state['_open_started']=False
                _reveal_after_open(win);win.queue_draw()
            return False
    size_now=win.get_size()
    if state.get('_last_size')!=size_now:
        state['_last_size']=size_now;state['_stable_polls']=0
        if attempt<30:
            GLib.timeout_add(40,lambda:_open_transition(win,attempt+1))
            return False
    else:
        state['_stable_polls']=state.get('_stable_polls',0)+1
    final=_win_rect(win)
    # Offscreen draw snapshot: shape-empty window ka backing store
    # paint nahi hota, lekin widget tree draw ho jata hai.  Content
    # check bare-glass/wallpaper ghost ko rokta hai.
    pixbuf=_snapshot_draw(win) if final[2]>=60 and final[3]>=60 else None
    if pixbuf is None:
        pixbuf=_snapshot(win) if final[2]>=60 and final[3]>=60 else None
        if pixbuf is not None and not _snapshot_has_content(pixbuf):
            pixbuf=None
    if pixbuf is None:
        # Content has not painted yet.  The real window stays
        # shape-empty concealed -- never shown full-size first --
        # while we retry; only a content snapshot may ghost.
        # Retry khatam ho to aik hi dafa reveal (hard pop), lekin
        # wallpaper genie ke baad doosra pop kabhi nahi. 30 tries
        # (~1.2s): VM mein page paint/WM settle aksar 640ms se bara
        # hota hai, aur adhoora snapshot wallpaper-inside frame tha.
        if attempt<30:
            GLib.timeout_add(40,lambda:_open_transition(win,attempt+1))
        else:
            state['opening']=False;state['_open_started']=False
            _reveal_after_open(win);win.queue_draw()
        return False
    origin=state['origin'] or origin_rect()
    state['busy']=True
    gen=state.get('gen',0)
    def done():
        state['busy']=False;state['opening']=False
        state['_open_started']=False
        if gen!=state.get('gen',0):
            # Darmiyan mein deiconify reveal ho gaya: ghost ka
            # done asal window ko dobara na chhere.
            if not state.get('iconified'):_reveal_after_open(win)
            return
        # Purana final rect dobara resize mat karo: ghost ke
        # darmiyan WM/app geometry settle ho chuki hoti hai aur
        # purana rect collapsed size wapas la deta tha (run 207
        # Files/Settings patli patti).  Sirf reveal+show.
        # Fixed panels (expected size locked by place_panel) are the
        # exception: their size is contractual, so re-assert it —
        # a hide/show cycle between snapshot and reveal can
        # otherwise keep the transient strip allocation (run 223).
        expected=getattr(win,'_sadique_expected_size',None)
        if expected and state.get('popup'):
            cw,ch=win.get_size()
            if abs(cw-expected[0])>2 or abs(ch-expected[1])>2:
                try:win.resize(expected[0],expected[1])
                except Exception:pass
        _show_again(win)
    # Snapshot mil gaya: asal window foran hide karo.  Pehle woh ghost
    # ready honay tak mapped rehti thi aur picom us transparent window
    # ke peeche blur karke poora frosted rectangle flash karta tha
    # (popup/open flash).  Ghost ka pehla frame chota/halka hai; agar
    # ghost na chal sakay to done() asal window wapas dikha deta hai.
    # Asal window ghost ka pehla frame paint honay ke baad hide
    # karo (ready callback): pehle hide karne se darmiyan mein
    # khaali/kaala frame ata tha jab ghost abhi opacity 0 tha.
    # Window pehle se concealed (empty shape) hai, is liye ready
    # tak mapped rehne se full-size flash nahi hota.
    if state.get('popup'):
        frm=_popup_offset_rect(final,state.get('popup_direction','up'),state.get('max_bottom'))
        ghost_transition(pixbuf,frm,final,200,0.17,1.0,'out',done,
                         mode='plain',ready=win.hide,hold_ms=60)
    elif final[2]>1150 or final[3]>760:
        frm=_popup_offset_rect(final,'up',None)
        ghost_transition(pixbuf,frm,final,220,0.25,1.0,'out',done,
                         mode='plain',ready=win.hide,hold_ms=60)
    else:
        ghost_transition(pixbuf,origin,final,450,0.15,1.0,'sine-inout',
                         done,mode='lamp-up',ready=win.hide,hold_ms=60)
    return False

def install_transitions(win,origin=None,open_anim=True):
    """Give a window dock-genie open/minimize, shrink close, smooth
    maximize/restore and Alt+F4 close animation.  Safe to call twice."""
    if id(win) in _transitions:
        state=_transitions[id(win)]
        if origin:state['origin']=origin
        state['open_anim']=open_anim
        if open_anim and _motion_on() and not win.get_visible() \
                and not state['opened']:
            _conceal_for_open(win)
        elif not open_anim and not state['busy'] \
                and not state['opening']:
            _reveal_after_open(win)
        return win
    state=_tstate(win);state['origin']=origin;state['open_anim']=open_anim
    if open_anim and _motion_on() and not win.get_visible():
        # Pre-arm concealed (opacity 0 + empty shape) so the very
        # first mapped frame can never be the full window, its
        # picom blur rectangle or its shadow before the ghost.
        _conceal_for_open(win)
    def on_realize(*_):
        # Shape realize par lagao, map se pehle: pehla mapped frame
        # hi ghayb ho, flash ka mauqa hi na mile.
        if state.get('open_anim',True) and _motion_on() \
                and (not state['opened'] or state['iconified']) \
                and not state['busy']:
            _conceal_for_open(win)
        return False
    def on_map(*_):
        # First map = launch; a map after iconify = restore.  Either
        # way the real window starts concealed and only the ghost
        # is seen until the final frame.
        if state.get('suppress_open'):
            _conceal_for_open(win)
            return False
        if state.get('iconified'):
            # Restore map: genie nahi, foran asal reveal (build 165).
            _reveal_now(win,state)
            return False
        if state.get('open_anim',True) and \
                (not state['opened'] or state['iconified']) and \
                not state['busy'] and not state['opening']:
            state['opened']=True;state['iconified']=False
            state['opening']=True;state['_open_started']=False
            if _motion_on():
                _conceal_for_open(win)
                GLib.timeout_add(30,lambda:_open_transition(win))
                # Watchdog: genie/retry kahin bhi atak jaye to window
                # concealed ghayb na rahe.  Retry zyada se zyada
                # 640ms + genie 450ms + hold 60ms hai, 1600ms us se
                # oopar hai, chalta genie disturb nahi hoga.
                def _open_watchdog(tries=0):
                    # Build 143: purana watchdog aik hi dafa chalta tha
                    # aur busy/hidden milne par chup chaap khatam ho
                    # jata tha -- genie atka ho to window khaali shape
                    # ke saath hamesha ghayb.  Ab dobara check karo;
                    # asal genie zyada se zyada retry 640ms + ghost
                    # 450ms + hold 60ms hai, is liye 1400+500+500ms
                    # ke baad bhi opening ho to zabardasti reveal.
                    # (Build 145: 3.2s wala force tour ke dobara
                    # click se haar gaya tha.)
                    if not state.get('opening'):
                        return False
                    if tries>=2:
                        if state.get('iconified') \
                                and not win.get_visible():
                            # User ne khud dobara minimize kiya hai:
                            # zabardasti wapas mat lao, concealed hi
                            # rakho taake agli restore genie chalaye.
                            state['opening']=False
                            state['_open_started']=False
                            return False
                        state['opening']=False;state['busy']=False
                        state['_open_started']=False
                        _reveal_after_open(win)
                        win.show();win.queue_draw();win.present()
                        return False
                    if not state.get('busy') and win.get_visible():
                        state['opening']=False
                        state['_open_started']=False
                        _reveal_after_open(win)
                        win.queue_draw();win.present()
                        return False
                    GLib.timeout_add(500,lambda:_open_watchdog(tries+1))
                    return False
                # 2600ms: snapshot retries now run up to ~1.2s
                # (allocation stability + slow page paint in VM)
                # plus the 450ms genie; the first watchdog must not
                # reveal mid-retry and freeze the transient size.
                GLib.timeout_add(2600,_open_watchdog)
            else:
                state['opening']=False
                _reveal_after_open(win)
        elif not state['busy'] and not state['opening']:
            # Safety: jo window open-anim mein nahi, woh concealed
            # shape ke saath kabhi atki na rahe.
            _reveal_after_open(win)
        return False
    def on_state(_win,event):
        # WM maximize/restore (Alt+F10) par content area dobara
        # allocate+paint karo: Writer/Store maximized mein sirf
        # header reh jata tha, baqi wallpaper (run 207).  Idle par
        # bhi, taake WM ki final geometry ke baad repaint ho.
        if event.changed_mask & (Gdk.WindowState.MAXIMIZED
                                 | Gdk.WindowState.FULLSCREEN):
            win.queue_resize();win.queue_draw()
            GLib.idle_add(lambda:(win.queue_resize(),
                                  win.queue_draw(),False)[2])
            GLib.timeout_add(120,lambda:(win.queue_resize(),
                                         win.queue_draw(),False)[2])
            GLib.timeout_add(400,lambda:(win.queue_resize(),
                                         win.queue_draw(),False)[2])
        mask=Gdk.WindowState.ICONIFIED
        if event.new_window_state & mask:
            # Iconify par conceal NAHI: concealed shape/opacity hi
            # restore par atakta tha (build 165).  Window WM ke
            # paas iconified hai, screen par hai hi nahi.
            state['iconified']=True
        elif state.get('iconified'):
            # Deiconify: Openbox map event bheje ya na bheje, yahan
            # se foran asal reveal.  Genie ghost restore par nahi
            # chalta, is liye adhoora ghost/opacity mumkin nahi.
            _reveal_now(win,state)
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
    def on_unmap(*_):
        # A plain hide (not ghost/minimize/maximize, which hide while
        # busy) re-arms the open transition, so a reused popup window
        # animates on its next show instead of appearing full-size.
        if state.get('iconified'):
            # Iconify ka unmap hai: opened/conceal mat chhero,
            # warna restore genie+conceal mein phans jata hai.
            return False
        if not state['busy'] and not state['opening'] and not state['closing']:
            state['opened']=False;state['_open_started']=False
            if state.get('open_anim',True) and _motion_on():
                _conceal_for_open(win)
        return False
    win.connect('realize',on_realize)
    win.connect('map',on_map)
    win.connect('unmap',on_unmap)
    win.connect('window-state-event',on_state)
    win.connect('configure-event',on_configure)
    win.connect('delete-event',on_delete)
    win.connect('destroy',lambda *_:_transitions.pop(id(win),None))
    return win

def animate_open(win,duration_ms=450):
    """Arm the open transition (call before show_all()).  Genie open
    is 450ms and popup open 200ms per the approved spec; the
    duration argument is kept only for caller compatibility."""
    install_transitions(win)
    if _motion_on() and not win.get_visible():
        _conceal_for_open(win)
    return _motion_on()

def animate_minimize(win):
    state=_tstate(win)
    if state['busy'] or state['opening']:return
    if not _motion_on() or not win.get_visible():
        win.iconify();return
    rect=_win_rect(win);state['normal']=rect
    pixbuf=_snapshot(win)
    if pixbuf is None:
        win.iconify();return
    state['busy']=True
    gen=state.get('gen',0)
    def done():
        state['busy']=False
        if gen!=state.get('gen',0):
            # Genie ke darmiyan deiconify reveal ho gaya: window
            # ko dobara iconify mat karo.
            if not state.get('iconified'):_reveal_after_open(win)
            return
        state['iconified']=True
        win.iconify()
        # Iconify on a hidden window is a no-op in some WMs; if it did not
        # take, show at zero opacity and iconify for real so the dock can
        # restore it later.  suppress_open stops that artificial map
        # from starting a second (restore) transition.
        def check():
            if win.get_visible():
                state['suppress_open']=True
                _conceal_for_open(win);win.show();win.iconify()
                def restore_opacity():
                    state['suppress_open']=False
                    # Concealed hi rakho: restore par genie chalega
                    # aur done() reveal karega.  Opacity 1 karne se
                    # restore map par full window flash hota tha.
                    if not _motion_on():_reveal_after_open(win)
                    return False
                GLib.timeout_add(120,restore_opacity)
            return False
        GLib.timeout_add(60,check)
    # Exact reverse of the genie open: same 450ms, same easing, same
    # funnel geometry driven the other way into the dock icon.
    ghost_transition(pixbuf,rect,state['origin'] or origin_rect(),
                     450,1.0,0.15,'sine-inout',done,mode='lamp-down',
                     ready=win.hide,hold_ms=0)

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
        state['busy']=False;state['closing']=False
        _reveal_after_open(win)
        win.destroy();return True
    state['busy']=True
    if state.get('popup'):
        # Popup close is the exact reverse of popup open: 200ms back
        # to scale 0.94 / +18px / 17% opacity.
        target=_popup_offset_rect(rect,state.get('popup_direction','up'),state.get('max_bottom'))
        ghost_transition(pixbuf,rect,target,200,1.0,0.17,'in',
                         lambda:win.destroy(),mode='plain',
                         ready=win.hide,hold_ms=0)
        return True
    # Close is the exact reverse of the genie open: 450ms funnel
    # back into the dock icon (approved preview), not a shrink fade.
    ghost_transition(pixbuf,rect,state['origin'] or origin_rect(),
                     450,1.0,0.15,'sine-inout',
                     lambda:win.destroy(),mode='lamp-down',ready=win.hide,
                     hold_ms=0)
    return True

# Shell dock ki jagah yahan batata hai (glass height + bottom margin,
# px): maximized window dock ke oopar rukti hai, dock neeche rehta hai,
# beech mein wallpaper strip nahi banti.  0 = sirf WM workarea.
dock_bottom_reserve=0

def animate_toggle_maximize(win):
    state=_tstate(win)
    if state['busy'] or state['opening']:return
    if not _motion_on() or not win.get_visible():
        win.unmaximize() if win.is_maximized() else win.maximize();return
    rect=_win_rect(win);pixbuf=_snapshot(win)
    if pixbuf is None:
        win.unmaximize() if win.is_maximized() else win.maximize();return
    monitor=Gdk.Display.get_default().get_monitor(0)
    # Workarea, not full geometry: the dock's strut keeps the
    # maximized window above the dock, and the ghost target must be
    # that same rect or a strip of repainting window shows beside it.
    work=monitor.get_workarea() if hasattr(monitor,'get_workarea') else monitor.get_geometry()
    geom=monitor.get_geometry()
    # Dock-safe fallback: never let a maximized window paint underneath the fixed taskbar.
    try:
        reserve=globals().get('dock_bottom_reserve',dock_bottom_reserve)
        if reserve:
            bottom=min(work.y+work.height,geom.y+geom.height-reserve)
            work=Gdk.Rectangle()
            work.x,work.y,work.width,work.height=geom.x,geom.y,geom.width,max(80,bottom-geom.y)
    except Exception:
        pass
    if dock_bottom_reserve:
        # Workarea kabhi strut se pehle ka hota hai (dock autohide par
        # strut utar jata hai): ghost target aur asal maximized rect
        # dono dock ke oopar bandho, warna ghost ke baad strip dikhti
        # thi.  Dock reveal par window ke neeche wali jagah par aata hai.
        bottom=min(work.y+work.height,geom.y+geom.height-dock_bottom_reserve)
        try:
            reserved=Gdk.Rectangle()
            reserved.x,reserved.y=geom.x,geom.y
            reserved.width=geom.width
            reserved.height=max(80,bottom-geom.y)
            work=reserved
        except Exception:
            pass
    # is_maximized() WM se lag karta hai: maximize ke foran baad
    # restore dabao to False milta tha aur restore dobara maximize
    # ban jata tha.  Apni flag hi sach hai.
    if state.get('maximized',win.is_maximized()):
        state['maximized']=False
        target=state['normal']
        if not target:
            w,h=round(work.width*.8),round(work.height*.8)
            target=(work.x+(work.width-w)//2,work.y+(work.height-h)//2,w,h)
        # Clamp the restore rect inside the workarea (dock-safe).
        tw=min(target[2],work.width);th=min(target[3],work.height)
        target=(max(work.x,min(target[0],work.x+work.width-tw)),
                max(work.y,min(target[1],work.y+work.height-th)),tw,th)
        def done():
            # busy restore settle honay tak rakho: warna configure
            # events normal rect ko maximized/target se overwrite kar
            # dete thay aur restore 0,0 par chala jata tha.
            # Pehle show, phir unmaximize: hidden window par
            # unmaximize WM ignore kar deta tha aur restore hota
            # hi nahi tha (maximize se chota transition gayab).
            _show_again(win,target);win.unmaximize()
            win.move(target[0],target[1]);win.resize(target[2],target[3])
            win.queue_draw()
            # WM unmaximize apni yaad wali geometry async lagata hai
            # aur hamari move ko overwrite kar deta tha (restore 0,0).
            # Settle par target dobara lagao.
            def reapply():
                if not state.get('maximized'):
                    win.move(target[0],target[1])
                    win.resize(target[2],target[3])
                win.queue_draw();return False
            GLib.timeout_add(80,reapply)
            GLib.timeout_add(200,reapply)
            def settle():
                reapply();state['busy']=False;return False
            GLib.timeout_add(320,settle)
            GLib.timeout_add(700,lambda:(reapply() if not state.get('maximized') else False))
    else:
        state['maximized']=True
        state['normal']=rect
        target=(work.x,work.y,work.width,work.height)
        def done():
            _show_again(win,target);win.maximize()
            win.queue_resize();win.queue_draw()
            GLib.idle_add(lambda:(win.queue_resize(),
                                  win.queue_draw(),False)[2])
            def settle():
                state['busy']=False;win.queue_draw();return False
            GLib.timeout_add(240,settle)
            GLib.timeout_add(700,lambda:(win.queue_draw(),False)[1] if state.get('maximized') else False)
    state['busy']=True
    # 320ms ease-in-out both ways (restore is the reverse), final
    # ghost frame held 180ms while the real window repaints under it
    # so no white/black strip is exposed.
    ghost_transition(pixbuf,rect,target,320,1.0,1.0,'inout',done,
                     mode='plain',ready=win.hide,hold_ms=180)

def popup_transition(win,origin=None,direction='up',max_bottom=None):
    """Popup slide+fade: direction='up' rises from the dock (Launcher,
    Control Center), direction='down' drops from the top (Command Bar).
    Open is 200ms from 17% opacity / scale 0.94 / +18px; close
    reverses the same slide via popup_close."""
    install_transitions(win,origin=origin)
    state=_tstate(win);state['popup']=True;state['popup_direction']=direction
    state['max_bottom']=max_bottom
    if _motion_on() and not win.get_visible() and not state['opened']:
        _conceal_for_open(win)
    return win

def popup_close(win):
    state=_tstate(win)
    if state['busy']:
        # Open transition ke darmiyan close manga gaya: pehle yeh
        # return kar deta tha aur popup khula reh jata tha.  Ab
        # busy khatam hotay hi close chalega (zyada se zyada ~1s).
        if not state.get('close_queued'):
            state['close_queued']=True
            tries=[0]
            def retry():
                tries[0]+=1
                if not win.get_visible():
                    state['close_queued']=False;return False
                if state['busy'] and tries[0]<20:return True
                state['close_queued']=False
                popup_close(win);return False
            GLib.timeout_add(50,retry)
        return
    if not _motion_on() or not win.get_visible():
        win.destroy();return
    rect=_win_rect(win);pixbuf=_snapshot(win)
    if pixbuf is None:
        win.destroy();return
    # Exact reverse of popup open: 200ms back to scale 0.94, +18px
    # towards its edge, ending at the same 17% opacity it began at.
    target=_popup_offset_rect(rect,state.get('popup_direction','up'))
    state['busy']=True;state['closing']=True
    ghost_transition(pixbuf,rect,target,200,1.0,0.17,'in',
                     lambda:win.destroy(),mode='plain',ready=win.hide,
                     hold_ms=0)

def static_ghost(pixbuf,rect,opacity=0.30):
    """Show-desktop peek ka ghost fallback (compositor na ho to).

    _NET_WM_WINDOW_OPACITY bina compositor ke kuch nahi karta, is liye
    peek par asal window iconify karke us ka snapshot ghost 30% par
    blurred wallpaper backdrop ke oopar dikhaya jata hai: window ka
    halka ghost nazar ata hai, kaala rectangle nahi.  Caller destroy
    karta hai jab peek khatam ho.
    """
    if pixbuf is None:return None
    x,y,w,h=(int(v) for v in rect)
    popup=Gtk.Window(type=Gtk.WindowType.POPUP,decorated=False,
                     resizable=False,name='sadiqueGhost')
    popup.set_accept_focus(False);popup.set_keep_above(True)
    popup.set_wmclass('sadique-ghost','sadique-ghost')
    popup.set_skip_taskbar_hint(True);popup.set_skip_pager_hint(True)
    popup.set_app_paintable(True)
    try:
        popup.override_background_color(Gtk.StateFlags.NORMAL,Gdk.RGBA(0,0,0,0))
    except (AttributeError,TypeError):
        pass
    screen=popup.get_screen()
    visual=screen.get_rgba_visual() if screen else None
    if visual is not None and screen.is_composited():
        popup.set_visual(visual)
    radius=min(token_px('radius_window'),w//2,h//2)
    scaled=pixbuf.scale_simple(w,h,GdkPixbuf.InterpType.BILINEAR) \
        if (pixbuf.get_width(),pixbuf.get_height())!=(w,h) else pixbuf
    surface=Gdk.cairo_surface_create_from_pixbuf(scaled,1,None)
    def draw(_widget,cr):
        cr.save();cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0,0,0,0);cr.paint();cr.restore()
        # Rounded rim clip: snapshot ke kaale square corners na ayen.
        cr.save();_rounded_rect_path(cr,0,0,w,h,radius);cr.clip()
        # Asal desktop (sharp wallpaper, screen-aligned) ke oopar
        # snapshot 30% par: window ka ghost nazar ata hai.  Pehle
        # blurred backdrop paint hota tha, woh grey slab ban jata tha
        # aur window dhundli ho jati thi (run 131).  Compositor ho to
        # kuch paint nahi: asal desktop khud peeche hai.
        if not _is_composited():
            _paint_wallpaper_aligned(cr,x,y,w,h)
        # Gradient alpha mask: titlebar/chrome zyada saaf, safed page
        # halka -- poori window ka ghost lagta hai, grey slab nahi.
        # Uniform 30% par safed page kaala wallpaper par grey
        # rectangle ban jata tha (run 134).
        base=max(0.0,min(1.0,opacity))
        mask=cairo.LinearGradient(0,0,0,h)
        mask.add_color_stop_rgba(0,1,1,1,min(1.0,base*1.7))
        mask.add_color_stop_rgba(min(1.0,64/max(1,h)),1,1,1,base*0.8)
        mask.add_color_stop_rgba(1,1,1,1,base*0.22)
        cr.set_source_surface(surface,0,0)
        cr.mask(mask)
        # Koi tint/rim nahi (user correction 2026-12-27): woh
        # ghost ke oopar glass frame/kinara ban jata tha.  Sirf
        # desktop snapshot + 30% ghost.
        cr.restore()
        return False
    popup.connect('draw',draw)
    popup.move(x,y);popup.resize(w,h);popup.set_size_request(w,h)
    popup.realize()
    # Peek ghost bhi click-through: corner click hotspot tak jana
    # chahiye, ghost par nahi rukna chahiye.
    if popup.get_window() is not None:
        popup.get_window().input_shape_combine_region(cairo.Region(),0,0)
    gdk=popup.get_window()
    if gdk is not None and not (visual is not None and screen.is_composited()):
        shape=cairo.Region(cairo.RectangleInt(0,radius,w,h-2*radius))
        for yy in range(radius):
            inset=round(radius-math.sqrt(max(0,radius**2-(radius-1-yy)**2)))
            for v in (yy,h-yy-1):
                shape.union(cairo.RectangleInt(inset,v,w-inset*2,1))
        gdk.shape_combine_region(shape,0,0)
    popup.show_all();popup.queue_draw()
    return popup

def peek_overlay(bg_pixbuf,ghosts,rect,opacity=0.30,click_through=True,exclude=None):
    """Show-desktop peek ka saada overlay (build 144 redesign).

    Asal windows ko bilkul haath nahi lagta: na iconify, na
    opacity, na khaali shape.  Oopar aik fullscreen click-through
    overlay aata hai jo desktop (wallpaper+branding snapshot)
    paint karke har window ka 30% ghost dikhata hai.  Peek khatam
    = overlay destroy, windows waisi ki waisi neeche maujood --
    restore fail ho hi nahi sakta (build 142/143/144 mein
    iconify+genie-conceal restore teen dafa atka tha).
    ghosts: [(pixbuf,(x,y,w,h)), ...] neeche se oopar ki tartib.
    Caller destroy karta hai.

    Minimize-all bhi yahi overlay hai (build 146): caller
    _sadique_set_cover(bg_alpha,ghost_mult) se crossfade chalata
    hai -- bg_alpha 0->1 desktop snapshot windows ke oopar
    aata hai, ghost_mult beech mein ubhar kar 0 ho jata hai.
    Restore usi ka reverse hai, phir destroy.  Windows kabhi
    iconify/conceal nahi hotin, is liye restore atakta hi nahi.
    click_through=False par overlay click leta hai (minimize
    haalat mein desktop click = restore)."""
    x,y,w,h=(int(v) for v in rect)
    popup=Gtk.Window(type=Gtk.WindowType.POPUP,decorated=False,
                     resizable=False,name='sadiquePeek')
    popup.set_accept_focus(False);popup.set_keep_above(True)
    popup.set_wmclass('sadique-peek','sadique-peek')
    popup.set_skip_taskbar_hint(True);popup.set_skip_pager_hint(True)
    popup.set_app_paintable(True)
    screen=popup.get_screen()
    visual=screen.get_rgba_visual() if screen else None
    if visual is not None and screen.is_composited():
        popup.set_visual(visual)
    prepared=[]
    for pix,(gx,gy,gw,gh) in ghosts:
        if pix is None or gw<8 or gh<8:continue
        scaled=pix.scale_simple(gw,gh,GdkPixbuf.InterpType.BILINEAR) \
            if (pix.get_width(),pix.get_height())!=(gw,gh) else pix
        prepared.append((Gdk.cairo_surface_create_from_pixbuf(scaled,1,None),
                         gx-x,gy-y,gw,gh))
    bg=None
    if bg_pixbuf is not None:
        scaled=bg_pixbuf.scale_simple(w,h,GdkPixbuf.InterpType.BILINEAR) \
            if (bg_pixbuf.get_width(),bg_pixbuf.get_height())!=(w,h) else bg_pixbuf
        bg=Gdk.cairo_surface_create_from_pixbuf(scaled,1,None)
    cover={'bg':1.0,'ghost':1.0}
    def draw(_widget,cr):
        # Desktop snapshot pehle; na mile to sharp wallpaper aligned.
        # Cover alpha crossfade ke liye hai: bg_alpha<1 par asal
        # windows neeche se dikhti hain, koi kaala frame nahi.
        if cover['bg']>0:
            cr.save();cr.push_group()
            if bg is not None:
                cr.set_operator(cairo.OPERATOR_SOURCE)
                cr.set_source_surface(bg,0,0);cr.paint()
            elif not _paint_wallpaper_aligned(cr,x,y,w,h):
                cr.set_operator(cairo.OPERATOR_SOURCE)
                cr.set_source_rgb(0.03,0.05,0.16);cr.paint()
            cr.pop_group_to_source()
            cr.paint_with_alpha(max(0.0,min(1.0,cover['bg'])))
            cr.restore()
        base=max(0.0,min(1.0,opacity))*max(0.0,min(1.0,cover['ghost']))
        for surface,gx,gy,gw,gh in (prepared if base>0 else []):
            # Maximized/fullscreen ghost ke kinare gol nahi:
            # screen ke chaaron taraf rounded frame banta tha.
            radius=0 if gw>=w-2 else \
                min(token_px('radius_window'),gw//2,gh//2)
            cr.save();_rounded_rect_path(cr,gx,gy,gw,gh,radius);cr.clip()
            mask=cairo.LinearGradient(0,gy,0,gy+gh)
            # Top par sharp kinara/dark patti nahi (user 2026-12-27):
            # ghost oopar se fade-in hota hai, pehle 64px mein ahista
            # ubharta hai -- maximized window ka titlebar ghost mein
            # nahi hota, is liye sakht horizontal line banti thi.
            mask.add_color_stop_rgba(0,1,1,1,0.0)
            mask.add_color_stop_rgba(min(1.0,64/max(1,gh)),1,1,1,base*0.8)
            mask.add_color_stop_rgba(1,1,1,1,base*0.22)
            cr.save();cr.translate(gx,gy)
            cr.set_source_surface(surface,0,0)
            cr.restore();cr.mask(mask)
            # Koi tint/rim nahi (user correction 2026-12-27):
            # glass frame/kinara nazar ata tha.  Sirf snapshot
            # + 30% ghost.
            cr.restore()
        return False
    popup.connect('draw',draw)
    def _set_cover(bg_alpha,ghost_mult):
        cover['bg']=bg_alpha;cover['ghost']=ghost_mult
        popup.queue_draw()
    popup._sadique_set_cover=_set_cover
    popup.move(x,y);popup.resize(w,h);popup.set_size_request(w,h)
    popup.realize()
    if popup.get_window() is not None:
        if exclude is not None:
            # Dock wali patti overlay ki shape se bahir: override-
            # redirect overlay managed dock se hamesha oopar rehta
            # hai, raise_() dock ko oopar nahi la sakta (build 148,
            # local Xvfb proof).  Shape se bahir karna stacking
            # race hi khatam kar deta hai: dock asal mein dikhta
            # aur click bhi leta hai.
            ex,ey,ew,eh=(int(v) for v in exclude)
            region=cairo.Region(cairo.RectangleInt(0,0,w,h))
            region.subtract(cairo.RectangleInt(ex-x,ey-y,ew,eh))
            popup.get_window().shape_combine_region(region,0,0)
        if click_through:
            # Click-through: corner click/leave hotspot tak jaye.
            popup.get_window().input_shape_combine_region(cairo.Region(),0,0)
        popup.get_window().set_override_redirect(True)
    popup.show_all();popup.queue_draw()
    if exclude is not None and popup.get_window() is not None:
        # Map ke baad shape dobara: compositor/WM map par shape
        # reset kar de to overlay dock par paint kar deta tha.
        ex,ey,ew,eh=(int(v) for v in exclude)
        region=cairo.Region(cairo.RectangleInt(0,0,w,h))
        region.subtract(cairo.RectangleInt(ex-x,ey-y,ew,eh))
        popup.get_window().shape_combine_region(region,0,0)
    return popup

def desktop_strip(bg_pixbuf,full_rect,strip_rect):
    """Dock patti ke peeche desktop snapshot strip.

    Overlay shape dock patti se bahir hai taake asal dock dikhe
    aur click le; lekin patti ke peeche maximized app safed
    rectangle ban jata tha.  Yeh DESKTOP-type strip app ke oopar
    aur dock ke neeche desktop paint karti hai.  Caller destroy
    karta hai, overlay ke saath hi."""
    x,y,w,h=(int(v) for v in full_rect)
    sx,sy,sw,sh=(int(v) for v in strip_rect)
    win=Gtk.Window(type=Gtk.WindowType.TOPLEVEL,decorated=False,
                   resizable=False,name='sadiqueDockStrip')
    win.set_type_hint(Gdk.WindowTypeHint.DOCK)
    win.set_wmclass('sadique-peek','sadique-peek')  # picom: no blur/shadow
    win.set_accept_focus(False);win.set_keep_above(True)
    win.set_skip_taskbar_hint(True);win.set_skip_pager_hint(True)
    win.set_app_paintable(True)
    surface=None
    if bg_pixbuf is not None:
        scaled=bg_pixbuf.scale_simple(w,h,GdkPixbuf.InterpType.BILINEAR) \
            if (bg_pixbuf.get_width(),bg_pixbuf.get_height())!=(w,h) else bg_pixbuf
        surface=Gdk.cairo_surface_create_from_pixbuf(scaled,1,None)
    def draw(_widget,cr):
        if surface is not None:
            cr.set_operator(cairo.OPERATOR_SOURCE)
            cr.set_source_surface(surface,x-sx,y-sy);cr.paint()
        elif not _paint_wallpaper_aligned(cr,sx,sy,sw,sh):
            cr.set_operator(cairo.OPERATOR_SOURCE)
            cr.set_source_rgb(0.03,0.05,0.16);cr.paint()
        return False
    win.connect('draw',draw)
    win.move(sx,sy);win.resize(sw,sh);win.set_size_request(sw,sh)
    win.show_all();win.queue_draw()
    return win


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
    # Apni class: picom is par shadow nahi lagata (shaped window ke
    # peeche rectangular shadow black rectangle lagta tha).
    dialog.set_wmclass('sadique-dialog','sadique-dialog')
    if parent is not None:
        dialog.set_transient_for(parent)
        dialog.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
    else:
        dialog.set_position(Gtk.WindowPosition.CENTER)
    round_edges(dialog)
    # Dim the parent itself (run 223 double footer, build 224 blur):
    # a separate backdrop POPUP stayed stacked above the dialog and
    # picom blur-background smeared the dialog text until OCR could
    # not read it. Parent opacity dims Back/Review behind the dialog
    # while the dialog window itself stays sharp and bright.
    _parent_opacity=[None]
    if parent is not None and parent.get_visible():
        try:
            _parent_opacity[0]=parent.get_opacity()
            parent.set_opacity(0.38)
        except Exception:
            _parent_opacity[0]=None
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
        # Width label se derive: lamba label katai nahi, chhota
        # label faltu chaura nahi (150..300 ref px clamp).
        _longest=max(len(a[0].replace('_','')) for a in actions)
        button.set_size_request(
            ref_px(max(150,min(300,90+_longest*9))),ref_px(62))
        button.connect('clicked',lambda _b,r=response:answer(r))
        row.add(button)
        buttons[response]=button
    def keys(_widget,event):
        # Enter = default jawab (khatarnak dialog mein default Cancel
        # hai, is liye Enter wahan install/delete nahi karega).
        if event.keyval in (Gdk.KEY_Return,Gdk.KEY_KP_Enter):
            # Tab se koi aur button focus ho to Enter usi ko dabaye
            # (GTK ka asal rawaiya); warna default jawab.
            focus=dialog.get_focus()
            if isinstance(focus,Gtk.Button) and \
                    focus is not buttons.get(default):
                return False
            answer(default);return True
        if event.keyval==Gdk.KEY_Escape:
            answer(default);return True
        # Explicit Alt+mnemonic: GTK mnemonic focus par nirbhar hai,
        # dialog focus na mile to Alt+I kahin nahi jata aur modal
        # dialog installer ko atka deta hai (build 231 dual result
        # timeout shak). Label ke _x se seedha answer karo.
        if event.state & Gdk.ModifierType.MOD1_MASK:
            pressed=chr(event.keyval).lower() if 32<=event.keyval<127 else ''
            for label,response,_kind in actions:
                if '_' in label and pressed==label.split('_',1)[1][:1].lower():
                    answer(response);return True
        return False
    def _dialog_gone(*_):
        if _parent_opacity[0] is not None:
            try:parent.set_opacity(_parent_opacity[0])
            except Exception:pass
            _parent_opacity[0]=None
        if loop.is_running():loop.quit()
    dialog.connect('destroy',_dialog_gone)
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
    dialog.set_keep_above(True)
    # Pehla frame shape/paint se pehle black rectangle ban jata tha:
    # opacity 0 par show karo, shape+paint lag jaye to idle par
    # zahir karo. Modal loop idle ko chalne deta hai.
    dialog.set_opacity(0)
    dialog.show_all();dialog.present()
    def _reveal_dialog():
        dialog.queue_draw()
        dialog.set_opacity(1)
        dialog.present()
        if default in buttons:
            buttons[default].grab_focus()
        return False
    GLib.idle_add(_reveal_dialog)
    # Idle starve ho to dialog invisible modal ban kar installer
    # atka sakta hai; timeout reveal lazmi hai.
    GLib.timeout_add(150,_reveal_dialog)
    if default in buttons:
        buttons[default].grab_focus()
    loop.run()
    return result['response']
