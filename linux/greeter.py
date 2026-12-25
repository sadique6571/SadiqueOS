#!/usr/bin/python3
"""SadiqueOS login and lock screen. Authentication stays with LightDM/PAM.

Layout measurements are taken from the 1672x941 login reference artwork
(20-Login.jpg) and scaled with ref_px(), so the brand, clock, glass card,
avatar, password pill and bottom controls keep the demo proportions on
every display size.
"""
import datetime, gi, os, subprocess
gi.require_version('Gtk','3.0')
gi.require_version('LightDM','1')
from gi.repository import Gtk, Gdk, LightDM, GLib
import midnight as ui
from zoneinfo import ZoneInfo

# Re-use a standard greeter only if the custom client cannot connect on this seat.
client=LightDM.Greeter()
ui.install()

def _alpha(name,fallback):
    fn=getattr(ui,name,None)
    try:return float(fn()) if callable(fn) else fallback
    except Exception:return fallback
OUTER=_alpha('glass_alpha',.62);INNER=_alpha('inner_alpha',.34)
ENTRY=_alpha('entry_alpha',.42);SIDE_A=_alpha('sidebar_alpha',.40);HEAD_A=_alpha('header_alpha',.48);LOGIN_A=_alpha('login_alpha',.58)
def _glass(css):
    provider=Gtk.CssProvider();provider.load_from_data(css.encode())
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),provider,740)
geom=Gdk.Display.get_default().get_primary_monitor()
geom=(geom or Gdk.Display.get_default().get_monitor(0)).get_geometry()
w,h=geom.width,geom.height
def r(n):return ui.ref_px(n,w,h)
win=Gtk.Window(name='login',decorated=False)
win.move(geom.x,geom.y)
win.set_default_size(w,h)
win.connect('delete-event',lambda *_:True)
canvas=Gtk.Fixed()
win.add(canvas)

# Brand, top-left: gradient S mark beside the wordmark.
brand=Gtk.Box(spacing=r(10),valign=Gtk.Align.CENTER)
brand.add(ui.icon('logo',r(60)))
brand.add(Gtk.Label(label='SadiqueOS',name='brand',valign=Gtk.Align.CENTER))
canvas.put(brand,r(48),r(34))

# Clock and date under the brand.
time=Gtk.Label(name='time',xalign=0)
day=Gtk.Label(name='date',xalign=0)
canvas.put(time,r(52),r(112))
canvas.put(day,r(56),r(202))
def tick():
    now=datetime.datetime.now(ZoneInfo('Asia/Karachi'))
    time.set_text(now.strftime('%I:%M %p'))
    day.set_text(now.strftime('%A, %d %B'))
    GLib.timeout_add_seconds(60-now.second,tick)
    return False
tick()

# Centered glass card.
card=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,name='loginbox',spacing=0)
card.set_size_request(r(558),r(476))
card_x,card_y=(w-r(558))//2,(h-r(476))//2
canvas.put(card,card_x,card_y)
shaking=False
def shake():
    # Wrong-password shake; skipped entirely when motion is reduced.
    global shaking
    if shaking or not ui.options.get('motion',True):return
    shaking=True
    offsets=[r(12),-r(12),r(9),-r(9),r(5),-r(5),0]
    def step(index=0):
        global shaking
        canvas.move(card,card_x+offsets[index],card_y)
        if index+1<len(offsets):
            GLib.timeout_add(45,step,index+1)
        else:
            shaking=False
        return False
    step()

# Circular avatar ring with the S mark, then the account name.
avatar=Gtk.Box(name='avatar',halign=Gtk.Align.CENTER)
avatar.set_size_request(r(172),r(172))
logo=ui.icon('logo',r(104))
logo.set_halign(Gtk.Align.CENTER);logo.set_valign(Gtk.Align.CENTER)
avatar.pack_start(logo,True,True,0)
card.add(avatar)
card.add(Gtk.Label(label='Sadique',name='account',margin_top=r(14)))

# Password pill: dots, divider, eye toggle, cyan arrow button.
row=Gtk.Box(name='passrow',spacing=0,margin_top=r(26),valign=Gtk.Align.CENTER)
row.set_size_request(-1,r(70))
card.add(row)
password=Gtk.Entry(visibility=False,placeholder_text='Password',width_chars=10,max_length=256)
password.set_input_purpose(Gtk.InputPurpose.PASSWORD)
password.set_invisible_char('•')
password.set_sensitive(False)
row.pack_start(password,True,True,0)
divider=Gtk.Separator(orientation=Gtk.Orientation.VERTICAL,name='passdivider',valign=Gtk.Align.CENTER)
divider.set_size_request(1,r(40))
row.add(divider)
eye=Gtk.Button(name='eye',tooltip_text='Show password',valign=Gtk.Align.CENTER)
eye.set_size_request(r(56),r(56))
eye_image=ui.icon('login-eye',r(34))
eye_image.set_halign(Gtk.Align.CENTER);eye_image.set_valign(Gtk.Align.CENTER)
eye.add(eye_image)
eye.get_accessible().set_name('Show password')
def toggle_eye(btn):
    password.set_visibility(not password.get_visibility())
    btn.set_tooltip_text('Hide password' if password.get_visibility() else 'Show password')
    btn.get_accessible().set_name(btn.get_tooltip_text())
    password.grab_focus()
