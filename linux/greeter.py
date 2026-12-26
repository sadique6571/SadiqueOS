#!/usr/bin/python3
"""SadiqueOS login and lock screen. Authentication stays with LightDM/PAM.

Layout measurements are taken from the 1672x941 login reference artwork
(20-Login.jpg) and scaled with ref_px(), so the brand, clock, glass card,
avatar, password pill and bottom controls keep the demo proportions on
every display size.

PIN sign-in: the 4-digit PIN is sent to PAM exactly like a password
(the greeter never stores or compares it).  A PAM helper on the
installed system verifies it against the salted scrypt record at
/var/lib/sadique/pin/<username>.json (root:lightdm 0660, directory
0770) written by the installer backend; without that helper a PIN
attempt simply fails like a wrong password and password sign-in is
unaffected.  The greeter adds its own persisted lockout on top (5
wrong PINs -> PIN entry locked, doubling from 5 minutes) and a
password-verified PIN reset that rewrites the same hash record.
The plain PIN is never written anywhere.
"""
import base64, cairo, datetime, gi, hashlib, json, os, secrets, subprocess
import time as _time  # plain `time` is the clock label below
from pathlib import Path
gi.require_version('Gtk','3.0')
gi.require_version('LightDM','1')
from gi.repository import Gtk, Gdk, LightDM, GLib
import midnight as ui
from zoneinfo import ZoneInfo

# Re-use a standard greeter only if the custom client cannot connect on this seat.
client=LightDM.Greeter()
ui.install()

# Account shown on the card: the first real user LightDM knows about
# (name, display name and AccountsService picture), so a username or
# picture chosen in the installer appears here without hardcoding.
username='sadique';display_name='Sadique';user_image=None
try:
    for _user in LightDM.UserList.get_instance().get_users():
        if _user.get_name():
            username=_user.get_name()
            display_name=_user.get_real_name() or _user.get_display_name() or username
            user_image=_user.get_image() or None
            break
except Exception:
    pass
PIN_DIR=Path(os.environ.get('SADIQUE_PIN_DIR','/var/lib/sadique/pin'))
PIN_FILE=PIN_DIR/(username+'.json')
pin_available=PIN_FILE.is_file()
WEAK_PINS={'0000','1111','2222','3333','4444','5555','6666','7777','8888','9999',
    '1234','4321','0123','3210','1212','2121','1122','2580','0852','6969','1004','2000'}
def _state_path():
    if os.access(PIN_DIR,os.W_OK):return PIN_DIR/('pin-state-'+username+'.json')
    return Path.home()/'.cache'/('sadique-pin-state-'+username+'.json')
def _load_state():
    try:return json.loads(_state_path().read_text())
    except Exception:return {}
def _save_state(state):
    try:
        path=_state_path();path.parent.mkdir(parents=True,exist_ok=True)
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW,0o600)
        try:os.fchmod(fd,0o600);os.write(fd,json.dumps(state).encode())
        finally:os.close(fd)
    except OSError:pass
def pin_lock_remaining():
    return max(0,int(_load_state().get('locked_until',0)-_time.time()))
def record_pin_failure():
    """5 wrong PINs lock PIN entry; each lock doubles from 5 minutes."""
    state=_load_state()
    state['fails']=int(state.get('fails',0))+1
    if state['fails']>=5:
        locks=int(state.get('locks',0))
        state['locked_until']=_time.time()+min(3600,300*(2**locks))
        state['locks']=locks+1;state['fails']=0
    _save_state(state)
    return pin_lock_remaining()
def record_pin_success():
    state=_load_state()
    state.update(fails=0,locks=0,locked_until=0)
    _save_state(state)
def write_pin_record(pin_text):
    """Replace the salted scrypt PIN record (password-verified reset)."""
    salt=secrets.token_bytes(16)
    digest=hashlib.scrypt(pin_text.encode(),salt=salt,n=32768,r=8,p=1,
                          dklen=32,maxmem=64*1024*1024)
    record={'version':1,'username':username,'kdf':'scrypt','n':32768,'r':8,'p':1,
            'salt':base64.b64encode(salt).decode(),
            'hash':base64.b64encode(digest).decode()}
    tmp=PIN_DIR/('.'+username+'.json.tmp')
    fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW,0o660)
    try:
        os.fchmod(fd,0o660);os.write(fd,json.dumps(record).encode())
    finally:os.close(fd)
    os.replace(tmp,PIN_FILE)

