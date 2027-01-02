#!/usr/bin/python3
"""SadiqueOS login and lock screen. Authentication stays with LightDM/PAM.

Layout is derived from the 1672x941 login reference artwork and scaled
adaptively for the live display: the brand, clock, glass card, avatar,
password pill and bottom controls keep the demo proportions on every
size, with a readable floor and content-sized card on small displays.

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
gi.require_version('Pango','1.0')
from gi.repository import Gtk, Gdk, LightDM, GLib, Pango
import midnight as ui
from zoneinfo import ZoneInfo

# Re-use a standard greeter only if the custom client cannot connect on this seat.
client=LightDM.Greeter()
# Central palette hi hai (ui.install).  Accent token parh sakay
# (live session / wahi home) to login bhi user ka chuna rang
# lagaye; LightDM user ke paas token na ho to asal Midnight
# Indigo rehta hai, koi andaza nahi lagta.
try:
    _token=(Path.home()/'.config/sadique/accent-token.txt').read_text().strip()
    if __import__('re').fullmatch(r'#[0-9a-fA-F]{6}',_token):
        ui.options['theme_color']=len(ui.colors)
        ui.options['custom_theme_color']=_token.lower()
        ui.options['adaptive_theme']=False
        ui.options['adaptive_accent']=False
except OSError:
    pass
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
    try:
        data=json.loads(_state_path().read_text())
        return data if isinstance(data,dict) else {}
    except Exception:return {}
def _state_int(state,key):
    try:return int(state.get(key,0))
    except (TypeError,ValueError):return 0
def _save_state(state):
    try:
        path=_state_path();path.parent.mkdir(parents=True,exist_ok=True)
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW,0o600)
        try:os.fchmod(fd,0o600);os.write(fd,json.dumps(state).encode())
        finally:os.close(fd)
    except OSError:pass
def pin_lock_remaining():
    return max(0,_state_int(_load_state(),'locked_until')-int(_time.time()))
def record_pin_failure():
    """5 wrong PINs lock PIN entry; each lock doubles from 5 minutes."""
    state=_load_state()
    state['fails']=_state_int(state,'fails')+1
    if state['fails']>=5:
        locks=_state_int(state,'locks')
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
OUTER=_alpha('glass_alpha',.55);INNER=0.0  # ek hi transparency: andar alag layer nahi
ENTRY=0.0;SIDE_A=0.0;HEAD_A=0.0;LOGIN_A=_alpha('login_alpha',.55)
_glass_provider=[None]
def _glass(css):
    text=css.encode()
    if _glass_provider[0] is None:
        provider=Gtk.CssProvider();provider.load_from_data(text)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),provider,740)
        _glass_provider[0]=provider
    else:
        _glass_provider[0].load_from_data(text)
def _monitor_geom():
    display=Gdk.Display.get_default()
    monitor=display.get_primary_monitor() or display.get_monitor(0)
    return monitor.get_geometry()
def _motion_on():
    return bool(ui.options.get('motion',True)) and \
        bool(ui.options.get('effects',True))
def _motion_css():
    # Reduce Motion (ya effects off) par greeter buttons ki CSS
    # transition band; warna hover/focus naram transition ke saath.
    return ('transition:background-image 140ms ease-out,'
            'border-color 140ms ease-out,box-shadow 140ms ease-out;'
            ) if _motion_on() else ''
def _set_icon(image,name,size):
    """Re-rasterise an icon after a resolution change so it stays sharp."""
    try:
        try:
            factor=max(1,Gdk.Display.get_default().get_monitor(0)
                       .get_scale_factor())
        except Exception:
            factor=1
        image.set_from_pixbuf(ui.pix(name,round(size*factor)))
        image.set_pixel_size(size)
    except Exception:
        pass
geom=_monitor_geom()
w,h=geom.width,geom.height

def _layout_scale(width,height):
    """Reference scale with a readable floor on small displays.

    At 800x600 the old 0.478 reference scale shrank labels to 8px while
    the CSS minimums stayed at 13-15px, so the card children overflowed.
    Keep at least 60% units down to 800x600 and shrink that floor below
    it, so the card always fits both the screen and its content.
    """
    s=ui.reference_scale(width,height)
    floor=min(.60,.60*width/800.0,.60*height/600.0)
    return max(s,floor)

_large_text=[False]
def layout_metrics(width,height,large=None):
    """All greeter geometry derived from the live display size.

    ``large`` is the accessibility large-text mode: type grows while the
    card height, row and wrapped-link allowance grow with it, instead of
    CSS font overrides spilling out of the fixed card.
    """
    if large is None:large=_large_text[0]
    s=_layout_scale(width,height)
    def m(v):return max(1,int(round(v*s)))
    pad_x,pad_top,pad_bottom=m(51),m(44),m(28)
    link_pad_x=max(4,m(8))
    avatar=m(172)
    account_font=max(13,m(40))
    label_font=max(11,m(16))
    entry_font=max(13,m(27))
    pin_font=max(15,m(34))
    link_font=max(11,m(17))
    if large:
        account_font=int(round(account_font*1.16))
        label_font=int(round(label_font*1.16))
        entry_font=int(round(entry_font*1.16))
        pin_font=int(round(pin_font*1.12))
        link_font=int(round(link_font*1.16))
    account_line=int(round(account_font*1.28))
    account_margin=max(6,m(14))
    label_line=int(round(label_font*1.35))
    label_margin=max(8,m(20))
    pass_pad=max(3,m(5))
    eye_size=max(24,m(56))
    eye_icon=max(16,m(34))
    go_w=max(30,m(66))
    go_h=max(26,m(58))
    row_h=max(m(70),go_h+2*pass_pad+2,eye_size+2*pass_pad+2,
              int(round(entry_font*1.35))+2*pass_pad+2)
    entry_min_h=max(8,row_h-2*pass_pad-2)
    divider_h=max(12,m(40))
    row_gap=max(4,m(8))
    link_line=int(round(link_font*1.35))
    link_pad_y=max(2,m(4))
    link_gap=m(18)
    max_card_w=max(180,width-2*max(12,m(24)))
    max_card_h=max(140,height-2*max(12,m(24)))
    card_w=min(m(558),max_card_w)
    # Size request covers the 1px card border too.
    inner_w=max(80,card_w-2*pad_x-2)
    mode_w=max(m(58),int(round(12*link_font*.58))+2*link_pad_x)
    # Links row = mode button + gap + hints button; hint button also
    # carries its own horizontal padding, so reserve all of it to keep
    # the natural card width inside the requested width at every size.
    hint_w=max(40,inner_w-mode_w-link_gap-2*link_pad_x-2)
    hint_chars=max(8,int(hint_w/max(1.0,link_font*.58)))
    # Longest current hint/message wraps inside the card; reserve enough
    # link rows that even the longest one fits without overflow.
    max_message_chars=38
    link_lines=max(2,(max_message_chars+hint_chars-1)//hint_chars)
    links_h=link_lines*link_line+2*link_pad_y
    account_chars=max(8,int((inner_w-m(14))/max(1.0,account_font*.60)))
    label_chars=max(8,int(inner_w/max(1.0,label_font*.60)))
    card_h=max(m(476),pad_top+avatar+account_margin+account_line+
               label_margin+label_line+row_gap+row_h+links_h+pad_bottom+2)
    card_h=min(card_h,max_card_h)
    card_x=max(0,(width-card_w)//2)
    card_y=max(0,(height-card_h)//2)
    brand_x,brand_y=m(48),m(34)
    brand_logo=max(16,m(60))
    brand_gap=max(4,m(10))
    brand_font=max(13,m(31))
    time_x,time_y=m(52),m(112)
    time_font=max(20,m(78))
    time_line=int(round(time_font*1.12))
    date_x=m(56)
    date_y=max(m(202),time_y+time_line+m(4))
    date_font=max(11,m(25))
    tool_widths=[m(58),m(80),m(58),m(58)]
    tool_gap=m(15)
    tool_icon=max(14,m(28))
    tool_h=max(m(52),tool_icon+2)
    tool_font=max(11,m(19))
    sep_h=max(12,m(30))
    controls_w=sum(tool_widths)+3+6*tool_gap
    controls_h=tool_h
    controls_margin=max(12,m(44))
    controls_x=max(0,width-controls_w-controls_margin)
    controls_y=max(0,height-controls_h-controls_margin)
    return {
        's':s,'w':width,'h':height,'large':bool(large),
        'pad_x':pad_x,'pad_top':pad_top,'pad_bottom':pad_bottom,
        'avatar':avatar,'account_font':account_font,
        'account_line':account_line,'account_margin':account_margin,
        'account_chars':account_chars,
        'label_font':label_font,'label_line':label_line,
        'label_margin':label_margin,'label_chars':label_chars,
        'entry_font':entry_font,'pin_font':pin_font,'pass_pad':pass_pad,
        'eye_size':eye_size,'eye_icon':eye_icon,'go_w':go_w,'go_h':go_h,
        'row_h':row_h,'entry_min_h':entry_min_h,'divider_h':divider_h,
        'row_gap':row_gap,'link_font':link_font,'link_line':link_line,
        'link_pad_y':link_pad_y,'link_pad_x':link_pad_x,
        'link_gap':link_gap,'links_h':links_h,
        'card_w':card_w,'card_h':card_h,'card_x':card_x,'card_y':card_y,
        'brand_x':brand_x,'brand_y':brand_y,'brand_logo':brand_logo,
        'brand_gap':brand_gap,'brand_font':brand_font,
        'time_x':time_x,'time_y':time_y,'time_font':time_font,
        'date_x':date_x,'date_y':date_y,'date_font':date_font,
        'tool_widths':tool_widths,'tool_gap':tool_gap,'tool_icon':tool_icon,
        'tool_h':tool_h,'tool_font':tool_font,'sep_h':sep_h,
        'controls_w':controls_w,'controls_h':controls_h,
        'controls_x':controls_x,'controls_y':controls_y,
        'hint_chars':hint_chars,'link_lines':link_lines,
        'entry_pad_left':m(22),'pin_pad_left':m(18),'save_font':m(30),
    }

S=_layout_scale(w,h)
def r(n):return max(1,int(round(n*S)))
M=layout_metrics(w,h)
card_x,card_y=M['card_x'],M['card_y']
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
try:
    from gi.repository import GdkPixbuf as _Pixbuf
except Exception:
    _Pixbuf=None
_wall_src=None
def _load_wallpaper(width,height):
    global _wall_src
    if _Pixbuf is None:return None
    try:
        if _wall_src is None:
            _wall_src=_Pixbuf.Pixbuf.new_from_file(str(ui.assets/'wall.jpg'))
        scale=max(width/_wall_src.get_width(),height/_wall_src.get_height())
        return _wall_src.scale_simple(round(_wall_src.get_width()*scale),
                                      round(_wall_src.get_height()*scale),
                                      _Pixbuf.InterpType.BILINEAR)
    except Exception:
        return None
def _make_card_blur(wall,width,height,x,y,cw,ch):
    if wall is None:return None
    try:
        bw,bh=max(1,int(cw)),max(1,int(ch))
        crop=wall.new_subpixbuf(
            max(0,(wall.get_width()-width)//2+x),
            max(0,(wall.get_height()-height)//2+y),bw,bh)
        return crop.scale_simple(max(8,bw//30),max(8,bh//30),2)\
            .scale_simple(bw,bh,2)
    except Exception:
        return None
_wall_pixbuf=_load_wallpaper(w,h)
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
brand=Gtk.Box(spacing=M['brand_gap'],valign=Gtk.Align.CENTER)
brand_logo=ui.icon('logo',M['brand_logo'])
brand.add(brand_logo)
brand.add(Gtk.Label(label='SadiqueOS',name='brand',valign=Gtk.Align.CENTER))
canvas.put(brand,M['brand_x'],M['brand_y'])

# Clock and date under the brand.
time=Gtk.Label(name='time',xalign=0)
day=Gtk.Label(name='date',xalign=0)
canvas.put(time,M['time_x'],M['time_y'])
canvas.put(day,M['date_x'],M['date_y'])
def tick():
    now=datetime.datetime.now(ZoneInfo('Asia/Karachi'))
    time.set_text(now.strftime('%I:%M %p'))
    day.set_text(now.strftime('%A, %d %B'))
    GLib.timeout_add_seconds(60-now.second,tick)
    return False
tick()

# Centered glass card.
card=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,name='loginbox',spacing=0)
card.set_size_request(M['card_w'],M['card_h'])
# Frosted card backdrop: blurred wallpaper card ke peeche, taake
# streak card ke andar sharp na guzre aur text saaf parha jaye.
# Card ka apna alpha (login_alpha) is ke oopar rehta hai.
_card_blur=_make_card_blur(_wall_pixbuf,w,h,card_x,card_y,
                           M['card_w'],M['card_h'])
_blur_area=None
if _card_blur is not None:
    _blur_area=Gtk.DrawingArea();_blur_area.set_size_request(M['card_w'],M['card_h'])
    def _draw_card_blur(widget,cr):
        import cairo as _cairo
        _w,_h=widget.get_allocated_width(),widget.get_allocated_height()
        _rad=max(6,r(34))
        cr.save()
        cr.new_path()
        cr.arc(_w-_rad,_rad,_rad,-1.5708,0);cr.arc(_w-_rad,_h-_rad,_rad,0,1.5708)
        cr.arc(_rad,_h-_rad,_rad,1.5708,3.1416);cr.arc(_rad,_rad,_rad,3.1416,4.7124)
        cr.close_path();cr.clip()
        _pb=_card_blur if (_card_blur is not None and
            (_w,_h)==(_card_blur.get_width(),_card_blur.get_height())) else (
            _card_blur.scale_simple(_w,_h,2) if _card_blur is not None else None)
        if _pb is not None:
            Gdk.cairo_set_source_pixbuf(cr,_pb,0,0);cr.paint()
        cr.restore();return False
    _blur_area.connect('draw',_draw_card_blur)
    if _motion_on():_blur_area.set_opacity(0.0)
    canvas.put(_blur_area,card_x,card_y)
canvas.put(card,card_x,card_y)
_shaking=[False]
_shake_source=[None]
def _cancel_shake():
    sid=_shake_source[0];_shake_source[0]=None
    if sid is not None:
        try:GLib.source_remove(sid)
        except Exception:pass
    _shaking[0]=False
def shake():
    # Wrong-password shake; skipped entirely when motion is reduced.
    if _shaking[0] or not _motion_on():return
    _shaking[0]=True
    offsets=[r(12),-r(12),r(9),-r(9),r(5),-r(5),0]
    def step(index=0):
        if not _shaking[0]:return False
        offset=offsets[index]
        canvas.move(card,card_x+offset,card_y)
        if _blur_area is not None:canvas.move(_blur_area,card_x+offset,card_y)
        if index+1<len(offsets):
            _shake_source[0]=GLib.timeout_add(45,step,index+1)
        else:
            _shaking[0]=False;_shake_source[0]=None
            canvas.move(card,card_x,card_y)
            if _blur_area is not None:canvas.move(_blur_area,card_x,card_y)
        return False
    step()

# Circular avatar: the account picture chosen at install time when
# AccountsService has one, otherwise a gradient disc with the initial.
avatar=Gtk.Box(name='avatar',halign=Gtk.Align.CENTER)
avatar.set_size_request(M['avatar'],M['avatar'])
avatar_draw=Gtk.DrawingArea()
avatar_draw.set_size_request(M['avatar'],M['avatar'])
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
        grad=cairo.RadialGradient(cx+size*.20,cy-size*.24,size*.03,
                                   cx,cy,size*.78)
        grad.add_color_stop_rgb(0,.33,.11,.76)
        grad.add_color_stop_rgb(.58,.08,.09,.36)
        grad.add_color_stop_rgb(1,.047,.196,.388)
        cr.set_source(grad);cr.paint()
        cr.set_source_rgba(1,1,1,.92)
        cr.select_font_face('Lato',cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(size*0.44)
        initial=(display_name[:1] or 'S').upper()
        ext=cr.text_extents(initial)
        cr.move_to(cx-ext.width/2-ext.x_bearing,cy-ext.height/2-ext.y_bearing)
        cr.show_text(initial)
    cr.reset_clip();cr.new_path()
    cr.set_line_width(max(1.5,size*.012));cr.set_source_rgba(.55,.82,1,.66)
    cr.arc(cx,cy,radius-1,0,6.2832);cr.stroke()
    return False
avatar_draw.connect('draw',draw_avatar)
avatar.pack_start(avatar_draw,True,True,0)
card.add(avatar)
account_label=Gtk.Label(label=display_name,name='account',xalign=.5,
                        margin_top=M['account_margin'])
account_label.set_ellipsize(Pango.EllipsizeMode.END)
account_label.set_max_width_chars(M['account_chars'])
card.add(account_label)

# Mode label above the pill: a focused Gtk.Entry hides its
# placeholder, so the placeholder alone cannot tell PIN from password.
entry_label=Gtk.Label(label='Password',name='entrylabel',xalign=0,
                      margin_top=M['label_margin'],margin_left=max(3,r(6)))
entry_label.set_ellipsize(Pango.EllipsizeMode.END)
entry_label.set_max_width_chars(M['label_chars'])
card.add(entry_label)
# Password pill: dots, divider, eye toggle, cyan arrow button.
row=Gtk.Box(name='passrow',spacing=0,margin_top=M['row_gap'],valign=Gtk.Align.CENTER)
row.set_size_request(-1,M['row_h'])
card.add(row)
password=Gtk.Entry(visibility=False,placeholder_text='Password',width_chars=10,max_length=256)
password.set_input_purpose(Gtk.InputPurpose.PASSWORD)
password.set_invisible_char('•')
password.set_sensitive(False)
row.pack_start(password,True,True,0)
def _row_focus(focused):
    ctx=row.get_style_context()
    ctx.add_class('focus') if focused else ctx.remove_class('focus')
    return False
password.connect('focus-in-event',lambda *_: _row_focus(True))
password.connect('focus-out-event',lambda *_: _row_focus(False))
divider=Gtk.Separator(orientation=Gtk.Orientation.VERTICAL,name='passdivider',valign=Gtk.Align.CENTER)
divider.set_size_request(1,M['divider_h'])
row.add(divider)
eye=Gtk.Button(name='eye',tooltip_text='Show password',valign=Gtk.Align.CENTER)
eye.set_size_request(M['eye_size'],M['eye_size'])
eye_image=ui.icon('login-eye',M['eye_icon'])
eye_image.set_halign(Gtk.Align.CENTER);eye_image.set_valign(Gtk.Align.CENTER)
eye.add(eye_image)
eye.get_accessible().set_name('Show password')
def toggle_eye(btn):
    password.set_visibility(not password.get_visibility())
    what='PIN' if mode in ('pin','reset-pin','reset-pin2') else 'password'
    btn.set_tooltip_text(('Hide ' if password.get_visibility() else 'Show ')+what)
    btn.get_accessible().set_name(btn.get_tooltip_text())
    password.grab_focus()
eye.connect('clicked',toggle_eye)
row.add(eye)
go=Gtk.Button(label='→',name='save',sensitive=False,valign=Gtk.Align.CENTER)
go.set_size_request(M['go_w'],M['go_h'])
go.get_accessible().set_name('Log in')
row.add(go)

# Caps Lock gets its own line under the pill; it never replaces the
# Forgot password link or an error message.
caps=Gtk.Label(label='Caps Lock is on',name='caps',margin_top=max(4,r(10)))
caps.set_no_show_all(True)
caps.hide()
card.add(caps)

# Sign-in modes share the one entry pill: password, PIN, and the
# password-verified PIN reset (reset-password -> reset-pin -> confirm).
mode='password';purpose='login';pending_secret=None;prompt_ready=False
new_pin_first=None
links=Gtk.Box(spacing=M['link_gap'],halign=Gtk.Align.CENTER)
mode_btn=Gtk.Button(label='Use PIN',name='help')
mode_btn.set_no_show_all(not pin_available)
hint=Gtk.Button(label='Forgot password?',name='help')
hint_label=hint.get_child()
hint_label.set_line_wrap(True)
hint_label.set_justify(Gtk.Justification.CENTER)
hint_label.set_max_width_chars(M['hint_chars'])
def set_hint(text,underline=False):
    if underline:
        hint.get_child().set_markup('<u>'+GLib.markup_escape_text(text)+'</u>')
    else:
        hint.set_label(text)
set_hint('Forgot password?',underline=True)
_error_source=[None]
_error_active=[False]
def _clear_error_classes():
    _error_source[0]=None
    if not _error_active[0]:return False
    _error_active[0]=False
    for widget in (password,row):
        try:widget.get_style_context().remove_class('error')
        except Exception:pass
    return False
def clear_error():
    sid=_error_source[0];_error_source[0]=None
    if sid is not None:
        try:GLib.source_remove(sid)
        except Exception:pass
    _clear_error_classes()
def mark_error():
    clear_error()
    _error_active[0]=True
    for widget in (password,row):
        try:widget.get_style_context().add_class('error')
        except Exception:pass
    _error_source[0]=GLib.timeout_add(1600,_clear_error_classes)
def hint_clicked(_btn):
    if mode=='pin':
        set_mode('reset-password')
    elif mode=='password':
        set_hint('Ask your administrator to reset.')
hint.connect('clicked',hint_clicked)
def mode_clicked(_btn):
    if mode=='password':
        remaining=pin_lock_remaining()
        if remaining:
            set_hint('PIN locked for %d min. Use password.'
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
controls=Gtk.Box(spacing=M['tool_gap'],valign=Gtk.Align.CENTER)
# Put the controls at their final bottom-right spot up front: moving a
# Gtk.Fixed child from inside its own size-allocate handler is ignored
# (the allocation in progress overwrites it), which left the icons
# stuck in the top-left corner.  Width: 58+80+58+58 buttons, three 1px
# separators and six 15px gaps = 347 reference px, height 52.
controls.set_size_request(M['controls_w'],M['controls_h'])
canvas.put(controls,M['controls_x'],M['controls_y'])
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
tool_widgets=[]
tool_separators=[]
def tool(icon_name,tooltip,callback,width=58):
    b=Gtk.Button(name='tool',tooltip_text=tooltip,valign=Gtk.Align.CENTER)
    image=None
    if icon_name=='EN':
        b.set_label('EN ▾')
    else:
        image=ui.icon(icon_name,M['tool_icon'])
        image.set_halign(Gtk.Align.CENTER);image.set_valign(Gtk.Align.CENTER)
        b.add(image)
    b.get_accessible().set_name(tooltip)
    slot=0 if icon_name=='login-accessibility' else (
        1 if icon_name=='EN' else (2 if icon_name=='wifi' else 3))
    b.set_size_request(M['tool_widths'][slot],M['tool_h'])
    b.connect('clicked',callback)
    controls.add(b)
    tool_widgets.append((b,image,slot,None if icon_name=='EN' else icon_name))
    return b
def separator():
    sep=Gtk.Separator(orientation=Gtk.Orientation.VERTICAL,name='toolsep',valign=Gtk.Align.CENTER)
    sep.set_size_request(1,M['sep_h'])
    controls.add(sep)
    tool_separators.append(sep)
# Accessibility menu: large text, high contrast, on-screen keyboard.
# Glass is the default; large text reshapes the layout adaptively and
# high contrast replaces the glass material only while on.
access_state={'contrast':False,'providers':{}}
def _access_css(key):
    return """
