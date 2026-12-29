#!/usr/bin/python3
"""Sadique Browser. WebKit tabs in the Midnight Indigo glass style."""
from pathlib import Path
import json, shutil, subprocess, sys
from urllib.parse import quote_plus
import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, Gdk, GLib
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
try:
    gi.require_version('WebKit2','4.1')
    from gi.repository import WebKit2
except (ValueError,ImportError):
    try:
        gi.require_version('WebKit2','4.0')
        from gi.repository import WebKit2
    except (ValueError,ImportError):
        WebKit2=None
win=Gtk.Window(title='Sadique Browser',name='browserWindow')
rect=Gdk.Display.get_default().get_monitor(0).get_geometry()
def px(n):return ui.px(n,rect.width,rect.height)
def ref_px(n):return ui.ref_px(n,rect.width,rect.height)
ui.place(win,.80,.72,.435,header=68)
EMBOSS=("background:linear-gradient(160deg,rgba(86,138,215,.68),rgba(30,56,125,.78) 48%,rgba(13,26,72,.88));"
        "border:1px solid rgba(155,222,255,.58);"
        "box-shadow:inset 0 2px 0 rgba(230,250,255,.58),inset 0 10px 16px rgba(140,210,255,.18),"
        "inset 0 -10px 16px rgba(0,5,35,.56),0 6px 16px rgba(0,0,0,.46),0 0 12px rgba(0,190,255,.16);")
EMBOSS_HOVER=("background:linear-gradient(160deg,rgba(110,165,240,.78),rgba(40,75,160,.82) 48%,rgba(17,35,92,.90));"
              "border-color:rgba(190,242,255,.82);")
