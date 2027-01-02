#!/usr/bin/python3
"""Sadique AI bar — Skydive jesa top bar, hamesha sab ke upar.

Search bar ki tarah screen ke upar darmiyan mein rehta hai.  Form
sikhana: har field ki jagah dikhao + sirf label batao, AI labels
yaad kar leta hai (details save nahi hotin).  Bharna: info do
("Naam: ..., Sheher: ... bharo") ya panel mein likho, AI pointer ke
saath khud bhar deta hai.  Submit site ke apne button par hota hai,
hamesha pehle approval preview (OK/Cancel) ke baad.  Field badal
jaye to panel mein us label par click karke nayi jagah dikha do.
"""
import gi, os, subprocess, sys, threading
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GLib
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
css.load_from_data(f'''
window {{background-image:{ui.outer_surface()};
 border:1px solid rgba(140,205,255,.30);border-radius:{ref_px(30)}px;
 box-shadow:inset 0 1px 0 rgba(190,240,255,.35),0 14px 34px rgba(0,4,28,.45);}}
label {{color:#eef5ff;text-shadow:0 1px 3px rgba(0,4,24,.55);}}
#tag {{color:#d7e6ff;}}
#bubble {{background-image:{ui.inner_surface()};
 border:1px solid rgba(140,205,255,.35);
 border-radius:{ref_px(16)}px;padding:{px(7)}px {px(12)}px;}}
#listening {{color:#7ff4ff;font-weight:bold;}}
#task {{color:#c9b8ff;font-size:90%;}}
#who {{font-weight:bold;}}
entry {{background-image:{ui.entry_surface()};
 border:1px solid rgba(92,140,205,.55);border-radius:999px;
 padding:0 {px(14)}px;min-height:{ref_px(38)}px;color:#ffffff;
 box-shadow:inset 0 1px 0 rgba(190,240,255,.28),inset 0 -8px 14px rgba(0,8,36,.30);}}
entry placeholder {{color:#dbe9ff;opacity:1;}}
button {{border-radius:999px;padding:0 {px(4)}px;min-height:{ref_px(34)}px;min-width:{ref_px(34)}px;
 background-image:{ui.inner_surface()};border:1px solid rgba(140,205,255,.34);
 color:white;box-shadow:inset 0 2px 0 rgba(225,250,255,.42),
  inset 0 -10px 16px rgba(0,5,35,.48),0 5px 14px rgba(0,0,0,.32);}}
button:hover {{border-color:#7fe9ff;box-shadow:inset 0 2px 0 rgba(240,253,255,.60),
 0 0 16px rgba(0,210,255,.30);}}
button#approve {{background-image:linear-gradient(130deg,{ui._shade(accent,0.82)},{accent} 55%,{ui._shade(accent,1.18)});
 border:1px solid #7ff4ff;font-weight:600;}}
button#reject {{border-color:rgba(255,150,170,.45);}}
button#reject:hover {{border-color:#ff93a6;}}
#panel {{background-image:{ui.outer_surface()};
 border:1px solid rgba(140,205,255,.22);border-radius:{ref_px(16)}px;
 padding:{px(10)}px {px(12)}px;}}
'''.encode())
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, 740)

def label(s, name=''):
    return Gtk.Label(label=s, xalign=0, name=name, wrap=True)

def glass_button(title, fn, name=''):
    b = Gtk.Button(label=title, name=name, valign=Gtk.Align.CENTER)
    b.connect('clicked', lambda _: fn())
    return b

root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(6),
               border_width=px(7))
win.add(root)

bar_row = Gtk.Box(spacing=px(6))
_ai_icon=ui.icon('ai', ref_px(30));_ai_icon.set_valign(Gtk.Align.CENTER);_ai_icon.set_margin_start(px(4))
bar_row.pack_start(_ai_icon, False, False, 0)
entry = Gtk.Entry(placeholder_text='AI ko bolo…')
bar_row.pack_start(entry, True, True, 0)
mic_btn = glass_button('', lambda: set_status(
    'Voice: chota model download hone ke baad chalegi — abhi likh kar bolo.'))
