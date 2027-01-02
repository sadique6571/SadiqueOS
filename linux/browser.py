#!/usr/bin/python3
"""Sadique Browser. WebKit tabs in the Midnight Indigo glass style."""
from pathlib import Path
import json, shutil, subprocess, sys, time
from urllib.parse import quote_plus, urlparse
import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, Gdk, GLib
import midnight as ui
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
# Rounded rim ke bahir kaala wedge na aaye: RGBA visual + X shape
# baqi apps ki tarah (browser par yeh missing tha, neeche-left corner
# par kaala triangle dikhta tha).
ui.round_edges(win,ref_px(24))
EMBOSS=("background:linear-gradient(160deg,rgba(86,138,215,.68),rgba(30,56,125,.78) 48%,rgba(13,26,72,.88));"
        "border:1px solid rgba(155,222,255,.58);"
        "box-shadow:inset 0 2px 0 rgba(230,250,255,.58),inset 0 10px 16px rgba(140,210,255,.18),"
        "inset 0 -10px 16px rgba(0,5,35,.56),0 6px 16px rgba(0,0,0,.46),0 0 12px rgba(0,190,255,.16);")
EMBOSS_HOVER=("background:linear-gradient(160deg,rgba(110,165,240,.78),rgba(40,75,160,.82) 48%,rgba(17,35,92,.90));"
              "border-color:rgba(190,242,255,.82);")
def confirm(message):
    d=Gtk.MessageDialog(transient_for=win,modal=True,text=message,buttons=Gtk.ButtonsType.OK_CANCEL)
    d.set_default_response(Gtk.ResponseType.CANCEL)
    ok=d.run()==Gtk.ResponseType.OK
    d.destroy()
    return ok
motion_css=('#browserWindow button {transition:background-image 170ms ease-out,border-color 170ms ease-out,box-shadow 170ms ease-out;}'
            if ui.options.get('motion',True) else '')