style=Gtk.CssProvider()
style.load_from_data(f"""
#browserWindow {{border:2px solid rgba(170,248,255,.30);border-radius:{ref_px(24)}px;box-shadow:inset 0 2px 0 rgba(240,255,255,.28),inset 0 -2px 0 rgba(200,250,255,.22),inset 2px 0 0 rgba(220,255,255,.22),inset -2px 0 0 rgba(220,255,255,.22),inset 6px 6px 6px rgba(0,235,255,.12),inset -6px 6px 6px rgba(0,235,255,.12),inset 6px -6px 6px rgba(0,235,255,.11),inset -6px -6px 6px rgba(0,235,255,.11),0 0 12px rgba(0,225,255,.15),0 0 4px rgba(190,250,255,.19);}}
#browserWindow headerbar {{box-shadow:inset 0 2px 0 rgba(240,255,255,.30),inset 0 10px 18px rgba(120,210,255,.14),inset 0 -10px 18px rgba(0,5,35,.42);}}
#browserWindow headerbar button.titlebutton {{padding:0;{EMBOSS}}}
#browserWindow headerbar button.titlebutton image {{margin:0;padding:0;}}
#navbtn {{padding:0;border-radius:{ref_px(14)}px;{EMBOSS}}}
#navbtn:hover {{{EMBOSS_HOVER}}}
#navbtn:disabled {{background:linear-gradient(160deg,rgba(70,96,150,.48),rgba(24,38,84,.62));color:#aebfe2;box-shadow:inset 0 1px 0 rgba(210,240,255,.34),inset 0 -8px 14px rgba(0,5,35,.48);}}
#navbtn label, #navbtn image {{margin:0;padding:0;}}
#tab {{padding:0 {px(10)}px;border-radius:{ref_px(14)}px {ref_px(14)}px {ref_px(8)}px {ref_px(8)}px;{EMBOSS}}}
#tab:hover {{{EMBOSS_HOVER}}}
#tabActive {{padding:0 {px(10)}px;border-radius:{ref_px(14)}px {ref_px(14)}px {ref_px(8)}px {ref_px(8)}px;background:linear-gradient(160deg,#35c4ff,#0098ff 44%,#0a72e8);border:1px solid rgba(200,250,255,.82);box-shadow:inset 0 2px 0 rgba(240,254,255,.82),inset 0 12px 20px rgba(170,240,255,.34),inset 0 -12px 20px rgba(0,20,120,.50),0 8px 20px rgba(0,0,0,.44),0 0 18px rgba(0,190,255,.42);color:white;}}
#tab label, #tabActive label {{margin:0;padding:0;font-size:{px(15)}px;}}
#tabClose {{padding:0;border-radius:{ref_px(9)}px;background:transparent;border:1px solid transparent;box-shadow:none;}}
#tabClose:hover {{background:rgba(179,56,104,.75);border-color:#ff8fab;}}
#tabClose label {{margin:0;padding:0;}}
#address {{border-radius:999px;border:1px solid rgba(155,222,255,.50);padding:0 {px(16)}px;background:linear-gradient(160deg,rgba(52,88,160,.52),rgba(8,18,58,.68) 52%,rgba(10,24,72,.80));box-shadow:inset 0 2px 0 rgba(230,250,255,.44),inset 0 10px 18px rgba(120,200,255,.13),inset 0 -10px 18px rgba(0,5,35,.54),0 6px 16px rgba(0,0,0,.42);}}
#address entry {{background:transparent;border:0;box-shadow:none;padding:0;font-size:{px(16)}px;}}
#browserWindow entry placeholder {{color:#d7e6ff;opacity:1;}}
#bookmark {{padding:0 {px(14)}px;border-radius:999px;font-size:{px(14)}px;{EMBOSS}}}
#bookmark:hover {{{EMBOSS_HOVER}}}
#bookmark label, #bookmark image {{margin:0;padding:0;}}
#shortcut {{padding:{px(8)}px {px(10)}px;border-radius:{ref_px(18)}px;{EMBOSS}}}
#shortcut:hover {{{EMBOSS_HOVER}}}
#shortcut label, #shortcut image {{margin:0;padding:0;}}
#ntpSearch {{border-radius:999px;border:1px solid rgba(155,222,255,.55);padding:0 {px(20)}px;background:linear-gradient(160deg,rgba(52,88,160,.55),rgba(8,18,58,.70) 52%,rgba(10,24,72,.82));box-shadow:inset 0 2px 0 rgba(230,250,255,.46),inset 0 12px 20px rgba(120,200,255,.14),inset 0 -12px 20px rgba(0,5,35,.55),0 8px 20px rgba(0,0,0,.44),0 0 14px rgba(0,190,255,.16);}}
#ntpSearch entry {{background:transparent;border:0;box-shadow:none;padding:0;font-size:{px(18)}px;}}
#ntpTitle {{font-size:{px(34)}px;font-weight:bold;color:white;}}
#ntpSub {{font-size:{px(16)}px;color:#c3d6f9;}}
""".encode())
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),style,675)
# Glass family override: outer/header/inner/search from midnight API.
_glass(f'''
#browserWindow {{background-image:{ui.outer_surface()};border:1px solid rgba(69,200,242,{ui.TOKENS['glass_border_alpha']});border-radius:{ref_px(24)}px;box-shadow:inset 0 1px 0 rgba(190,240,255,{ui.TOKENS['glass_highlight_alpha']}),0 0 12px rgba(0,174,255,{ui.TOKENS['glass_glow_alpha']});}}
#browserWindow headerbar {{background-image:{ui.header_surface()};border:0;border-bottom:1px solid rgba(69,200,242,.14);border-radius:{ref_px(24)}px {ref_px(24)}px 0 0;box-shadow:inset 0 1px 0 rgba(190,240,255,{ui.TOKENS['glass_highlight_alpha']});}}
#browserWindow label {{text-shadow:0 1px 3px rgba(0,4,24,.55);}}
#navbtn,#tab,#bookmark,#shortcut,#browserWindow headerbar button.titlebutton {{background-image:{ui.inner_surface()};border:1px solid rgba(140,205,255,.24);box-shadow:inset 0 1px 0 rgba(190,240,255,{ui.TOKENS['glass_highlight_alpha']});}}
#navbtn:hover,#tab:hover,#bookmark:hover,#shortcut:hover {{background-image:{ui.entry_surface()};}}
#tabActive {{background-image:linear-gradient(160deg,#35c4ff,#0098ff 44%,#0a72e8);color:white;}}
#address,#ntpSearch {{background-image:{ui.entry_surface()};border:1px solid rgba(92,140,205,{ui.TOKENS['glass_border_alpha']});box-shadow:inset 0 1px 0 rgba(190,240,255,{ui.TOKENS['glass_highlight_alpha']});}}
#address entry,#ntpSearch entry {{background:transparent;background-image:none;border:0;box-shadow:none;}}
#tabClose {{background:transparent;background-image:none;border:1px solid transparent;box-shadow:none;}}
#muted,.dim-label,label:disabled,#ntpSub {{color:#e6f0ff;}}
#browserWindow.maximized,#browserWindow.fullscreen {{background-color:{ui.maximized_surface()};border:0;border-radius:0;box-shadow:none;}}
#browserWindow.maximized headerbar,#browserWindow.fullscreen headerbar {{border-radius:0;}}
''')
header=Gtk.HeaderBar(show_close_button=True)
header.set_size_request(-1,px(52))
header.pack_start(ui.icon('logo',px(33)))
ui.title(header,'SadiqueOS    │    Browser')
ui.window_controls(header,win)
outer=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,border_width=px(12),spacing=px(10))
win.add(outer)
ui.integrate_header(win,header)

