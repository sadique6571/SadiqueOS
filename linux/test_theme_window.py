#!/usr/bin/python3
"""Theme window helper + Annotate + popup toggle ke offline tests.

Display nahi chahiye: pure helpers asal chalte hain, Gtk wiring
source se verify hoti hai (shell.py import poora desktop chala deta
hai, is liye import nahi karte).
"""
import os, sys, unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import midnight as ui
import theme_window as tw

HERE = Path(__file__).resolve().parent
SHELL = (HERE / 'shell.py').read_text()
MIDNIGHT = (HERE / 'midnight.py').read_text()


class PureHelpers(unittest.TestCase):
    def test_clamp_keeps_inside_work_area(self):
        self.assertEqual(ui.clamp_window_size(2000, 1500, 1280, 720),
                         (1248, 688))
        self.assertEqual(ui.clamp_window_size(400, 300, 1280, 720),
                         (400, 300))
        w, h = ui.clamp_window_size(10, 10, 320, 240)
        self.assertGreaterEqual(w, 120)
        self.assertGreaterEqual(h, 120)

    def test_centered_position_on_screen(self):
        self.assertEqual(ui.centered_position(400, 300, 0, 0, 1280, 720),
                         (440, 210))
        x, y = ui.centered_position(1248, 688, 0, 0, 1280, 720)
        self.assertGreaterEqual(x, 0)
        self.assertLessEqual(x + 1248, 1280)
        self.assertLessEqual(y + 688, 720)

    def test_normalize_and_arrow(self):
        self.assertEqual(ui.normalize_rect(50, 60, 10, 20), (10, 20, 40, 40))
        self.assertEqual(ui.arrow_head_points(0, 0, 0, 0, 10), [])
        pts = ui.arrow_head_points(0, 0, 100, 0, 20)
        self.assertEqual(len(pts), 2)
        for x, y in pts:  # head tip ke peeche, dono taraf
            self.assertLess(x, 100)
        self.assertLess(pts[0][1] * pts[1][1], 0)

    def test_image_stats_and_honest_description(self):
        # 4x2: aadha laal, aadha neela (RGB, rowstride 12)
        row = bytes([255, 0, 0, 255, 0, 0, 0, 0, 255, 0, 0, 255])
        stats = ui.image_stats(row * 2, 4, 2, 3, 12, sample_step=1)
        self.assertEqual(stats['samples'], 8)
        self.assertEqual(len(stats['dominant']), 2)
        self.assertAlmostEqual(
            sum(d[3] for d in stats['dominant']), 1.0)
        lines = ui.describe_image(stats, ocr_text='', ocr_available=False)
        joined = '\n'.join(lines)
        self.assertIn('4×2', joined)
        self.assertIn('not a vision model', joined)
        self.assertIn('tesseract', joined)  # OCR ghayb saaf likha hai
        lines = ui.describe_image(stats, ocr_text='Hello SadiqueOS',
                                  ocr_available=True)
        self.assertIn('Hello SadiqueOS', '\n'.join(lines))

    def test_clamp_tiny_work_area_and_gray_stats(self):
        # Work area 120 se chota ho to window us se bari na ho.
        self.assertEqual(ui.clamp_window_size(400, 300, 100, 80),
                         (100, 80))
        # 1-channel pixels par padosi pixel rang na banayein.
        stats = ui.image_stats(bytes([200] * 8), 4, 2, 1, 4)
        self.assertEqual(stats['samples'], 0)

    def test_daylight_maximized_rule_not_swallowed(self):
        # #launcher rule maximized selector list ke beech mein ghus
        # kar maximized windows ko launcher gradient de raha tha.
        old = ui.options.get('theme')
        ui.options['theme'] = 1
        try:
            css = ui.daylight_css()
        finally:
            ui.options['theme'] = old
        self.assertIn('#launcher { background-image:', css)
        block = css[css.index('window.maximized, window.fullscreen,'):]
        self.assertIn('background-image: none;', block[:600])
        self.assertNotIn('#launcher', block[:200])

    def test_theme_window_reexports(self):
        self.assertIs(tw.apply_theme_window, ui.themed_window)
        self.assertIs(tw.image_stats, ui.image_stats)


