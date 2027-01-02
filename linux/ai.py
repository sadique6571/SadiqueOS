#!/usr/bin/python3
"""Sadique AI — alag app. Settings se juda: chat, approval, model, yaad.

Parhna (system, files) bina password. Likhna/badlnna sirf approval +
account password ke baad (localai.execute_action). Model ISO mein nahi,
sirf Download dabane par aata hai.
"""
import gi, os, re, sys, subprocess, threading
from pathlib import Path
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GLib, Pango
import midnight as ui
import localai
if '--app' not in sys.argv:
    # Default: Skydive jesa top AI bar.  Poori app ⤢ / --app se.
    import aibar
    aibar.main()
    raise SystemExit
ui.install()

win = Gtk.Window(title='Sadique AI')
win.set_name('aiWindow')
screen = Gdk.Display.get_default().get_monitor(0).get_geometry()
win.set_default_size(min(980, screen.width - 80), min(760, screen.height - 160))
def px(n): return ui.px(n, screen.width, screen.height)
def ref_px(n): return ui.ref_px(n, screen.width, screen.height)
ui.place(win, .60, .72, .40, header=72)
ui.round_edges(win)
head = Gtk.HeaderBar(show_close_button=True, has_subtitle=False)
head.set_size_request(-1, px(52))
ui.window_controls(head, win)
head.pack_start(ui.icon('ai', 36))
head.pack_start(Gtk.Label(label='Sadique AI', name='aiTitle'))
win.connect('destroy', Gtk.main_quit)

