#!/usr/bin/python3
"""Adaptive-resolution geometry check — fast, no Gtk, no display.

Asal constants/functions product files se parse hote hain (midnight
scale functions ast se exec, shell/installer/theme/boot-art numbers
regex se), taake koi constant badle to test usi nayi value ko
check kare — purani copy par pass na ho. Parse na mile to test
fail hota hai, khamoshi se skip nahi.

Har resolution par: taskbar poori screen ke andar aur bottom flush,
Launcher/Control Center/Clipboard/Notifications/popups panel_bottom
(taskbar se oopar) ke andar, launcher centre mein,
installer window screen ke andar aur taskbar se oopar, GRUB menu
box/labels/countdown poori screen mein, saari entries bina scroll,
baked title menu box se oopar aur poora nazar aata huwa.

Broken-geometry proof bhi andar hai: jaan boojh kar tooti values
par violations lazmi aani chahiyein, warna test andha hai.
"""
import ast
import copy
import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
MATRIX = [(1672, 941), (1920, 1080), (1680, 1050), (1440, 900),
          (1366, 768), (1280, 1024), (1280, 720), (1024, 768),
          (800, 600), (2560, 1440), (2560, 1080), (3840, 2160)]


def _read(name):
    return (HERE / name).read_text()


def _need(pattern, text, what, flags=0):
    m = re.search(pattern, text, flags)
    if not m:
        raise AssertionError('geometry parse miss: ' + what)
    return m


def _scale_functions():
    """midnight.py ke asal ui_scale/reference_scale/px/ref_px.

    Gtk import kiye baghair: sirf constants aur pure functions ast
    se nikaal kar exec karte hain.
    """
    tree = ast.parse(_read('midnight.py'))
    keep = []
    names = {'DESIGN_WIDTH', 'DESIGN_HEIGHT', 'LEGACY_WIDTH',
             'LEGACY_HEIGHT', 'MAX_UI_SCALE'}
    funcs = {'_screen_size', 'ui_scale', 'reference_scale', 'px',
             'ref_px'}
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id in names
                for t in node.targets):
            keep.append(node)
        elif isinstance(node, ast.FunctionDef) and node.name in funcs:
            keep.append(node)
    found = {getattr(n, 'name', None) for n in keep}
    if not funcs <= found:
        raise AssertionError('midnight scale functions missing: %r'
                             % (funcs - found,))
    ns = {}
    exec(compile(ast.Module(body=keep, type_ignores=[]),
                 'midnight-geometry', 'exec'), ns)
    return ns