style=Gtk.CssProvider()
style.load_from_data(f"""
#browserWindow {{border:2px solid rgba(170,248,255,.30);border-radius:{ref_px(24)}px;box-shadow:inset 0 2px 0 rgba(240,255,255,.28),inset 0 -2px 0 rgba(200,250,255,.22),inset 2px 0 0 rgba(220,255,255,.22),inset -2px 0 0 rgba(220,255,255,.22),inset 6px 6px 6px rgba(0,235,255,.12),inset -6px 6px 6px rgba(0,235,255,.12),inset 6px -6px 6px rgba(0,235,255,.11),inset -6px -6px 6px rgba(0,235,255,.11),0 0 12px rgba(0,225,255,.15),0 0 4px rgba(190,250,255,.19);}}
#browserWindow headerbar {{box-shadow:inset 0 2px 0 rgba(240,255,255,.30),inset 0 10px 18px rgba(120,210,255,.14),inset 0 -10px 18px rgba(0,5,35,.42);}}
#browserWindow headerbar button.titlebutton {{padding:0;{EMBOSS}}}
#browserWindow headerbar button.titlebutton image {{margin:0;padding:0;}}
#navbtn {{padding:0;border-radius:{ref_px(10)}px;{EMBOSS}}}
#navbtn:hover {{{EMBOSS_HOVER}}}
#navbtn:disabled {{background:linear-gradient(160deg,rgba(70,96,150,.48),rgba(24,38,84,.62));color:#aebfe2;box-shadow:inset 0 1px 0 rgba(210,240,255,.34),inset 0 -8px 14px rgba(0,5,35,.48);}}
#navbtn label, #navbtn image {{margin:0;padding:0;}}
#tab {{padding:0 {px(8)}px;border-radius:{ref_px(10)}px {ref_px(10)}px {ref_px(6)}px {ref_px(6)}px;{EMBOSS}}}
#tab:hover {{{EMBOSS_HOVER}}}
#tabActive {{padding:0 {px(8)}px;border-radius:{ref_px(10)}px {ref_px(10)}px {ref_px(6)}px {ref_px(6)}px;background-image:{ui.entry_surface()};border:1px solid rgba(140,225,255,.65);border-bottom:2px solid {ui.accent_color()};box-shadow:inset 0 1px 0 rgba(190,240,255,.45),0 4px 14px rgba(0,0,0,.35);color:white;}}
#tab label, #tabActive label {{margin:0;padding:0;font-size:{px(14)}px;}}
#tabClose {{padding:0;border-radius:{ref_px(9)}px;background:transparent;border:1px solid transparent;box-shadow:none;}}
#tabClose:hover {{background:rgba(179,56,104,.75);border-color:#ff8fab;}}
#tabClose label {{margin:0;padding:0;}}
#address {{border-radius:999px;border:1px solid rgba(155,222,255,.50);padding:0 {px(12)}px;background:linear-gradient(160deg,rgba(52,88,160,.52),rgba(8,18,58,.68) 52%,rgba(10,24,72,.80));box-shadow:inset 0 2px 0 rgba(230,250,255,.44),inset 0 10px 18px rgba(120,200,255,.13),inset 0 -10px 18px rgba(0,5,35,.54),0 6px 16px rgba(0,0,0,.42);}}
#address entry {{background:transparent;border:0;box-shadow:none;padding:0;font-size:{px(15)}px;}}
#browserWindow entry placeholder {{color:#ffffff;opacity:1;text-shadow:0 1px 4px rgba(0,4,28,.85);}}
#bookmark {{padding:0 {px(10)}px;border-radius:999px;font-size:{px(13)}px;{EMBOSS}}}
#bookmark:hover {{{EMBOSS_HOVER}}}
#bookmark label, #bookmark image {{margin:0;padding:0;}}
#shortcut {{padding:{px(8)}px {px(10)}px;border-radius:{ref_px(18)}px;{EMBOSS}}}
#shortcut:hover {{{EMBOSS_HOVER}}}
#shortcut label, #shortcut image {{margin:0;padding:0;}}
#ntpSearch {{border-radius:999px;border:1px solid rgba(155,222,255,.55);padding:0 {px(20)}px;background:linear-gradient(160deg,rgba(52,88,160,.55),rgba(8,18,58,.70) 52%,rgba(10,24,72,.82));box-shadow:inset 0 2px 0 rgba(230,250,255,.46),inset 0 12px 20px rgba(120,200,255,.14),inset 0 -12px 20px rgba(0,5,35,.55),0 8px 20px rgba(0,0,0,.44),0 0 14px rgba(0,190,255,.16);}}
#ntpSearch entry {{background:transparent;border:0;box-shadow:none;padding:0;font-size:{px(18)}px;}}
#ntpTitle {{font-size:{px(34)}px;font-weight:bold;color:white;}}
#ntpSub {{font-size:{px(16)}px;color:#c3d6f9;}}
#historyRow {{padding:10px 14px;border-radius:14px;}}
#menuPanel {{padding:8px;}}
#menuItem {{padding:10px 16px;border-radius:12px;}}
#menuItem:hover {{background-image:{ui.entry_surface()};}}
#findBar {{border-radius:14px;border:1px solid rgba(155,222,255,.45);padding:6px 10px;background:linear-gradient(160deg,rgba(43,74,143,.58),rgba(10,20,56,.72));}}
#errorTitle {{font-size:{px(26)}px;font-weight:bold;color:white;}}
#errorBody {{font-size:{px(15)}px;color:#d7e6ff;}}
{motion_css}
""".encode())
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),style,675)
# Glass family override: outer/header/inner/search from midnight API.
_glass(f'''
#browserWindow {{background-image:{ui.outer_surface()};border:1px solid rgba(69,200,242,{ui.TOKENS['glass_border_alpha']});border-radius:{ref_px(24)}px;box-shadow:inset 0 1px 0 rgba(190,240,255,{ui.TOKENS['glass_highlight_alpha']}),0 0 12px rgba(0,174,255,{ui.TOKENS['glass_glow_alpha']});}}
#browserWindow headerbar {{padding:{px(4)}px {px(8)}px;min-height:0;background-image:{ui.header_surface()};border:0;border-bottom:1px solid rgba(69,200,242,.14);border-radius:{ref_px(24)}px {ref_px(24)}px 0 0;box-shadow:inset 0 1px 0 rgba(190,240,255,{ui.TOKENS['glass_highlight_alpha']});}}
#browserWindow label {{text-shadow:0 1px 3px rgba(0,4,24,.55);}}
#navbtn,#tab,#bookmark,#shortcut,#browserWindow headerbar button.titlebutton {{background-image:{ui.inner_surface()};border:1px solid rgba(140,205,255,.24);box-shadow:inset 0 1px 0 rgba(190,240,255,{ui.TOKENS['glass_highlight_alpha']});}}
#navbtn:hover,#tab:hover,#bookmark:hover,#shortcut:hover {{background-image:{ui.entry_surface()};}}
#tabActive {{background-image:{ui.entry_surface()};border:1px solid rgba(140,225,255,.65);border-bottom:2px solid {ui.accent_color()};color:white;}}
#address,#ntpSearch {{background-image:{ui.entry_surface()};border:1px solid rgba(92,140,205,{ui.TOKENS['glass_border_alpha']});box-shadow:inset 0 1px 0 rgba(190,240,255,{ui.TOKENS['glass_highlight_alpha']});}}
#address entry,#ntpSearch entry {{background:transparent;background-image:none;border:0;box-shadow:none;}}
#tabClose {{background:transparent;background-image:none;border:1px solid transparent;box-shadow:none;}}
#muted,.dim-label,label:disabled,#ntpSub {{color:#e6f0ff;}}
#browserWindow.maximized,#browserWindow.fullscreen {{background-color:{ui.maximized_surface()};border:0;border-radius:0;box-shadow:none;}}
#browserWindow.maximized headerbar,#browserWindow.fullscreen headerbar {{border-radius:0;}}
''')
# Chrome-style top: tabs titlebar wali patti mein, us ke neeche sirf
# address bar aur patli bookmark patti. Alag title/status row nahi,
# is liye page ko bohat zyada jagah milti hai.
header=Gtk.HeaderBar(show_close_button=True)
header.set_size_request(-1,ref_px(44))
ui.window_controls(header,win)
outer=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,border_width=0,spacing=0)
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

