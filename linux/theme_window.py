#!/usr/bin/python3
"""Theme-matching helper for any new SadiqueOS app window.

Usage (future apps get Midnight Indigo automatically)::

    import midnight as ui
    from theme_window import apply_theme_window

    ui.install()
    win = Gtk.Window(name='myApp')
    parts = apply_theme_window(win, 'My App', subtitle='…',
                               status='Ready', default_size=(720, 520))
    parts['body'].add(my_content)          # your widgets go here
    parts['set_status']('Saved')           # bottom status bar
    win.show_all(); win.present()

apply_theme_window gives the window: undecorated rounded glass
(midnight.round_edges), its own headerbar (title/subtitle/close,
drag-to-move), a bottom status bar, Esc/close destroys the window,
and the size is clamped to the work area and centred on screen.

The implementation lives in midnight.py (themed_window) so it ships
in the ISO via the existing explicit install list; this module is the
documented re-export.  NOTE for whoever wires the build: add
theme_window.py next to midnight.py in linux/ci.sh's install line so
new apps can import it on the installed system too.  Until then apps
can call midnight.themed_window directly with identical behaviour.

Also re-exported: pure helpers clamp_window_size/centered_position/
normalize_rect/arrow_head_points and the honest offline image
analysis image_stats/describe_image (dominant colours, brightness,
optional OCR text -- no vision model, no download).
"""
import midnight as _ui

apply_theme_window = _ui.themed_window
themed_window = _ui.themed_window
clamp_window_size = _ui.clamp_window_size
centered_position = _ui.centered_position
normalize_rect = _ui.normalize_rect
arrow_head_points = _ui.arrow_head_points
image_stats = _ui.image_stats
describe_image = _ui.describe_image

__all__ = ['apply_theme_window', 'themed_window', 'clamp_window_size',
           'centered_position', 'normalize_rect', 'arrow_head_points',
           'image_stats', 'describe_image']
