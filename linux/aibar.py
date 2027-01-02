#!/usr/bin/python3
"""Sadique AI bar — Skydive jesa top bar, hamesha sab ke upar.

Search bar ki tarah screen ke upar darmiyan mein rehta hai.  Form
sikhana: har field ki jagah dikhao + sirf label batao, AI labels
yaad kar leta hai (details save nahi hotin).  Bharna: info do
("Naam: ..., Sheher: ... bharo") ya panel mein likho, AI pointer ke
saath khud bhar deta hai.  Submit site ke apne button par hota hai,
command milte hi foran, alag confirm nahi.  Field badal
jaye to panel mein us label par click karke nayi jagah dikha do.
"""
import gi, os, re, subprocess, sys, tempfile, threading
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GLib, Pango
import cairo as _cairo
import midnight as ui
import localai
ui.install()

screen = Gdk.Display.get_default().get_monitor(0).get_geometry()
W, H = screen.width, screen.height
def px(n): return ui.px(n, W, H)
def ref_px(n): return ui.ref_px(n, W, H)

accent = ui.accent_color()
BAR_W = min(ref_px(520), W - 40)  # compact Skydive pill

win = Gtk.Window(title='Sadique AI')
win.set_name('aibar')  # midnight.py gives it a denser glass floor
win.set_wmclass('sadique-ai-bar', 'sadique-ai-bar')
win.set_decorated(False)
win.set_keep_above(True)
win.set_skip_taskbar_hint(True)
win.set_skip_pager_hint(True)
win.set_type_hint(Gdk.WindowTypeHint.UTILITY)
win.set_default_size(BAR_W, -1)
win.move((W - BAR_W) // 2, ref_px(18))
try:
    ui.round_edges(win, ref_px(24))
except Exception:
    pass

css = Gtk.CssProvider()
# Pill glass ghana rakho: outer alpha .40 par peeche ki app (Store
# search, Writer tab) pill ke andar se parhi jati thi aur blur kam
# lagta tha.  .74 outer + .42 entry par picom blur saaf dikhta hai
# aur placeholder/status peeche ke text se nahi takrata.  Koi pink
# border nahi — close/reject/stop sab theme ke cyan/white kinare par.
css.load_from_data(f'''
window {{background-image:{ui.glass_gradient(False, ui.glass_alpha())};
 border:1px solid rgba(140,205,255,.42);border-radius:{ref_px(30)}px;
 box-shadow:inset 0 1px 0 rgba(190,240,255,.40),0 14px 34px rgba(0,4,28,.50);}}
label {{color:#ffffff;font-weight:600;
 text-shadow:0 1px 4px rgba(0,2,18,.85),0 0 2px rgba(0,2,18,.65);}}
#tag {{color:#eaf4ff;}}
#bubble {{background-image:none;
 border:1px solid rgba(150,215,255,.55);
 border-radius:{ref_px(16)}px;padding:{px(7)}px {px(12)}px;
 color:#ffffff;font-weight:600;font-size:{ref_px(15)}px;}}
#listening {{color:#7ff4ff;font-weight:bold;}}
#task {{color:#e3d9ff;font-size:95%;}}
#who {{font-weight:bold;}}
entry {{background-image:none;
 border:1px solid rgba(150,215,255,.70);border-radius:999px;
 padding:0 {px(14)}px;min-height:{ref_px(40)}px;color:#ffffff;
 font-size:{ref_px(16)}px;font-weight:600;
 caret-color:#7ff4ff;
 box-shadow:inset 0 1px 0 rgba(190,240,255,.35),inset 0 -8px 14px rgba(0,8,36,.45);}}
entry placeholder {{color:#ffffff;opacity:1;font-weight:bold;}}
entry selection {{background-color:#1fb6e8;color:#ffffff;}}
button {{border-radius:999px;padding:0;min-height:{ref_px(40)}px;min-width:{ref_px(40)}px;
 font-size:{ref_px(16)}px;
 background-image:none;border:1px solid rgba(140,205,255,.42);
 color:white;box-shadow:inset 0 2px 0 rgba(225,250,255,.42),
  inset 0 -10px 16px rgba(0,5,35,.48),0 5px 14px rgba(0,0,0,.32);}}
button:hover {{border-color:#7fe9ff;box-shadow:inset 0 2px 0 rgba(240,253,255,.60),
 0 0 16px rgba(0,210,255,.30);}}
button#approve {{background-image:linear-gradient(130deg,{ui._rgba(ui._shade(accent,0.82),ui.accent_alpha())},{ui._rgba(accent,ui.accent_alpha())} 55%,{ui._rgba(ui._shade(accent,1.18),ui.accent_alpha())});
 border:1px solid #7ff4ff;font-weight:600;}}
button#reject,button#close {{border-color:rgba(190,225,255,.55);color:#ffffff;}}
button#close {{font-size:{ref_px(21)}px;font-weight:700;padding:0;}}
button#mic {{padding:0;}}
button#reject:hover,button#close:hover {{border-color:#ffffff;
 box-shadow:inset 0 2px 0 rgba(240,253,255,.60),0 0 14px rgba(140,205,255,.35);}}
button label {{margin:0;padding:0;}}
#panel {{background-image:none;
 border:1px solid rgba(140,205,255,.30);border-radius:{ref_px(16)}px;
 padding:{px(10)}px {px(12)}px;}}
'''.encode())
# 755: midnight theme (745) / daylight (750) se oopar taake pill ka
# placeholder/glass un ke rang se dab na jaye; contrast (760) phir bhi jeet-ta hai.
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, 755)

def label(s, name=''):
    return Gtk.Label(label=s, xalign=0, name=name, wrap=True)

def glass_button(title, fn, name=''):
    b = Gtk.Button(label=title, name=name, valign=Gtk.Align.CENTER,
                   halign=Gtk.Align.CENTER)
    # ✕ glyph button ke bilkul centre mein: label ko dono taraf
    # centre align karo, warna font baseline ki wajah se X oopar
    # chipka lagta tha. Icon-only button square bhi rakho.
    child = b.get_child()
    if child is not None:
        child.set_xalign(0.5); child.set_yalign(0.5)
        child.set_halign(Gtk.Align.CENTER)
        child.set_valign(Gtk.Align.CENTER)
        child.set_margin_start(0); child.set_margin_end(0)
        child.set_margin_top(0); child.set_margin_bottom(0)
    if len(title) <= 1:
        b.set_size_request(ref_px(40), ref_px(40))
    b.connect('clicked', lambda _: fn())
    return b

root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(6),
               border_width=px(7))
win.add(root)

def close_pill():
    """✕ / Esc / Alt+F4: pill asal mein band ho.  Pehle sirf
    Gtk.main_quit tha aur tour-ai-closed mein pill khuli reh gayi
    thi — ab kaam/glow/pointer/timer sab rok kar window chhupa kar
    main loop band karo, taake band hona picture mein bhi dikhe."""
    state = globals().get('work') or {}
    q = globals().get('task_queue')
    if q is not None:
        q.clear()
    state['stop'] = True
    state['active'] = False
    if globals().get('_chat') is not None:
        _chat['gen'] += 1
    run = globals().get('run_state') or {}
    run['stop'] = True
    for name in ('glow', 'pointer'):
        widget = globals().get(name)
        if widget is not None:
            try:
                widget.stop() if name == 'glow' else widget.hide()
            except Exception:
                pass
    win.hide()
    Gtk.main_quit()
    return True