history_file=Path.home()/'.config/sadique/browser-history.json'
downloads_file=Path.home()/'.config/sadique/browser-downloads.json'
def load_list(path):
    try:
        data=json.loads(path.read_text())
        return [d for d in data if isinstance(d,dict)] if isinstance(data,list) else []
    except (OSError,ValueError,TypeError):
        return []
def save_list(path,data):
    try:
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(data[:300]))
    except OSError:pass
history=load_list(history_file)
downloads=load_list(downloads_file)

def _download_started(_context,download):
    try:
        suggested=Path(download.get_suggested_filename() or 'download').name or 'download'  # ../ traversal rok
        target=Path.home()/'Downloads';target.mkdir(parents=True,exist_ok=True)
        dest=target/suggested
        n=1
        while dest.exists():
            dest=target/(Path(suggested).stem+f' ({n})'+Path(suggested).suffix);n+=1
        uri=dest.as_uri()
        try:
            if hasattr(download,'set_destination'):
                download.set_destination(uri)
            elif hasattr(download,'set_destination_uri'):
                download.set_destination_uri(uri)
        except (AttributeError,TypeError,GLib.Error):
            pass
        url=''
        try:url=download.get_request().get_uri() or ''
        except Exception:pass
        entry={'filename':suggested,'destination':str(dest),'url':url,'status':'Downloading'}
        downloads.append(entry);del downloads[:-300]
        save_list(downloads_file,downloads)
        def mark(status):
            entry['status']=status
            save_list(downloads_file,downloads)
        try:download.connect('finished',lambda *_:mark('Completed'))
        except Exception:pass
        try:download.connect('failed',lambda *_:mark('Failed'))
        except Exception:pass
    except Exception:
        pass
    return True
if WebKit2 is not None:
    try:WebKit2.WebContext.get_default().connect('download-started',_download_started)
    except Exception:pass
def record_history(url,title=''):
    if not url or url.startswith(('about:','chrome:','sadique:')):return
    now=int(time.time())
    if history and history[0].get('url')==url:
        if title:history[0]['title']=title
        history[0]['time']=now
    else:
        history.insert(0,{'url':url,'title':title or url,'time':now})
    del history[200:]
    save_list(history_file,history)
def update_history_title(url,title):
    for item in history:
        if item.get('url')==url:
            item['title']=title;break
    save_list(history_file,history)

HOME_URL='https://www.google.com/'  # Homepage: Google
SEARCH_URL='https://www.google.com/search?q='  # Default search: Google
WEB_STORE_URL='https://chromewebstore.google.com/'
def normalize(text):
    text=text.strip()
    if not text:return None
    if text.startswith(('http://','https://','file://','about:')):return text
    if ' ' in text or '.' not in text.split('/')[0]:
        return SEARCH_URL+quote_plus(text)
    return 'https://'+text

tabs=[]          # dicts: button, label, page (stack child), view, uri, title
closed_tabs=[]
session_file=Path.home()/'.config/sadique/browser-session.json'
current=[None]
stack=Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE if ui.options.get('motion',True) and ui.options.get('effects',True) else Gtk.StackTransitionType.NONE,transition_duration=120 if ui.options.get('motion',True) and ui.options.get('effects',True) else 0)
tabbar=Gtk.Box(spacing=px(6),valign=Gtk.Align.CENTER)
tabbar.set_margin_start(px(8));tabbar.set_margin_top(px(4));tabbar.set_margin_bottom(px(4))

def square_button(glyph,tooltip,size=38,icon_size=20):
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
home_btn=square_button('go-home','Home — Google')
star=square_button('starred','Bookmark this page')
address_box=Gtk.Box(name='address',spacing=px(8),valign=Gtk.Align.CENTER)
lock_icon=ui.symbol('web-browser',ref_px(18));lock_icon.set_valign(Gtk.Align.CENTER)
address_box.add(lock_icon)
address=Gtk.Entry(placeholder_text='Search Google or enter address',valign=Gtk.Align.CENTER)
address_box.pack_start(address,True,True,0)
address_box.set_size_request(-1,ref_px(40))
navbar=Gtk.Box(spacing=px(6),valign=Gtk.Align.CENTER)
navbar.set_margin_start(px(8));navbar.set_margin_end(px(8))
navbar.set_margin_top(px(6));navbar.set_margin_bottom(px(4))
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