bookmarks_file=Path.home()/'.config/sadique/bookmarks.json'
DEFAULT_BOOKMARKS=[('Google','https://www.google.com/'),('YouTube','https://www.youtube.com/'),
                   ('Wikipedia','https://www.wikipedia.org/'),('GitHub','https://github.com/'),
                   ('BBC','https://www.bbc.com/')]
def load_bookmarks():
    try:
        data=json.loads(bookmarks_file.read_text())
        marks=[(str(t),str(u)) for t,u in data if isinstance(t,str) and isinstance(u,str)]
        return marks or list(DEFAULT_BOOKMARKS)
    except (OSError,ValueError,TypeError):
        return list(DEFAULT_BOOKMARKS)
bookmarks=load_bookmarks()
def save_bookmarks():
    try:
        bookmarks_file.parent.mkdir(parents=True,exist_ok=True)
        bookmarks_file.write_text(json.dumps(bookmarks))
    except OSError:
        pass

def normalize(text):
    text=text.strip()
    if not text:return None
    if text.startswith(('http://','https://','file://','about:')):return text
    if ' ' in text or '.' not in text.split('/')[0]:
        return 'https://www.google.com/search?q='+quote_plus(text)
    return 'https://'+text

tabs=[]          # dicts: button, label, page (stack child), view, uri, title
closed_tabs=[]
session_file=Path.home()/'.config/sadique/browser-session.json'
current=[None]
stack=Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE,transition_duration=120)
tabbar=Gtk.Box(spacing=px(8),valign=Gtk.Align.CENTER)

def square_button(glyph,tooltip,size=54,icon_size=28):
    button=Gtk.Button(name='navbtn',valign=Gtk.Align.CENTER,tooltip_text=tooltip)
    if glyph in ('back','forward','reload'):
        button.add(ui.icon(glyph,ref_px(icon_size)))
    else:
        button.add(ui.symbol(glyph,ref_px(icon_size)))
    button.set_size_request(ref_px(size),ref_px(size))
    return button

back=square_button('back','Back')
forward=square_button('forward','Forward')
reload_btn=square_button('reload','Reload')
home_btn=square_button('go-home','Home')
star=square_button('starred','Bookmark this page')
address_box=Gtk.Box(name='address',spacing=px(10),valign=Gtk.Align.CENTER)
lock_icon=ui.symbol('web-browser',ref_px(22));lock_icon.set_valign(Gtk.Align.CENTER)
address_box.add(lock_icon)
address=Gtk.Entry(placeholder_text='Search or enter address',valign=Gtk.Align.CENTER)
address_box.pack_start(address,True,True,0)
address_box.set_size_request(-1,ref_px(54))
navbar=Gtk.Box(spacing=px(9),valign=Gtk.Align.CENTER)
for widget in (back,forward,reload_btn,home_btn):navbar.add(widget)
navbar.pack_start(address_box,True,True,0)
print_btn=square_button('document-print','Print (Ctrl+P)')
def print_page(*_):
    tab=current[0]
    if tab and tab['view'] is not None and WebKit2 is not None:
        op=WebKit2.PrintOperation.new(tab['view'])
        try:
            op.set_page_setup(ui.print_page_setup())
            op.set_print_settings(ui.print_settings())
        except Exception:
            pass
        op.run_dialog(win)