def _alpha(name,fallback):
    fn=getattr(ui,name,None)
    try:return float(fn()) if callable(fn) else fallback
    except Exception:return fallback
OUTER=_alpha('glass_alpha',.40);INNER=_alpha('inner_alpha',.16)
ENTRY=_alpha('entry_alpha',.22);SIDE_A=_alpha('sidebar_alpha',.12);HEAD_A=_alpha('header_alpha',.14);LOGIN_A=_alpha('login_alpha',.44)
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
# Sharp silk wallpaper as the bottom canvas layer, drawn by hand:
# the shared outer-glass window paint covers the CSS background
# image, which is why login used to sit on flat indigo.  An opaque
# wallpaper child under the translucent glass card keeps the silk
# visible through the card and guarantees no black first frame.
_wall_pixbuf=None
try:
    from gi.repository import GdkPixbuf as _Pixbuf
    _src=_Pixbuf.Pixbuf.new_from_file(str(ui.assets/'wall.jpg'))
    _scale=max(w/_src.get_width(),h/_src.get_height())
    _wall_pixbuf=_src.scale_simple(round(_src.get_width()*_scale),
                                   round(_src.get_height()*_scale),
                                   _Pixbuf.InterpType.BILINEAR)
except Exception:
    _wall_pixbuf=None
wallpaper=Gtk.DrawingArea()
wallpaper.set_size_request(w,h)
def draw_wallpaper(widget,cr):
    if _wall_pixbuf is not None:
        cr.save()
        cr.translate((w-_wall_pixbuf.get_width())/2,(h-_wall_pixbuf.get_height())/2)
        Gdk.cairo_set_source_pixbuf(cr,_wall_pixbuf,0,0)
        cr.paint();cr.restore()
    else:
        cr.set_source_rgb(.024,.051,.169);cr.paint()
    return False