zoom_level=[1.0]
find_bar=Gtk.Box(name='findBar',spacing=px(8),valign=Gtk.Align.CENTER)
find_bar.set_margin_start(px(8));find_bar.set_margin_end(px(8));find_bar.set_margin_bottom(px(6))
find_entry=Gtk.Entry(placeholder_text='Find in page',width_chars=24)
find_bar.add(find_entry)
find_status=Gtk.Label(label='',name='muted');find_bar.add(find_status)
find_prev=Gtk.Button(label='↑',tooltip_text='Previous match')
find_next=Gtk.Button(label='↓',tooltip_text='Next match')
find_close=Gtk.Button(label='Close')
for b in (find_prev,find_next,find_close):find_bar.add(b)
find_bar.set_no_show_all(True);find_bar.hide()
def _find_done(view,result,_data=None):
    try:
        value=view.evaluate_javascript_finish(result)
        if hasattr(value,'to_boolean'):found=bool(value.to_boolean())
        else:found=bool(value)
        find_status.set_text('Found' if found else 'No matches')
    except Exception:
        find_status.set_text('')
def _find_js(text,forward=True):
    import json as _json
    tab=current[0]
    view=tab.get('view') if tab else None
    if view is None or WebKit2 is None or not text:return
    js=('window.getSelection().removeAllRanges();'
        'window.find('+_json.dumps(text)+',false,'+('false' if forward else 'true')+',true);')  # 3rd arg backwards hai
    try:
        if hasattr(view,'evaluate_javascript'):
            view.evaluate_javascript(js,-1,None,None,None,_find_done,None)
            return
    except Exception:
        pass
    try:
        view.run_javascript(js,None,None,None)
    except Exception:
        try:view.run_javascript(js,None,None)
        except Exception:pass
def find_in_page(forward=True):
    text=find_entry.get_text()
    if not text:
        find_status.set_text('');return
    find_bar.show_all()
    find_status.set_text('')
    _find_js(text,forward)
find_entry.connect('changed',lambda *_:find_in_page(True))
find_entry.connect('activate',lambda *_:find_in_page(True))
find_next.connect('clicked',lambda *_:find_in_page(True))
find_prev.connect('clicked',lambda *_:find_in_page(False))
find_close.connect('clicked',lambda *_:(find_bar.hide(),find_entry.set_text('')))
def show_find(*_):
    tab=current[0]
    if tab and tab.get('view') is None:return
    find_bar.show_all();find_entry.grab_focus();find_entry.select_region(0,-1)

def show_history(*_):
    dlg=Gtk.Dialog(title='History',transient_for=win,modal=True)
    dlg.set_default_size(ref_px(620),ref_px(480))
    dlg.add_buttons('Close',0)
    body=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(8),border_width=px(14))
    dlg.get_content_area().add(body)
    search=Gtk.SearchEntry(placeholder_text='Search history')
    body.add(search)
    scroll=Gtk.ScrolledWindow();scroll.set_vexpand(True);body.add(scroll)
    listing=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(4));scroll.add(listing)
    def fill():
        for child in listing.get_children():child.destroy()
        q=search.get_text().casefold().strip()
        count=0
        for item in history:
            text=(item.get('title','')+' '+item.get('url','')).casefold()
            if q and q not in text:continue
            if count==0:
                def clear_history():
                    dlg.destroy()
                    if confirm('Clear all browsing history?'):
                        history.clear();save_list(history_file,history)
                listing.add(button('Clear history',clear_history))
            when=time.strftime('%Y-%m-%d %H:%M',time.localtime(int(item.get('time',0))))
            row=Gtk.Button(name='historyRow')
            col=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(2))
            col.set_halign(Gtk.Align.FILL)
            col.add(Gtk.Label(label=item.get('title') or item.get('url',''),xalign=0,ellipsize=3))
            col.add(Gtk.Label(label=(item.get('url','')+'   ·   '+when),xalign=0,name='muted',ellipsize=3))
            row.add(col)
            row.connect('clicked',lambda _b,u=item.get('url'):(dlg.destroy(),go(current[0],u)))
            listing.add(row);count+=1
        if count==0:listing.add(Gtk.Label(label='No history entries match.',name='muted'))
        listing.show_all()
    search.connect('changed',lambda *_:fill())
    fill();dlg.show_all();dlg.run();dlg.destroy()

def show_downloads(*_):
    dlg=Gtk.Dialog(title='Downloads',transient_for=win,modal=True)
    dlg.set_default_size(ref_px(560),ref_px(420))
    dlg.add_buttons('Close',0)
    body=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(8),border_width=px(14))
    dlg.get_content_area().add(body)
    if not downloads:
        body.add(Gtk.Label(label='No downloads yet.',xalign=0,name='muted'))
    else:
        sc=Gtk.ScrolledWindow();sc.set_vexpand(True);body.add(sc)
        listing=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(4));sc.add(listing)
        for item in downloads[-40:][::-1]:
            row=Gtk.Box(spacing=px(8))
            col=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(2))
            col.pack_start(Gtk.Label(label=item.get('filename') or item.get('url',''),xalign=0,ellipsize=3),True,True,0)
            col.pack_start(Gtk.Label(label=item.get('destination') or item.get('status','') or item.get('url',''),xalign=0,name='muted',ellipsize=3),True,True,0)
            row.pack_start(col,True,True,0)
            path=item.get('destination') or ''
            if path and Path(path).exists():
                openb=Gtk.Button(label='Open')
                openb.connect('clicked',lambda _b,p=Path(path):(dlg.destroy(),subprocess.Popen(['xdg-open',str(p)])))
                folder=Gtk.Button(label='Folder')
                folder.connect('clicked',lambda _b,p=Path(path):(dlg.destroy(),subprocess.Popen(['sadique-files',str(p.parent)])))
                row.add(openb);row.add(folder)
            listing.add(row)
    clear=Gtk.Button(label='Clear downloads list')
    def clear_dl(*_):
        if confirm('Clear the downloads list?'):
            downloads.clear();save_list(downloads_file,downloads);dlg.destroy()
    clear.connect('clicked',clear_dl);body.add(clear)
    dlg.show_all();dlg.run();dlg.destroy()