#login {background:#000000;background-image:none;color:#ffffff;}
#loginbox {background:#000000;background-image:none;border:3px solid #ffffff;box-shadow:none;}
#passrow {background:#000000;background-image:none;border:2px solid #ffffff;}
#passrow.focus {border:3px solid #7ff7ff;box-shadow:none;}
#passrow.error {border:3px solid #ffe600;box-shadow:none;}
#login entry {background:#000000;color:#ffffff;caret-color:#ffe600;}
#login entry selection {background:#ffe600;color:#000000;}
#login entry placeholder {color:#e8e8e8;opacity:1;}
#passrow.error entry placeholder {color:#ffe600;}
#help,#entrylabel,#account,#brand,#time,#date,#caps {color:#ffffff;}
#help:hover {color:#ffe600;}
#eye {background:#000000;background-image:none;border:2px solid #ffffff;color:#ffffff;}
#tool {background:#000000;background-image:none;border:2px solid #ffffff;color:#ffffff;}
#tool:hover,#eye:hover {background:#222222;background-image:none;border-color:#ffe600;}
#login #save {background:#ffe600;background-image:none;color:#000000;border:2px solid #ffffff;box-shadow:none;}
#login #save:disabled {background:#000000;color:#ffe600;border:2px solid #ffe600;}
#toolsep {background:#ffffff;}
"""
def _install_access_provider(key):
    screen=Gdk.Screen.get_default()
    old=access_state['providers'].pop(key,None)
    if old is not None:Gtk.StyleContext.remove_provider_for_screen(screen,old)
    provider=Gtk.CssProvider();provider.load_from_data(_access_css(key).encode())
    Gtk.StyleContext.add_provider_for_screen(screen,provider,795)
    access_state['providers'][key]=provider
    access_state[key]=True
    if key=='contrast':
        try:wallpaper.set_opacity(0.0)
        except Exception:pass
        if _blur_area is not None:
            try:_blur_area.set_opacity(0.0)
            except Exception:pass
def _remove_access_provider(key):
    screen=Gdk.Screen.get_default()
    old=access_state['providers'].pop(key,None)
    if old is not None:Gtk.StyleContext.remove_provider_for_screen(screen,old)
    access_state[key]=False
    if key=='contrast':
        try:wallpaper.set_opacity(1.0)
        except Exception:pass
        if _blur_area is not None:
            try:_blur_area.set_opacity(1.0)
            except Exception:pass
def toggle_large_text(_item):
    _large_text[0]=not _large_text[0]
    relayout(geom)
    set_hint('Large text on.' if _large_text[0] else 'Large text off.')
    password.grab_focus()
def toggle_high_contrast(_item):
    if 'contrast' in access_state['providers']:_remove_access_provider('contrast')
    else:_install_access_provider('contrast')
    set_hint('High contrast on.' if access_state['contrast']
             else 'High contrast off.')
    password.grab_focus()
def open_keyboard(_item):
    import shutil
    if shutil.which('onboard'):
        subprocess.Popen(['onboard'])
        set_hint('On-screen keyboard opened.')
    else:
        set_hint('On-screen keyboard unavailable.')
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
            ('Large text',_large_text[0],toggle_large_text),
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

def _main_css():
    return f"""