class Wiring(unittest.TestCase):
    def test_annotate_themed_and_complete(self):
        block = SHELL[SHELL.index('def open_screenshot_annotator'):]
        block = block[:block.index('def _region_selection')]
        for needle in ('ui.themed_window', "name='shotAnnotate'",
                       "'Pen'", "'Line'", "'Rectangle'", "'Arrow'",
                       "'Eraser'", "'Crop'", "'Undo'", "'Clear'",
                       "'Rotate'", "'Resize 50%'", "'AI analysis'",
                       "'Save copy'", "'Close'", 'sadique-swatch',
                       'sadique-selected', 'Drag on the image to draw',
                       "'Red'", "'Yellow'", "'Cyan'",
                       'ui.image_stats', 'ui.describe_image',
                       'tesseract', 'localai.summarize',
                       'annotate_win=None'):
            self.assertIn(needle, block, needle)
        # Decorated purani window wapas na aye.
        self.assertNotIn("Gtk.Window(title='Annotate screenshot',"
                         "name='shotAnnotate')\n    w.set_default_size",
                         block)

    def test_popup_toggle_never_stuck(self):
        for needle in ('def request_popup_close(win):',
                       'def _popup_toggle_state(win):',
                       "if _popup_toggle_state(controls)=='open':",
                       "if _popup_toggle_state(launcher)=='open':",
                       "if _popup_toggle_state(popup)=='open':",
                       'seen_active', '_repair_desktop_damage()'):
            self.assertIn(needle, SHELL, needle)
        # Control Center focus lazmi le, set_focus(None) wapas na aye
        # control() ke andar.
        block = SHELL[SHELL.index('def control(button=None):'):]
        block = block[:block.index('\nsep=Gtk.Separator')]
        self.assertNotIn('w.set_focus(None)', block)
        self.assertIn('w.grab_focus()', block)

    def test_big_window_text_not_pale(self):
        css = ui.glass_css()
        # Bari window ke plain + muted labels poori opacity par saaf.
        self.assertIn('window label, window button label', css)
        self.assertIn('color:white;opacity:1', css)
        self.assertIn('window #muted, window .dim-label', css)
        self.assertIn('color:#e6f0ff;opacity:1', css)
        self.assertIn('window entry placeholder', css)
        office = (HERE / 'office.py').read_text()
        self.assertIn('#suite label {{color:white;opacity:1', office)

    def test_show_password_everywhere(self):
        # User 2027-01-02: "Show password nahi hai".  Har password
        # field par aankh wala button: installer (password, confirm,
        # PIN, confirm PIN, encryption), AI approval, login/PIN.
        self.assertIn('def show_password_button(', MIDNIGHT)
        self.assertIn('def password_row(', MIDNIGHT)
        self.assertIn('#showPassword', MIDNIGHT)
        installer = (HERE / 'installer.py').read_text()
        # 4 call sites, 6 fields (encryption + PIN loop mein hain).
        self.assertEqual(installer.count('ui.password_row('), 4)
        ai = (HERE / 'ai.py').read_text()
        self.assertIn("ui.password_row(pw, 'password')", ai)
        greeter = (HERE / 'greeter.py').read_text()
        self.assertIn('eye.set_visible(True)', greeter)
        self.assertNotIn('eye.set_visible(not pin_mode)', greeter)

    def test_widgets_no_forced_repaint(self):
        # User 2027-01-02: "widget q repaint hote hain... widget ka
        # jo kaam ho wo krte rahain load q barhana".  Panel
        # khulne/band honay par poora widget queue_draw nahi hoga;
        # clock sirf minute badalnay par, aur apni panels bari
        # foreign app samajh kar widgets nahi chhupayengi.
        block = SHELL[SHELL.index('def _repair_desktop_damage():'):]
        block = block[:block.index('\ndef make_transparent')]
        self.assertNotIn('queue_draw()', block)
        sync = SHELL[SHELL.index('def sync_desktop():'):]
        sync = sync[:sync.index('GLib.timeout_add(1000,sync_desktop)')]
        self.assertNotIn('widget.queue_draw()', sync)
        self.assertIn("'_clipboard_history_w','notification_center_win'",
                      SHELL)
        self.assertIn('if clock.get_text()!=text:', SHELL)
        self.assertIn('GLib.timeout_add_seconds(61-now.second,tick)',
                      SHELL)

    def test_midnight_helper_and_launcher_alpha(self):
        for needle in ('def themed_window(', 'def clamp_window_size(',
                       'def image_stats(', '#shotAnnotate',
                       'glass_alpha()', '__LAUNCHER__',
                       'background-color:transparent;\n'
                       '      border-radius:'):
            self.assertIn(needle, MIDNIGHT, needle)


if __name__ == '__main__':
    unittest.main(verbosity=2)