def set_zoom(value):
    zoom_level[0]=max(.25,min(5.0,value))
    tab=current[0]
    view=tab.get('view') if tab else None
    if view is not None:
        try:view.set_zoom_level(zoom_level[0])
        except Exception:pass

def show_clear_data(*_):
    if not confirm('Clear browsing history, downloads list, cookies, and cached files? Bookmarks are kept.'):
        return
    history.clear();downloads.clear()
    save_list(history_file,history);save_list(downloads_file,downloads)
    try:session_file.unlink(missing_ok=True)
    except OSError:pass
    try:
        context=WebKit2.WebContext.get_default() if WebKit2 is not None else None
        if context is not None:
            manager=context.get_website_data_manager()
            if hasattr(manager,'clear'):
                manager.clear(WebKit2.WebsiteDataTypes.ALL,0,None,None)
    except Exception:
        pass


# --- Extensions: built-in halke tools + Chrome Web Store ka rasta ---
# Note: Sadique Browser WebKit par hai; Chrome ki .crx extensions is
# engine mein nahi chalti. Is liye built-in extensions (ad block, dark
# pages, reader) asal mein kaam karti hain, aur Web Store button se
# store khulta hai. On/off state save hoti hai.
extensions_file=Path.home()/'.config/sadique/browser-extensions.json'
BUILTIN_EXTENSIONS=[
 ('adblock','Ad blocker','Aam ads aur trackers chupata hai',
  "document.querySelectorAll('[class*=ad-],[id*=ad-],[class~='ads'],[class*='-ads'],[class*='ads-'],[id*=banner],iframe[src*=doubleclick],iframe[src*=googlesyndication]').forEach(e=>e.style.display='none')"),
 ('dark','Dark pages','Har page ko dark kar deta hai',
  "if(!document.getElementById('sadique-dark')){var s=document.createElement('style');s.id='sadique-dark';s.textContent='html{filter:invert(1) hue-rotate(180deg)}img,video{filter:invert(1) hue-rotate(180deg)}';document.head.appendChild(s)}"),
 ('reader','Reader saaf view','Page ka sirf asal text bara kar deta hai',
  "document.body.style.maxWidth='760px';document.body.style.margin='40px auto';document.body.style.fontSize='20px';document.body.style.lineHeight='1.7'"),
]
def load_extensions():
    try:
        data=json.loads(extensions_file.read_text())
        return {k:bool(data.get(k)) for k,_n,_d,_j in BUILTIN_EXTENSIONS}
    except Exception:
        return {k:False for k,_n,_d,_j in BUILTIN_EXTENSIONS}
extensions_state=load_extensions()
def save_extensions():
    try:
        extensions_file.parent.mkdir(parents=True,exist_ok=True)
        extensions_file.write_text(json.dumps(extensions_state))
    except OSError:pass
def apply_extensions(view):
    if view is None:return
    for key,_n,_d,js in BUILTIN_EXTENSIONS:
        if extensions_state.get(key):
            try:view.run_javascript(js,None,None,None)
            except Exception:pass
def show_extensions(*_):
    rows=[]
    dialog=Gtk.Window(name='sadiqueDialog',modal=True,decorated=False,
                      resizable=False,transient_for=win)
    dialog.set_default_size(ref_px(760),ref_px(620))
    try:ui.round_edges(dialog)
    except Exception:pass
    body=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(14),
                 border_width=ref_px(22))
    dialog.add(body)
    head=Gtk.Box(spacing=ref_px(12));head.add(ui.icon('browser',ref_px(34)))
    head.add(Gtk.Label(label='Extensions',name='dialogTitle',xalign=0))
    body.add(head)
    body.add(Gtk.Label(label='Built-in extensions asal mein chalti hain. '
        'Chrome Web Store ki .crx extensions WebKit engine mein nahi '
        'chalti — store dekhne ke liye neeche wala button hai.',
        xalign=0,wrap=True))
    for key,name,desc,_js in BUILTIN_EXTENSIONS:
        row=Gtk.Box(spacing=ref_px(12))
        texts=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        texts.add(Gtk.Label(label=name,name='dialogTitle',xalign=0))
        texts.add(Gtk.Label(label=desc,xalign=0))
        row.pack_start(texts,True,True,0)
        switch=Gtk.Switch(active=extensions_state.get(key,False),
                          valign=Gtk.Align.CENTER)
        def _toggle(sw,_ps,k=key):
            extensions_state[k]=sw.get_active();save_extensions()
            tab=current[0]
            if tab and tab.get('view') is not None:
                if sw.get_active():
                    apply_extensions(tab['view'])
                else:
                    # OFF ka asar foran: page reload se purana style gaya.
                    try:tab['view'].reload()
                    except Exception:pass
        switch.connect('notify::active',_toggle)
        row.pack_end(switch,False,False,0)
        body.add(row)
    btns=Gtk.Box(spacing=ref_px(12),halign=Gtk.Align.END)
    store_btn=Gtk.Button(label='Chrome Web Store',name='dialogBtn')
    store_btn.set_size_request(ref_px(230),ref_px(54))
    store_btn.connect('clicked',lambda _b:(dialog.destroy(),new_tab(WEB_STORE_URL)))
    btns.add(store_btn)
    close=Gtk.Button(label='Close',name='dialogBtnPrimary')
    close.set_size_request(ref_px(150),ref_px(54))
    close.connect('clicked',lambda _b:dialog.destroy())
    btns.add(close);body.add(btns)
    dialog.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
    dialog.show_all()