print_btn.connect('clicked',print_page)
navbar.add(print_btn);navbar.add(star)
bookmark_bar=Gtk.Box(spacing=px(8),valign=Gtk.Align.CENTER)

SHORTCUTS=[('Google','https://www.google.com/','G','#4285f4'),
           ('YouTube','https://www.youtube.com/','▶','#e62117'),
           ('Wikipedia','https://www.wikipedia.org/','W','#5b7db5'),
           ('GitHub','https://github.com/','GH','#7262ff'),
           ('Facebook','https://www.facebook.com/','f','#1877f2'),
           ('WhatsApp','https://web.whatsapp.com/','WA','#12b76a'),
           ('BBC','https://www.bbc.com/','BBC','#b33868'),
           ('Dawn','https://www.dawn.com/','D','#0a72e8')]
def new_tab_page(tab):
    page=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(12),valign=Gtk.Align.CENTER,halign=Gtk.Align.CENTER)
    logo=Gtk.Image.new_from_pixbuf(ui.centered_pix('logo',ref_px(92)))
    logo.set_halign(Gtk.Align.CENTER)
    page.add(logo)
    title=Gtk.Label(label='Sadique Browser',name='ntpTitle',halign=Gtk.Align.CENTER)
    page.add(title)
    sub=Gtk.Label(label='Search the web or pick a shortcut',name='ntpSub',halign=Gtk.Align.CENTER)
    page.add(sub)
    search_box=Gtk.Box(name='ntpSearch',spacing=px(10),halign=Gtk.Align.CENTER)
    search_icon=ui.symbol('system-search',ref_px(24));search_icon.set_valign(Gtk.Align.CENTER)
    search_box.add(search_icon)
    search=Gtk.Entry(placeholder_text='Search the web',valign=Gtk.Align.CENTER)
    search.set_size_request(ref_px(520),ref_px(54))
    search.connect('activate',lambda e:go(tab,normalize(e.get_text())))
    search_box.add(search)
    page.add(search_box)
    grid=Gtk.Grid(row_spacing=px(14),column_spacing=px(14),halign=Gtk.Align.CENTER)
    for i,(name,url,letter,color) in enumerate(SHORTCUTS):
        tile=Gtk.Button(name='shortcut',tooltip_text=url)
        tile.set_size_request(ref_px(146),ref_px(96))
        inner=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(8),valign=Gtk.Align.CENTER,halign=Gtk.Align.CENTER)
        badge=Gtk.Label(halign=Gtk.Align.CENTER)
        badge.set_markup(f'<span size="{px(22)*1024}" weight="bold" foreground="{color}">{letter}</span>')
        inner.add(badge)
        inner.add(Gtk.Label(label=name,halign=Gtk.Align.CENTER))
        tile.add(inner)
        tile.connect('clicked',lambda _b,u=url:go(tab,u))
        grid.attach(tile,i%4,i//4,1,1)
    page.add(grid)
    return page

def refresh_chrome():
    tab=current[0]
    if tab is None:return
    view=tab['view']
    back.set_sensitive(bool(view and view.can_go_back()))
    forward.set_sensitive(bool(view and view.can_go_forward()))
    uri=tab['uri'] or ''
    if not address.has_focus():
        address.set_text('' if uri in ('','about:blank') else uri)
    marked=any(u==uri for _t,u in bookmarks) and bool(uri)
    star.set_tooltip_text('Remove bookmark' if marked else 'Bookmark this page')
    for child in star.get_children():child.destroy()
    star.add(ui.symbol('starred' if marked else 'non-starred',ref_px(28)))
    star.show_all()
    for item in tabs:
        item['button'].set_name('tabActive' if item is tab else 'tab')

def refresh_bookmarks():
    for child in bookmark_bar.get_children():child.destroy()
    for name,url in bookmarks:
        chip=Gtk.Button(name='bookmark',tooltip_text=url,valign=Gtk.Align.CENTER)
        inner=Gtk.Box(spacing=px(7),valign=Gtk.Align.CENTER,halign=Gtk.Align.CENTER)
        inner.add(ui.symbol('web-browser',ref_px(17)))
        inner.add(Gtk.Label(label=name,valign=Gtk.Align.CENTER))
        chip.add(inner)
        chip.set_size_request(-1,ref_px(40))
        chip.connect('clicked',lambda _b,u=url:go(current[0],u))
        bookmark_bar.add(chip)
    bookmark_bar.show_all()

def make_view(tab):
    if WebKit2 is None:return None
    view=WebKit2.WebView()
    settings=view.get_settings()
    settings.set_enable_javascript(True)
    settings.set_enable_media_stream(True)
    settings.set_enable_webaudio(True)
    settings.set_user_agent_with_application_details('SadiqueBrowser','1.0')
    view.connect('notify::title',lambda v,_p:tab_title(tab,v.get_title()))
    view.connect('notify::uri',lambda v,_p:tab_uri(tab,v.get_uri()))
    view.connect('load-changed',lambda *_:refresh_chrome())
    view.connect('create',lambda _v,_a:new_tab())
    view.connect('decide-policy',decide_policy)
    return view

def decide_policy(view,decision,decision_type):
    if decision_type==WebKit2.PolicyDecisionType.NEW_WINDOW_ACTION:
        uri=decision.get_navigation_action().get_request().get_uri()
        new_tab(uri)
        decision.ignore()
        return True
    return False

def tab_title(tab,title):
    if title:
        tab['title']=title
        tab['label'].set_text(title)
        if tab is current[0]:win.set_title(title+' — Sadique Browser')
def tab_uri(tab,uri):
    tab['uri']=uri or ''
    if tab is current[0]:refresh_chrome()

def go(tab,url):
    if tab is None or not url:return
    if tab['view'] is None:
        external=shutil.which('netsurf-gtk') or shutil.which('firefox') or shutil.which('chromium')
        if external:
            subprocess.Popen([external,url])
        else:
            tab['label'].set_text('No web engine installed')
        return
    tab['uri']=url
    tab['view'].load_uri(url)
    if tab['page'] is not tab['view']:
        stack.remove(tab['page'])
        tab['page']=tab['view']
        stack.add_named(tab['view'],tab['id'])
        stack.set_visible_child(tab['view'])
        tab['view'].show_all()
    refresh_chrome()

def select_tab(tab):
    current[0]=tab
    stack.set_visible_child(tab['page'])
    win.set_title((tab['title'] or 'New Tab')+' — Sadique Browser')
    refresh_chrome()

def close_tab(tab):
    if len(tabs)==1:
        ui.animate_close(win);return
    index=tabs.index(tab)
    closed_tabs.insert(0,tab['uri'] or '')
    del closed_tabs[10:]
    tabs.remove(tab)
    tab['button'].destroy()
    stack.remove(tab['page'])
    select_tab(tabs[min(index,len(tabs)-1)])

def new_tab(url=None):
    tab={'id':f'tab{len(tabs)}-{id(object())}','uri':'','title':'New Tab','view':None,'page':None}
    button=Gtk.Button(name='tab',valign=Gtk.Align.CENTER)
    inner=Gtk.Box(spacing=px(8),valign=Gtk.Align.CENTER)
    inner.add(ui.icon('browser',ref_px(22)))
    label=Gtk.Label(label='New Tab',xalign=0,ellipsize=3,valign=Gtk.Align.CENTER)
    label.set_size_request(ref_px(170),-1)
    inner.add(label)
    close=Gtk.Button(name='tabClose',tooltip_text='Close tab',valign=Gtk.Align.CENTER)
    close.add(Gtk.Label(label='×',valign=Gtk.Align.CENTER,halign=Gtk.Align.CENTER))
    close.set_size_request(ref_px(30),ref_px(30))
    close.connect('clicked',lambda _b,t=tab:close_tab(t))
    inner.add(close)
    button.add(inner)
    button.set_size_request(-1,ref_px(50))
    button.connect('clicked',lambda _b,t=tab:select_tab(t))
    tab['button']=button;tab['label']=label
    tab['view']=make_view(tab)
    tab['page']=new_tab_page(tab)
    stack.add_named(tab['page'],tab['id'])
    tabs.append(tab)
    tabbar.pack_start(button,False,False,0)
    tabbar.reorder_child(new_tab_btn,-1)
    tabbar.show_all()
    select_tab(tab)
    if url:go(tab,url)
    return tab['view']

new_tab_btn=Gtk.Button(name='navbtn',tooltip_text='New tab (Ctrl+T)',valign=Gtk.Align.CENTER)
new_tab_btn.add(Gtk.Label(label='+',valign=Gtk.Align.CENTER,halign=Gtk.Align.CENTER))
new_tab_btn.set_size_request(ref_px(50),ref_px(50))
new_tab_btn.connect('clicked',lambda _:new_tab())
tabbar.add(new_tab_btn)

back.connect('clicked',lambda _:current[0]['view'] and current[0]['view'].go_back())
forward.connect('clicked',lambda _:current[0]['view'] and current[0]['view'].go_forward())
reload_btn.connect('clicked',lambda _:current[0]['view'] and current[0]['view'].reload())
def go_home(_=None):
    tab=current[0]
    if tab['page'] is tab['view'] and tab['view'] is not None:
        stack.remove(tab['page'])
        tab['page']=new_tab_page(tab)
        stack.add_named(tab['page'],tab['id'])
    tab['uri']='';tab['title']='New Tab';tab['label'].set_text('New Tab')
    select_tab(tab)
home_btn.connect('clicked',go_home)
address.connect('activate',lambda e:go(current[0],normalize(e.get_text())))
def toggle_bookmark(_):
    tab=current[0];uri=tab['uri']
    if not uri:return
    if any(u==uri for _t,u in bookmarks):
        bookmarks[:] =[(t,u) for t,u in bookmarks if u!=uri]
    else:
        bookmarks.append((tab['title'] or uri,uri))
    save_bookmarks();refresh_bookmarks();refresh_chrome()
star.connect('clicked',toggle_bookmark)

def keys(_win,event):
    ctrl=event.state & Gdk.ModifierType.CONTROL_MASK
    alt=event.state & Gdk.ModifierType.MOD1_MASK
    key=Gdk.keyval_name(event.keyval)
    if ctrl and key=='t':new_tab();return True
    if ctrl and key=='l':address.grab_focus();address.select_region(0,-1);return True
    if ctrl and event.state & Gdk.ModifierType.SHIFT_MASK and key=='t':
        if closed_tabs:new_tab(closed_tabs.pop(0));return True
    if ctrl and key=='w':close_tab(current[0]);return True
    if ctrl and key=='p':print_page();return True
    if (ctrl and key=='r') or key=='F5':
        if current[0]['view']:current[0]['view'].reload()
        return True
    if alt and key=='Left' and current[0]['view']:current[0]['view'].go_back();return True
    if alt and key=='Right' and current[0]['view']:current[0]['view'].go_forward();return True
    return False
win.connect('key-press-event',keys)
def save_session(*_):
    urls=[tab['uri'] for tab in tabs if tab['uri']]
    try:
        session_file.parent.mkdir(parents=True,exist_ok=True)
        session_file.write_text(json.dumps({'urls':urls,'active':tabs.index(current[0]) if current[0] in tabs else 0}))
    except (OSError,TypeError):pass

def restore_session():
    try:
        payload=json.loads(session_file.read_text())
        urls=payload.get('urls',[])[:20]
        active=max(0,min(int(payload.get('active',0)),len(urls)-1)) if urls else 0
        if urls:
            tabbar.remove(new_tab_btn)
            for index,url in enumerate(urls):
                tab=new_tab(normalize(url) if url else None)
                if index==active:select_tab(tab)
            tabbar.add(new_tab_btn)
            tabbar.reorder_child(new_tab_btn,-1)
            tabbar.show_all()
            return
    except (OSError,json.JSONDecodeError,TypeError,ValueError):pass

win.connect('destroy',lambda *_:(save_session(),Gtk.main_quit()))

outer.add(tabbar)
outer.add(navbar)
outer.add(bookmark_bar)
outer.pack_start(stack,True,True,0)
refresh_bookmarks()
if len(sys.argv)>1:
    new_tab(normalize(sys.argv[1]))
else:
    restore_session()
if not tabs:
    new_tab()
GLib.timeout_add_seconds(10,lambda:(save_session(),True)[1])
win.show_all()
if __name__=='__main__':
    Gtk.main()