mic_btn.set_image(ui.symbol('audio-input-microphone', ref_px(18)))
mic_btn.set_always_show_image(True)
mic_btn.set_tooltip_text('Voice')
mic_btn.get_accessible().set_name('Voice')
bar_row.pack_start(mic_btn, False, False, 0)
stop_btn = glass_button('■ Stop', lambda: stop_work(), 'reject')
stop_btn.set_no_show_all(True)
bar_row.pack_start(stop_btn, False, False, 0)
_approval = {'ok': None, 'cancel': None}
def _approve_click():
    fn, _approval['ok'], _approval['cancel'] = _approval['ok'], None, None
    approve_btn.set_visible(False); reject_btn.set_visible(False)
    if fn: fn()
def _reject_click():
    fn, _approval['ok'], _approval['cancel'] = _approval['cancel'], None, None
    approve_btn.set_visible(False); reject_btn.set_visible(False)
    if fn: fn()
approve_btn = glass_button('✓', _approve_click, 'approve')
reject_btn = glass_button('✕', _reject_click, 'reject')
for _b, _tip in ((approve_btn, 'OK'), (reject_btn, 'Cancel')):
    _b.set_tooltip_text(_tip); _b.set_no_show_all(True)
    bar_row.pack_start(_b, False, False, 0)
bar_row.pack_start(glass_button('✕', Gtk.main_quit, 'reject'),
                   False, False, 0)
root.pack_start(bar_row, False, False, 0)

listen_label = label('● Listening', 'listening')
listen_label.set_no_show_all(True)
task_label = label('', 'task')
task_label.set_no_show_all(True)
status = label('', 'bubble')
status.set_no_show_all(True)

panel_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)

_status_timer = [None]
def set_status(text):
    # Sirf compact pill: status entry ke placeholder mein, panel nahi.
    status.set_text(text)
    entry.set_placeholder_text(text[:90] if text else 'AI ko bolo…')
    if _status_timer[0]:
        GLib.source_remove(_status_timer[0])
        _status_timer[0] = None
    if text:
        def _hide():
            _status_timer[0] = None
            if not work.get('active'):
                entry.set_placeholder_text('AI ko bolo…')
            return False
        _status_timer[0] = GLib.timeout_add(6000, _hide)

def inline_approval(text, ok, cancel):
    _approval.update(ok=ok, cancel=cancel)
    approve_btn.set_visible(True); reject_btn.set_visible(True)
    set_status(text)
    win.present()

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
            self.x = sx + (tx - sx) * ease
            self.y = sy + (ty - sy) * ease
            self.queue_draw()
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
            self.queue_draw()
            if state['r'] >= 52:
                self.pulse_r = 0
                self.queue_draw()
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
            self.phase += 0.16
            self.queue_draw()
            return True
        self._timer = GLib.timeout_add(50, tick)

    def stop(self):
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = None
        self.hide()

glow = EdgeGlow()
work = {'active': False, 'stop': False, 'step': ''}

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
        _wave['timer'] = GLib.timeout_add(280, tick)
    if not on and _wave['timer']:
        GLib.source_remove(_wave['timer'])
        _wave['timer'] = None

def set_step(text):
    """Pill mein step dikhao — Skydive ki tarah pata chale AI kahan hai."""
    set_status(text)

def stop_work():
    work['stop'] = True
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
    work.update(active=True, stop=False, paused=False)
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
            path = '/tmp/sadique-ai-scan.png'
            root = Gdk.get_default_root_window()
            pix = Gdk.pixbuf_get_from_window(root, 0, 0, W, H)
            if pix:
                pix.savev(path, 'png', [], [])
            def detect():
                found = localai.detect_form(path, W, H)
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
    if missing and not info:
        set_step('Yeh fields mile: ' + ', '.join(labels) +
                 ' — info batao, main bharta hoon')
        entry.grab_focus()
        return False
    if missing:
        set_step('Fields: ' + ', '.join(labels) + ' — ' +
                 ', '.join(missing) + ' ki info bhi bata do, '
                 'baqi bhar raha hoon')
    else:
        set_step('Fields mil gaye: ' + ', '.join(labels) +
                 ' — bhar raha hoon')
    GLib.timeout_add(1400, lambda: fill_detected(
        fields, info, found.get('submit'), auto_submit) or False)
    return False