def ai_summarize_page(*_):
    import localai
    localai.learn('app:Browser')
    tab=current[0];view=tab.get('view') if tab else None
    if view is None:
        localai.show_panel(win,'Sadique Local AI — Browser',
            [('Local AI','Pehle koi page kholo, phir AI us ka summary dega. '
                         'Sab offline, isi device par.')])
        return
    def _done(_v,result,_d=None):
        text=''
        try:
            value=view.run_javascript_finish(result)
            js=value.get_js_value() if hasattr(value,'get_js_value') else value
            text=js.to_string() if js is not None else ''
        except Exception:
            text=''
        localai.show_panel(win,'Sadique Local AI — Browser',
                           localai.analyze_text(text[:20000]))
    try:
        view.run_javascript("document.body?document.body.innerText:''",None,_done,None)
    except Exception:
        localai.show_panel(win,'Sadique Local AI — Browser',
            [('Local AI','Is page ka text nahi mila.')])

menu_btn=square_button('open-menu','Menu',38,20)
navbar.add(menu_btn)
menu_popover=Gtk.Popover.new(menu_btn)
menu_box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(3),border_width=px(6),name='menuPanel')
menu_popover.add(menu_box)
def menu_action(fn):
    def run(_b):
        menu_popover.popdown();fn()
    return run
for label,fn in [
        ('New tab',lambda:new_tab()),
        ('History',show_history),
        ('Downloads',show_downloads),
        ('Find in page',show_find),
        ('Zoom in',lambda:set_zoom(zoom_level[0]+.1)),
        ('Zoom out',lambda:set_zoom(zoom_level[0]-.1)),
        ('Reset zoom',lambda:set_zoom(1.0)),
        ('✦ AI summary (offline)',ai_summarize_page),
        ('Extensions',show_extensions),
        ('Chrome Web Store',lambda:new_tab(WEB_STORE_URL)),
        ('Print',print_page),
        ('Clear browsing data…',show_clear_data)]:
    b=Gtk.Button(label=label,name='menuItem')
    b.connect('clicked',menu_action(fn))
    menu_box.add(b)
menu_box.show_all();menu_btn.connect('clicked',lambda _b:menu_popover.popup())

bookmark_bar=Gtk.Box(spacing=px(6),valign=Gtk.Align.CENTER)
bookmark_bar.set_margin_start(px(8));bookmark_bar.set_margin_end(px(8));bookmark_bar.set_margin_bottom(px(6))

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
    sub=Gtk.Label(label='Search Google or pick a shortcut',name='ntpSub',halign=Gtk.Align.CENTER)
    page.add(sub)
    search_box=Gtk.Box(name='ntpSearch',spacing=px(10),halign=Gtk.Align.CENTER)
    search_icon=ui.symbol('system-search',ref_px(24));search_icon.set_valign(Gtk.Align.CENTER)
    search_box.add(search_icon)
    search=Gtk.Entry(placeholder_text='Search Google',valign=Gtk.Align.CENTER)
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
        badge.set_markup(f'<span size="{px(22)*1024}" weight="bold" foreground="{color}">{GLib.markup_escape_text(letter)}</span>')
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
    star.add(ui.symbol('starred' if marked else 'non-starred',ref_px(20)))
    star.show_all()
    for item in tabs:
        item['button'].set_name('tabActive' if item is tab else 'tab')