def parse_constants():
    shell = _read('shell.py')
    installer = _read('installer.py')
    theme = _read('theme.txt')
    boot_art = _read('boot-art.sh')
    c = {}
    c['panel_bottom_gap'] = int(_need(
        r'PANEL_BOTTOM_GAP=(\d+)', shell, 'PANEL_BOTTOM_GAP').group(1))
    c['panel_right_gap'] = int(_need(
        r'PANEL_RIGHT_GAP=(\d+)', shell, 'PANEL_RIGHT_GAP').group(1))
    c['dock_bottom_margin'] = int(_need(
        r'dock_bottom_margin=(\d+)', shell, 'dock_bottom_margin').group(1))
    c['dock_headroom'] = int(_need(
        r'DOCK_HEADROOM=(\d+)', shell, 'DOCK_HEADROOM').group(1))
    m = _need(r'pw,ph=ref_px\((\d+)\),ref_px\((\d+)\)', shell,
              'launcher pw/ph')
    c['launcher_w'], c['launcher_h'] = int(m.group(1)), int(m.group(2))
    m = _need(r'pw=ref_px\((\d+)\)\s*\n\s*ph=ref_px\((\d+) if forecast'
              r'.*?else (\d+)\)', shell, 'control pw/ph')
    c['control_w'] = int(m.group(1))
    c['control_h_on'], c['control_h_off'] = int(m.group(2)), int(m.group(3))
    # Height content ke hisab se hai (khaali 300, zyada se zyada
    # 560): geometry check zyada se zyada height par hota hai.
    clips = re.findall(
        r'pw=min\(ref_px\((\d+)\),rect\.width-px\((\d+)\)\)\s*\n'
        r'(?:\s*#[^\n]*\n)*\s*ph=min\(ref_px\(300 if not \w+ '
        r'else min\((\d+),240\+len\(\w+\)\*92\)\),'
        r'rect\.height-px\((\d+)\)\)', shell)
    if len(clips) < 2 or len(set(clips)) != 1:
        raise AssertionError('clipboard/notification geometry parse: %r'
                             % (clips,))
    c['clip_w'], c['clip_w_pad'], c['clip_h'], c['clip_h_pad'] = (
        int(v) for v in clips[0])
    c['popup_w'] = int(_need(r'def make_popup\(button,title,width=(\d+)',
                             shell, 'popup width').group(1))
    c['popup_max_h'] = int(_need(
        r'set_max_content_height\(ref_px\((\d+)\)\)', shell,
        'popup max height').group(1))
    c['popup_border'] = int(_need(
        r'box=Gtk\.Box\(orientation=Gtk\.Orientation\.VERTICAL,'
        r'spacing=ref_px\(\d+\),border_width=ref_px\((\d+)\)\)', shell,
        'popup border').group(1))
    # Desktop weather hata diya gaya (user 2027-01-02): card desktop par
    # nahi lagta, sirf Control Center mein hai.
    assert 'desktop_weather' not in shell
    c['taskbar_ref'] = int(_need(
        r'def taskbar_height_ref\(\):.*?return round\((\d+)\*dock_factor\(\)\)',
        shell, 'taskbar height', re.S).group(1))
    m = _need(r'return max\(([\d.]+),min\(([\d.]+),value/([\d.]+)\)\)',
              shell, 'dock factor clamp')
    c['dock_factor_min'] = float(m.group(1))
    c['dock_factor_max'] = float(m.group(2))
    c['dock_factor_base'] = float(m.group(3))
    c['dock_cell_ref'] = int(_need(
        r'cell=round\(ref_px\((\d+)\)\*factor\)', shell,
        'dock cell').group(1))
    # Installer FULL SCREEN hai (user 2027-01-02): lock/place
    # numbers khatam, window poori screen, content capped centre.
    assert 'win.fullscreen()' in installer
    # Multi-monitor: primary monitor ki geometry (origin samait),
    # kul screen size sirf fallback hai.
    assert 'get_primary_monitor()' in installer
    assert '_screen_x,_screen_y=_geo.x,_geo.y' in installer
    assert 'win.move(_screen_x,_screen_y)' in installer
    c['inst_content_cap'] = int(_need(
        r'_content_w=min\(_screen_w,max\(720,ref_px\((\d+)\)\)\)',
        installer, 'installer content cap').group(1))
    # GRUB theme + baked art. Geometry hybrid ho sakti hai
    # (p%, px, ya p%+-px) — teeno shakal parse hoti hain aur
    # har resolution par asal px mein badli jati hain.
    def theme_dim(block, key):
        raw = _need(key + r'\s*=\s*([0-9.%+\-]+)', block,
                    'theme ' + key).group(1)
        m = re.fullmatch(r'(?:([\d.]+)%)?([+-]\d+|\d+)?', raw)
        if not m or (m.group(1) is None and m.group(2) is None):
            raise AssertionError('theme dim %s=%r' % (key, raw))
        pct = float(m.group(1)) if m.group(1) else 0.0
        pxv = int(m.group(2)) if m.group(2) else 0
        return (pct, pxv)
    # boot_menu block pehla hai; usi ke left/top/width/height.
    menu_block = _need(r'\+ boot_menu \{(.*?)\n\}', theme,
                       'boot_menu block', re.S).group(1)
    for key in ('left', 'top', 'width', 'height'):
        c['grub_menu_' + key] = theme_dim(menu_block, key)
    c['grub_font_px'] = int(_need(
        r'item_font\s*=\s*"Sadique Regular (\d+)"', menu_block,
        'grub item font').group(1))
    # Panel slice = entries ke gird inset (boot-art tile panel).
    c['grub_panel_pad'] = int(_need(
        r'^tile panel .* (\d+)$', boot_art, 'panel pad', re.M).group(1))
    for key in ('item_height', 'item_spacing', 'item_padding'):
        c['grub_' + key] = int(_need(key + r'\s*=\s*(\d+)', menu_block,
                                     'grub ' + key).group(1))
    labels = re.findall(r'\+ label \{(.*?)\n\}', theme, re.S)
    if len(labels) != 2:
        raise AssertionError('theme labels: %r' % (labels,))
    c['grub_labels'] = []
    for block in labels:
        c['grub_labels'].append({
            'top': theme_dim(block, 'top'),
            'height': theme_dim(block, 'height'),
            'text': _need(r'text\s*=\s*"(.*?)"', block,
                          'label text').group(1),
        })
    c['grub_title_text'] = _need(r'title-text:\s*"(.*?)"', theme,
                                 'title-text').group(1)
    # Pehla mark/title composite menu.jpg wala hai (loading baad mein).
    m = _need(r'"\$share/mark\.png" -resize (\d+)x\d+.*?'
              r'-geometry \+0\+(\d+)', boot_art, 'grub mark')
    c['grub_mark_size'], c['grub_mark_y'] = int(m.group(1)), int(m.group(2))
    m = _need(r'"\$share/title\.png" -resize x(\d+).*?'
              r'-geometry \+0\+(\d+)', boot_art, 'grub title')
    c['grub_title_h'], c['grub_title_y'] = int(m.group(1)), int(m.group(2))
    c['grub_font_range'] = _need(r'grub-mkfont .*?--range=([0-9a-fx,\-]+)',
                                 boot_art, 'grub font range').group(1)
    return c