bar_row = Gtk.Box(spacing=px(6))
_ai_icon=ui.icon('ai', ref_px(30));_ai_icon.set_valign(Gtk.Align.CENTER);_ai_icon.set_margin_start(px(4))
bar_row.pack_start(_ai_icon, False, False, 0)
entry = Gtk.Entry(placeholder_text='AI ko bolo…')
# Placeholder ka rang screen-level providers se dab jata tha (dim
# gray, parha nahi jata tha) — entry par apna provider lazmi jeete.
_entry_css = Gtk.CssProvider()
_entry_css.load_from_data(
    b'entry placeholder {color:#ffffff;opacity:1;font-weight:bold;}'
    b'entry {color:#ffffff;font-weight:600;caret-color:#7ff4ff;}'
    b'entry selection {background-color:#1fb6e8;color:#ffffff;}')
entry.get_style_context().add_provider(_entry_css, 800)
bar_row.pack_start(entry, True, True, 0)
mic_btn = glass_button('', lambda: set_status(
    'Voice: chota model download hone ke baad chalegi — abhi likh kar bolo.'),
    'mic')
# Mic aur ✕ baray aur button ke bilkul centre mein.
mic_btn.set_size_request(ref_px(44), ref_px(44))
mic_btn.set_halign(Gtk.Align.CENTER); mic_btn.set_valign(Gtk.Align.CENTER)
_mic_img = ui.symbol('audio-input-microphone', ref_px(24))
_mic_img.set_halign(Gtk.Align.CENTER); _mic_img.set_valign(Gtk.Align.CENTER)
_mic_img.set_margin_start(0); _mic_img.set_margin_end(0)
_mic_img.set_margin_top(0); _mic_img.set_margin_bottom(0)
mic_btn.set_image(_mic_img)
mic_btn.set_always_show_image(True)
mic_btn.set_tooltip_text('Voice')
mic_btn.get_accessible().set_name('Voice')
bar_row.pack_start(mic_btn, False, False, 0)
stop_btn = glass_button('■ Stop', lambda: stop_work(), 'reject')
stop_btn.set_no_show_all(True)
bar_row.pack_start(stop_btn, False, False, 0)
# Koi confirm step nahi: pehla Enter ya bolna hi command hai aur
# kaam foran hota hai. Pill par sirf ek hi ✕ hai — band karne wala.
close_btn = glass_button('✕', close_pill, 'close')
close_btn.set_size_request(ref_px(44), ref_px(44))
close_btn.set_halign(Gtk.Align.CENTER); close_btn.set_valign(Gtk.Align.CENTER)
close_btn.set_tooltip_text('Band karo (Esc)')
close_btn.get_accessible().set_name('Close')
bar_row.pack_start(close_btn, False, False, 0)
root.pack_start(bar_row, False, False, 0)

listen_label = label('● Listening', 'listening')
listen_label.set_no_show_all(True)
task_label = label('', 'task')
task_label.set_no_show_all(True)
status = label('', 'bubble')
status.set_no_show_all(True)
status.set_line_wrap(True)
status.set_ellipsize(Pango.EllipsizeMode.NONE)
_status_chars = max(24, min(52, int(BAR_W / (ref_px(15) * 0.62))))
status.set_width_chars(_status_chars)
status.set_max_width_chars(_status_chars)
# Status sirf placeholder mein tha, lekin focused entry par GTK
# placeholder dikhata hi nahi — step/approval text gayab rehta tha.
# Ab status ho to pill ke neeche ek chhoti si line khul jati hai,
# status khatam ho to pill wapas compact.
root.pack_start(status, False, False, 0)

panel_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)

_status_timer = [None]
_status_shown = [None]
_last_status = ['']
def set_status(text, seconds=6):
    # Sirf compact pill: status entry ke placeholder mein, panel nahi.
    # Change-guard: wahi status dobara aaye to redraw/layout nahi.
    if text == _status_shown[0] and not text:
        return
    _status_shown[0] = text
    if text:
        _last_status[0] = text
    status.set_text(text)
    status.set_visible(bool(text))
    entry.set_placeholder_text(text[:90] if text else 'AI ko bolo…')
    if _status_timer[0]:
        GLib.source_remove(_status_timer[0])
        _status_timer[0] = None
    if text:
        def _hide():
            _status_timer[0] = None
            _status_shown[0] = ''
            status.set_visible(False)
            if not work.get('active'):
                entry.set_placeholder_text('AI ko bolo…')
            return False
        _status_timer[0] = GLib.timeout_add(int(seconds * 1000), _hide) if seconds else None

def show_panel(card):
    # Panel band hai — sirf upar compact pill rahegi.
    for child in panel_box.get_children():
        child.destroy()

def panel_card(title, detail=''):
    card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(7),
                   name='panel')
    card.add(label(title, 'who'))
    if detail:
        card.add(label(detail, 'tag'))
    return card