accent = ui.accent_color()
_lum = sum(c * w for c, w in zip(ui._hex_rgb(accent), (0.299, 0.587, 0.114)))
bubble_ink = '#10203a' if _lum > 0.55 else '#ffffff'
css = Gtk.CssProvider()
css.load_from_data(f'''
window {{background-image:{ui.outer_surface()};}}
headerbar {{background-image:{ui.header_surface()};border:0;
 border-bottom:1px solid rgba(69,200,242,.14);
 border-radius:{ref_px(24)}px {ref_px(24)}px 0 0;
 box-shadow:inset 0 1px 0 rgba(190,240,255,{ui.TOKENS['glass_highlight_alpha']});}}
label {{text-shadow:0 1px 3px rgba(0,4,24,.55);color:#eef5ff;}}
#aiTitle {{font-size:1.25em;font-weight:600;}}
#card {{background-image:{ui.inner_surface()};
 border:1px solid rgba(140,205,255,.22);border-radius:{ref_px(18)}px;
 box-shadow:inset 0 1px 0 rgba(190,240,255,{ui.TOKENS['glass_highlight_alpha']}),
  inset 0 -12px 20px rgba(0,8,36,.32),0 8px 20px rgba(0,8,36,.34);
 padding:{px(14)}px {px(16)}px;}}
#bubbleAI {{background-image:{ui.inner_surface()};
 border:1px solid rgba(140,205,255,.24);border-radius:{ref_px(18)}px;
 box-shadow:inset 0 1px 0 rgba(190,240,255,.30),0 6px 16px rgba(0,8,36,.30);
 padding:{px(12)}px {px(16)}px;}}
#bubbleUser {{background-image:linear-gradient(130deg,{ui._rgba(ui._shade(accent,0.82),ui.accent_alpha())},{ui._rgba(accent,ui.accent_alpha())} 55%,{ui._rgba(ui._shade(accent,1.18),ui.accent_alpha())});color:{bubble_ink};}}
#bubbleUser label {{color:{bubble_ink};text-shadow:none;}}
#bubbleUser {{
 border:1px solid #7ff4ff;border-radius:{ref_px(18)}px;
 box-shadow:inset 0 2px 0 rgba(230,255,255,.75),inset 0 -10px 16px rgba(0,70,150,.32),
  0 6px 16px rgba(0,180,240,.26);padding:{px(12)}px {px(16)}px;}}
#who {{font-weight:bold;font-size:1.02em;}}
#tag {{color:#d7e6ff;}}
entry {{background-image:{ui.entry_surface()};
 border:1px solid rgba(92,140,205,{ui.TOKENS['glass_border_alpha']});
 border-radius:999px;padding:0 {px(18)}px;min-height:{ref_px(52)}px;
 box-shadow:inset 0 1px 0 rgba(190,240,255,.28),inset 0 -8px 14px rgba(0,8,36,.30);}}
entry placeholder {{color:#ffffff;opacity:1;font-weight:bold;}}
button {{border-radius:999px;padding:0 {px(22)}px;min-height:{ref_px(52)}px;
 background-image:{ui.inner_surface()};
 border:1px solid rgba(140,205,255,.34);color:white;
 box-shadow:inset 0 2px 0 rgba(225,250,255,.42),inset 0 10px 18px rgba(125,205,255,.14),
  inset 0 -12px 18px rgba(0,5,35,.48),0 6px 16px rgba(0,0,0,.34);
 transition:background-image 170ms ease-out,border-color 170ms ease-out,box-shadow 170ms ease-out;}}
button:hover {{background-image:{ui.entry_surface()};border-color:#7fe9ff;
 box-shadow:inset 0 2px 0 rgba(240,253,255,.60),inset 0 -12px 18px rgba(0,5,35,.42),
  0 8px 20px rgba(0,0,0,.36),0 0 18px rgba(0,210,255,.30);}}
button:active {{box-shadow:inset 0 3px 12px rgba(0,5,35,.60),0 3px 10px rgba(0,0,0,.40);}}
button#approve,button#send {{background-image:linear-gradient(130deg,{ui._rgba(ui._shade(accent,0.82),ui.accent_alpha())},{ui._rgba(accent,ui.accent_alpha())} 55%,{ui._rgba(ui._shade(accent,1.18),ui.accent_alpha())});
 border:1px solid #7ff4ff;font-weight:600;
 box-shadow:inset 0 2px 0 rgba(230,255,255,.80),inset 0 12px 18px rgba(160,245,255,.28),
  inset 0 -12px 18px rgba(0,70,150,.34),0 6px 16px rgba(0,180,240,.30),
  0 0 14px rgba(0,200,255,.18);}}
button#approve:hover,button#send:hover {{border-color:#c8fbff;
 box-shadow:inset 0 2px 0 rgba(240,255,255,.90),inset 0 -12px 18px rgba(0,70,150,.30),
  0 8px 20px rgba(0,180,240,.34),0 0 22px rgba(0,220,255,.40);}}
button#reject {{border-color:rgba(190,225,255,.55);color:#ffffff;}}
button#reject:hover {{border-color:#ffffff;box-shadow:inset 0 2px 0 rgba(240,253,255,.60),
 0 8px 20px rgba(0,0,0,.36),0 0 14px rgba(140,205,255,.35);}}
button#chip {{min-height:{ref_px(44)}px;padding:0 {px(18)}px;}}
#approval {{border:1.5px solid {accent};border-radius:{ref_px(18)}px;
 background-image:{ui.inner_surface()};
 box-shadow:inset 0 1px 0 rgba(220,245,255,.35),0 8px 20px rgba(0,8,36,.38),
  0 0 16px rgba(0,190,255,.18);
 padding:{px(14)}px {px(16)}px;}}
#approval label {{color:#ffffff;}}
#approval #tag {{color:#e6f1ff;}}
switch {{min-width:56px;min-height:30px;}}
window.maximized,window.fullscreen {{background-color:{ui.maximized_surface()};
 border:0;border-radius:0;box-shadow:none;}}
window.maximized headerbar,window.fullscreen headerbar {{border-radius:0;}}
'''.encode())
# 755: midnight theme (745) / daylight (750) se oopar taake pill ka
# placeholder/glass un ke rang se dab na jaye; contrast (760) phir bhi jeet-ta hai.
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, 755)

def label(s, name=''):
    return Gtk.Label(label=s, xalign=0, name=name, wrap=True)

def glass_button(title, fn, name=''):
    b = Gtk.Button(label=title, name=name)
    b.set_valign(Gtk.Align.CENTER)
    b.connect('clicked', lambda _: fn())
    return b

root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(10),
               border_width=px(14))
win.add(root)
ui.integrate_header(win, head)

status = label('Offline · On-device · Data computer se bahar nahi jata', 'tag')
top = Gtk.Box(spacing=px(12), name='card')
top.pack_start(ui.icon('ai', ref_px(40)), False, False, 0)
col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2,
              valign=Gtk.Align.CENTER)