_fav_tried=set()
def _bookmark_icon(name,url):
    # Asal favicon cache se; na ho to rang-daar letter badge aur
    # peeche async fetch (offline par badge hi rehta hai, generic
    # web-browser symbol sab par nahi lagta -- build 238 defect).
    host=urlparse(url).hostname or ''
    cache=Path.home()/'.cache/sadique/favicons'/(host+'.ico')
    if host and cache.exists():
        try:
            from gi.repository import GdkPixbuf
            pix=GdkPixbuf.Pixbuf.new_from_file_at_scale(str(cache),ref_px(16),ref_px(16),True)
            img=Gtk.Image.new_from_pixbuf(pix);img.set_pixel_size(ref_px(16));return img
        except Exception:pass
    if host and host not in _fav_tried:
        _fav_tried.add(host)
        def fetch():
            try:
                import urllib.request
                req=urllib.request.Request('https://'+host+'/favicon.ico',headers={'User-Agent':'SadiqueBrowser/1.0'})
                data=urllib.request.urlopen(req,timeout=6).read(262144)
                if data:
                    # HTML error page cache zehar na banay: sirf
                    # asal image (pixbuf parse ho) cache karo.
                    _loader=GdkPixbuf.PixbufLoader();_loader.write(data);_loader.close()
                    if _loader.get_pixbuf() is None:raise ValueError('not image')
                    cache.parent.mkdir(parents=True,exist_ok=True)
                    cache.write_bytes(data)
                    GLib.idle_add(refresh_bookmarks)
            except Exception:pass
        import threading;threading.Thread(target=fetch,daemon=True).start()
    known={n:(letter,color) for n,_u,letter,color in SHORTCUTS}
    letter,color=known.get(name,((name[:1] or '?').upper(),'#35d6ff'))
    badge=Gtk.Label(valign=Gtk.Align.CENTER)
    badge.set_markup(f'<span weight="bold" foreground="{color}">{GLib.markup_escape_text(letter)}</span>')
    badge.set_size_request(ref_px(16),-1)
    return badge

def refresh_bookmarks():
    for child in bookmark_bar.get_children():child.destroy()
    for name,url in bookmarks:
        chip=Gtk.Button(name='bookmark',tooltip_text=url,valign=Gtk.Align.CENTER)
        inner=Gtk.Box(spacing=px(7),valign=Gtk.Align.CENTER,halign=Gtk.Align.CENTER)
        inner.add(_bookmark_icon(name,url))
        inner.add(Gtk.Label(label=name,valign=Gtk.Align.CENTER))
        chip.add(inner)
        chip.set_size_request(-1,ref_px(30))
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
    # Hardware acceleration hamesha: VAAPI (i965/mesa) + gstreamer
    # vaapi plugin se website video GPU decode kare, CPU na ghise.
    # Driver na mile to WebKit khud software par gir jata hai.
    try:settings.set_hardware_acceleration_policy(WebKit2.HardwareAccelerationPolicy.ALWAYS)
    except Exception:pass
    settings.set_user_agent_with_application_details('SadiqueBrowser','1.0')
    view.connect('notify::title',lambda v,_p:tab_title(tab,v.get_title()))
    def _favicon(v,_p):
        try:
            surface=v.get_favicon()
            if surface is None:return
            from gi.repository import GdkPixbuf
            pix=Gdk.pixbuf_get_from_surface(surface,0,0,surface.get_width(),surface.get_height())
            if pix is None:return
            pix=pix.scale_simple(ref_px(18),ref_px(18),GdkPixbuf.InterpType.BILINEAR)
            tab['icon'].set_from_pixbuf(pix);tab['icon'].set_pixel_size(ref_px(18))
        except Exception:pass
    try:view.connect('notify::favicon',_favicon)
    except Exception:pass
    view.connect('notify::uri',lambda v,_p:tab_uri(tab,v.get_uri()))
    view.connect('load-changed',lambda v,e:(refresh_chrome(),apply_extensions(v) if str(e).endswith('FINISHED') or e==3 else None))
    view.connect('create',lambda _v,_a:new_tab())
    view.connect('decide-policy',decide_policy)
    try:view.connect('load-failed',lambda v,load_event,failed_uri,error:show_load_error(tab,failed_uri,error) or True)
    except Exception:pass
    return view

def show_load_error(tab,uri,error):
    if tab not in tabs:return False
    box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(14),valign=Gtk.Align.CENTER,halign=Gtk.Align.CENTER)
    box.add(ui.icon('browser',ref_px(86)))
    box.add(Gtk.Label(label='This page could not be loaded',name='errorTitle'))
    detail=str(error or 'The server did not respond.')
    if uri:detail+='\n'+uri
    msg=Gtk.Label(label=detail,name='errorBody',justify=Gtk.Justification.CENTER,wrap=True,max_width_chars=60)
    box.add(msg)
    buttons=Gtk.Box(spacing=px(10),halign=Gtk.Align.CENTER)
    retry=Gtk.Button(label='Try again')
    retry.connect('clicked',lambda _b:(go(tab,uri) if uri else go_home()))
    homeb=Gtk.Button(label='Home')
    homeb.connect('clicked',lambda _b:go_home())
    buttons.add(retry);buttons.add(homeb);box.add(buttons)
    if tab['page'] is not None:
        try:stack.remove(tab['page'])
        except Exception:pass
    tab['page']=box
    stack.add_named(box,tab['id']+'-error')
    stack.set_visible_child(box)
    box.show_all()
    return True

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
        if tab.get('uri'):update_history_title(tab['uri'],title)
        if tab is current[0]:win.set_title(title+' — Sadique Browser')