# --- AI pointer: jahan kaam kare, wahan nazar aaye ---
class AIPointer(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.POPUP)
        self.set_wmclass('sadique-ai-pointer', 'sadique-ai-pointer')
        self.set_decorated(False)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_app_paintable(True)
        visual = self.get_screen().get_rgba_visual()
        if visual:
            self.set_visual(visual)
        self.move(0, 0)
        self.resize(W, H)
        self.x, self.y = W // 2, ref_px(90)
        self.caption = ''
        self.marks = []
        self.pulse_r = 0
        self._anim = None
        self.connect('draw', self._draw)
        self.connect('realize', lambda w: w.input_shape_combine_region(
            _cairo.Region()))

    def _draw(self, _w, cr):
        cr.set_operator(_cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(_cairo.OPERATOR_OVER)
        x, y = self.x, self.y
        for i, (mx, my, mlabel) in enumerate(self.marks):
            cr.new_path()
            cr.arc(mx, my, 17, 0, 6.2832)
            cr.set_source_rgba(0.05, 0.12, 0.42, .92)
            cr.fill_preserve()
            cr.set_source_rgba(0.45, 0.95, 1.0, .95)
            cr.set_line_width(2.2)
            cr.stroke()
            cr.select_font_face('Sans', _cairo.FONT_SLANT_NORMAL,
                                _cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(17)
            cr.set_source_rgba(1, 1, 1, 1)
            num = str(i + 1)
            cr.move_to(mx - cr.text_extents(num).width / 2, my + 6)
            cr.show_text(num)
            cr.set_font_size(15)
            cr.move_to(mx + 24, my + 5)
            cr.show_text(mlabel)
        for r, a in ((30, .16), (21, .28)):
            cr.arc(x, y, r, 0, 6.2832)
            cr.set_source_rgba(0.1, 0.85, 1.0, a)
            cr.fill()
        if self.pulse_r:
            cr.arc(x, y, self.pulse_r, 0, 6.2832)
            cr.set_source_rgba(0.45, 0.95, 1.0,
                               max(0.0, 0.85 - self.pulse_r / 60.0))
            cr.set_line_width(3)
            cr.stroke()
        cr.arc(x, y, 15, 0, 6.2832)
        cr.set_source_rgba(0.55, 0.97, 1.0, .95)
        cr.set_line_width(2.5)
        cr.stroke()
        cr.move_to(x, y)
        cr.line_to(x, y + 30)
        cr.line_to(x + 8, y + 22)
        cr.line_to(x + 13, y + 34)
        cr.line_to(x + 18, y + 31)
        cr.line_to(x + 13, y + 20)
        cr.line_to(x + 23, y + 20)
        cr.close_path()
        cr.set_source_rgba(1, 1, 1, 1)
        cr.fill_preserve()
        cr.set_source_rgba(0.0, 0.55, 0.85, 1)
        cr.set_line_width(2)
        cr.stroke()
        if self.caption:
            text = 'Sadique AI — ' + self.caption
            cr.select_font_face('Sans', _cairo.FONT_SLANT_NORMAL,
                                _cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(17)
            tw = cr.text_extents(text).width
            if tw > W - 90:
                text = text[:max(10, int(len(text) * (W - 90) / tw))] + '…'
                tw = cr.text_extents(text).width
            cw, ch = tw + 34, 42
            cx = min(max(10, x + 30), W - cw - 10)
            cy = min(max(10, y + 34), H - ch - 10)
            r = 14
            cr.new_sub_path()
            cr.arc(cx + cw - r, cy + r, r, -1.5708, 0)
            cr.arc(cx + cw - r, cy + ch - r, r, 0, 1.5708)
            cr.arc(cx + r, cy + ch - r, r, 1.5708, 3.1416)
            cr.arc(cx + r, cy + r, r, 3.1416, 4.7124)
            cr.close_path()
            cr.set_source_rgba(0.05, 0.10, 0.34, .88)
            cr.fill_preserve()
            cr.set_source_rgba(0.45, 0.92, 1.0, .9)
            cr.set_line_width(1.6)
            cr.stroke()
            cr.set_source_rgba(1, 1, 1, 1)
            cr.move_to(cx + 17, cy + 28)
            cr.show_text(text)
        return False

    def _damage(self, x, y):
        # Poori screen redraw nahi — sirf pointer + caption wali
        # jagah.  Fullscreen queue_draw har frame CPU khata tha.
        self.queue_draw_area(max(0, int(x) - 60), max(0, int(y) - 60),
                             560, 180)

    def move_to(self, tx, ty, caption, done=None):
        self.caption = caption
        self.show_all()
        sx, sy = self.x, self.y
        steps = 42  # ahista cursor: user dekh kar correction de sake
        state = {'i': 0}
        if self._anim:
            GLib.source_remove(self._anim)
        def tick():
            state['i'] += 1
            t = state['i'] / steps
            ease = 1 - (1 - t) ** 3
            self._damage(self.x, self.y)
            self.x = sx + (tx - sx) * ease
            self.y = sy + (ty - sy) * ease
            self._damage(self.x, self.y)
            if state['i'] >= steps:
                self._anim = None
                if done:
                    done()
                return False
            return True
        self._anim = GLib.timeout_add(16, tick)

    def pulse(self, done=None):
        state = {'r': 6}
        def tick():
            state['r'] += 4
            self.pulse_r = state['r']
            self._damage(self.x, self.y)
            if state['r'] >= 52:
                self.pulse_r = 0
                self._damage(self.x, self.y)
                if done:
                    done()
                return False
            return True
        GLib.timeout_add(16, tick)

pointer = AIPointer()

# --- Edge glow: AI kaam kar raha hai to screen ke kinare chamakte hain ---
class EdgeGlow(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.POPUP)
        self.set_wmclass('sadique-ai-glow', 'sadique-ai-glow')
        self.set_decorated(False)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_app_paintable(True)
        visual = self.get_screen().get_rgba_visual()
        if visual:
            self.set_visual(visual)
        self.move(0, 0)
        self.resize(W, H)
        self.phase = 0
        self._timer = None
        self.connect('draw', self._draw)
        self.connect('realize', lambda w: w.input_shape_combine_region(
            _cairo.Region()))

    def _draw(self, _w, cr):
        cr.set_operator(_cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(_cairo.OPERATOR_OVER)
        import math
        glow = 0.55 + 0.30 * math.sin(self.phase)
        for inset, alpha, width in ((0, .55, 3), (4, .30, 7), (10, .16, 14),
                                    (20, .07, 26)):
            grad = _cairo.LinearGradient(0, 0, W, H)
            grad.add_color_stop_rgba(0, 0.10, 0.85, 1.0, alpha * glow)
            grad.add_color_stop_rgba(.5, 0.55, 0.35, 1.0, alpha * glow)
            grad.add_color_stop_rgba(1, 0.15, 0.95, 0.85, alpha * glow)
            cr.set_source(grad)
            cr.set_line_width(width)
            cr.rectangle(inset + width / 2, inset + width / 2,
                         W - 2 * inset - width, H - 2 * inset - width)
            cr.stroke()
        return False

    def start(self):
        self.show_all()
        if self._timer:
            return
        def tick():
            # 50ms par fullscreen glow redraw CPU khata tha; 120ms
            # par chamak waisi hi lagti hai, kaam aadha se kam.
            self.phase += 0.38
            if self.get_visible():
                for area in ((0, 0, W, 44), (0, H - 44, W, 44),
                             (0, 0, 44, H), (W - 44, 0, 44, H)):
                    self.queue_draw_area(*area)
            return True
        self._timer = GLib.timeout_add(120, tick)

    def stop(self):
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = None
        self.hide()

glow = EdgeGlow()
work = {'active': False, 'stop': False, 'step': ''}
# Structured nateeja: queue nakami isi se pehchanti hai, status
# ke lafzon se guess kabhi nahi.
_last_result = {'ok': True, 'message': '', 'code': 'done'}
def _set_result(ok, message='', code=''):
    _last_result.update(ok=bool(ok), message=message,
                        code=code or ('done' if ok else 'failed'))
_chat = {'busy': False, 'gen': 0}

# --- Pill app ko na dhakay: maximized/fullscreen/installer/power ---
# Store search / Writer View tab pill ke neeche kat jata tha aur
# installer/power screen par bhi pill khuli rehti thi.  Ab aisi
# window active ho to pill khud chhup jati hai, window band/chhoti
# ho to khud wapas aa jati hai.  Kaam chal raha ho ya approval
# chal raha ho to kabhi nahi chhupti (Stop haath mein rahe).
# Check halka hai: focus badalne par foran, warna 2s (khuli) /
# 900ms (chhupi, wapas aane ke liye) — redraw sirf tab jab halat
# asal mein badle.
_pill_auto_hidden = [False]
_pill_check_timer = [None]

def _window_title(gdk_win):
    for atom_name in ('_NET_WM_NAME', 'WM_NAME'):
        try:
            ok, _type, _fmt, data = Gdk.property_get(
                gdk_win, Gdk.atom_intern(atom_name, False), None,
                0, 512, False)
            if ok and data:
                return bytes(data).split(b'\x00')[0].decode(
                    'utf-8', 'replace')
        except Exception:
            pass
    return ''

def _active_window_info():
    try:
        active = Gdk.Screen.get_default().get_active_window()
    except Exception:
        return None
    if active is None:
        return None
    own = win.get_window()
    if own is not None and active == own:
        return {'is_pill': True}
    try:
        state = active.get_state()
        geo = active.get_geometry()
        geometry = (geo.x, geo.y, geo.width, geo.height)
    except Exception:
        state, geometry = 0, None
    return {'is_pill': False, 'title': _window_title(active),
            'class': '',
            'maximized': bool(state & Gdk.WindowState.MAXIMIZED),
            'fullscreen': bool(state & Gdk.WindowState.FULLSCREEN),
            'geometry': geometry}

def _sync_pill_visibility():
    _pill_check_timer[0] = None
    busy = bool(work.get('active') or
                (globals().get('run_state') or {}).get('running') or
                False)
    if not busy:
        pos = win.get_position()
        size = win.get_size()
        hide = localai.pill_should_hide(
            _active_window_info(),
            (pos[0], pos[1], size[0], size[1]),
            work_active=busy)
        if hide and not _pill_auto_hidden[0]:
            _pill_auto_hidden[0] = True
            win.hide()
        elif not hide and _pill_auto_hidden[0]:
            _pill_auto_hidden[0] = False
            win.show()
            win.present()
    # Chhupi ho to jaldi check (wapas aana hai), khuli ho to sust —
    # dono halaton mein sirf ek halki X query, koi redraw nahi.
    _pill_check_timer[0] = GLib.timeout_add(
        900 if _pill_auto_hidden[0] else 2000, _sync_pill_visibility)
    return False

def _pill_focus_out(*_):
    # Doosri app active hui — 250ms mein check karo (window ko
    # maximized/installer halat mein settle hone do).
    if _pill_check_timer[0]:
        GLib.source_remove(_pill_check_timer[0])
    _pill_check_timer[0] = GLib.timeout_add(250, _sync_pill_visibility)
    return False
win.connect('focus-out-event', _pill_focus_out)

_wave = {'i': 0, 'timer': None}
def set_listening(on, task=''):
    listen_label.set_text('● Listening' + ((' — ' + task) if task else ''))
    task_label.set_text(task)
    if on:
        entry.set_placeholder_text('● Listening…')
    if on and not _wave['timer']:
        def tick():
            _wave['i'] = (_wave['i'] + 1) % 4
            dots = '●' * (1 + _wave['i']) + '○' * (3 - _wave['i'])
            if not entry.get_text():
                entry.set_placeholder_text(
                    dots + ' Listening…')
            return True
        _wave['timer'] = GLib.timeout_add(450, tick)
    if not on and _wave['timer']:
        GLib.source_remove(_wave['timer'])
        _wave['timer'] = None

def set_step(text):
    """Pill mein step dikhao — Skydive ki tarah pata chale AI kahan hai."""
    set_status(text)

def stop_work():
    q = globals().get('task_queue')
    if q is not None:
        q.clear()
    _chat['gen'] += 1
    work['stop'] = True
    work['queue_hold'] = False
    work['pending'] = None
    work['filling'] = False
    set_listening(False)
    run_state['stop'] = True
    glow.stop()
    pointer.marks = []
    pointer.hide()
    stop_btn.set_visible(False)
    show_panel(None)
    set_step('')
    set_status('Stop kar diya — AI ruk gaya.')

def scan_form(info_text='', next_form=False, pattern=None):
    """Step 1: AI khud screen parh kar saaray fields bana kar dikhaye.
    User OK kare to hi aage barhega."""
    if work['active']:
        return
    work.update(active=True, stop=False, paused=False, queue_hold=False)
    win.set_focus(None)
    stop_btn.set_visible(True)
    set_listening(True, 'Form bharna')
    glow.start()
    set_step('Screen dekh raha hoon…')
    show_panel(None)
    def grab():
        win.hide()
        glow.hide()
        pointer.hide()
        def shot():
            # Screenshot private temp file mein, kaam ke baad delete:
            # screen par password/form ho sakta hai, /tmp mein para
            # purana screenshot dobara use bhi nahi hona chahiye.
            fd, path = tempfile.mkstemp(prefix='sadique-ai-scan-',
                                        suffix='.png')
            os.close(fd)
            try:
                root = Gdk.get_default_root_window()
                pix = Gdk.pixbuf_get_from_window(root, 0, 0, W, H)
                if not pix:
                    raise OSError('screenshot nahi mila')
                pix.savev(path, 'png', [], [])
            except Exception:
                try:
                    os.unlink(path)
                except OSError:
                    pass
                GLib.idle_add(show_fields,
                              {'fields': [], 'submit': None},
                              info_text, next_form, pattern)
                return False
            def detect():
                try:
                    found = localai.detect_form(path, W, H)
                finally:
                    try:
                        os.unlink(path)
                    except OSError:
                        pass
                GLib.idle_add(show_fields, found, info_text, next_form, pattern)
            threading.Thread(target=detect, daemon=True).start()
            return False
        GLib.timeout_add(380, shot)
        return False
    GLib.timeout_add(650, grab)

def show_fields(found, info_text='', next_form=False, pattern=None):
    win.move((W - BAR_W) // 2, ref_px(18))
    win.show_all()
    win.present()
    if work['stop']:
        work['active'] = False
        return False
    fields = found.get('fields') or []
    if not fields:
        work['active'] = False
        glow.stop()
        stop_btn.set_visible(False)
        set_listening(False)
        set_step('')
        _set_result(bool(next_form),
                    'Submit ho gaya' if next_form else
                    'Form ke fields nahi mile',
                    'done' if next_form else 'not-found')
        set_status('Submit ho gaya — naya form khol kar sirf '
                   'values bolo.' if next_form else
                   'Is screen par form ke fields nahi mile. '
                   'Form khol kar phir bolo: form bharo.')
        return False
    glow.start()
    pointer.marks = [(f['x'] * W, f['y'] * H, f['label']) for f in fields]
    pointer.caption = ''
    pointer.x, pointer.y = W // 2, ref_px(110)
    pointer.show_all()
    pointer.queue_draw()
    labels = [f['label'] for f in fields]
    info = localai.parse_fill_info(info_text, labels)
    # Pehli dafa: "name mein ali likho cell mein 493939 likho submit"
    # Agli dafa: sirf "sadique 60606" — tartib yaad wali, values nayi.
    teach = localai.parse_teach_instruction(info_text)
    remembered = pattern or localai.load_form_pattern()
    auto_submit = bool(teach['submit'] or
                       (remembered and remembered.get('submit') and
                        not teach['labels']))
    pattern_labels = teach['labels'] or (
        remembered['labels'] if remembered else [])
    if pattern_labels and not info:
        by_label = localai.parse_values_only(info_text, pattern_labels)
        for spoken, value in by_label.items():
            matched = localai.parse_fill_info(
                spoken + ': ' + value, labels)
            info.update(matched)
    if pattern_labels:
        # Sirf sikhaye gaye fields bharein, tartib bhi wahi rakhein.
        ordered = []
        for spoken in pattern_labels:
            hit = next((f for f in fields
                        if localai.parse_fill_info(spoken + ': x',
                                                   [f['label']])), None)
            if hit and hit not in ordered:
                ordered.append(hit)
        if ordered:
            fields = ordered
            labels = [f['label'] for f in fields]
            pointer.marks = [(f['x'] * W, f['y'] * H, f['label'])
                             for f in fields]
    work['pattern_labels'] = pattern_labels or labels
    work['auto_submit'] = auto_submit
    # Skydive continuous: OK nahi mangna.  Fields dikhao, info hai to
    # khud bharna shuru karo; info kam hai to pill mein poochho, user
    # bolay/likhay to wahin se aage barho.  Approval sirf Submit/Delete.
    missing = [l for l in labels if l not in info]
    work['pending'] = {'fields': fields, 'info': info,
                       'submit': found.get('submit'),
                       'auto_submit': auto_submit}
    show_panel(None)
    if missing:
        # Adhoori info par bhar kar submit nahi karna: baqi info
        # ka intezaar karo.  User khud 'submit kar do' bole to
        # jitna hai utna bhar kar submit hoga.
        _set_result(False, 'Form ki info baqi hai: ' +
                    ', '.join(missing), 'pending-form')
        set_step('Fields: ' + ', '.join(labels) + ' — ' +
                 ', '.join(missing) + ' ki info bhi bata do')
        entry.grab_focus()
        return False
    else:
        work['pending'] = None
        set_step('Fields mil gaye: ' + ', '.join(labels) +
                 ' — bhar raha hoon')
    GLib.timeout_add(1400, lambda: fill_detected(
        fields, info, found.get('submit'), auto_submit) or False)
    return False

def fill_detected(fields, values, submit, auto_submit=False):
    """Step 2: OK ke baad pointer ke saath khud bharo."""
    if work['stop']:
        work['active'] = False
        glow.stop(); pointer.hide(); stop_btn.set_visible(False)
        set_listening(False)
        return
    todo = [f for f in fields if f['label'] in values]
    work['pending'] = None
    work['filling'] = True
    work['paused'] = False
    work['values'] = values
    work['fields'] = fields
    pointer.marks = []
    show_panel(None)
    set_step('Form bhar raha hoon…')
    state = {'i': 0}
    def finish():
        work['filling'] = False
        if work['stop']:
            work['active'] = False
            return
        if submit:
            submit_detected(submit, auto_submit)
        else:
            work['active'] = False
            glow.stop()
            pointer.hide()
            stop_btn.set_visible(False)
            set_listening(False)
            set_step('')
            localai.remember_task(
                'Form bharna', 'form',
                'Labels: ' + ', '.join(f['label'] for f in fields))
            _set_result(True, 'Form bhar gaya')
            set_status('Form bhar gaya aur kaam yaad kar liya. '
                       'Submit button nahi mila — khud dekh kar '
                       'submit kar do.')
    def next_field():
        if work.get('paused') and not work['stop']:
            GLib.timeout_add(700, lambda: next_field() or False)
            return
        if work['stop']:
            work['active'] = False
            return
        if state['i'] >= len(todo):
            finish()
            return
        field = todo[state['i']]
        if field['label'] not in work.get('values', values):
            state['i'] += 1
            next_field()
            return
        caption = '%d/%d %s' % (state['i'] + 1, len(todo), field['label'])
        set_step('Bhar raha hoon: ' + caption)
        def do_fill():
            def thread():
                ok = localai.fill_field(field, work['values'][field['label']], W, H)
                GLib.idle_add(after, ok)
            threading.Thread(target=thread, daemon=True).start()
        def after(ok):
            if not ok:
                work['active'] = False
                glow.stop()
                pointer.hide()
                stop_btn.set_visible(False)
                _set_result(False, 'Field nahi bhara: ' +
                            field['label'])
                set_status('Field nahi bhara: ' + field['label'])
                return False
            state['i'] += 1
            GLib.timeout_add(800, lambda: next_field() or False)
            return False
        pointer.move_to(field['x'] * W, field['y'] * H, caption,
                        lambda: pointer.pulse(do_fill))
    GLib.timeout_add(450, lambda: next_field() or False)

def submit_detected(submit, auto_submit):
    """Step 3: Submit foran — command mil chuka hai, alag confirm
    nahi (auto_submit ho ya na ho). Phir agla form khud check."""
    pointer.hide()
    set_step('Submit kar raha hoon…')
    def do_click():
        def thread():
            okk = localai.click_at(submit['x'], submit['y'], W, H)
            GLib.idle_add(after_submit, okk)
        threading.Thread(target=thread, daemon=True).start()
    pointer.move_to(submit['x'] * W, submit['y'] * H, 'Submit',
                    lambda: pointer.pulse(do_click))

def after_submit(okk):
    pointer.hide()
    work['active'] = False
    work['queue_hold'] = False
    if work['stop']:
        glow.stop(); stop_btn.set_visible(False); set_listening(False)
        return False
    if not okk:
        glow.stop()
        stop_btn.set_visible(False)
        _set_result(False, 'Submit click nahi huwa')
        set_status('Submit click nahi huwa.')
        return False
    localai.remember_form_pattern(
        work.get('pattern_labels') or
        [f['label'] for f in work.get('fields', [])], submit=True)
    localai.remember_task('Form bhar kar submit karna', 'form',
                          'Labels: ' + ', '.join(
                              f['label'] for f in work.get('fields', [])))
    _set_result(True, 'Submit kar diya')
    set_status('Submit kar diya, kaam yaad kar liya — agla form '
               'check kar raha hoon…')
    work['queue_hold'] = True
    GLib.timeout_add(1600, lambda: (not work['stop'] and
                     scan_form('', next_form=True)) or False)
    return False

def pick_place(prompt, done):
    """Screen par click karke jagah dikhao.  Bar chup jata hai taake
    form poora nazar aaye; Esc = cancel."""
    cap = Gtk.Window(type=Gtk.WindowType.POPUP)
    cap.set_decorated(False)
    cap.set_keep_above(True)
    cap.set_app_paintable(True)
    visual = cap.get_screen().get_rgba_visual()
    if visual:
        cap.set_visual(visual)
    cap.move(0, 0)
    cap.resize(W, H)
    cap.add_events(Gdk.EventMask.BUTTON_PRESS_MASK |
                   Gdk.EventMask.KEY_PRESS_MASK)
    def draw_cap(_w, cr):
        cr.set_source_rgba(0.02, 0.05, 0.22, .40)
        cr.paint()
        cr.set_source_rgba(1, 1, 1, 1)
        cr.select_font_face('Sans', _cairo.FONT_SLANT_NORMAL,
                            _cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(26)
        tw = cr.text_extents(prompt).width
        cr.move_to((W - tw) / 2, ref_px(70))
        cr.show_text(prompt)
        return False
    cap.connect('draw', draw_cap)
    def picked(_w, event):
        cap.destroy()
        win.show_all()
        win.present()
        done(event.x / W, event.y / H)
        return True
    cap.connect('button-press-event', picked)
    def esc(_w, e):
        if e.keyval == Gdk.KEY_Escape:
            cap.destroy()
            win.show_all()
            win.present()
            set_status('Cancel kar diya.')
            return True
        return False
    cap.connect('key-press-event', esc)
    win.hide()
    cap.show_all()
    cap.grab_focus()

# --- Sikhana: sirf labels + jagah ---
teach = {'fields': [], 'submit': None, 'pending': None}

def teach_panel():
    teach.update(fields=[], submit=None, pending=None)
    card = panel_card(
        'Form sikhao — sirf labels yaad rahenge, details nahi',
        'Form kholo. Har field ke liye: "Field dikhao" dabao, field par '
        'click karo, phir uska label likh kar Add karo. Aakhir mein '
        'site ka Submit button bhi dikha do. Password/OTP mat sikhao.')
    name_entry = Gtk.Entry(placeholder_text='Form ka naam: masalan Admission form')
    card.add(name_entry)
    fields_view = label('Labels: abhi koi nahi', 'tag')
    card.add(fields_view)
    label_entry = Gtk.Entry(placeholder_text='Field ka label: masalan Naam')
    card.add(label_entry)
    def refresh():
        names = [f['label'] for f in teach['fields']]
        text = 'Labels: ' + (', '.join(names) if names else 'abhi koi nahi')
        if teach['submit']:
            text += ' · Submit: ' + teach['submit']['label']
        fields_view.set_text(text)
    def pick_field():
        def done(x, y):
            teach['pending'] = (x, y)
            set_status('Jagah mil gayi — ab label likh kar Add dabao.')
            label_entry.grab_focus()
        pick_place('Field wali jagah par click karo  ·  Esc = cancel', done)
    def add_field():
        name = label_entry.get_text().strip()
        if not teach['pending']:
            set_status('Pehle "Field dikhao" se jagah dikhao.')
            return
        if not name:
            set_status('Label likho, masalan Naam.')
            return
        x, y = teach['pending']
        teach['fields'].append({'label': name, 'x': x, 'y': y})
        teach['pending'] = None
        label_entry.set_text('')
        refresh()
        set_status('Label yaad kar liya: ' + name)
    def pick_submit():
        def done(x, y):
            teach['submit'] = {'x': x, 'y': y, 'label': 'Submit'}
            refresh()
            set_status('Submit ki jagah yaad kar li — submit hamesha '
                       'command par foran hoga, confirm nahi.')
        pick_place('Site ke Submit button par click karo  ·  Esc = cancel',
                   done)
    row1 = Gtk.Box(spacing=px(10), homogeneous=True)
    row1.add(glass_button('👆 Field dikhao', pick_field))
    row1.add(glass_button('＋ Label add karo', add_field))
    row1.add(glass_button('Submit dikhao', pick_submit))
    card.add(row1)
    row2 = Gtk.Box(spacing=px(10), homogeneous=True)
    def save():
        name = name_entry.get_text().strip()
        if not name or not teach['fields']:
            set_status('Form ka naam aur kam az kam ek label lazmi hai.')
            return
        if localai.save_form(name, teach['fields'], teach['submit']):
            show_panel(None)
            set_status('Seekh liya: "%s" ke %d labels. Ab bolo: '
                       'Naam: ..., Sheher: ... bharo'
                       % (name, len(teach['fields'])))
        else:
            set_status('Save nahi huwa — password/OTP wala label '
                       'save nahi hota.')
    row2.add(glass_button('Cancel', lambda: show_panel(None), 'reject'))
    row2.add(glass_button('✓ Save karo', save, 'approve'))
    card.add(row2)
    show_panel(card)
    name_entry.grab_focus()

# --- Bharna: user ki info, labels se match ---
run_state = {'stop': False, 'running': False}

def forms():
    return {n: f for n, f in localai.load_workflows().items()
            if f.get('kind') == 'form'}

def pick_form(text=''):
    known = forms()
    if not known:
        return None
    name = localai.find_workflow(text)
    if name in known:
        return name
    if len(known) == 1:
        return next(iter(known))
    return None

def fill_panel(text=''):
    name = pick_form(text)
    if not name:
        known = forms()
        if not known:
            set_status('Abhi koi form seekha nahi — pehle "Sikhao" dabao.')
            teach_panel()
        else:
            set_status('Konsa form? Naam bolo: ' + ', '.join(known))
        return
    flow = forms()[name]
    labels = [f['label'] for f in flow['fields']]
    info = localai.parse_fill_info(text, labels)
    card = panel_card(
        'Form bharo — ' + name,
        'Info likho, AI labels se match karke khud bharega. '
        'Field ki jagah badal gayi ho to label par click karke '
        'nayi jagah dikha do.')
    entries = {}
    for field in flow['fields']:
        row = Gtk.Box(spacing=px(10))
        lbl_btn = glass_button(field['label'] + ' 👆',
                               lambda f=field: repoint(name, f))
        row.pack_start(lbl_btn, False, False, 0)
        ent = Gtk.Entry(placeholder_text=field['label'] + ' ki info',
                        text=info.get(field['label'], ''))
        entries[field['label']] = ent
        row.pack_start(ent, True, True, 0)
        card.add(row)
    if flow.get('submit'):
        card.add(label('Bharne ke baad site par Submit foran ho '
                       'jayega — alag confirm nahi.', 'tag'))
    row = Gtk.Box(spacing=px(10), homogeneous=True)
    def ok():
        values = {k: e.get_text().strip() for k, e in entries.items()
                  if e.get_text().strip()}
        if not values:
            set_status('Pehle info likho.')
            return
        run_fill(name, values)
    row.add(glass_button('Cancel', lambda: show_panel(None), 'reject'))
    row.add(glass_button('✓ OK — bharo', ok, 'approve'))
    card.add(row)
    show_panel(card)

def repoint(name, field):
    """Field change ho gayi — sirf isi label ki nayi jagah yaad karo."""
    def done(x, y):
        if localai.update_field_place(name, field['label'], x, y):
            set_status('"%s" ki nayi jagah yaad kar li.' % field['label'])
        fill_panel(name + ' bharo')
    pick_place('"%s" field ki nayi jagah par click karo  ·  Esc = cancel'
               % field['label'], done)

def run_fill(name, values):
    flow = forms().get(name) or {}
    todo = [f for f in flow.get('fields', []) if f['label'] in values]
    if not todo or run_state['running']:
        return
    run_state.update(stop=False, running=True)
    # Bharte waqt bar chota rakho taake form ki fields na dhakain.
    card = Gtk.Box(spacing=px(12), name='panel')
    card.pack_start(label('AI form bhar raha hai — ' + name, 'who'),
                    True, True, 0)
    card.add(glass_button('■ Stop',
                          lambda: run_state.update(stop=True), 'reject'))
    show_panel(card)
    win.set_accept_focus(False)
    state = {'i': 0}
    def finish(msg, ask_submit=True):
        run_state['running'] = False
        pointer.hide()
        win.set_accept_focus(True)
        win.present()
        if ask_submit and flow.get('submit') and not run_state['stop']:
            submit_preview(name, flow)
        else:
            show_panel(None)
            set_status(msg)
    def next_field():
        if run_state['stop']:
            finish('Rok diya — baqi fields nahi bhare.', ask_submit=False)
            return
        if state['i'] >= len(todo):
            localai.note_workflow_run(name)
            localai.learn('form:' + name)
            finish('Form bhar gaya.')
            return
        field = todo[state['i']]
        if field['label'] not in work.get('values', values):
            state['i'] += 1
            next_field()
            return
        caption = '%d/%d %s' % (state['i'] + 1, len(todo), field['label'])
        set_status('Bhar raha hoon: ' + caption)
        def do_fill():
            # Naam 'work' mat rakho: woh global kaam-wali dict ko
            # chhupa deta tha aur work['values'] par thread mar jata
            # tha — seekha form kabhi bharta hi nahi tha.
            def fill_thread():
                ok = localai.fill_field(
                    field,
                    work.get('values', values)[field['label']], W, H)
                GLib.idle_add(after, ok)
            threading.Thread(target=fill_thread, daemon=True).start()
        def after(ok):
            if not ok:
                finish('Field nahi bhara: ' + field['label'] +
                       ' (xdotool chahiye hota hai).', ask_submit=False)
                return False
            state['i'] += 1
            GLib.timeout_add(400, lambda: next_field() or False)
            return False
        pointer.move_to(field['x'] * W, field['y'] * H, caption,
                        lambda: pointer.pulse(do_fill))
    GLib.timeout_add(500, lambda: next_field() or False)

def submit_preview(name, flow):
    """Form bhar gaya to Submit foran — alag confirm nahi."""
    show_panel(None)
    set_status('Site par Submit kar raha hoon…')
    win.set_accept_focus(False)
    sub = flow['submit']
    def do_click():
        def work():
            okk = localai.click_at(sub['x'], sub['y'], W, H)
            def done():
                pointer.hide()
                win.set_accept_focus(True)
                win.present()
                set_status('Submit kar diya site par.' if okk
                           else 'Submit click nahi huwa.')
                return False
            GLib.idle_add(done)
        threading.Thread(target=work, daemon=True).start()
    pointer.move_to(sub['x'] * W, sub['y'] * H,
                    'Submit — ' + name,
                    lambda: pointer.pulse(do_click))

def send_direct(text):
    """Aam 'message bhejo' ka koi target nahi hota — jhoota
    'bhej diya' nahi bolna.  Form ka submit asal click se hota
    hai; yahan user ko sahi raasta batao."""
    glow.stop(); stop_btn.set_visible(False); show_panel(None)
    _set_result(False, 'Message yahan se khud nahi bhej sakta',
                'guidance')
    set_status('Message yahan se khud nahi bhej sakta — woh app/form '
               'kholo jahan bhejna hai, phir "form bharo" bolo.')

def delete_direct(text):
    """Delete par password maang kar kuch na karna band hai: AI
    app/password card nahi khulta, bina password saaf raasta
    (Files > Delete > Trash) batao."""
    glow.stop(); stop_btn.set_visible(False); show_panel(None)
    action = localai.parse_action(text)
    message = (action or {}).get('detail') or \
        localai._danger_guidance('delete')
    _set_result(False, message, 'guidance')
    set_status(message)

def small_direct(action, text):
    """Choti change (theme/transparency) foran apply — preview/
    confirm nahi, pehla Enter ya bolna hi command hai."""
    outcome = localai.execute_action_result(action)
    _set_result(outcome['ok'], outcome['message'], outcome['code'])
    result = outcome['message']
    if outcome['ok']:
        localai.remember_task(action['title'], 'setting',
                              action.get('detail', ''), text)
        result += ' Kaam yaad kar liya.'
    set_status(result)

def _execute_command(text, from_queue=False):
    low = text.lower()
    if re.search(r'\b(sikhao|seekho|sikhana|teach)\b', low):
        set_status('Bolo: name mein ali likho, cell mein number likho, '
                   'submit kar do')
        return
    if work.get('pending') and not from_queue:
        # Pending-form ki info sirf user ki direct correction se
        # aati hai; queue ka agla kaam is mein info samajh kar
        # ghayab nahi hota, woh apna kaam karta hai.
        pend = work['pending']
        labels = [f['label'] for f in pend['fields']]
        if re.search(r'\b(submit|bhejo|bhej do)\b', low) and pend['info']:
            work['pending'] = None
            fill_detected(pend['fields'], pend['info'], pend['submit'],
                          pend.get('auto_submit', False))
            return
        got = localai.parse_fill_info(text, labels)
        if got:
            pend['info'].update(got)
            missing = [l for l in labels if l not in pend['info']]
            if missing:
                set_step(', '.join(missing) + ' ki info bhi bata do')
            else:
                work['pending'] = None
                fill_detected(pend['fields'], pend['info'],
                              pend['submit'],
                              pend.get('auto_submit', False))
            return
    if work.get('active') and work.get('fields'):
        labels = [f['label'] for f in work['fields']]
        got = localai.parse_fill_info(text, labels)
        if got:
            work.setdefault('values', {}).update(got)
            work['paused'] = False
            set_status('Theek hai — ' + ', '.join(
                '%s: %s' % kv for kv in got.items()) + ' kar diya.')
            return
        if any(w in low for w in ('ruk', 'stop', 'thehro')):
            stop_work()
            return
    # Ek gate: negation/sawal/mustaqbil par teach/form/delete/
    # send kuch nahi chalta ("delete mat karo" par approval/app
    # nahi khulta).  Saf parhne wala sawal parse_action se jawab
    # pata hai.
    _early = localai.parse_action(text)
    if localai._command_blocked(low) and not (
            _early and _early.get('op') in
            ('clock', 'date', 'battery', 'calc', 'help')):
        outcome = localai.chat_reply_result(text)
        _set_result(outcome['ok'], outcome['message'],
                    outcome['code'])
        set_status(outcome['message'])
        return
    teach = localai.parse_teach_instruction(text)
    if teach['labels'] and any(w in low for w in
                               ('likho', 'bharo', 'submit')):
        scan_form(text)
        return
    pattern = localai.load_form_pattern()
    if pattern and localai.parse_values_only(text, pattern['labels']) \
            and not any(w in low for w in ('?', 'kya', 'kaise', 'kahan',
                                           'browser', 'writer', 'theme')):
        scan_form(text, pattern=pattern)
        return
    if re.search(r'\b(bhejo|bhej do|send karo)\b', low):
        send_direct(text)
        return
    if re.search(r'\b(delete|mitao|hatao)\b', low):
        delete_direct(text)
        return
    # 'information'/'format'/'platform' mein 'form' hai — woh
    # form bharna nahi hai, poora lafz lazmi hai.
    if re.search(r'\b(bharo|bharna|bhar do|fill|form)\b', low):
        scan_form(text)
        return
    action = localai.parse_action(text)
    if action and action['kind'] == 'small':
        small_direct(action, text)
        return
    if action and action['kind'] == 'danger':
        # Password maang kar kuch na karna band: saaf raasta batao.
        outcome = localai.execute_action_result(action)
        _set_result(outcome['ok'], outcome['message'],
                    outcome['code'])
        set_status(outcome['message'])
        return
    if action and action['kind'] != 'read':
        outcome = localai.execute_action_result(action)
        _set_result(outcome['ok'], outcome['message'],
                    outcome['code'])
        set_status(outcome['message'])
        return
    if not action and localai.model_ready() and localai.engine_path():
        # Model jawab mein waqt lagta hai: thread mein chalao taake
        # pill/Esc/queue freeze na ho.  Stop par purana jawab
        # ignore ho jata hai (model process timeout par rukta hai).
        _chat['busy'] = True
        _chat['gen'] += 1
        gen = _chat['gen']
        set_status('Soch raha hoon…', seconds=0)
        def chat_thread():
            try:
                outcome = localai.chat_reply_result(text)
            except Exception as exc:
                outcome = {'ok': False, 'code': 'model-error',
                           'message': 'Model chala nahi: %s' % exc}
            GLib.idle_add(chat_done, outcome)
        def chat_done(outcome):
            _chat['busy'] = False
            if gen == _chat['gen']:
                _chat_result(text, outcome['message'], outcome)
            return False
        threading.Thread(target=chat_thread, daemon=True).start()
        return
    outcome = localai.chat_reply_result(text)
    _chat_result(text, outcome['message'], outcome)

def _chat_result(text, result, outcome=None):
    ok = True if outcome is None else bool(outcome.get('ok'))
    code = 'done' if outcome is None else outcome.get('code', '')
    if result.startswith('APP:'):
        name = result[4:]
        try:
            if name.startswith('SettingsPage:'):
                page = name.split(':', 1)[1]
                subprocess.Popen(('sadique-center', page))
                result = page + ' settings khol di.'
            else:
                cmd = localai.APP_COMMANDS.get(name)
                if cmd:
                    subprocess.Popen(cmd)
                result = name + ' khol diya.'
        except OSError:
            result = name + ' nahi khula.'
            ok, code = False, 'spawn-failed'
    _set_result(ok, result, code)
    set_status(result.replace('\n', ' · ')[:220])
    localai.learn('chat')
    if ok:
        localai.remember_task(text, 'chat/app', '', text)


# --- Task queue: jaldi jaldi Enter = line, ek ke baad ek ---
# 1 active + 20 pending.  Form ki correction/missing info aur Stop
# queue mein nahi jate, woh chal rahe kaam ko foran milte hain.
# Masla aaye to pill prompt kar ke agla pending kaam chal padta hai;
# masla wala kaam ruka rehta hai.  User masla hal kar ke 'hal ho
# gaya' likhe to woh kaam bhi dobara chal jata hai.
task_queue = localai.CommandQueue()
_queue_timer = [None]

def _queue_busy():
    return bool(work.get('active') or run_state.get('running') or
                work.get('queue_hold') or _chat.get('busy'))

def _ensure_queue_poll():
    if _queue_timer[0] is None:
        _queue_timer[0] = GLib.timeout_add(500, _queue_poll)

def _queue_problem():
    # Nakami structured result se: status ke lafz guess nahi.
    if _last_result.get('ok'):
        return ''
    return _last_result.get('message') or 'Kaam nahi huwa.'

def _queue_prompt():
    # Queue khaali honay par masla prompt khud gayab nahi hota;
    # user ke 'hal ho gaya' ya Esc tak rehta hai.
    set_status(task_queue.prompt(), seconds=0)
    win.show(); win.present(); entry.grab_focus()

def _queue_after_problem():
    # Prompt dikha kar baqi pending kaam pooray karo; masla wala
    # ruka rahega.  Prompt aglay kaam ke status ke saath jud kar
    # aata hai taake foran mit na jaye, aur queue khaali honay
    # par phir poora prompt aa jata hai.
    prompt = task_queue.prompt()
    if task_queue.pending:
        _queue_next(prefix=prompt + ' Agla kaam: ')
    else:
        _queue_prompt()

def _queue_poll():
    _queue_timer[0] = None
    if task_queue.active is None:
        if _queue_busy():
            # Form/chat chal raha hai aur queue ka kaam line mein
            # hai: khatam honay par khud chalega, atka nahi rahega.
            _ensure_queue_poll()
            return False
        _queue_next()
        return False
    if work.get('pending'):
        if task_queue.pending:
            # Pending-form baqi kaam na roke: yeh kaam masla ban
            # kar ruka rehta hai (info milne par direct correction
            # se wahi form aage barhega), queue ka agla kaam abhi
            # chal padta hai.
            problem = _queue_problem() or 'Form ki info baqi hai.'
            task_queue.finish(ok=False, problem=problem)
            _queue_after_problem()
            return False
        # Koi agla kaam nahi: info ka intezaar yahin theek hai.
        _queue_timer[0] = GLib.timeout_add(700, _queue_poll)
        return False
    if _queue_busy():
        _queue_timer[0] = GLib.timeout_add(500, _queue_poll)
        return False
    problem = _queue_problem()
    task_queue.finish(ok=not problem, problem=problem)
    if problem:
        _queue_after_problem()
        return False
    _queue_next()
    return False

def _queue_next(prefix=''):
    text = task_queue.start_next()
    if text is None:
        if task_queue.issues:
            _queue_prompt()
        elif task_queue.total:
            set_status('Saaray %d kaam ho gaye.' % task_queue.done)
            task_queue.done = task_queue.total = 0
        return
    if prefix or task_queue.total > 1:
        set_status(prefix + 'Task %d/%d kar raha hoon: %s' % (
            task_queue.done + len(task_queue.issues) + 1,
            task_queue.total, text[:70]),
            seconds=0 if prefix else 6)
    _last_status[0] = ''
    _set_result(True, '', 'done')
    try:
        _execute_command(text, from_queue=True)
    except Exception as exc:
        _set_result(False, 'Error: %s' % exc)
        task_queue.finish(ok=False, problem='Error: %s' % exc)
        _queue_after_problem(); return
    if work.get('pending') and task_queue.pending:
        _queue_timer[0] = GLib.timeout_add(50, _queue_poll)
    elif _queue_busy() or work.get('pending'):
        _queue_timer[0] = GLib.timeout_add(500, _queue_poll)
    else:
        problem = _queue_problem()
        task_queue.finish(ok=not problem, problem=problem)
        if problem:
            _queue_after_problem()
        else:
            GLib.idle_add(_queue_next)

def _is_correction(text):
    low = text.lower()
    if any(w in low for w in ('ruk jao', 'stop karo', 'thehro')):
        return True
    for fields in ((work.get('pending') or {}).get('fields'),
                   work.get('fields') if work.get('active') else None):
        if fields and localai.parse_fill_info(
                text, [f['label'] for f in fields]):
            return True
    return False

def send(*_):
    text = entry.get_text().strip()
    if task_queue.issues and task_queue.is_retry_signal(text):
        # Masla hal ho gaya: rukay kaam dobara line ke agay.
        # Chal raha kaam rukega nahi, us ke baad yeh chalenge.
        entry.set_text('')
        if not task_queue.retry_issue(text):
            set_status('Queue full hai — ruka kaam abhi line mein '
                       'nahi lag sakta, thora ruk kar dobara bolo.',
                       seconds=0)
            return
        if task_queue.active is not None or _queue_busy():
            set_status('Masla hal samajh liya — ruka kaam line '
                       'mein agay lag gaya, chal rahay ke baad hoga.')
            _ensure_queue_poll()
        else:
            _queue_next()
        return
    if not text:
        # Queue khaali ho aur masla ruka ho to khaali Enter bhi
        # 'hal ho gaya' ka ishara hai.
        if (task_queue.issues and task_queue.active is None
                and not task_queue.pending and not _queue_busy()):
            if task_queue.retry_issue():
                _queue_next()
        return
    entry.set_text('')
    if _is_correction(text):
        _execute_command(text)
        return
    ok, why, waiting = task_queue.enqueue(text)
    if not ok:
        if why == 'full':
            set_status('Queue full hai: 1 chal raha + 20 line mein. '
                       'Yeh wala nahi liya — thora ruk kar dobara bolo.',
                       seconds=0)
        elif why == 'power':
            set_status('Line mein computer band/restart wala kaam hai, '
                       'us ke baad wala kaam nahi chalega — pehle Esc '
                       'se line cancel karo ya woh kaam honay do.',
                       seconds=0)
        return
    if task_queue.active is not None or _queue_busy():
        set_status('Task line mein lag gaya (%d pending) — pehle '
                   'walay ke baad chalega.' % waiting)
        _ensure_queue_poll()
    else:
        _queue_next()

entry.connect('activate', send)
def _entry_focus(*_):
    # User correction likhne aaye to AI ruk jaye — uski typing form
    # mein nahi jani chahiye.  Bhejne par wahin se aage barhega.
    if work.get('active') and work.get('filling'):
        work['paused'] = True
        set_status('Ruk gaya hoon — correction batao, phir aage barhunga.')
    return False
entry.connect('focus-in-event', _entry_focus)
win.connect('destroy', Gtk.main_quit)
win.connect('delete-event', lambda *_: close_pill())
def _keys(_w, e):
    # Enter entry ka apna activate hai: command foran chalta hai,
    # doosra confirm Enter nahi. Esc kaam roke ya pill band kare.
    if e.keyval != Gdk.KEY_Escape:
        return False
    if (globals().get('task_queue') is not None and task_queue.issues
            and task_queue.active is None and not task_queue.pending
            and not work['active'] and not run_state['running']):
        # Sirf ruka masla hai: Esc usay cancel kare, pill khuli rahe.
        task_queue.clear()
        set_status('Ruka masla wala kaam cancel kar diya.')
    elif work['active'] or run_state['running'] or task_queue.pending:
        stop_work()  # kaam/queue chal raha: pehla Esc roke, doosra band kare
    else:
        close_pill()  # khaali pill: Esc asal mein band kare
    return True
win.connect('key-press-event', _keys)

def main():
    win.show_all()
    entry.grab_focus()
    _sync_pill_visibility()
    Gtk.main()

if __name__ == '__main__':
    main()