col.add(label('Sadique Local AI', 'who'))
col.add(status)
top.pack_start(col, True, True, 0)
root.pack_start(top, False, False, 0)

chat_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(10))
chat_scroll = Gtk.ScrolledWindow()
chat_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
chat_scroll.set_min_content_height(70)
chat_scroll.add(chat_box)
root.pack_start(chat_scroll, True, True, 0)

def add_msg(who, text):
    mine = who == 'Tum'
    bubble = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(4),
                     name='bubbleUser' if mine else 'bubbleAI')
    bubble.add(label(who, 'who'))
    bubble.add(label(text))
    row = Gtk.Box()
    if mine:
        row.pack_end(bubble, False, False, 0)
    else:
        row.pack_start(bubble, False, False, 0)
    chat_box.add(row)
    # Lambi chat mein bubbles jama ho kar memory na khayein.
    children = chat_box.get_children()
    for old_row in children[:-60]:
        old_row.destroy()
    chat_box.show_all()
    adj = chat_scroll.get_vadjustment()
    GLib.idle_add(lambda: adj.set_value(adj.get_upper()) or False)

add_msg('✦ Sadique AI', 'Assalam o alaikum! System parh sakta hoon, '
        'files dhoondh sakta hoon. Har aam kaam Enter/bolne par foran '
        'hoga, alag confirm nahi; sirf base/bari change par password.')

action_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
root.pack_start(action_box, False, False, 0)

# Har aam kaam pehle Enter/bolne par foran. Yeh pending sirf
# password wali bari change aur teach-save ke liye hai; password/
# name entry mein Enter usi entry se chalta hai.
_pending_enter = {'ok': None, 'cancel': None}
def _set_pending(ok, cancel=None):
    _pending_enter.update(ok=ok, cancel=cancel)
def _clear_pending():
    _pending_enter.update(ok=None, cancel=None)
def _enter_keys(_w, event):
    if event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
        focus = win.get_focus()
        if isinstance(focus, (Gtk.Entry, Gtk.Button)) and focus is not entry:
            # Password/name entry aur Reject/Approve button apna
            # Enter khud chalaye: Reject par focus ho to Enter se
            # Approve kabhi na ho jaye.
            return False
        if _pending_enter['ok'] is not None and not entry.get_text().strip():
            fn, _pending_enter['ok'], _pending_enter['cancel'] = \
                _pending_enter['ok'], None, None
            fn()
            return True
        return False
    if event.keyval == Gdk.KEY_Escape and _pending_enter['cancel']:
        fn, _pending_enter['ok'], _pending_enter['cancel'] = \
            _pending_enter['cancel'], None, None
        fn()
        return True
    return False
win.connect('key-press-event', _enter_keys)

def show_preview(action):
    """Choti change foran apply — preview/confirm nahi, pehla
    Enter ya bolna hi command hai."""
    outcome = localai.execute_action_result(action)
    result = outcome['message']
    add_msg('✦ Sadique AI', result)
    if outcome['ok']:
        localai.remember_task(action['title'], 'setting',
                              action.get('detail', ''), action['title'])
        refresh_history_row()

def show_action(action):
    for child in action_box.get_children():
        child.destroy()
    card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(12),
                   name='approval')
    head_row = Gtk.Box(spacing=px(12))
    head_row.pack_start(ui.symbol('dialog-warning', ref_px(30)), False, False, 0)
    text_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2,
                       valign=Gtk.Align.CENTER)
    text_col.add(label('Approval chahiye — ' + action['title'], 'who'))
    text_col.add(label(action['detail'] + ' · Password lazmi hai', 'tag'))
    head_row.pack_start(text_col, True, True, 0)
    card.add(head_row)
    pw = Gtk.Entry(placeholder_text='Account password', visibility=False)
    card.add(ui.password_row(pw, 'password'))
    # Buttons apni asal height par, row mein stretch nahi hote:
    # barabar width, gol glass pill, darmiyan mein saaf gap.
    btn_row = Gtk.Box(spacing=px(12), homogeneous=True)
    def approve():
        _clear_pending()
        outcome = localai.execute_action_result(action, pw.get_text())
        result = outcome['message']
        pw.set_text('')
        for child in action_box.get_children():
            child.destroy()
        add_msg('✦ Sadique AI', result)
        if outcome['ok']:
            localai.remember_task(action['title'], 'bari change',
                                  action.get('detail', ''), action['title'])
            refresh_history_row()
    def reject():
        _clear_pending()
        for child in action_box.get_children():
            child.destroy()
        add_msg('✦ Sadique AI', 'Theek hai, kuch change nahi kiya.')
    btn_row.add(glass_button('Reject', reject, 'reject'))
    btn_row.add(glass_button('✓ Approve + chalao', approve, 'approve'))
    card.add(btn_row)
    action_box.add(card)
    action_box.show_all()
    _set_pending(approve, reject)
    pw.connect('activate', lambda *_: _pending_enter['ok'] and approve())
    pw.grab_focus()