def fill_detected(fields, values, submit, auto_submit=False):
    """Step 2: OK ke baad pointer ke saath khud bharo."""
    todo = [f for f in fields if f['label'] in values]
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
            set_status('Form bhar gaya aur kaam yaad kar liya. '
                       'Submit button nahi mila — khud dekh kar '
                       'submit kar do.')
    def next_field():
        if work.get('paused') and not work['stop']:
            GLib.timeout_add(500, lambda: next_field() or False)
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
                set_status('Field nahi bhara: ' + field['label'])
                return False
            state['i'] += 1
            GLib.timeout_add(800, lambda: next_field() or False)
            return False
        pointer.move_to(field['x'] * W, field['y'] * H, caption,
                        lambda: pointer.pulse(do_fill))
    GLib.timeout_add(450, lambda: next_field() or False)

def submit_detected(submit, auto_submit):
    """Step 3: Submit site par, approval ke baad.  Phir agla form
    khud check — naya form mile to phir Step 1 se dikhao."""
    pointer.hide()
    if auto_submit:
        # User ne pehli hidayat mein hi submit kaha tha aur wahi kaam
        # yaad hai — dobara OK nahi mangna, khud submit karo.
        set_step('Submit kar raha hoon…')
        def do_click_auto():
            def thread():
                okk = localai.click_at(submit['x'], submit['y'], W, H)
                GLib.idle_add(after_submit, okk)
            threading.Thread(target=thread, daemon=True).start()
        pointer.move_to(submit['x'] * W, submit['y'] * H, 'Submit',
                        lambda: pointer.pulse(do_click_auto))
        return
    set_step('Submit ka approval chahiye')
    def cancel():
        work['active'] = False
        glow.stop()
        stop_btn.set_visible(False)
        show_panel(None)
        set_step('')
        set_status('Submit nahi kiya — form bhara huwa hai.')
    def ok():
        show_panel(None)
        set_step('Site par Submit kar raha hoon…')
        def do_click():
            def thread():
                okk = localai.click_at(submit['x'], submit['y'], W, H)
                GLib.idle_add(after_submit, okk)
            threading.Thread(target=thread, daemon=True).start()
        pointer.move_to(submit['x'] * W, submit['y'] * H, 'Submit',
                        lambda: pointer.pulse(do_click))
    inline_approval('Submit karoon? ✓ / ✕', ok, cancel)

def after_submit(okk):
    pointer.hide()
    work['active'] = False
    if not okk:
        glow.stop()
        stop_btn.set_visible(False)
        set_status('Submit click nahi huwa.')
        return False
    localai.remember_form_pattern(
        work.get('pattern_labels') or
        [f['label'] for f in work.get('fields', [])], submit=True)
    localai.remember_task('Form bhar kar submit karna', 'form',
                          'Labels: ' + ', '.join(
                              f['label'] for f in work.get('fields', [])))
    set_status('Submit kar diya, kaam yaad kar liya — agla form '
               'check kar raha hoon…')
    GLib.timeout_add(1600, lambda: scan_form('', next_form=True) or False)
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
                       'approval ke baad hoga.')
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
        card.add(label('Bharne ke baad site par Submit ka approval '
                       'aayega — bina OK ke submit nahi hoga.', 'tag'))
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
            def work():
                ok = localai.fill_field(field, work['values'][field['label']], W, H)
                GLib.idle_add(after, ok)
            threading.Thread(target=work, daemon=True).start()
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
    """Submit site par hoga — lekin pehle approval preview."""
    card = panel_card(
        'Form bhar gaya — site par Submit karoon?',
        'OK dabane par AI pointer site ke "%s" button par click '
        'karega. Cancel par form bhara rahega, submit nahi hoga.'
        % flow['submit']['label'])
    row = Gtk.Box(spacing=px(10), homogeneous=True)
    def cancel():
        show_panel(None)
        set_status('Submit nahi kiya — form bhara huwa hai, khud '
                   'dekh kar submit kar sakte ho.')
    def ok():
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
    row.add(glass_button('Cancel', cancel, 'reject'))
    row.add(glass_button('✓ OK — Submit karo', ok, 'approve'))
    card.add(row)
    show_panel(card)
    win.present()