#login {{background-color:#060d2b;background-image:url("{(ui.assets/'wall.jpg').as_uri()}"),linear-gradient(150deg,#10275e,#060d2b 60%,#1a1450);background-size:cover;background-position:center;border:0;color:white;font-family:Lato;}}
#brand {{font-size:{M['brand_font']}px;font-weight:600;color:white;}}
#time {{font-size:{M['time_font']}px;font-weight:300;color:white;}}
#date {{font-size:{M['date_font']}px;font-weight:400;color:#eef4ff;}}
#loginbox {{background:linear-gradient(150deg,rgba(20,92,172,.55),rgba(5,12,48,.74) 55%,rgba(36,26,112,.56));border:1px solid #2ea8d8;border-radius:{r(34)}px;box-shadow:0 0 {r(34)}px rgba(0,150,255,.28),inset 0 1px 0 rgba(140,225,255,.55),inset 0 0 {r(42)}px rgba(30,110,230,.22);padding:{M['pad_top']}px {M['pad_x']}px {M['pad_bottom']}px;}}
#avatar {{background:radial-gradient(ellipse at 65% 25%,#541dc2,#101656 64%,#0c3263);border:1px solid rgba(130,210,255,.55);border-radius:{r(999)}px;box-shadow:inset 2px 1px {r(15)}px rgba(17,185,255,.74),0 0 {r(20)}px rgba(104,46,255,.33);}}
#account {{font-size:{M['account_font']}px;font-weight:600;color:white;}}
#passrow {{background:linear-gradient(120deg,rgba(16,38,96,.72),rgba(8,18,58,.78));border:1px solid #2c4f9e;border-radius:{r(15)}px;padding:{M['pass_pad']}px;box-shadow:inset 0 1px 8px rgba(90,170,255,.18);}}
#passrow.focus {{border-color:#4fa9e8;box-shadow:0 0 0 1px rgba(110,215,255,.35),0 0 14px rgba(0,170,255,.28),inset 0 1px 8px rgba(90,170,255,.22);}}
#passrow.error {{border-color:#ff5a7a;box-shadow:0 0 0 1px rgba(255,90,122,.55),0 0 16px rgba(255,60,100,.55),inset 0 1px 8px rgba(90,170,255,.18);}}
#passrow.error entry placeholder {{color:#ffb3c1;}}
#passrow.error entry {{caret-color:#ff9db0;}}
#login entry {{border-radius:{r(11)}px;background:transparent;border:0;box-shadow:none;color:white;font-size:{M['entry_font']}px;font-weight:500;min-height:{M['entry_min_h']}px;letter-spacing:{r(3)}px;padding:0 {M['entry_pad_left']}px;caret-color:#7ee7ff;}}
#login entry:disabled {{color:rgba(255,255,255,.72);}}
#login entry.pin {{font-size:{M['pin_font']}px;letter-spacing:{r(18)}px;padding-left:{M['pin_pad_left']}px;}}
#login entry placeholder {{color:#a9c2e8;opacity:1;}}
#login entry selection {{background-color:rgba(0,196,245,.55);color:white;}}
#passdivider {{background:rgba(190,215,255,.38);min-width:1px;}}
#eye {{background:transparent;border:0;box-shadow:none;padding:0;}}
#eye:hover {{background:rgba(90,170,255,.16);border-radius:{r(11)}px;}}
#eye:focus {{border:1px solid #8ef0ff;border-radius:{r(11)}px;box-shadow:0 0 0 2px rgba(110,225,255,.45),0 0 {r(12)}px rgba(0,190,255,.35);}}
#login #save {{padding:0;background:linear-gradient(110deg,#037abe,#4533da,#7122c7);color:white;font-size:{M['save_font']}px;font-weight:600;min-width:{max(0,M['go_w']-2)}px;min-height:{max(0,M['go_h']-2)}px;border:1px solid rgba(130,200,255,.72);border-radius:{r(12)}px;box-shadow:inset 0 1px 4px rgba(119,255,255,.95),inset 0 -3px 5px rgba(8,14,72,.35),0 8px 22px rgba(40,20,130,.45),0 0 18px rgba(80,60,240,.35);{_motion_css()}}}
#login #save:hover {{background:linear-gradient(110deg,#0a8fd8,#5544ee,#8232dc);border-color:#a8e6ff;box-shadow:inset 0 1px 4px rgba(160,255,255,.98),inset 0 -3px 5px rgba(8,14,72,.30),0 10px 26px rgba(40,20,150,.50),0 0 24px rgba(100,70,255,.48);}}
#login #save:active {{background:linear-gradient(110deg,#02649e,#3527b8,#55189f);box-shadow:inset 0 2px 8px rgba(4,10,54,.55),0 4px 12px rgba(40,20,130,.35);}}
#login #save:focus {{border-color:#9ff4ff;box-shadow:0 0 0 2px rgba(110,225,255,.55),inset 0 1px 4px rgba(140,255,255,.95),0 0 20px rgba(90,70,255,.48);}}
#login #save:disabled {{background:linear-gradient(110deg,#2a4d78,#3a357e,#46307c);color:#d8e4ff;border-color:#5a6d9d;box-shadow:none;opacity:.88;}}
#caps {{font-size:{max(10,r(15))}px;color:#ffd23d;}}
#entrylabel {{font-size:{M['label_font']}px;font-weight:600;color:#c9dcfa;}}
#help {{background:transparent;border:0;box-shadow:none;color:#eef4ff;font-size:{M['link_font']}px;padding:{M['link_pad_y']}px {M['link_pad_x']}px;}}
#help:hover {{color:#8ef0ff;}}
#help:focus {{color:#8ef0ff;box-shadow:0 0 0 1px rgba(110,225,255,.45);border-radius:{r(8)}px;}}
#tool {{background:linear-gradient(150deg,rgba(20,48,110,.62),rgba(6,12,42,.72));border:1px solid #35619f;border-radius:{r(14)}px;box-shadow:inset 0 1px 0 rgba(140,205,255,.35);color:white;font-size:{M['tool_font']}px;font-weight:600;padding:0;{_motion_css()}}}
#tool:hover {{background:linear-gradient(150deg,rgba(30,70,150,.7),rgba(10,20,64,.78));border-color:#4da3dd;}}
#tool:active {{background:linear-gradient(150deg,rgba(12,32,80,.82),rgba(4,9,30,.86));}}
#tool:focus {{border-color:#8ef0ff;box-shadow:inset 0 1px 0 rgba(190,240,255,.35),0 0 0 2px rgba(110,225,255,.50);}}
#toolsep {{background:rgba(210,230,255,.38);min-width:1px;}}
"""
def _glass_css():
    return f"""