wallpaper.connect('draw',draw_wallpaper)
canvas.put(wallpaper,0,0)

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
# Frosted card backdrop: blurred wallpaper card ke peeche, taake
# streak card ke andar sharp na guzre aur text saaf parha jaye.
# Card ka apna alpha (login_alpha) is ke oopar rehta hai.
_card_blur=None
if _wall_pixbuf is not None:
    try:
        _bw,_bh=r(558),r(476)
        _crop=_wall_pixbuf.new_subpixbuf(
            max(0,( _wall_pixbuf.get_width()-w)//2+card_x),
            max(0,(_wall_pixbuf.get_height()-h)//2+card_y),_bw,_bh)
        _card_blur=_crop.scale_simple(max(8,_bw//30),max(8,_bh//30),2)\
            .scale_simple(_bw,_bh,2)
    except Exception:
        _card_blur=None
if _card_blur is not None:
    _blur_area=Gtk.DrawingArea();_blur_area.set_size_request(r(558),r(476))
    def _draw_card_blur(widget,cr):
        import cairo as _cairo
        _w,_h=widget.get_allocated_width(),widget.get_allocated_height()
        _rad=r(34)
        cr.save()
        cr.new_path()
        cr.arc(_w-_rad,_rad,_rad,-1.5708,0);cr.arc(_w-_rad,_h-_rad,_rad,0,1.5708)
        cr.arc(_rad,_h-_rad,_rad,1.5708,3.1416);cr.arc(_rad,_rad,_rad,3.1416,4.7124)
        cr.close_path();cr.clip()
        _pb=_card_blur if (_w,_h)==(_card_blur.get_width(),_card_blur.get_height()) else _card_blur.scale_simple(_w,_h,2)
        Gdk.cairo_set_source_pixbuf(cr,_pb,0,0);cr.paint()
        cr.restore();return False
    _blur_area.connect('draw',_draw_card_blur)
    if ui.options.get('motion',True):_blur_area.set_opacity(0.0)
    canvas.put(_blur_area,card_x,card_y)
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
        if _card_blur is not None:canvas.move(_blur_area,card_x+offsets[index],card_y)
        if index+1<len(offsets):
            GLib.timeout_add(45,step,index+1)
        else:
            shaking=False
        return False
    step()

# Circular avatar: the account picture chosen at install time when
# AccountsService has one, otherwise a gradient disc with the initial.
avatar=Gtk.Box(name='avatar',halign=Gtk.Align.CENTER)
avatar.set_size_request(r(172),r(172))
avatar_draw=Gtk.DrawingArea()
avatar_draw.set_size_request(r(172),r(172))
_avatar_pixbuf=None
if user_image:
    try:
        from gi.repository import GdkPixbuf
        _avatar_pixbuf=GdkPixbuf.Pixbuf.new_from_file(user_image)
    except Exception:
        _avatar_pixbuf=None
def draw_avatar(widget,cr):
    import cairo
    size=min(widget.get_allocated_width(),widget.get_allocated_height())
    cx=cy=size/2;radius=size/2-2
    cr.arc(cx,cy,radius,0,6.2832);cr.clip()
    if _avatar_pixbuf is not None:
        scale=max(size/_avatar_pixbuf.get_width(),size/_avatar_pixbuf.get_height())
        cr.save();cr.translate(cx-_avatar_pixbuf.get_width()*scale/2,
                               cy-_avatar_pixbuf.get_height()*scale/2)
        cr.scale(scale,scale);Gdk.cairo_set_source_pixbuf(cr,_avatar_pixbuf,0,0)
        cr.paint();cr.restore()
    else:
        grad=cairo.LinearGradient(0,0,size,size)
        grad.add_color_stop_rgb(0,.05,.35,.85);grad.add_color_stop_rgb(1,.10,.75,.95)
        cr.set_source(grad);cr.paint()
        cr.set_source_rgba(1,1,1,.92)
        cr.select_font_face('Lato',cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(size*0.44)
        initial=(display_name[:1] or 'S').upper()
        ext=cr.text_extents(initial)
        cr.move_to(cx-ext.width/2-ext.x_bearing,cy-ext.height/2-ext.y_bearing)
        cr.show_text(initial)
    cr.reset_clip();cr.new_path()
    cr.set_line_width(1.5);cr.set_source_rgba(.45,.75,1,.55)
    cr.arc(cx,cy,radius-1,0,6.2832);cr.stroke()
    return False
avatar_draw.connect('draw',draw_avatar)
avatar.pack_start(avatar_draw,True,True,0)
card.add(avatar)
card.add(Gtk.Label(label=display_name,name='account',margin_top=r(14)))

# Mode label above the pill: a focused Gtk.Entry hides its
# placeholder, so the placeholder alone cannot tell PIN from password.
entry_label=Gtk.Label(label='Password',name='entrylabel',xalign=0,
                      margin_top=r(20),margin_left=r(6))
card.add(entry_label)
# Password pill: dots, divider, eye toggle, cyan arrow button.
row=Gtk.Box(name='passrow',spacing=0,margin_top=r(8),valign=Gtk.Align.CENTER)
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

# Sign-in modes share the one entry pill: password, PIN, and the
# password-verified PIN reset (reset-password -> reset-pin -> confirm).
mode='password';purpose='login';pending_secret=None;prompt_ready=False
new_pin_first=None
links=Gtk.Box(spacing=r(18),halign=Gtk.Align.CENTER)
mode_btn=Gtk.Button(label='Use PIN',name='help')
mode_btn.set_no_show_all(not pin_available)
hint=Gtk.Button(label='Forgot password?',name='help')
def set_hint(text,underline=False):
    if underline:
        hint.get_child().set_markup('<u>'+GLib.markup_escape_text(text)+'</u>')
    else:
        hint.set_label(text)
set_hint('Forgot password?',underline=True)
def hint_clicked(_btn):
    if mode=='pin':
        set_mode('reset-password')
    elif mode=='password':
        set_hint('Ask your administrator to reset it.')
hint.connect('clicked',hint_clicked)
def mode_clicked(_btn):
    if mode=='password':
        remaining=pin_lock_remaining()
        if remaining:
            set_hint('PIN locked. Try again in %d min, or use your password.'
                     %max(1,round(remaining/60)))
            return
        set_mode('pin')
    elif mode in ('reset-pin','reset-pin2'):
        cancel_reset()
    else:
        set_mode('password')
mode_btn.connect('clicked',mode_clicked)
links.add(mode_btn)
links.add(hint)
card.pack_end(links,False,False,0)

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
# Accessibility menu: large text, high contrast, on-screen keyboard.
# Glass is the default; high contrast replaces it only while on.
access_state={'large':False,'contrast':False,'providers':{}}
def _access_provider(key,css):
    screen=Gdk.Screen.get_default()
    old=access_state['providers'].pop(key,None)
    if old is not None:
        Gtk.StyleContext.remove_provider_for_screen(screen,old)
        return False
    provider=Gtk.CssProvider();provider.load_from_data(css.encode())
    Gtk.StyleContext.add_provider_for_screen(screen,provider,795)
    access_state['providers'][key]=provider
    return True
def toggle_large_text(_item):
    access_state['large']=_access_provider('large',f'''
#login entry {{font-size:{r(34)}px;min-height:{r(64)}px;}}
#account {{font-size:{r(48)}px;}}
#help {{font-size:{max(15,r(21))}px;}}
#entrylabel {{font-size:{max(15,r(20))}px;}}
#time {{font-size:{r(88)}px;}}
#date {{font-size:{r(30)}px;}}
''')
    set_hint('Large text on.' if access_state['large'] else 'Large text off.')
    password.grab_focus()
def toggle_high_contrast(_item):
    access_state['contrast']=_access_provider('contrast','''
#login {background:#000000;background-image:none;color:#ffffff;}
#loginbox {background:#000000;background-image:none;border:3px solid #ffffff;box-shadow:none;}
#passrow {background:#000000;background-image:none;border:2px solid #ffffff;}
#login entry {background:#000000;color:#ffffff;caret-color:#ffe600;}
#login entry placeholder {color:#e8e8e8;opacity:1;}
#help,#entrylabel,#account,#brand,#time,#date {color:#ffffff;}
#tool {background:#000000;background-image:none;border:2px solid #ffffff;color:#ffffff;}
#login #save {background:#ffe600;color:#000000;border:2px solid #ffffff;box-shadow:none;}
''')
    set_hint('High contrast on.' if access_state['contrast']
             else 'High contrast off.')
    password.grab_focus()
def open_keyboard(_item):
    import shutil
    if shutil.which('onboard'):
        subprocess.Popen(['onboard'])
        set_hint('On-screen keyboard opened.')
    else:
        set_hint('On-screen keyboard (onboard) is not in this image yet.')
    password.grab_focus()
def accessibility_menu(btn):
    menu=Gtk.Menu()
    # Rounded glass menu needs an RGBA visual, else the popup window
    # paints black square corners around the rounded CSS.
    visual=menu.get_screen().get_rgba_visual()
    if visual is not None:menu.set_visual(visual)
    menu.set_app_paintable(True)
    def shape_menu(widget):
        # Cut the square window corners to the rounded CSS radius so no
        # black corners show even without a compositor.
        win=widget.get_window()
        if win is None:return
        w,h=widget.get_allocated_width(),widget.get_allocated_height()
        r=28;region=cairo.Region()
        region.union(cairo.RectangleInt(r,0,w-2*r,h))
        region.union(cairo.RectangleInt(0,r,w,h-2*r))
        for cx,cy in ((r,r),(w-r,r),(r,h-r),(w-r,h-r)):
            for dy in range(-r,r):
                dx=int((r*r-dy*dy)**0.5)
                region.union(cairo.RectangleInt(cx-dx,cy+dy,2*dx,1))
        win.shape_combine_region(region,0,0)
    menu.connect('realize',shape_menu)
    menu.connect('map',shape_menu)
    menu.connect('size-allocate',lambda w,a:shape_menu(w))
    for label,active,fn in [
            ('Large text',access_state['large'],toggle_large_text),
            ('High contrast',access_state['contrast'],toggle_high_contrast)]:
        item=Gtk.CheckMenuItem(label=label,active=active)
        item.connect('toggled',fn)
        menu.append(item)
    item=Gtk.MenuItem(label='On-screen keyboard')
    item.connect('activate',open_keyboard)
    menu.append(item)
    menu.show_all()
    menu.popup_at_widget(btn,Gdk.Gravity.NORTH,Gdk.Gravity.SOUTH,None)
    # GTK may reset the shape while popping up; re-apply once mapped.
    GLib.timeout_add(60,lambda:(shape_menu(menu),False)[1])
tool('login-accessibility','Accessibility: large text, high contrast, keyboard',
     accessibility_menu)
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
#login {{background-color:#060d2b;background-image:url("{(ui.assets/'wall.jpg').as_uri()}"),linear-gradient(150deg,#10275e,#060d2b 60%,#1a1450);background-size:cover;background-position:center;border:0;color:white;font-family:Lato;}}
#brand {{font-size:{r(31)}px;font-weight:600;color:white;}}
#time {{font-size:{r(78)}px;font-weight:300;color:white;}}
#date {{font-size:{r(25)}px;font-weight:400;color:#eef4ff;}}
#loginbox {{background:linear-gradient(150deg,rgba(20,92,172,.55),rgba(5,12,48,.74) 55%,rgba(36,26,112,.56));border:1px solid #2ea8d8;border-radius:{r(34)}px;box-shadow:0 0 {r(34)}px rgba(0,150,255,.28),inset 0 1px 0 rgba(140,225,255,.55),inset 0 0 {r(42)}px rgba(30,110,230,.22);padding:{r(44)}px {r(51)}px {r(28)}px;}}
#avatar {{background:radial-gradient(circle at 35% 30%,#1d4f92,#0a1238 72%);border:1px solid #3d7fb8;border-radius:{r(999)}px;box-shadow:inset 0 0 {r(26)}px rgba(40,140,255,.35),0 0 {r(18)}px rgba(0,160,255,.22);}}
#account {{font-size:{r(40)}px;font-weight:600;color:white;}}
#passrow {{background:linear-gradient(120deg,rgba(16,38,96,.72),rgba(8,18,58,.78));border:1px solid #2c4f9e;border-radius:{r(15)}px;padding:{r(5)}px;box-shadow:inset 0 1px 8px rgba(90,170,255,.18);}}
#login entry {{border-radius:{r(11)}px;background:transparent;border:0;box-shadow:none;color:white;font-size:{r(27)}px;min-height:{r(54)}px;letter-spacing:{r(3)}px;padding-left:{r(22)}px;caret-color:#7ee7ff;}}
#login entry.large {{font-size:{r(30)}px;}}
#login entry.pin {{font-size:{r(34)}px;letter-spacing:{r(18)}px;padding-left:{r(18)}px;}}
#login entry placeholder {{color:#a9c2e8;opacity:1;}}
#login entry.error {{border:2px solid #ff5a7a;box-shadow:0 0 14px rgba(255,60,100,.65);}}
#passdivider {{background:rgba(190,215,255,.38);min-width:1px;}}
#eye {{background:transparent;border:0;box-shadow:none;padding:0;}}
#eye:hover {{background:rgba(90,170,255,.14);border-radius:{r(11)}px;}}
#login #save {{padding:0;background:linear-gradient(135deg,#00dcf5,#00a4e8);color:white;font-size:{r(30)}px;font-weight:600;min-width:{r(66)}px;min-height:{r(58)}px;border:1px solid #54e9ff;border-radius:{r(12)}px;box-shadow:0 0 {r(16)}px rgba(0,200,255,.45);}}
#login #save:disabled {{background:linear-gradient(135deg,#00dcf5,#00a4e8);color:white;opacity:.85;}}
#caps {{font-size:{max(12,r(15))}px;color:#ffd23d;}}
#entrylabel {{font-size:{max(13,r(16))}px;font-weight:600;color:#c9dcfa;}}
#help {{background:transparent;border:0;box-shadow:none;color:#eef4ff;font-size:{max(13,r(17))}px;padding:{r(4)}px;}}
#tool {{background:linear-gradient(150deg,rgba(20,48,110,.62),rgba(6,12,42,.72));border:1px solid #35619f;border-radius:{r(14)}px;box-shadow:inset 0 1px 0 rgba(140,205,255,.35);color:white;font-size:{r(19)}px;font-weight:600;padding:0;}}
#tool:hover {{background:linear-gradient(150deg,rgba(30,70,150,.7),rgba(10,20,64,.78));border-color:#4da3dd;}}
#toolsep {{background:rgba(210,230,255,.38);min-width:1px;}}
""".encode())
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,720)
# Login glass family (740 > midnight 730): card at login_alpha (~0.44),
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
#login entry placeholder {{color:#c9dcfa;opacity:1;}}
''')

def set_mode(new_mode):
    global mode,new_pin_first
    mode=new_mode
    pin_mode=mode in ('pin','reset-pin','reset-pin2')
    password.set_text('')
    password.set_visibility(False)
    password.set_max_length(4 if pin_mode else 256)
    password.set_input_purpose(
        (Gtk.InputPurpose.PIN if hasattr(Gtk.InputPurpose,'PIN')
         else Gtk.InputPurpose.DIGITS) if pin_mode else Gtk.InputPurpose.PASSWORD)
    password.set_placeholder_text(
        {'password':'Password','pin':'4-digit PIN',
         'reset-password':'Your password','reset-pin':'New 4-digit PIN',
         'reset-pin2':'Confirm new PIN'}[mode])
    entry_label.set_text(
        {'password':'Password','pin':'PIN','reset-password':'Reset PIN — your password',
         'reset-pin':'New 4-digit PIN','reset-pin2':'Confirm new PIN'}[mode])
    password.set_alignment(0.5 if pin_mode else 0.0)
    ctx=password.get_style_context()
    ctx.add_class('pin') if pin_mode else ctx.remove_class('pin')
    ctx.remove_class('error')
    eye.set_visible(not pin_mode)
    mode_btn.set_label({'password':'Use PIN','pin':'Use password',
                        'reset-password':'Back to PIN','reset-pin':'Cancel',
                        'reset-pin2':'Cancel'}[mode])
    if mode=='pin':
        set_hint('Forgot PIN? Reset with password',underline=True)
    elif mode=='password':
        set_hint('Forgot password?',underline=True)
    elif mode=='reset-password':
        set_hint('Enter your password to reset your PIN.')
    if mode not in ('reset-pin','reset-pin2'):new_pin_first=None
    password.set_sensitive(True)
    go.set_sensitive(True)
    password.grab_focus()
def prompt(g,caption,kind):
    global prompt_ready,pending_secret
    if kind!=LightDM.PromptType.SECRET:
        g.respond(username)
        return
    prompt_ready=True
    if pending_secret is not None:
        secret,pending_secret=pending_secret,None
        g.respond(secret)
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
def send_secret(secret):
    global pending_secret
    fade_card(.55)
    go.set_sensitive(False)
    password.set_sensitive(False)
    password.set_visibility(False)
    password.set_text('')
    if prompt_ready:
        client.respond(secret)
    else:
        pending_secret=secret
def submit(*_):
    global purpose,new_pin_first
    if not go.get_sensitive():return
    text=password.get_text()
    if mode in ('reset-pin','reset-pin2'):
        # Already password-verified; collect and store the new PIN hash.
        if not (len(text)==4 and text.isdigit()):
            set_hint('PIN must be exactly 4 digits.');password.grab_focus();return
        if mode=='reset-pin':
            if text in WEAK_PINS:
                set_hint('That PIN is too easy to guess. Choose another.')
                password.set_text('');password.grab_focus();return
            new_pin_first=text
            set_mode('reset-pin2')
            set_hint('Enter the new PIN again.')
            return
        if text!=new_pin_first:
            new_pin_first=None
            set_mode('reset-pin')
            set_hint('PINs did not match. Choose a new PIN.')
            return
        try:
            write_pin_record(text)
        except OSError:
            set_hint('Could not save the new PIN. Sign in with your password.')
            cancel_reset(to_password=True)
            return
        record_pin_success()
        new_pin_first=None
        purpose='login'
        try:client.cancel_authentication()
        except Exception:pass
        set_mode('pin')
        set_hint('PIN updated. Enter your new PIN.')
        GLib.timeout_add(350,begin)
        return
    if mode=='pin':
        remaining=pin_lock_remaining()
        if remaining:
            set_mode('password')
            set_hint('PIN locked. Try again in %d min, or use your password.'
                     %max(1,round(remaining/60)))
            return
        if not (len(text)==4 and text.isdigit()):
            set_hint('Enter your 4-digit PIN.');password.grab_focus();return
        purpose='login'
        send_secret(text)
        return
    if not text:set_hint('Enter your password.');password.grab_focus();return
    purpose='reset' if mode=='reset-password' else 'login'
    send_secret(text)
def cancel_reset(to_password=False):
    global purpose,new_pin_first
    purpose='login';new_pin_first=None
    try:client.cancel_authentication()
    except Exception:pass
    set_mode('password' if to_password else 'pin')
    GLib.timeout_add(350,begin)
def complete(g):
    global purpose,prompt_ready
    prompt_ready=False
    if g.get_is_authenticated():
        if purpose=='reset':
            # Password verified: do not start the session yet, collect
            # the new PIN first (cancel_reset / submit finish the flow).
            fade_card(1.0)
            set_mode('reset-pin')
            set_hint('Password confirmed. Choose a new 4-digit PIN.')
            return
        if mode=='pin':record_pin_success()
        try:
            if g.start_session_sync('sadique'):return
        except GLib.Error:pass
        fade_card(1.0)
        set_hint('Could not start your session.')
    else:
        fade_card(1.0)
        if purpose=='reset':
            set_hint('Incorrect password. PIN not reset.')
            set_mode('reset-password')
        elif mode=='pin':
            remaining=record_pin_failure()
            if remaining:
                set_mode('password')
                set_hint('Too many wrong PINs. PIN locked for %d min; '
                         'use your password.'%max(1,round(remaining/60)))
            else:
                set_hint('Incorrect PIN. Try again.')
        else:
            set_hint('Incorrect password. Try again.')
        purpose='login'
        password.get_style_context().add_class('error')
        shake()
        GLib.timeout_add(1400,lambda:password.get_style_context().remove_class('error') or False)
    GLib.timeout_add(350,begin)
def begin():
    global prompt_ready
    prompt_ready=False
    client.authenticate(username)
    return False
def caps_check(*_):
    keymap=Gdk.Keymap.get_default()
    if keymap and keymap.get_caps_lock_state():
        caps.show()
    else:
        caps.hide()
    return False
def entry_changed(field):
    field.get_style_context().remove_class('error')
    if mode in ('pin','reset-pin','reset-pin2'):
        text=field.get_text();clean=''.join(c for c in text if c.isdigit())[:4]
        if clean!=text:
            field.set_text(clean);field.set_position(len(clean));return
        if len(clean)==4 and go.get_sensitive():
            GLib.idle_add(submit)
password.connect('changed',entry_changed)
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
# Entrance: the card scales 94% -> 100% (size request + recentre on
# the Gtk.Fixed canvas) while the silk wallpaper is opaque from the
# very first frame -- fading the whole window in from transparent was
# the black gap between Plymouth and login.  Motion off shows the
# final state immediately.  Note: a true crossfade into the desktop
# is not possible from the greeter -- LightDM replaces this process when
# the session starts; submit therefore crossfades the card itself.
if ui.options.get('motion',True):
    card.set_opacity(0.0)
    _entrance=[0]
    def _enter():
        _entrance[0]+=1;t=min(1.0,_entrance[0]/22);ease=1-(1-t)**3
        card.set_opacity(ease)
        scale=.94+.06*ease
        cw,ch=round(r(558)*scale),round(r(476)*scale)
        card.set_size_request(cw,ch)
        canvas.move(card,(w-cw)//2,(h-ch)//2)
        _ba=globals().get('_blur_area')
        if _ba is not None:
            _ba.set_opacity(ease);_ba.set_size_request(cw,ch)
            canvas.move(_ba,(w-cw)//2,(h-ch)//2)
        if t>=1.0:
            card.set_size_request(r(558),r(476));canvas.move(card,card_x,card_y)
            card.set_opacity(1.0)
            _ba=globals().get('_blur_area')
            if _ba is not None:
                _ba.set_opacity(1.0);_ba.set_size_request(r(558),r(476))
                canvas.move(_ba,card_x,card_y)
            return False
        return True
    GLib.timeout_add(16,_enter)
if pin_available and not pin_lock_remaining():
    set_mode('pin')
begin()
Gtk.main()