def send_approval(text):
    glow.start()
    stop_btn.set_visible(True)
    def cancel():
        glow.stop(); stop_btn.set_visible(False); show_panel(None)
        set_status('Nahi bheja.')
    def ok():
        glow.stop(); stop_btn.set_visible(False); show_panel(None)
        set_status('Bhej diya.')
    inline_approval('Bhejoon? ✓ / ✕', ok, cancel)

def delete_approval(text):
    """Approval sirf Submit aur Delete par — baqi kaam continuous."""
    glow.start()
    stop_btn.set_visible(True)
    def cancel():
        glow.stop()
        stop_btn.set_visible(False)
        show_panel(None)
        set_status('Delete nahi kiya.')
    def ok():
        glow.stop()
        stop_btn.set_visible(False)
        show_panel(None)
        action = localai.parse_action(text)
        result = (localai.execute_action(action) if action
                  else 'Delete ka kaam samajh nahi aaya.')
        if action:
            localai.remember_task('Delete wala kaam', 'delete')
        set_status(result)
    inline_approval('Delete karoon? ✓ / ✕', ok, cancel)

def send(*_):
    text = entry.get_text().strip()
    if not text:
        return
    entry.set_text('')
    low = text.lower()
    if any(w in low for w in ('sikhao', 'seekho', 'teach')):
        set_status('Bolo: name mein ali likho, cell mein number likho, '
                   'submit kar do')
        return
    if work.get('pending'):
        pend = work['pending']
        labels = [f['label'] for f in pend['fields']]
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
    if any(w in low for w in ('bhejo', 'send karo', 'message bhej')):
        send_approval(text)
        return
    if any(w in low for w in ('delete', 'mitao', 'hatao')):
        delete_approval(text)
        return
    if any(w in low for w in ('bharo', 'fill', 'form')):
        scan_form(text)
        return
    action = localai.parse_action(text)
    if action and action['kind'] == 'small':
        result = localai.execute_action(action)
        localai.remember_task(action['title'], 'setting',
                              action.get('detail', ''), text)
        set_status(result + ' Kaam yaad kar liya.')
        return
    if action and action['kind'] != 'read':
        set_status('Yeh bari change hai — ⤢ app mein approval + '
                   'password se hogi.')
        return
    result = localai.chat_reply(text)
    if result.startswith('APP:'):
        apps = {'Browser': ('sadique-browser',), 'Files': ('sadique-files',),
                'Writer': ('sadique-office', 'writer'),
                'Sheets': ('sadique-office', 'sheets'),
                'Notes': ('sadique-notepad',), 'Settings': ('sadique-center',),
                'Terminal': ('sadique-terminal',),
                'Store': ('sadique-center', 'Apps'),
                'Player': ('sadique-player',)}
        cmd = apps.get(result[4:])
        if cmd:
            subprocess.Popen(cmd)
        result = result[4:] + ' khol diya.'
    set_status(result.replace('\n', ' · ')[:220])
    localai.learn('chat')
    if not result.startswith(('Samajh nahi', 'Model')):
        localai.remember_task(text, 'chat/app', '', text)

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
def _esc(_w, e):
    if e.keyval != Gdk.KEY_Escape:
        return False
    if work['active'] or run_state['running']:
        stop_work()
    else:
        show_panel(None)
    return True
win.connect('key-press-event', _esc)

def main():
    win.show_all()
    entry.grab_focus()
    Gtk.main()

if __name__ == '__main__':
    main()