# --- AI pointer: jahan AI kaam kare, wahan chamakta pointer nazar aaye ---
# Fullscreen click-through overlay: asal mouse nahi rukta, sirf AI ka
# pointer + step caption dikhta hai.  Click par ring pulse hoti hai.
import cairo as _cairo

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
        self.resize(screen.width, screen.height)
        self.x, self.y = screen.width // 2, screen.height // 2
        self.caption = ''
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
        # glow ring + click pulse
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
        # cursor arrow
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
        # caption chip: pointer ke paas, screen se bahir nahi
        if self.caption:
            text = 'Sadique AI — ' + self.caption
            cr.select_font_face('Sans', _cairo.FONT_SLANT_NORMAL,
                                _cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(17)
            tw = cr.text_extents(text).width
            if tw > screen.width - 90:
                text = text[:max(10, int(len(text) *
                                         (screen.width - 90) / tw))] + '…'
                tw = cr.text_extents(text).width
            cw, ch = tw + 34, 42
            cx = min(max(10, x + 30), screen.width - cw - 10)
            cy = min(max(10, y + 34), screen.height - ch - 10)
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

    def show_at(self, x, y, caption):
        self.x, self.y, self.caption = x, y, caption
        self.show_all()
        self.queue_draw()

    def _damage(self, x, y):
        # Sirf pointer + caption wali jagah redraw, poori screen nahi.
        self.queue_draw_area(max(0, int(x) - 60), max(0, int(y) - 60),
                             560, 180)

    def move_to(self, tx, ty, caption, done=None):
        self.caption = caption
        self.show_all()
        sx, sy = self.x, self.y
        steps = 26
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

# --- Seekha kaam: ek dafa direction, phir AI khud repeat kare ---
teach_steps = []
run_state = {'stop': False, 'running': False}

def refresh_workflow_row():
    for child in workflow_row.get_children():
        child.destroy()
    flows = localai.load_workflows()
    if not flows:
        workflow_row.add(label(
            'Seekha kaam: abhi koi nahi. "Kaam sikhao" dabao, ek dafa '
            'form bharna sikha do — phir AI pointer ke saath khud karega.',
            'tag'))
    for name in flows:
        btn = glass_button('▶ ' + name,
                           lambda n=name: run_workflow_preview(n), 'chip')
        btn.get_child().set_ellipsize(Pango.EllipsizeMode.END)
        btn.get_child().set_max_width_chars(30)
        workflow_row.add(btn)
        workflow_row.add(glass_button(
            '✕', lambda n=name: (localai.delete_workflow(n),
                                 refresh_workflow_row()), 'chip'))
    workflow_row.show_all()

def teach_card():
    for child in action_box.get_children():
        child.destroy()
    teach_steps.clear()
    card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(10),
                   name='card')
    card.add(label('Kaam sikhao — ek dafa direction do, AI yaad kar lega',
                   'who'))
    card.add(label('Form kholo, phir har step sikhao: pehle click wali '
                   'jagah dikhao, phir jo likhna hai woh add karo. '
                   'Sikhate waqt asal form submit nahi hoga. '
                   'Password/OTP kabhi mat sikhao.', 'tag'))
    name_entry = Gtk.Entry(placeholder_text='Kaam ka naam: masalan Form bharna')
    card.add(name_entry)
    step_label = Gtk.Entry(placeholder_text='Step ka naam: masalan Naam wali jagah')
    card.add(step_label)
    steps_view = label('Steps: abhi koi nahi', 'tag')
    card.add(steps_view)
    def show_steps():
        steps_view.set_text('Steps:\n' + '\n'.join(
            '%d. %s' % (i, s['label'] +
                        (': "' + s['text'] + '"' if s['kind'] == 'type' else ''))
            for i, s in enumerate(teach_steps, 1)) or 'Steps: abhi koi nahi')
    def pick_click():
        cap = Gtk.Window(type=Gtk.WindowType.POPUP)
        cap.set_decorated(False)
        cap.set_keep_above(True)
        cap.set_app_paintable(True)
        visual = cap.get_screen().get_rgba_visual()
        if visual:
            cap.set_visual(visual)
        cap.move(0, 0)
        cap.resize(screen.width, screen.height)
        cap.add_events(Gdk.EventMask.BUTTON_PRESS_MASK |
                       Gdk.EventMask.KEY_PRESS_MASK)
        def draw_cap(_w, cr):
            cr.set_source_rgba(0.02, 0.05, 0.22, .45)
            cr.paint()
            cr.set_source_rgba(1, 1, 1, 1)
            cr.select_font_face('Sans', _cairo.FONT_SLANT_NORMAL,
                                _cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(26)
            text = 'Jis jagah AI click kare, wahan click karo  ·  Esc = cancel'
            tw = cr.text_extents(text).width
            cr.move_to((screen.width - tw) / 2, 70)
            cr.show_text(text)
            return False
        cap.connect('draw', draw_cap)
        def picked(_w, event):
            teach_steps.append({
                'kind': 'click', 'x': event.x / screen.width,
                'y': event.y / screen.height,
                'label': step_label.get_text().strip() or 'Click karo'})
            step_label.set_text('')
            cap.destroy()
            win.present()
            show_steps()
            return True
        cap.connect('button-press-event', picked)
        def esc(_w, e):
            if e.keyval == Gdk.KEY_Escape:
                cap.destroy()
                win.deiconify()
                win.present()
                return True
            return False
        cap.connect('key-press-event', esc)
        win.iconify()
        cap.show_all()
        cap.grab_focus()
    type_entry = Gtk.Entry(placeholder_text='Jo likhna hai: masalan Sadique Sadiq')
    card.add(type_entry)
    row1 = Gtk.Box(spacing=px(10), homogeneous=True)
    row1.add(glass_button('👆 Click wali jagah dikhao', pick_click, 'chip'))
    def add_type():
        text = type_entry.get_text().strip()
        if text and localai._is_secret_label(
                step_label.get_text() + ' ' + text):
            add_msg('✦ Sadique AI', 'Password/passcode/OTP/2FA '
                    'wala step seekha nahi ja sakta — woh kabhi '
                    'save nahi hota.')
            return
        if text:
            teach_steps.append({'kind': 'type', 'text': text,
                                'label': step_label.get_text().strip()
                                or 'Likhna'})
            type_entry.set_text('')
            step_label.set_text('')
            show_steps()
    type_entry.connect('activate', lambda *_: add_type())
    row1.add(glass_button('⌨ Likhna add karo', add_type, 'chip'))
    card.add(row1)
    row2 = Gtk.Box(spacing=px(10), homogeneous=True)
    for title, key in (('Tab add karo', 'Tab'), ('Enter add karo', 'Return')):
        row2.add(glass_button(title, lambda k=key: (
            teach_steps.append({'kind': 'key', 'key': k,
                                'label': k + ' dabao'}), show_steps()), 'chip'))
    card.add(row2)
    row3 = Gtk.Box(spacing=px(10), homogeneous=True)
    def cancel_teach():
        _clear_pending()
        teach_steps.clear()
        for child in action_box.get_children():
            child.destroy()
    def save_teach():
        name = name_entry.get_text().strip()
        if not name or not teach_steps:
            add_msg('✦ Sadique AI', 'Naam aur kam az kam ek step lazmi hai.')
            return
        if not localai.save_workflow(name, teach_steps):
            add_msg('✦ Sadique AI', 'Save nahi huwa — naam/step '
                    'mein password/passcode/OTP/2FA jaisi secret '
                    'cheez ho to workflow save nahi hota.')
        elif True:
            _clear_pending()
            add_msg('✦ Sadique AI',
                    'Seekh liya: "%s" (%d steps). Ab form khol kar bolo '
                    '"%s karo" — pointer ke saath khud kar dunga.'
                    % (name, len(teach_steps), name))
            teach_steps.clear()
            for child in action_box.get_children():
                child.destroy()
            refresh_workflow_row()
    row3.add(glass_button('Cancel', cancel_teach, 'reject'))
    row3.add(glass_button('✓ Seekhna khatam — save karo', save_teach,
                          'approve'))
    card.add(row3)
    action_box.add(card)
    action_box.show_all()
    _set_pending(save_teach, cancel_teach)
    name_entry.connect('activate', lambda *_: _pending_enter['ok'] and save_teach())
    name_entry.grab_focus()

def run_workflow_preview(name):
    """Seekha kaam foran chalao — preview/confirm nahi. Pointer
    har step par nazar aayega aur Stop haath mein rahega."""
    run_workflow(name)

def run_workflow(name):
    _clear_pending()
    flow = localai.load_workflows().get(name) or {}
    steps = flow.get('steps', [])
    if not steps or run_state['running']:
        return
    run_state.update(stop=False, running=True)
    for child in action_box.get_children():
        child.destroy()
    stop_card = Gtk.Box(spacing=px(12), name='approval')
    stop_card.pack_start(label('AI kaam kar raha hai — ' + name, 'who'),
                         True, True, 0)
    stop_card.add(glass_button(
        '■ Stop', lambda: run_state.update(stop=True), 'reject'))
    action_box.add(stop_card)
    action_box.show_all()
    win.iconify()
    state = {'i': 0}
    def finish(msg):
        run_state['running'] = False
        pointer.hide()
        win.deiconify()
        win.present()
        for child in action_box.get_children():
            child.destroy()
        add_msg('✦ Sadique AI', msg)
    def next_step():
        if run_state['stop']:
            finish('Rok diya — baqi steps nahi chalaye.')
            return
        if state['i'] >= len(steps):
            localai.note_workflow_run(name)
            localai.learn('workflow:' + name)
            localai.remember_task(name, 'seekha kaam',
                                  '%d steps' % len(steps), name + ' karo')
            refresh_history_row()
            finish('Ho gaya: "%s" ke saaray %d steps kar diye.'
                   % (name, len(steps)))
            return
        step = steps[state['i']]
        caption = '%d/%d %s' % (state['i'] + 1, len(steps), step['label'])
        def do_step():
            def work():
                ok = localai.run_workflow_step(step, screen.width,
                                               screen.height)
                GLib.idle_add(after, ok)
            threading.Thread(target=work, daemon=True).start()
        def after(ok):
            if not ok:
                finish('Step nahi chala: ' + step['label'] +
                       ' (xdotool chahiye hota hai).')
                return False
            state['i'] += 1
            GLib.timeout_add(450, lambda: next_step() or False)
            return False
        if step['kind'] == 'click':
            pointer.move_to(step['x'] * screen.width,
                            step['y'] * screen.height, caption,
                            lambda: pointer.pulse(do_step))
        else:
            pointer.caption = caption
            pointer.show_all()
            pointer.queue_draw()
            GLib.timeout_add(500, lambda: do_step() or False)
    GLib.timeout_add(700, lambda: next_step() or False)


entry = Gtk.Entry(placeholder_text='AI se baat karo: system check / theme green karo / note banao: ...')
_chat = {'busy': False}
def send(*_):
    text = entry.get_text().strip()
    if not text:
        return
    if _chat['busy']:
        add_msg('✦ Sadique AI', 'Ek jawab chal raha hai — thora ruko, '
                'phir Enter dabao.')
        return
    entry.set_text('')
    _clear_pending()
    add_msg('Tum', text)
    low = text.lower()
    _early = localai.parse_action(text)
    if localai._command_blocked(low) and not (
            _early and _early.get('op') in
            ('clock', 'date', 'battery', 'calc', 'help')):
        # Negation/mustaqbil/bayan: teach/workflow/power kuch
        # nahi chalta, approval bhi nahi khulta.
        add_msg('✦ Sadique AI',
                localai.chat_reply_result(text)['message'])
        return
    if re.search(r'\b(sikhao|seekho|sikhana|teach)\b', low):
        add_msg('✦ Sadique AI', 'Theek hai, ek dafa direction do — '
                'yaad kar lunga.')
        teach_card()
        return
    remembered = localai.find_remembered_task(text)
    if remembered and any(w in low for w in ('dobara', 'wahi', 'phir',
                                             'repeat')):
        command = (remembered.get('command') or '').strip()
        if command and command.lower() != low:
            add_msg('✦ Sadique AI', 'Yaad hai: ' + remembered['title'] +
                    ' — dobara kar raha hoon.')
            entry.set_text(command)
            send()
            return
        if not command:
            add_msg('✦ Sadique AI', 'Yaad hai: ' + remembered['title'] +
                    ' — dobara kar raha hoon.')
            return
        # Command wahi text hai jo abhi likha: khud ko dobara
        # bhej kar loop nahi banana, neeche asal command chalega.
    wf = localai.find_workflow(text)
    if wf and any(w in low for w in ('karo', 'chalao', 'fill', 'bhar',
                                      'repeat', 'dobara')):
        add_msg('✦ Sadique AI', 'Seekha kaam mil gaya: ' + wf +
                ' — foran chala raha hoon.')
        run_workflow_preview(wf)
        return
    action = localai.parse_action(text)
    if action and action['kind'] == 'small':
        add_msg('✦ Sadique AI', 'Kar raha hoon — alag confirm nahi.')
        show_preview(action)
        return
    if action and action['kind'] == 'danger':
        # Password maang kar kuch na karna band: saaf raasta batao.
        add_msg('✦ Sadique AI',
                localai.execute_action_result(action)['message'])
        return
    if action and action['kind'] != 'read':
        add_msg('✦ Sadique AI', 'Yeh base/bari change hai — sirf '
                'account password lagega.')
        show_action(action)
        return
    if not action and localai.model_ready() and localai.engine_path():
        # Model jawab thread mein: app/Esc freeze na ho, aur ek
        # waqt mein ek hi model process chale (RAM hifazat).
        _chat['busy'] = True
        add_msg('✦ Sadique AI', 'Soch raha hoon…')
        def chat_thread():
            try:
                outcome = localai.chat_reply_result(text)
            except Exception as exc:
                outcome = {'ok': False, 'code': 'model-error',
                           'message': 'Model chala nahi: %s' % exc}
            GLib.idle_add(chat_done, outcome)
        def chat_done(outcome):
            _chat['busy'] = False
            _chat_result(text, outcome['message'], outcome)
            return False
        threading.Thread(target=chat_thread, daemon=True).start()
        return
    _outcome = localai.chat_reply_result(text)
    _chat_result(text, _outcome['message'], _outcome)

def _chat_result(text, result, outcome=None):
    ok = True if outcome is None else bool(outcome.get('ok'))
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
            ok = False
    add_msg('✦ Sadique AI', result)
    localai.learn('chat')
    if ok:
        localai.remember_task(text, 'chat/app', '', text)
        refresh_history_row()
entry.connect('activate', send)
send_row = Gtk.Box(spacing=px(10))
send_row.pack_start(entry, True, True, 0)
send_row.pack_start(glass_button('Send', send, 'send'), False, False, 0)
root.pack_start(send_row, False, False, 0)

chip_row = Gtk.Box(spacing=px(10))
for text in ('System check', 'Theme green karo', 'Kaam sikhao'):
    chip_row.add(glass_button(text, lambda t=text: (entry.set_text(t), send()), 'chip'))
root.pack_start(chip_row, False, False, 0)

workflow_row = Gtk.FlowBox(name='card', selection_mode=Gtk.SelectionMode.NONE,
                           max_children_per_line=4, min_children_per_line=1,
                           column_spacing=px(8), row_spacing=px(8))
root.pack_start(workflow_row, False, False, 0)
refresh_workflow_row()

# Yaad kiye kaam: jo karwaya woh khud yaad — ek click par dobara.
history_row = Gtk.FlowBox(name='card', selection_mode=Gtk.SelectionMode.NONE,
                          max_children_per_line=3, min_children_per_line=1,
                          column_spacing=px(8), row_spacing=px(8))
root.pack_start(history_row, False, False, 0)
def refresh_history_row():
    for child in history_row.get_children():
        child.destroy()
    tasks = localai.task_history(6)
    if not tasks:
        history_row.add(label(
            'Yaad kiye kaam: abhi koi nahi. Jo kaam mujh se karwaoge, '
            'woh khud yaad kar lunga — agli dafa ek click par dobara.',
            'tag'))
    else:
        _hl = label('Yaad kiye kaam:', 'tag'); _hl.set_line_wrap(False)
        history_row.add(_hl)
        for task in tasks:
            title = task['title']
            if int(task.get('count', 1)) > 1:
                title += ' (%d dafa)' % task['count']
            def repeat(t=task):
                if t.get('command'):
                    entry.set_text(t['command'])
                    send()
                else:
                    add_msg('✦ Sadique AI', 'Yaad hai: ' + t['title'] +
                            (' — ' + t['detail'] if t.get('detail') else '') +
                            '. Form khol kar bolo: form bharo.')
            btn = glass_button('↻ ' + title, repeat, 'chip')
            btn.get_child().set_ellipsize(Pango.EllipsizeMode.END)
            btn.get_child().set_max_width_chars(30)
            history_row.add(btn)
            history_row.add(glass_button(
                '✕', lambda t=task: (localai.delete_task(t['title']),
                                     refresh_history_row()), 'chip'))
    history_row.show_all()
refresh_history_row()

# Model (ISO mein nahi) + yaad + permissions — sab isi app mein.
bottom = Gtk.Box(spacing=px(12), name='card')
model_label = label(
    'Model download ho chuka hai — asal chat chalegi.' if localai.model_ready()
    else 'Chota AI model (Qwen2.5-1.5B, ' + localai.MODEL_SIZE +
         ') ISO mein nahi hai — sirf tumhare dabane par download hoga.', 'tag')
bottom.pack_start(model_label, True, True, 0)

_downloading = [False]
def do_download():
    if _downloading[0]:
        return  # doosra click wahi .part file kharab na kare
    if localai.model_ready():
        localai.delete_model()
        model_label.set_text('Model delete ho gaya.')
        download_btn.set_label('Download (' + localai.MODEL_SIZE + ')')
        return
    _downloading[0] = True
    download_btn.set_sensitive(False)
    download_btn.set_label('Download ho raha hai…')
    model_label.set_text('Download ho raha hai…')
    shown_mb = [-1]
    def progress(done, total):
        # Har 256KB chunk par label/idle kaam nahi — sirf jab MB
        # badle tab UI update (change-guard, CPU halka).
        mb = int(done / 1e6)
        if mb == shown_mb[0]:
            return
        shown_mb[0] = mb
        GLib.idle_add(lambda: model_label.set_text(
            'Download: %.0f / %.0f MB' % (done / 1e6, (total or done) / 1e6)) or False)
    def work():
        try:
            localai.download_model(progress)
            message = 'Model tayyar hai — ab asal AI chat chalegi.'
        except Exception as exc:
            message = 'Download nahi huwa: %s' % exc
        def done():
            _downloading[0] = False
            download_btn.set_sensitive(True)
            # Label halat ke mutabiq: download ke baad button par
            # 'Download' likha reh jaye to agla click model delete
            # kar deta tha bina bataye.
            download_btn.set_label(
                'Model delete karo' if localai.model_ready()
                else 'Download (' + localai.MODEL_SIZE + ')')
            model_label.set_text(message)
            return False
        GLib.idle_add(done)
    threading.Thread(target=work, daemon=True).start()

download_btn = glass_button(
    'Model delete karo' if localai.model_ready()
    else 'Download (' + localai.MODEL_SIZE + ')', do_download, 'chip')
bottom.add(download_btn)
bottom.add(glass_button('Yaad delete karo', lambda: (
    localai.delete_memory(),
    add_msg('✦ Sadique AI', 'Meri yaad delete kar di hai.'), refresh_history_row()), 'chip'))
root.pack_start(bottom, False, False, 0)

perm_row = Gtk.Box(spacing=px(18), name='card')
for title, key in (('Apps chalana', 'ai_apps'), ('Files parhna', 'ai_files'),
                   ('Settings badalna', 'ai_settings')):
    cell = Gtk.Box(spacing=px(8), valign=Gtk.Align.CENTER)
    cell.add(label(title))
    sw = Gtk.Switch(active=bool(ui.options.get(key)), valign=Gtk.Align.CENTER)
    sw.connect('notify::active', lambda w, _, k=key: ui.change(k, w.get_active()))
    cell.add(sw)
    perm_row.add(cell)
root.pack_start(perm_row, False, False, 0)

win.show_all()
Gtk.main()
