#!/usr/bin/python3
"""SadiqueOS login and lock screen. Authentication stays with LightDM/PAM."""
import datetime, gi, os, subprocess
gi.require_version('Gtk','3.0')
gi.require_version('LightDM','1')
from gi.repository import Gtk, Gdk, LightDM, GLib
import midnight as ui
from zoneinfo import ZoneInfo

# Re-use a standard greeter only if the custom client cannot connect on this seat.
client=LightDM.Greeter()
ui.install()
geom=Gdk.Display.get_default().get_primary_monitor()
geom=(geom or Gdk.Display.get_default().get_monitor(0)).get_geometry()
w,h=geom.width,geom.height
def px(n):return ui.px(n,w,h)
def ref_px(n):return ui.ref_px(n,w,h)
win=Gtk.Window(name='login',decorated=False)
win.move(geom.x,geom.y)
win.set_default_size(w,h)
win.connect('delete-event',lambda *_:True)
canvas=Gtk.Fixed()
win.add(canvas)
brand=Gtk.Box(spacing=px(6))
brand.add(ui.icon('logo',px(39)))
brand.add(Gtk.Label(label='SadiqueOS',name='brand'))
canvas.put(brand,px(31),px(26))
time=Gtk.Label(name='time')
day=Gtk.Label(name='date')
canvas.put(time,px(35),px(81))
canvas.put(day,px(38),px(150))
def tick():
    now=datetime.datetime.now(ZoneInfo('Asia/Karachi'))
    time.set_text(now.strftime('%I:%M %p'))
    day.set_text(now.strftime('%A, %d %B'))
    GLib.timeout_add_seconds(60-now.second,tick)
    return False
tick()
card=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,name='loginbox',spacing=px(13))
card.set_size_request(px(436),px(366))
card_x,card_y=(w-px(436))//2,(h-px(366))//2
canvas.put(card,card_x,card_y)
shaking=False
def shake():
    # Wrong-password shake; skipped entirely when motion is reduced.
    global shaking
    if shaking or not ui.options.get('motion',True):return
    shaking=True
    offsets=[px(12),-px(12),px(9),-px(9),px(5),-px(5),0]
    def step(index=0):
        global shaking
        canvas.move(card,card_x+offsets[index],card_y)
        if index+1<len(offsets):
            GLib.timeout_add(45,step,index+1)
        else:
            shaking=False
        return False
    step()
avatar=Gtk.Box(name='avatar',halign=Gtk.Align.CENTER)
avatar.add(ui.icon('logo',px(83)))
card.add(avatar)
card.add(Gtk.Label(label='Sadique',name='account'))
row=Gtk.Box(spacing=px(4),margin_top=px(10))
card.add(row)
password=Gtk.Entry(visibility=False,placeholder_text='Password',width_chars=10,max_length=256)
password.set_input_purpose(Gtk.InputPurpose.PASSWORD)
password.set_icon_from_icon_name(Gtk.EntryIconPosition.SECONDARY,'view-reveal-symbolic')
password.connect('icon-press',lambda e,*_:e.set_visibility(not e.get_visibility()))
password.set_sensitive(False)
row.pack_start(password,True,True,0)
go=Gtk.Button(label='→',name='save',sensitive=False)
row.add(go)
hint=Gtk.Button(label='Forgot password?',name='help')
hint.connect('clicked',lambda b:b.set_label('Ask your administrator to reset it.'))
card.pack_end(hint,False,False,0)
controls=Gtk.Box(spacing=px(14))
canvas.put(controls,0,0)
controls.connect('size-allocate',lambda obj,alloc:canvas.move(obj,w-alloc.width-px(26),h-alloc.height-px(26)) if alloc.x!=w-alloc.width-px(26) or alloc.y!=h-alloc.height-px(26) else None)
def confirm(action):
    dialog=Gtk.MessageDialog(transient_for=win,modal=True,text=action+' the computer?',buttons=Gtk.ButtonsType.CANCEL)
    dialog.add_button(action,Gtk.ResponseType.YES)
    result=dialog.run()
    dialog.destroy()
    if result==Gtk.ResponseType.YES:
        try:
            (LightDM.shutdown if action=='Shut down' else LightDM.restart)()
        except GLib.Error:hint.set_label('Power controls unavailable.')
    password.grab_focus()