#loginbox {{background-image:radial-gradient(circle at 18% 0%,rgba(150,220,255,.16),transparent 46%),linear-gradient(150deg,rgba(20,92,172,{LOGIN_A}),rgba(5,12,48,{LOGIN_A}) 55%,rgba(36,26,112,{LOGIN_A}));border:1px solid rgba(90,200,240,.55);box-shadow:0 {r(12)}px {r(38)}px rgba(0,2,22,.52),0 0 {r(30)}px rgba(0,150,255,.22),inset 0 1px 0 rgba(190,240,255,.45),inset 0 0 {r(34)}px rgba(50,130,255,.20);}}
#passrow {{background-image:linear-gradient(120deg,rgba(16,38,96,{ENTRY}),rgba(8,18,58,{ENTRY}));border:1px solid rgba(120,200,255,.38);box-shadow:inset 0 1px 8px rgba(90,170,255,.18),inset 0 -1px 0 rgba(0,5,30,.25);}}
#login #save {{background-image:linear-gradient(110deg,#037abe,#4533da,#7122c7);border-color:rgba(130,200,255,.72);box-shadow:inset 0 1px 4px rgba(119,255,255,.95),inset 0 -3px 5px rgba(8,14,72,.35),0 8px 22px rgba(40,20,130,.45),0 0 18px rgba(80,60,240,.35);}}
#login #save:hover {{background-image:linear-gradient(110deg,#0a8fd8,#5544ee,#8232dc);border-color:#a8e6ff;box-shadow:inset 0 1px 4px rgba(160,255,255,.98),inset 0 -3px 5px rgba(8,14,72,.30),0 10px 26px rgba(40,20,150,.50),0 0 24px rgba(100,70,255,.48);}}
#login #save:active {{background-image:linear-gradient(110deg,#02649e,#3527b8,#55189f);box-shadow:inset 0 2px 8px rgba(4,10,54,.55),0 4px 12px rgba(40,20,130,.35);}}
#login #save:focus {{background-image:linear-gradient(110deg,#037abe,#4533da,#7122c7);border-color:#9ff4ff;box-shadow:0 0 0 2px rgba(110,225,255,.55),inset 0 1px 4px rgba(140,255,255,.95),0 0 20px rgba(90,70,255,.48);}}
#login #save:disabled {{background-image:linear-gradient(110deg,#2a4d78,#3a357e,#46307c);color:#d8e4ff;border-color:#5a6d9d;box-shadow:none;opacity:.88;}}
#passrow.focus {{border-color:#7cd7ff;}}
#passrow.error {{border-color:#ff5a7a;}}
#login entry {{background:transparent;background-image:none;border:0;box-shadow:none;}}
#help,#help:hover,#help:active {{background:transparent;background-image:none;border:0;box-shadow:none;color:#eef4ff;padding:{M['link_pad_y']}px {M['link_pad_x']}px;}}
#help:focus {{background:transparent;border:0;color:#8ef0ff;box-shadow:0 0 0 1px rgba(110,225,255,.45);border-radius:{r(8)}px;}}
#help:hover,#help:active {{color:#8ef0ff;}}
#eye,#eye:hover {{background:transparent;background-image:none;border:0;box-shadow:none;}}
#eye:hover {{background:rgba(90,170,255,.16);border-radius:{r(11)}px;}}
#eye:focus {{background:transparent;border:1px solid #8ef0ff;border-radius:{r(11)}px;box-shadow:0 0 0 2px rgba(110,225,255,.45),0 0 {r(12)}px rgba(0,190,255,.35);}}
#tool {{background-image:linear-gradient(150deg,rgba(20,48,110,{INNER}),rgba(6,12,42,{INNER}));border:1px solid rgba(120,200,255,.38);box-shadow:inset 0 1px 0 rgba(190,240,255,.28);}}
#tool:hover {{background-image:linear-gradient(150deg,rgba(30,70,150,{ENTRY}),rgba(10,20,64,{ENTRY}));border-color:#4da3dd;}}
#tool:active {{background-image:linear-gradient(150deg,rgba(12,32,80,.82),rgba(4,9,30,.86));}}
#tool:focus {{border-color:#8ef0ff;box-shadow:inset 0 1px 0 rgba(190,240,255,.28),0 0 0 2px rgba(110,225,255,.50);}}
#login label {{text-shadow:0 1px 4px rgba(0,4,24,.65);}}
#login entry placeholder {{color:#c9dcfa;opacity:1;}}
"""
css=Gtk.CssProvider()
_css_registered=[False]
def apply_styles():
    css.load_from_data(_main_css().encode())
    if not _css_registered[0]:
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,720)
        _css_registered[0]=True
    _glass(_glass_css())
    for key in list(access_state['providers']):
        _install_access_provider(key)
apply_styles()
if ui.options.get('contrast',False):
    _install_access_provider('contrast')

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
    password.set_alignment(0.0)  # PIN caret beech mein nahi, shuru mein
    ctx=password.get_style_context()
    ctx.add_class('pin') if pin_mode else ctx.remove_class('pin')
    clear_error()
    # Show password/PIN har mode mein (user 2027-01-02): aankh
    # hamesha dikhe, mode badalnay par wapas hidden se shuru.
    eye.set_visible(True)
    eye.set_tooltip_text('Show PIN' if pin_mode else 'Show password')
    eye.get_accessible().set_name(eye.get_tooltip_text())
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
    go.set_sensitive(bool(password.get_text()))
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
    go.set_sensitive(bool(password.get_text()))
    password.grab_focus()
_fade_generation=[0]
_fade_source=[None]
def fade_card(target,duration=260):
    # Crossfade helper: card opacity eases to target (submit -> dimmed
    # while PAM checks, failure -> back).  Motion off = instant.  A new
    # fade cancels any older fade so success/dim callbacks cannot fight.
    if _entrance_running[0]:_finish_entrance()
    gen=_fade_generation[0]+1;_fade_generation[0]=gen
    sid=_fade_source[0];_fade_source[0]=None
    if sid is not None:
        try:GLib.source_remove(sid)
        except Exception:pass
    if not _motion_on():
        card.set_opacity(target);return
    start=card.get_opacity();steps=max(1,duration//16);state=[0]
    def step():
        if _fade_generation[0]!=gen:return False
        state[0]+=1;t=min(1.0,state[0]/steps)
        card.set_opacity(start+(target-start)*(1-(1-t)**3))
        if t>=1.0:
            _fade_source[0]=None
            return False
        return True
    _fade_source[0]=GLib.timeout_add(16,step)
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
                set_hint('PIN too easy. Choose another.')
                password.set_text('');password.grab_focus();return
            new_pin_first=text
            set_mode('reset-pin2')
            set_hint('Enter the new PIN again.')
            return
        if text!=new_pin_first:
            new_pin_first=None
            set_mode('reset-pin')
            set_hint('PINs did not match. Try again.')
            return
        try:
            write_pin_record(text)
        except OSError:
            set_hint('Could not save PIN. Use password.')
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
            set_hint('PIN locked for %d min. Use password.'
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
            set_hint('Password confirmed. Choose new PIN.')
            return
        if mode=='pin':record_pin_success()
        try:
            if g.start_session_sync('sadique'):return
        except GLib.Error:pass
        fade_card(1.0)
        set_hint('Could not start your session.')
        password.set_sensitive(True);go.set_sensitive(True)
        password.grab_focus()
    else:
        fade_card(1.0)
        if purpose=='reset':
            set_mode('reset-password')
            set_hint('Incorrect password. PIN not reset.')
        elif mode=='pin':
            remaining=record_pin_failure()
            if remaining:
                set_mode('password')
                set_hint('PIN locked for %d min. Use password.'
                         %max(1,round(remaining/60)))
            else:
                set_hint('Incorrect PIN. Try again.')
        else:
            set_hint('Incorrect password. Try again.')
        purpose='login'
        password.set_sensitive(True);go.set_sensitive(True)
        password.grab_focus()
        mark_error()
        shake()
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
    if _error_active[0]:clear_error()
    go.set_sensitive(bool(field.get_text()))  # khaali field par arrow band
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
_entrance_running=[False]
_entrance_source=[None]
def _finish_entrance():
    """Stop the entrance timeline and snap every layer to its final state."""
    sid=_entrance_source[0];_entrance_source[0]=None
    if sid is not None:
        try:GLib.source_remove(sid)
        except Exception:pass
    _entrance_running[0]=False
    card.set_size_request(M['card_w'],M['card_h'])
    canvas.move(card,card_x,card_y)
    card.set_opacity(1.0)
    if _blur_area is not None:
        _blur_area.set_size_request(M['card_w'],M['card_h'])
        canvas.move(_blur_area,card_x,card_y)
        _blur_area.set_opacity(0.0 if access_state.get('contrast') else 1.0)
    for widget,x,y in ((brand,M['brand_x'],M['brand_y']),
                       (time,M['time_x'],M['time_y']),
                       (day,M['date_x'],M['date_y']),
                       (controls,M['controls_x'],M['controls_y'])):
        widget.set_opacity(1.0);canvas.move(widget,x,y)
    return False
def _start_entrance():
    if not _motion_on():
        _finish_entrance();return
    card.set_opacity(0.0)
    for widget in (brand,time,day,controls):widget.set_opacity(0.0)
    if _blur_area is not None:_blur_area.set_opacity(0.0)
    started=_time.monotonic();duration=.42
    _entrance_running[0]=True
    def seg(t,a,b):
        if t<=a:return 0.0
        if t>=b:return 1.0
        x=(t-a)/(b-a)
        return 1-(1-x)**3
    def step():
        if not _entrance_running[0]:return False
        t=min(1.0,(_time.monotonic()-started)/duration)
        ce=seg(t,0.0,0.78)
        settle=seg(t,0.0,0.82)
        rise=round(r(16)*(1-settle))
        card.set_opacity(ce)
        canvas.move(card,card_x,card_y+rise)
        if _blur_area is not None:
            canvas.move(_blur_area,card_x,card_y+rise)
            _blur_area.set_opacity(0.0 if access_state.get('contrast') else ce)
        be=seg(t,0.08,0.62)
        brand.set_opacity(be)
        canvas.move(brand,M['brand_x']-round(r(12)*(1-be)),M['brand_y'])
        te=seg(t,0.14,0.72)
        time.set_opacity(te)
        canvas.move(time,M['time_x'],M['time_y']+round(r(9)*(1-te)))
        de=seg(t,0.20,0.78)
        day.set_opacity(de)
        canvas.move(day,M['date_x'],M['date_y']+round(r(9)*(1-de)))
        coe=seg(t,0.28,1.0)
        controls.set_opacity(coe)
        canvas.move(controls,M['controls_x'],M['controls_y']+round(r(10)*(1-coe)))
        if t>=1.0:
            _entrance_source[0]=None
            _finish_entrance()
            return False
        return True
    _entrance_source[0]=GLib.timeout_add(16,step)

_relayout_pending=[False]
def _on_display_changed(*_):
    if _relayout_pending[0]:return False
    _relayout_pending[0]=True
    def _run():
        _relayout_pending[0]=False
        try:
            new_geom=_monitor_geom()
            if ((new_geom.width,new_geom.height)!=(w,h) or
                    (new_geom.x,new_geom.y)!=(geom.x,geom.y)):
                relayout(new_geom)
        except Exception:
            pass
        return False
    GLib.timeout_add(80,_run)
    return False

def relayout(new_geom):
    """Recompute every size/position after a monitor/resolution change."""
    global geom,w,h,S,M,card_x,card_y,_wall_pixbuf,_card_blur
    if _shaking[0]:_cancel_shake()
    if _entrance_running[0]:_finish_entrance()
    old_w,old_h=w,h
    geom=new_geom
    w,h=geom.width,geom.height
    S=_layout_scale(w,h)
    M=layout_metrics(w,h)
    card_x,card_y=M['card_x'],M['card_y']
    win.set_default_size(w,h)
    if (old_w,old_h)!=(w,h):
        try:win.resize(w,h)
        except Exception:pass
    win.move(geom.x,geom.y)
    _wall_pixbuf=_load_wallpaper(w,h)
    wallpaper.set_size_request(w,h);wallpaper.queue_resize()
    _set_icon(brand_logo,'logo',M['brand_logo'])
    brand.set_spacing(M['brand_gap'])
    canvas.move(brand,M['brand_x'],M['brand_y'])
    canvas.move(time,M['time_x'],M['time_y'])
    canvas.move(day,M['date_x'],M['date_y'])
    card.set_size_request(M['card_w'],M['card_h'])
    canvas.move(card,card_x,card_y)
    avatar.set_size_request(M['avatar'],M['avatar'])
    avatar_draw.set_size_request(M['avatar'],M['avatar'])
    avatar_draw.queue_draw()
    account_label.set_margin_top(M['account_margin'])
    try:account_label.set_max_width_chars(M['account_chars'])
    except Exception:pass
    entry_label.set_margin_top(M['label_margin'])
    entry_label.set_margin_left(max(3,r(6)))
    try:entry_label.set_max_width_chars(M['label_chars'])
    except Exception:pass
    row.set_margin_top(M['row_gap'])
    row.set_size_request(-1,M['row_h'])
    divider.set_size_request(1,M['divider_h'])
    eye.set_size_request(M['eye_size'],M['eye_size'])
    _set_icon(eye_image,'login-eye',M['eye_icon'])
    go.set_size_request(M['go_w'],M['go_h'])
    caps.set_margin_top(max(4,r(10)))
    links.set_spacing(M['link_gap'])
    try:
        hint_label.set_max_width_chars(M['hint_chars'])
        hint.queue_resize();links.queue_resize()
    except Exception:pass
    controls.set_spacing(M['tool_gap'])
    controls.set_size_request(M['controls_w'],M['controls_h'])
    canvas.move(controls,M['controls_x'],M['controls_y'])
    for button,image,slot,icon_name in tool_widgets:
        button.set_size_request(M['tool_widths'][slot],M['tool_h'])
        if image is not None and icon_name:
            _set_icon(image,icon_name,M['tool_icon'])
    for sep in tool_separators:sep.set_size_request(1,M['sep_h'])
    _card_blur=_make_card_blur(_wall_pixbuf,w,h,card_x,card_y,
                               M['card_w'],M['card_h'])
    if _blur_area is not None:
        _blur_area.set_size_request(M['card_w'],M['card_h'])
        canvas.move(_blur_area,card_x,card_y)
        _blur_area.queue_draw()
    apply_styles()
    wallpaper.queue_draw();canvas.queue_draw();win.queue_draw()

_screen=Gdk.Screen.get_default()
for _signal in ('size-changed','monitors-changed'):
    try:_screen.connect(_signal,_on_display_changed)
    except Exception:pass

_initial_motion=_motion_on()
if _initial_motion:
    card.set_opacity(0.0)
    for _widget in (brand,time,day,controls):_widget.set_opacity(0.0)
    if _blur_area is not None:_blur_area.set_opacity(0.0)
win.show_all()
caps.hide()
# Entrance: the card rises a few pixels while it fades in and the silk
# wallpaper is opaque from the very first frame -- fading the whole window
# in from transparent was the black gap between Plymouth and login.
# Brand, clock/date and controls stagger in with a small slide so the
# screen feels alive without moving settled text.  Motion off shows the
# final state immediately.  Note: a true crossfade into the desktop is
# not possible from the greeter -- LightDM replaces this process when the
# session starts; submit therefore crossfades the card itself.
if _initial_motion:
    _start_entrance()
if pin_available and not pin_lock_remaining():
    set_mode('pin')
else:
    set_mode('password')
    if pin_available:
        _remaining=pin_lock_remaining()
        if _remaining:
            set_hint('PIN locked for %d min. Use password.'
                     %max(1,round(_remaining/60)))
begin()
Gtk.main()