eye.connect('clicked',toggle_eye)
row.add(eye)
go=Gtk.Button(label='→',name='save',sensitive=False,valign=Gtk.Align.CENTER)
go.set_size_request(r(66),r(58))
go.get_accessible().set_name('Log in')
row.add(go)

# Caps Lock gets its own line under the pill; it never replaces the
# Forgot password link or an error message.
caps=Gtk.Label(label='Caps Lock is on',name='caps',margin_top=r(10))
caps.set_no_show_all(True)
caps.hide()
card.add(caps)

hint=Gtk.Button(label='Forgot password?',name='help')
def set_hint(text,underline=False):
    if underline:
        hint.get_child().set_markup('<u>'+GLib.markup_escape_text(text)+'</u>')
    else:
        hint.set_label(text)
set_hint('Forgot password?',underline=True)
hint.connect('clicked',lambda b:set_hint('Ask your administrator to reset it.'))
card.pack_end(hint,False,False,0)

# Bottom-right controls: accessibility | EN | Wi-Fi | power, separated
# by thin vertical rules exactly like the reference.
controls=Gtk.Box(spacing=r(15),valign=Gtk.Align.CENTER)
# Put the controls at their final bottom-right spot up front: moving a
# Gtk.Fixed child from inside its own size-allocate handler is ignored
# (the allocation in progress overwrites it), which left the icons
# stuck in the top-left corner.  Width: 58+80+58+58 buttons, three 1px
# separators and six 15px gaps = 347 reference px, height 52.
controls.set_size_request(r(347),r(52))
canvas.put(controls,w-r(347)-r(44),h-r(52)-r(44))
def power_menu(btn):
    dialog=Gtk.MessageDialog(transient_for=win,modal=True,text='Power',secondary_text='Restart or shut down the computer?',buttons=Gtk.ButtonsType.CANCEL)
    dialog.add_button('Restart',1)
    dialog.add_button('Shut down',2)
    result=dialog.run()
    dialog.destroy()
    if result in (1,2):
        try:
            (LightDM.restart if result==1 else LightDM.shutdown)()
        except GLib.Error:set_hint('Power controls unavailable.')
    password.grab_focus()
def tool(icon_name,tooltip,callback,width=58):
    b=Gtk.Button(name='tool',tooltip_text=tooltip,valign=Gtk.Align.CENTER)
    if icon_name=='EN':
        b.set_label('EN ▾')
    else:
        image=ui.icon(icon_name,r(28))
        image.set_halign(Gtk.Align.CENTER);image.set_valign(Gtk.Align.CENTER)
        b.add(image)
    b.get_accessible().set_name(tooltip)
    b.set_size_request(r(width),r(52))
    b.connect('clicked',callback)
    controls.add(b)
    return b
def separator():
    sep=Gtk.Separator(orientation=Gtk.Orientation.VERTICAL,name='toolsep',valign=Gtk.Align.CENTER)
    sep.set_size_request(1,r(30))
    controls.add(sep)
def enlarge(btn):
    password.get_style_context().remove_class('large') if password.get_style_context().has_class('large') else password.get_style_context().add_class('large')
    password.grab_focus()
tool('login-accessibility','Large password text',enlarge)
separator()
def keyboard(btn):
    layout='pk' if btn.get_label().startswith('EN') else 'us'
    if subprocess.call(['setxkbmap','-layout',layout,'-variant','urd-phonetic' if layout=='pk' else '','-option','grp:alt_shift_toggle'])==0:btn.set_label('UR ▾' if layout=='pk' else 'EN ▾')
    password.grab_focus()
tool('EN','Switch between US and Pakistan keyboards',keyboard,width=80)
separator()
def wifi(btn):
    # Toggle the radio when NetworkManager allows it from the greeter;
    # otherwise say so instead of pretending.
    try:
        state=subprocess.check_output(['nmcli','-t','radio','wifi'],text=True,timeout=3).strip()
        target='off' if state=='enabled' else 'on'
        if subprocess.call(['nmcli','radio','wifi',target],timeout=3)==0:
            set_hint('Wi-Fi turned '+target+'.')
        else:
            set_hint('Wi-Fi controls unavailable.')
    except (OSError,subprocess.SubprocessError):
        set_hint('Wi-Fi controls unavailable.')
    password.grab_focus()