def tab_uri(tab,uri):
    tab['uri']=uri or ''
    if uri and uri!='about:blank':record_history(uri,tab.get('title') or '')
    if tab is current[0]:refresh_chrome()

def go(tab,url):
    if tab is None or not url:return
    if tab['view'] is None:
        external=shutil.which('netsurf-gtk') or shutil.which('firefox') or shutil.which('chromium')
        if external:
            subprocess.Popen([external,url])
            tab['uri']=url
            tab['title']=url
            tab['label'].set_text(url)
            record_history(url,tab.get('title') or '')
            if tab is current[0]:
                win.set_title(url+' — Sadique Browser')
                refresh_chrome()
        else:
            tab['label'].set_text('No web engine installed')
        return
    tab['uri']=url
    if tab['page'] is not tab['view']:
        if tab['page'] is not None:
            try:stack.remove(tab['page'])
            except Exception:pass
        tab['page']=tab['view']
        stack.add_named(tab['view'],tab['id'])
        stack.set_visible_child(tab['view'])
        tab['view'].show_all()
    tab['view'].load_uri(url)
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
    inner=Gtk.Box(spacing=px(6),valign=Gtk.Align.CENTER)
    tab_icon=ui.icon('browser',ref_px(18));inner.add(tab_icon);tab['icon']=tab_icon
    label=Gtk.Label(label='New Tab',xalign=0,ellipsize=3,valign=Gtk.Align.CENTER)
    label.set_size_request(ref_px(140),-1)
    inner.add(label)
    close=Gtk.Button(name='tabClose',tooltip_text='Close tab',valign=Gtk.Align.CENTER)
    close.add(Gtk.Label(label='×',valign=Gtk.Align.CENTER,halign=Gtk.Align.CENTER))
    close.set_size_request(ref_px(24),ref_px(24))
    close.connect('clicked',lambda _b,t=tab:close_tab(t))
    inner.add(close)
    button.add(inner)
    button.set_size_request(-1,ref_px(36))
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
new_tab_btn.set_size_request(ref_px(36),ref_px(36))
new_tab_btn.connect('clicked',lambda _:new_tab())
tabbar.add(new_tab_btn)

def reload_current(*_):
    tab=current[0]
    if not tab:return
    view=tab.get('view')
    if view is None:return
    if tab.get('page') is not view:
        uri=tab.get('uri')
        if uri:
            go(tab,uri)
        else:
            go_home()
    else:
        try:view.reload()
        except Exception:
            uri=tab.get('uri')
            if uri:go(tab,uri)
back.connect('clicked',lambda _:current[0]['view'] and current[0]['view'].go_back())
forward.connect('clicked',lambda _:current[0]['view'] and current[0]['view'].go_forward())
reload_btn.connect('clicked',reload_current)
def go_home(_=None):
    tab=current[0]
    if tab is not None:go(tab,HOME_URL)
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
    key=Gdk.keyval_name(event.keyval) or ''
    kl=key.lower()
    if ctrl and (event.state & Gdk.ModifierType.SHIFT_MASK) and kl=='t':
        if closed_tabs:new_tab(closed_tabs.pop(0))
        return True
    if ctrl and kl=='t':new_tab();return True
    if ctrl and kl=='l':address.grab_focus();address.select_region(0,-1);return True
    if ctrl and kl=='w':close_tab(current[0]);return True
    if ctrl and kl=='p':print_page();return True
    if ctrl and kl=='f':show_find();return True
    if ctrl and kl in ('plus','equal','kp_add'):set_zoom(zoom_level[0]+.1);return True
    if ctrl and kl in ('minus','kp_subtract'):set_zoom(zoom_level[0]-.1);return True
    if ctrl and key=='0':set_zoom(1.0);return True
    if ctrl and kl=='h':show_history();return True
    if ctrl and kl=='j':show_downloads();return True
    if (ctrl and kl=='r') or key=='F5':
        reload_current()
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

# Tabs header (titlebar) mein; zyada tabs hon to patti scroll ho,
# window controls kabhi screen se bahir na jayein.
tab_scroll=Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.EXTERNAL,
                              vscrollbar_policy=Gtk.PolicyType.NEVER)
tab_scroll.add(tabbar);tab_scroll.set_hexpand(True);tab_scroll.set_valign(Gtk.Align.CENTER)
header.pack_start(tab_scroll)
outer.add(navbar)
outer.add(find_bar)
bookmark_scroll=Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.EXTERNAL,
                                   vscrollbar_policy=Gtk.PolicyType.NEVER)
bookmark_scroll.add(bookmark_bar)
outer.add(bookmark_scroll)
outer.pack_start(stack,True,True,0)
refresh_bookmarks()
if len(sys.argv)>1:
    new_tab(normalize(sys.argv[1]))
else:
    restore_session()
if not tabs:
    new_tab(HOME_URL)
GLib.timeout_add_seconds(10,lambda:(save_session(),True)[1])
win.show_all()
if __name__=='__main__':
    Gtk.main()