SCALE = _scale_functions()
ref_px = SCALE['ref_px']
px = SCALE['px']


def text_width(text, size=30):
    """Theme font size par asal chauraai; PIL na ho to sakht andaza."""
    try:
        from PIL import ImageFont
        font = ImageFont.truetype(
            '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', size)
        return font.getlength(text)
    except Exception:
        return len(text) * size * 0.62


def layout_violations(w, h, c):
    bad = []

    def rect(name, x, y, rw, rh, max_bottom=None):
        if rw <= 0 or rh <= 0:
            bad.append('%s size %sx%s' % (name, rw, rh))
        if x < 0 or y < 0 or x + rw > w or y + rh > h:
            bad.append('%s (%s,%s %sx%s) screen %sx%s se bahir'
                       % (name, x, y, rw, rh, w, h))
        if max_bottom is not None and y + rh > max_bottom:
            bad.append('%s bottom %s panel_bottom %s se neeche'
                       % (name, y + rh, max_bottom))

    def ref(v):
        return ref_px(v, w, h)

    # Taskbar: har dock size (36/44/52) par full-width, bottom flush,
    # cell glass ke andar.
    taskbar_h = None
    for dock_value in (36, 44, 52):
        factor = max(c['dock_factor_min'],
                     min(c['dock_factor_max'],
                         dock_value / c['dock_factor_base']))
        th = ref(round(c['taskbar_ref'] * factor))
        if dock_value == 44:
            taskbar_h = th
        rect('taskbar-%d' % dock_value, 0,
             h - th - ref(c['dock_bottom_margin']), w, th)
        cell = round(ref(c['dock_cell_ref']) * factor)
        if cell > th:
            bad.append('taskbar cell %s > glass %s @%sx%s'
                       % (cell, th, w, h))
    dock_top = h - taskbar_h - ref(c['dock_bottom_margin'])
    panel_bottom = dock_top - ref(c['panel_bottom_gap'])
    if panel_bottom <= 0:
        bad.append('panel_bottom %s @%sx%s' % (panel_bottom, w, h))

    # Launcher centre mein hai (desktop weather card nahi hai).
    pw, ph = ref(c['launcher_w']), ref(c['launcher_h'])
    lx = (w - pw) // 2
    rect('launcher', lx, panel_bottom - ph, pw, ph, panel_bottom)

    # Control Center online/offline dono height.
    pw = ref(c['control_w'])
    for name, href in (('control-online', c['control_h_on']),
                       ('control-offline', c['control_h_off'])):
        ph = ref(href)
        rect(name, w - pw - ref(c['panel_right_gap']),
             panel_bottom - ph, pw, ph, panel_bottom)
        if ph > panel_bottom - ref(16):
            bad.append('%s fit_control avail se bara @%sx%s' % (name, w, h))

    # Clipboard / Notifications (aik hi geometry dono ki).
    pw = min(ref(c['clip_w']), w - px(c['clip_w_pad'], w, h))
    ph = min(ref(c['clip_h']), h - px(c['clip_h_pad'], w, h))
    rect('clipboard/notifications', w - pw - ref(c['panel_right_gap']),
         panel_bottom - ph, pw, ph, panel_bottom)

    # Chhote popups (Wi-Fi/Volume/Power): clamp tabhi kaam karega jab
    # width dono right-gap ke beech aur height panel_bottom ke andar ho.
    popup_w = ref(c['popup_w']) + 2 * ref(c['popup_border'])
    popup_h = ref(c['popup_max_h']) + 2 * ref(c['popup_border'])
    if popup_w > w - 2 * ref(c['panel_right_gap']):
        bad.append('popup width %s @%sx%s' % (popup_w, w, h))
    if popup_h > panel_bottom - 8:
        bad.append('popup height %s panel_bottom %s @%sx%s'
                   % (popup_h, panel_bottom, w, h))

    # Installer full-screen: poori screen, taskbar ke oopar hona
    # shart nahi (full-screen taskbar ko dhakta hai). Content
    # capped chauraai centre mein, dono taraf margin barabar.
    rect('installer', 0, 0, w, h)
    if ref(c['inst_content_cap']) > w:
        bad.append('installer content cap %s screen %s se chaura @%sx%s'
                   % (ref(c['inst_content_cap']), w, w, h))
    content_w = min(w, max(720, ref(c['inst_content_cap'])))
    if content_w > w:
        bad.append('installer content %s screen %s se chaura @%sx%s'
                   % (content_w, w, w, h))
    if abs((w - content_w) // 2 - (w - content_w - (w - content_w) // 2)) > 1:
        bad.append('installer content centre mein nahi @%sx%s' % (w, h))

    # GRUB: menu box, entries bina scroll, labels/countdown poora,
    # baked title menu se oopar aur crop-cover mein poora.
    def dim(spec, total):
        return total * spec[0] / 100 + spec[1]
    mx = dim(c['grub_menu_left'], w)
    my = dim(c['grub_menu_top'], h)
    mw = dim(c['grub_menu_width'], w)
    mh = dim(c['grub_menu_height'], h)
    rect('grub-menu', mx, my, mw, mh)
    # Menu horizontally centre mein ho (demo): dono margin barabar.
    if abs(mx - (w - mx - mw)) > 2:
        bad.append('grub menu centre mein nahi @%sx%s' % (w, h))
    entries = 8  # ISO entries UEFI + Shutdown समेत
    rows = (entries * c['grub_item_height']
            + (entries - 1) * c['grub_item_spacing']
            + 2 * c['grub_panel_pad'])
    if rows > mh:
        bad.append('grub entries %spx menu %spx mein scroll @%sx%s'
                   % (rows, round(mh), w, h))
    # Khaali dabba nahi: menu entries se aik row se zyada bara na ho.
    if mh - rows >= c['grub_item_height']:
        bad.append('grub menu mein khaali jagah %spx @%sx%s'
                   % (round(mh - rows), w, h))
    # Selected pill agli entry ko na chooay.
    if c['grub_item_spacing'] < 6:
        bad.append('grub item spacing %s bohat kam' % c['grub_item_spacing'])
    inner_w = mw - 2 * c['grub_item_padding'] - 2 * c['grub_panel_pad']
    for title in ('SadiqueOS  ·  Try Live Desktop',
                  'SadiqueOS  ·  Recovery Environment',
                  'UEFI  ·  Firmware Settings'):
        if text_width(title, c['grub_font_px']) > inner_w:
            bad.append('grub entry %r width %s > %s @%sx%s'
                       % (title, round(text_width(title, c['grub_font_px'])),
                          round(inner_w), w, h))
    label_boxes = []
    for label in c['grub_labels']:
        ly = dim(label['top'], h)
        lh = dim(label['height'], h)
        label_boxes.append((ly, ly + lh))
        rect('grub-label', 0, ly, w, lh)
        if ly < my + mh:
            bad.append('grub label menu box se takrata @%sx%s' % (w, h))
    # Countdown aur footer aapas mein bhi na takrayen (600px par
    # purani 87% / 100%-76 wali jagah dono ko aik hi band mein
    # le aati thi).
    label_boxes.sort()
    for (top1, bottom1), (top2, _bottom2) in zip(
            label_boxes, label_boxes[1:]):
        if top2 < bottom1:
            bad.append('grub labels overlap %s..%s / %s @%sx%s'
                       % (round(top1), round(bottom1), round(top2),
                          w, h))
        if lh < c['grub_font_px'] + 6:
            bad.append('grub label height %s font se chhoti @%sx%s'
                       % (round(lh), w, h))
        version = (HERE / 'version.txt').read_text().strip()
        text = label['text'].replace('%d', '10').replace(
            '__VERSION__', version)
        if text_width(text, c['grub_font_px']) > w:
            bad.append('grub label %r cut @%sx%s' % (text, w, h))
    # menu.jpg 1920x1080 crop-cover transform.
    scale = max(w / 1920, h / 1080)
    y_off = (h - 1080 * scale) / 2
    title_top = c['grub_title_y'] * scale + y_off
    title_bottom = (c['grub_title_y'] + c['grub_title_h']) * scale + y_off
    mark_bottom = (c['grub_mark_y'] + c['grub_mark_size']) * scale + y_off
    if title_top < 0 or title_bottom > my:
        bad.append('grub title %s..%s menu top %s @%sx%s'
                   % (round(title_top), round(title_bottom),
                      round(my), w, h))
    if mark_bottom > my:
        bad.append('grub mark bottom %s menu top %s @%sx%s'
                   % (round(mark_bottom), round(my), w, h))
    return bad


def gfxmode_violations(modes):
    bad = []
    if not modes or modes[-1] != 'auto':
        bad.append('gfxmode auto aakhir mein nahi: %r' % (modes,))
    sizes = []
    for mode in modes[:-1]:
        m = re.fullmatch(r'(\d+)x(\d+)', mode)
        if not m:
            bad.append('gfxmode ajnabi mode %r' % mode)
        else:
            sizes.append((int(m.group(1)) * int(m.group(2)), mode))
    if sizes != sorted(sizes, reverse=True):
        bad.append('gfxmode bari-se-chhoti tartib nahi: %r' % (modes,))
    for need in ('2560x1440', '1920x1080', '800x600'):
        if need not in modes:
            bad.append('gfxmode mein %s nahi' % need)
    if '2560x1440' in modes and '1920x1080' in modes and \
            modes.index('2560x1440') > modes.index('1920x1080'):
        bad.append('gfxmode 1920 pehle hai, 1440p ko native nahi milega')
    return bad


class Geometry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = parse_constants()

    def test_scale_reference(self):
        self.assertEqual(SCALE['reference_scale'](1672, 941), 1.0)
        self.assertEqual(ref_px(60, 1672, 941), 60)

    def test_matrix(self):
        for w, h in MATRIX:
            bad = layout_violations(w, h, self.c)
            self.assertEqual(bad, [], '%sx%s: %s' % (w, h, bad))

    def test_broken_geometry_fails(self):
        # Har tooti value par violation lazmi — warna test andha hai.
        for key, value in (('launcher_h', 6050),
                           ('control_h_on', 7600),
                           ('inst_content_cap', 4000),
                           ('panel_bottom_gap', -200),
                           ('grub_item_height', 200),
                           ('grub_labels', [
                               {'top': (87, 0), 'height': (0, 38),
                                'text': 'countdown'},
                               {'top': (100, -76), 'height': (0, 38),
                                'text': 'footer'}]),
                           ('grub_title_y', 900),
                           ('taskbar_ref', 600)):
            broken = copy.deepcopy(self.c)
            broken[key] = value
            found = [v for w, h in MATRIX
                     for v in layout_violations(w, h, broken)]
            self.assertTrue(found, 'broken %s pakra nahi gaya' % key)

    def test_grub_row_slices_match(self):
        # GRUB shifts a row's text by its pixmap's top slice.  Unequal
        # slices printed the selected row over the next one (build 233).
        theme, art = _read('theme.txt'), _read('boot-art.sh')
        self.assertIn('item_pixmap_style = "item_*.png"', theme)
        pads = {name: pad for name, pad in re.findall(
            r'^tile (active|item) .* (\d+)$', art, re.M)}
        self.assertEqual(set(pads), {'active', 'item'}, pads)
        self.assertEqual(pads['active'], pads['item'], pads)

    def test_taskbar_win11_full_width_flush(self):
        c = parse_constants()
        self.assertEqual(c['dock_bottom_margin'], 0)
        shell = _read('shell.py')
        self.assertIn('dock_glass.set_margin_start(0)', shell)
        self.assertIn('dock_glass.set_size_request(rect.width,-1)', shell)

    def test_calendar_fits_popup(self):
        shell = _read('shell.py')
        cell = int(_need(r'label\.set_size_request\(ref_px\((\d+)\)', shell,
                         'calendar cell').group(1))
        popup = int(_need(r'make_popup\(taskbar_clock,.*?,(\d+)\)', shell,
                          'calendar popup width').group(1))
        # 8 columns (week number + 7 days), 10px padding and popup border.
        border = parse_constants()['popup_border']
        self.assertLessEqual(8 * cell + 2 * (10 + 1 + border), popup)

    def test_grub_config(self):
        iso = _read('iso.sh')
        copy_system = _read('copy-system.sh')
        iso_modes = _need(r'set gfxmode=([0-9a-zx,]+)', iso,
                          'iso gfxmode').group(1).split(',')
        inst_modes = _need(r'GRUB_GFXMODE=([0-9a-zx,]+)', copy_system,
                           'installed gfxmode').group(1).split(',')
        self.assertEqual(iso_modes, inst_modes)
        self.assertEqual(gfxmode_violations(iso_modes), [])
        # Broken tartib (purani 1920-pehle wali) pakri jani chahiye.
        self.assertTrue(gfxmode_violations(
            ['1920x1080', '2560x1440', '800x600', 'auto']))
        # ISO: font pehle, gfxterm baad mein, theme aakhir mein;
        # pehle menuentry se pehle koi clear/paint nahi.
        # sadique_loading ke andar wala clear selection ke baad chalta
        # hai; menu se pehle wala hissa sirf us se pehle ka hai.
        head = iso.split('function sadique_loading')[0]
        # Comment mein likhi tartib nahi, asal command lines.
        pos = lambda pat: _need(pat, head, pat, re.M).start()
        self.assertLess(pos(r'^loadfont unicode'),
                        pos(r'^\s*terminal_output gfxterm'))
        self.assertLess(pos(r'^\s*terminal_output gfxterm'),
                        pos(r'^\s*set theme='))
        self.assertNotRegex(head, r'(?m)^\s*clear\s*$')
        self.assertIn('set timeout_style=menu', head)
        # all_video.mod not found: seedha insmod kabhi nahi, sirf
        # file-maujood guard se (EFI embedded modules par .mod
        # file hoti hi nahi).
        self.assertNotRegex(iso, r'(?m)^insmod ')
        self.assertIn('sadique_insmod all_video', iso)
        self.assertIn('[ -f "$prefix/$grub_cpu-$grub_platform/$1.mod" ]',
                      iso)
        # pf2 strike theme font ke barabar ho.
        art = _read('boot-art.sh')
        strike = int(_need(r'grub-mkfont .*?--size=(\d+)', art,
                           'mkfont size').group(1))
        self.assertEqual(strike, self.c['grub_font_px'])
        titles = re.findall(r'^menuentry "(.*?)"', iso, re.M)
        self.assertEqual(len(titles), len(set(titles)), titles)
        # Installed: GRUB_FONT set nahi (unicode font ghayb hota tha),
        # theme + timeout menu style maujood.
        self.assertNotRegex(copy_system, r'(?m)^GRUB_FONT=')
        self.assertIn('GRUB_THEME=/boot/grub/themes/midnight/theme.txt',
                      copy_system)
        self.assertIn('GRUB_TIMEOUT_STYLE=menu', copy_system)
        # Aik hi title: theme title-text khaali, baked title menu se
        # oopar (matrix test), font mein · glyph maujood.
        self.assertEqual(self.c['grub_title_text'], '')
        # GRUB theme parser sirf integer percent leta hai: 93.5%
        # par poora theme reject ho gaya tha, live plain kala aur
        # installed solid neela fallback aya (build 238). Decimal
        # percent aur ajnabi property kabhi wapas na aye.
        theme = _read('theme.txt')
        self.assertNotRegex(theme, r'\d+\.\d+\s*%')
        self.assertNotIn('item_icon_size', theme)
        self.assertIn('0x00b7-0x00b7', self.c['grub_font_range'])
        # grub-mkfont har comma hisse ko FROM-TO range maangta hai;
        # akela codepoint (0x00b7) "invalid range" par build girata
        # hai (build 227) — har hissa range ki shakal mein ho.
        for part in self.c['grub_font_range'].split(','):
            self.assertRegex(part, r'^0x[0-9a-f]+-0x[0-9a-f]+$', part)


if __name__ == '__main__':
    unittest.main(verbosity=2)