tool('wifi','Wi-Fi on/off',wifi)
separator()
tool('login-power','Restart or shut down',power_menu)
# Final exact placement from the real preferred size (before show_all,
# so the controls never appear in the top-left corner even for a frame).
_min_w,_nat_w=controls.get_preferred_width()
_min_h,_nat_h=controls.get_preferred_height()
canvas.move(controls,w-max(_nat_w,r(347))-r(44),h-max(_nat_h,r(52))-r(44))

css=Gtk.CssProvider()
css.load_from_data(f"""
#login {{background-image:url("{(ui.assets/'wall.jpg').as_uri()}");background-size:cover;background-position:center;border:0;color:white;font-family:Lato;}}
#brand {{font-size:{r(31)}px;font-weight:600;color:white;}}
#time {{font-size:{r(78)}px;font-weight:300;color:white;}}
#date {{font-size:{r(25)}px;font-weight:400;color:#eef4ff;}}
#loginbox {{background:linear-gradient(150deg,rgba(20,92,172,.55),rgba(5,12,48,.74) 55%,rgba(36,26,112,.56));border:1px solid #2ea8d8;border-radius:{r(34)}px;box-shadow:0 0 {r(34)}px rgba(0,150,255,.28),inset 0 1px 0 rgba(140,225,255,.55),inset 0 0 {r(42)}px rgba(30,110,230,.22);padding:{r(44)}px {r(51)}px {r(28)}px;}}
#avatar {{background:radial-gradient(circle at 35% 30%,#1d4f92,#0a1238 72%);border:1px solid #3d7fb8;border-radius:{r(999)}px;box-shadow:inset 0 0 {r(26)}px rgba(40,140,255,.35),0 0 {r(18)}px rgba(0,160,255,.22);}}
#account {{font-size:{r(40)}px;font-weight:600;color:white;}}
#passrow {{background:linear-gradient(120deg,rgba(16,38,96,.72),rgba(8,18,58,.78));border:1px solid #2c4f9e;border-radius:{r(15)}px;padding:{r(5)}px;box-shadow:inset 0 1px 8px rgba(90,170,255,.18);}}
#login entry {{border-radius:{r(11)}px;background:transparent;border:0;box-shadow:none;color:white;font-size:{r(27)}px;min-height:{r(54)}px;letter-spacing:{r(3)}px;padding-left:{r(22)}px;caret-color:#7ee7ff;}}
#login entry.large {{font-size:{r(30)}px;}}
#login entry.error {{border:2px solid #ff5a7a;box-shadow:0 0 14px rgba(255,60,100,.65);}}
#passdivider {{background:rgba(190,215,255,.38);min-width:1px;}}
#eye {{background:transparent;border:0;box-shadow:none;padding:0;}}
#eye:hover {{background:rgba(90,170,255,.14);border-radius:{r(11)}px;}}
#login #save {{padding:0;background:linear-gradient(135deg,#00dcf5,#00a4e8);color:white;font-size:{r(30)}px;font-weight:600;min-width:{r(66)}px;min-height:{r(58)}px;border:1px solid #54e9ff;border-radius:{r(12)}px;box-shadow:0 0 {r(16)}px rgba(0,200,255,.45);}}
#login #save:disabled {{background:linear-gradient(135deg,#00dcf5,#00a4e8);color:white;opacity:.85;}}
#caps {{font-size:{max(12,r(15))}px;color:#ffd23d;}}
#help {{background:transparent;border:0;box-shadow:none;color:#eef4ff;font-size:{max(13,r(17))}px;padding:{r(4)}px;}}
#tool {{background:linear-gradient(150deg,rgba(20,48,110,.62),rgba(6,12,42,.72));border:1px solid #35619f;border-radius:{r(14)}px;box-shadow:inset 0 1px 0 rgba(140,205,255,.35);color:white;font-size:{r(19)}px;font-weight:600;padding:0;}}
#tool:hover {{background:linear-gradient(150deg,rgba(30,70,150,.7),rgba(10,20,64,.78));border-color:#4da3dd;}}
#toolsep {{background:rgba(210,230,255,.38);min-width:1px;}}
""".encode())
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,720)
# Login glass family (740 > midnight 730): card at login_alpha (~0.58),
# password row at entry_alpha, tools at inner_alpha.  Forgot password is
# plain text -- midnight's shared button glass used to paint a pill
# behind it.  Wallpaper above is wall.jpg (sharp silk); lock.jpg is a
# deliberately blurred derivative and must not be used here.
_glass(f'''
#loginbox {{background-image:linear-gradient(150deg,rgba(20,92,172,{LOGIN_A}),rgba(5,12,48,{LOGIN_A}) 55%,rgba(36,26,112,{LOGIN_A}));border:1px solid rgba(90,200,240,.55);box-shadow:0 0 {r(34)}px rgba(0,150,255,.24),inset 0 1px 0 rgba(190,240,255,.40);}}
#passrow {{background-image:linear-gradient(120deg,rgba(16,38,96,{ENTRY}),rgba(8,18,58,{ENTRY}));border:1px solid rgba(120,200,255,.38);}}
#login entry {{background:transparent;background-image:none;border:0;box-shadow:none;}}
#help,#help:hover,#help:active {{background:transparent;background-image:none;border:0;box-shadow:none;color:#eef4ff;padding:{r(4)}px;}}
#eye,#eye:hover {{background:transparent;background-image:none;border:0;box-shadow:none;}}
#tool {{background-image:linear-gradient(150deg,rgba(20,48,110,{INNER}),rgba(6,12,42,{INNER}));border:1px solid rgba(120,200,255,.38);box-shadow:inset 0 1px 0 rgba(190,240,255,.28);}}
#tool:hover {{background-image:linear-gradient(150deg,rgba(30,70,150,{ENTRY}),rgba(10,20,64,{ENTRY}));}}
#login label {{text-shadow:0 1px 4px rgba(0,4,24,.65);}}
''')