def tool(label,tooltip,callback):
    b=Gtk.Button(tooltip_text=tooltip)
    if label=='EN':b.set_label(label)
    else:
        b.add(ui.symbol({'Aa':'preferences-desktop-accessibility','↻':'view-refresh','⏻':'system-shutdown'}[label],px(20)))
    b.get_accessible().set_name(tooltip)
    b.set_size_request(px(43),px(40))
    b.connect('clicked',callback)
    controls.add(b)
    return b
def enlarge(btn):
    password.get_style_context().remove_class('large') if password.get_style_context().has_class('large') else password.get_style_context().add_class('large')
    password.grab_focus()
tool('Aa','Large password text',enlarge)
def keyboard(btn):
    layout='pk' if btn.get_label()=='EN' else 'us'
    if subprocess.call(['setxkbmap',layout])==0:btn.set_label('UR' if layout=='pk' else 'EN')
    password.grab_focus()
tool('EN','Switch between US and Pakistan keyboards',keyboard)
tool('↻','Restart',lambda *_:confirm('Restart'))
tool('⏻','Shut down',lambda *_:confirm('Shut down'))
css=Gtk.CssProvider()
css.load_from_data(f"""
#login {{background-image:url("{(ui.assets/'lock.jpg').as_uri()}");background-size:cover; border:0;}}
#brand {{font-size:{px(24)}px;}}
#time {{font-size:{px(62)}px;font-weight:300;}}
#date {{font-size:{px(20)}px;}}
#loginbox {{background:linear-gradient(132deg,rgba(16,75,149,.6),rgba(4,10,38,.76),rgba(29,26,107,.64));border:1px solid #5396d4;border-radius:{px(32)}px;box-shadow:inset 0 2px 14px rgba(48,194,255,.35);padding:{px(34)}px {px(40)}px {px(12)}px;}}
#avatar {{background:linear-gradient(145deg,#18437b,#080d2d,#1f215d);border-radius:{px(72)}px; border:1px solid #477db1;padding:{px(16)}px;}}
#account {{font-size:{px(33)}px;}}
#login entry {{border-radius:{px(13)}px;background:linear-gradient(120deg,#222d67,#0c1743);border-color:#3954ae;font-size:{px(19)}px;min-height:{px(36)}px;}}
#login entry.large {{font-size:{px(26)}px;}}
#login #save {{padding:0 {px(7)}px;background:linear-gradient(135deg,#0261bc,#00c9fa);font-size:{px(24)}px;min-width:{px(38)}px;}}
#login entry.error {{border:2px solid #ff5a7a;box-shadow:0 0 14px rgba(255,60,100,.65);}}
#help {{background:transparent;border:0;font-size:{max(13,px(15))}px;}}
""".encode())
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,720)
def prompt(g,caption,kind):
    if kind!=LightDM.PromptType.SECRET:
        g.respond('sadique')
        return
    password.set_sensitive(True)
    go.set_sensitive(True)
    password.grab_focus()
def submit(*_):
    if not go.get_sensitive():return
    if not password.get_text():hint.set_label('Enter your password.');password.grab_focus();return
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
        hint.set_label('Could not start your session.')
    else:
        hint.set_label('Incorrect password. Try again.')
        password.get_style_context().add_class('error')
        shake()
        GLib.timeout_add(1400,lambda:password.get_style_context().remove_class('error') or False)
    GLib.timeout_add(350,begin)
def begin():
    client.authenticate('sadique')
    return False
def caps_check(*_):
    keymap=Gdk.Keymap.get_default()
    if keymap and keymap.get_caps_lock_state():hint.set_label('Caps Lock is on.')
    elif hint.get_label()=='Caps Lock is on.':hint.set_label('Forgot password?')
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
begin()
Gtk.main()