def prompt(g,caption,kind):
    if kind!=LightDM.PromptType.SECRET:
        g.respond('sadique')
        return
    password.set_sensitive(True)
    go.set_sensitive(True)
    password.grab_focus()
def fade_card(target,duration=260):
    # Crossfade helper: card opacity eases to target (submit -> dimmed
    # while PAM checks, failure -> back).  Motion off = instant.
    if not ui.options.get('motion',True):
        card.set_opacity(target);return
    start=card.get_opacity();steps=max(1,duration//16);state=[0]
    def step():
        state[0]+=1;t=state[0]/steps
        card.set_opacity(start+(target-start)*(1-(1-t)**3))
        return state[0]<steps
    GLib.timeout_add(16,step)
def submit(*_):
    if not go.get_sensitive():return
    if not password.get_text():set_hint('Enter your password.');password.grab_focus();return
    fade_card(.55)
    go.set_sensitive(False)
    password.set_sensitive(False)
    password.set_visibility(False)
    secret=password.get_text()
    password.set_text('')
    client.respond(secret)
def complete(g):
    if g.get_is_authenticated():
        try:
            if g.start_session_sync('sadique'):return
        except GLib.Error:pass
        fade_card(1.0)
        set_hint('Could not start your session.')
    else:
        fade_card(1.0)
        set_hint('Incorrect password. Try again.')
        password.get_style_context().add_class('error')
        shake()
        GLib.timeout_add(1400,lambda:password.get_style_context().remove_class('error') or False)
    GLib.timeout_add(350,begin)
def begin():
    client.authenticate('sadique')
    return False
def caps_check(*_):
    keymap=Gdk.Keymap.get_default()
    if keymap and keymap.get_caps_lock_state():
        caps.show()
    else:
        caps.hide()
    return False
password.connect('changed',lambda *_:password.get_style_context().remove_class('error'))
password.connect('key-release-event',caps_check)
password.connect('focus-in-event',caps_check)
go.connect('clicked',submit)
password.connect('activate',submit)
client.connect('show-prompt',prompt)
client.connect('authentication-complete',complete)
connect=getattr(client,'connect_to_daemon_sync',None) or client.connect_sync
try:
    if not connect():raise RuntimeError('LightDM connection unavailable')
except (GLib.Error,RuntimeError):
    os.execlp('lightdm-gtk-greeter','lightdm-gtk-greeter')
win.show_all()
caps.hide()
# Entrance: whole login fades in while the card scales 94% -> 100%
# (size request + recentre on the Gtk.Fixed canvas).  Motion off shows
# the final state immediately.  Note: a true crossfade into the desktop
# is not possible from the greeter -- LightDM replaces this process when
# the session starts; submit therefore crossfades the card itself.
if ui.options.get('motion',True):
    win.set_opacity(0.0);card.set_opacity(0.0)
    _entrance=[0]
    def _enter():
        _entrance[0]+=1;t=min(1.0,_entrance[0]/22);ease=1-(1-t)**3
        win.set_opacity(ease);card.set_opacity(ease)
        scale=.94+.06*ease
        cw,ch=round(r(558)*scale),round(r(476)*scale)
        card.set_size_request(cw,ch)
        canvas.move(card,(w-cw)//2,(h-ch)//2)
        if t>=1.0:
            card.set_size_request(r(558),r(476));canvas.move(card,card_x,card_y)
            win.set_opacity(1.0);card.set_opacity(1.0);return False
        return True
    GLib.timeout_add(16,_enter)
begin()
Gtk.main()
