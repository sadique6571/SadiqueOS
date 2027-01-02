#!/usr/bin/python3
"""SadiqueOS Terminal — Midnight Indigo glass terminal with a real PTY shell.

No VTE dependency (the ISO does not ship gir1.2-vte): each tab/pane owns a
pseudo-terminal running the user's shell, and a small ANSI/VT parser renders
it into a Gtk.TextView.  Supports SGR colours (16/256/truecolour), cursor
addressing, erase/insert/delete, scroll regions, the alternate screen,
bracketed paste, OSC 7 cwd + OSC title, tabs, a split pane, search,
copy/paste and font zoom.  Full-screen programs (vim, htop, alsamixer)
work through the alternate screen; mouse reporting is not forwarded, so
text selection always stays available.
"""
import cairo
import codecs
import math
import fcntl
import os
import pty
import re
import signal
import struct
import subprocess
import sys
import termios
import unicodedata
from pathlib import Path

import gi
import json
gi.require_version("Gtk", "3.0")
gi.require_version("Pango", "1.0")
from gi.repository import Gtk, Gdk, GLib, Pango

# ---------------------------------------------------------------- palette
BASE16 = ["#1b2440", "#ff687e", "#2ee66b", "#ffd23d", "#588bff", "#aa7aff",
          "#12d8c8", "#dbe7ff", "#5b6f9e", "#ff8fa3", "#7dffb0", "#ffe27a",
          "#8fb4ff", "#c9a6ff", "#6ef2e4", "#ffffff"]
DEFAULT_FG = "#eef6ff"
CURSOR_BG = "#5ae6ff"
CURSOR_FG = "#04203a"


def colour256(n):
    if n < 16:
        return BASE16[n]
    if n < 232:
        n -= 16
        steps = [0, 95, 135, 175, 215, 255]
        return "#%02x%02x%02x" % (steps[n // 36], steps[(n // 6) % 6], steps[n % 6])
    v = 8 + (n - 232) * 10
    return "#%02x%02x%02x" % (v, v, v)


# style tuple: (fg, bg, bold, italic, underline, dim, strike, reverse, hidden)
PLAIN = (None, None, False, False, False, False, False, False, False)
CURSOR_STYLE = (CURSOR_FG, CURSOR_BG, True, False, False, False, False, False, False)


def char_width(ch):
    if unicodedata.combining(ch):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


# ---------------------------------------------------------------- VT grid
class Grid:
    """Scrollback grid + ANSI/VT parser.  Cells are (char, style)."""

    def __init__(self, on_title=None, on_cwd=None, on_reply=None):
        self.lines = [[]]
        self.row = self.col = 0
        self.top = 0                      # first viewport row in self.lines
        self.cols, self.rows = 124, 19
        self.style = PLAIN
        self.saved = (0, 0, PLAIN)
        self.region = None                # (top_rel, bottom_rel)
        self.pending_wrap = False
        self.cursor_visible = True
        self.bracketed_paste = False
        self.app_cursor_keys = False
        self.alt = None
        self.decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self.leftover = ""
        self.on_title, self.on_cwd, self.on_reply = on_title, on_cwd, on_reply
        self.max_lines = 4000

    # -- helpers ------------------------------------------------------
    def _ensure(self, row):
        while len(self.lines) <= row:
            self.lines.append([])

    def _region_abs(self):
        if self.region:
            return self.top + self.region[0], self.top + self.region[1]
        return self.top, self.top + self.rows - 1

    def _clamp_view(self):
        if self.row >= self.top + self.rows:
            self.top = self.row - self.rows + 1
        if self.row < self.top:
            self.top = self.row
        if len(self.lines) > self.max_lines:
            drop = len(self.lines) - self.max_lines
            del self.lines[:drop]
            self.row = max(0, self.row - drop)
            self.top = max(0, self.top - drop)

    def clear_all(self):
        self.lines = [[]]
        self.row = self.col = self.top = 0
        self.pending_wrap = False

    def _newline(self):
        self.col = 0
        self.pending_wrap = False
        rtop, rbottom = self._region_abs()
        if self.row == rbottom and self.region:
            # scroll the region up
            if rtop < len(self.lines):
                del self.lines[rtop]
            self.lines.insert(rbottom, [])
            self.row = rbottom
        else:
            self.row += 1
            self._ensure(self.row)
        self._clamp_view()

    def _put(self, ch):
        w = char_width(ch)
        if w == 0:                        # combining mark: glue to previous
            line = self.lines[self.row]
            if self.col > 0 and line and self.col - 1 < len(line):
                prev, st = line[self.col - 1]
                if prev:
                    line[self.col - 1] = (prev + ch, st)
            return
        if self.pending_wrap or self.col + w > self.cols:
            self._newline()
        line = self.lines[self.row]
        while len(line) < self.col:
            line.append((" ", PLAIN))
        cell = (ch, self.style)
        if self.col < len(line):
            line[self.col] = cell
        else:
            line.append(cell)
        if w == 2:                        # wide char placeholder
            if self.col + 1 < len(line):
                line[self.col + 1] = ("", self.style)
            else:
                line.append(("", self.style))
        self.col += w
        self.pending_wrap = self.col >= self.cols

    # -- SGR ----------------------------------------------------------
    def _sgr(self, params):
        if not params:
            params = [0]
        fg, bg, bold, italic, under, dim, strike, rev, hidden = self.style
        i = 0
        while i < len(params):
            p = params[i]
            if p == 0:
                fg, bg, bold, italic, under, dim, strike, rev, hidden = PLAIN
            elif p == 1:
                bold = True
            elif p == 2:
                dim = True
            elif p == 3:
                italic = True
            elif p == 4:
                under = True
            elif p == 7:
                rev = True
            elif p == 8:
                hidden = True
            elif p == 9:
                strike = True
            elif p == 22:
                bold = dim = False
            elif p == 23:
                italic = False
            elif p == 24:
                under = False
            elif p == 27:
                rev = False
            elif p == 28:
                hidden = False
            elif p == 29:
                strike = False
            elif 30 <= p <= 37:
                fg = BASE16[p - 30]
            elif p == 38:
                fg, i = self._extended(params, i, fg)
            elif p == 39:
                fg = None
            elif 40 <= p <= 47:
                bg = BASE16[p - 40]
            elif p == 48:
                bg, i = self._extended(params, i, bg)
            elif p == 49:
                bg = None
            elif 90 <= p <= 97:
                fg = BASE16[p - 90 + 8]
            elif 100 <= p <= 107:
                bg = BASE16[p - 100 + 8]
            i += 1
        self.style = (fg, bg, bold, italic, under, dim, strike, rev, hidden)

    @staticmethod
    def _extended(params, i, current):
        if i + 2 < len(params) and params[i + 1] == 5:
            return colour256(params[i + 2] & 0xFF), i + 2
        if i + 4 < len(params) and params[i + 1] == 2:
            r, g, b = (params[i + 2] & 0xFF, params[i + 3] & 0xFF, params[i + 4] & 0xFF)
            return "#%02x%02x%02x" % (r, g, b), i + 4
        return current, i

    # -- CSI / OSC ----------------------------------------------------
    def _csi(self, raw, final):
        private = raw.startswith("?")
        body = raw[1:] if private else raw
        parts = body.split(";") if body else []
        params = []
        for part in parts:
            try:
                params.append(int(part) if part else 0)
            except ValueError:
                params.append(0)

        def n(idx, default=1):
            v = params[idx] if idx < len(params) else 0
            return v if v else default

        rtop, rbottom = self._region_abs()
        if final == "m" and not private:
            self._sgr(params)
        elif final in "Hf":
            self.row = self.top + max(0, n(0) - 1)
            self.col = max(0, n(1) - 1)
            self._ensure(self.row)
            self.pending_wrap = False
        elif final == "A":
            self.row = max(rtop, self.row - n(0))
        elif final == "B":
            self.row = min(rbottom, self.row + n(0))
            self._ensure(self.row)
        elif final == "C" or final == "a":
            self.col = min(self.cols - 1, self.col + n(0))
        elif final == "D":
            self.col = max(0, self.col - n(0))
        elif final == "E":
            self.row = min(rbottom, self.row + n(0)); self.col = 0; self._ensure(self.row)
        elif final == "F":
            self.row = max(rtop, self.row - n(0)); self.col = 0
        elif final in "G`":
            self.col = max(0, n(0) - 1)
        elif final == "d":
            self.row = self.top + max(0, n(0) - 1); self._ensure(self.row)
        elif final == "e":
            self.row = min(rbottom, self.row + n(0)); self._ensure(self.row)
        elif final == "J":
            mode = params[0] if params else 0
            if mode == 0:
                self._erase_line(0)
                del self.lines[self.row + 1:]
            elif mode == 1:
                for r in range(self.top, self.row):
                    if r < len(self.lines):
                        self.lines[r] = []
                self._erase_line(1)
            else:
                self.clear_all()
        elif final == "K":
            self._erase_line(params[0] if params else 0)
        elif final == "X":
            line = self.lines[self.row]
            for c in range(self.col, min(len(line), self.col + n(0))):
                line[c] = (" ", PLAIN)
        elif final == "P":
            line = self.lines[self.row]
            del line[self.col:self.col + n(0)]
        elif final == "@":
            line = self.lines[self.row]
            while len(line) < self.col:
                line.append((" ", PLAIN))
            for _ in range(n(0)):
                line.insert(self.col, (" ", PLAIN))
            del line[self.cols:]
        elif final == "L":
            for _ in range(n(0)):
                self.lines.insert(self.row, [])
                if len(self.lines) > rbottom + 1:
                    del self.lines[rbottom + 1]
        elif final == "M":
            for _ in range(n(0)):
                if self.row < len(self.lines):
                    del self.lines[self.row]
                self.lines.insert(rbottom, [])
        elif final == "S":
            for _ in range(n(0)):
                if rtop < len(self.lines):
                    del self.lines[rtop]
                self.lines.insert(rbottom, [])
        elif final == "T":
            for _ in range(n(0)):
                if rbottom < len(self.lines):
                    del self.lines[rbottom]
                self.lines.insert(rtop, [])
        elif final == "r":
            top = max(0, n(0) - 1)
            bottom = min(self.rows - 1, (params[1] - 1) if len(params) > 1 and params[1] else self.rows - 1)
            self.region = (top, bottom) if bottom > top else None
            self.row, self.col = self.top, 0
        elif final == "s":
            self.saved = (self.row, self.col, self.style)
        elif final == "u":
            self.row, self.col, self.style = self.saved
            self._ensure(self.row)
        elif final == "n" and params and params[0] == 6 and self.on_reply:
            self.on_reply("\x1b[%d;%dR" % (self.row - self.top + 1, self.col + 1))
        elif final == "c" and self.on_reply:
            self.on_reply("\x1b[?62;22c")
        elif final in "hl":
            on = final == "h"
            for p in params:
                if private and p == 25:
                    self.cursor_visible = on
                elif private and p == 2004:
                    self.bracketed_paste = on
                elif private and p == 1:
                    self.app_cursor_keys = on
                elif private and p in (47, 1047, 1049):
                    if on and self.alt is None:
                        self.alt = (self.lines, self.row, self.col, self.top, self.region)
                        self.clear_all()
                    elif not on and self.alt is not None:
                        (self.lines, self.row, self.col,
                         self.top, self.region) = self.alt
                        self.alt = None
        self._clamp_view()

    def _erase_line(self, mode):
        line = self.lines[self.row]
        if mode == 0:
            del line[self.col:]
        elif mode == 1:
            for c in range(min(len(line), self.col + 1)):
                line[c] = (" ", PLAIN)
        else:
            self.lines[self.row] = []

    def _osc(self, body):
        if body.startswith(("0;", "2;")) and self.on_title:
            self.on_title(body[2:])
        elif body.startswith("7;") and self.on_cwd:
            uri = body[2:]
            m = re.match(r"file://[^/]*(/.*)", uri)
            if m:
                from urllib.parse import unquote
                self.on_cwd(unquote(m.group(1)))

    # -- feed ---------------------------------------------------------
    def feed(self, data):
        text = self.leftover + self.decoder.decode(data)
        self.leftover = ""
        i, end = 0, len(text)
        while i < end:
            ch = text[i]
            if ch == "\x1b":
                if i + 1 >= end:
                    self.leftover = text[i:]
                    break
                nxt = text[i + 1]
                if nxt == "[":                       # CSI
                    j = i + 2
                    while j < end and not ("@" <= text[j] <= "~"):
                        j += 1
                    if j >= end:
                        self.leftover = text[i:]
                        break
                    self._csi(text[i + 2:j], text[j])
                    i = j + 1
                elif nxt == "]":                     # OSC
                    bel = text.find("\a", i + 2)
                    st = text.find("\x1b\\", i + 2)
                    stops = [p for p in (bel, st) if p != -1]
                    if not stops:
                        self.leftover = text[i:]
                        break
                    stop = min(stops)
                    self._osc(text[i + 2:stop])
                    i = stop + (1 if text[stop] == "\a" else 2)
                elif nxt in "()#%":
                    if i + 2 >= end:
                        self.leftover = text[i:]
                        break
                    i += 3
                elif nxt == "M":                     # reverse index
                    rtop, _ = self._region_abs()
                    if self.row == rtop and self.region:
                        self.lines.insert(rtop, [])
                        _, rbottom = self._region_abs()
                        if len(self.lines) > rbottom + 1:
                            del self.lines[rbottom + 1]
                    else:
                        self.row = max(0, self.row - 1)
                    i += 2
                elif nxt == "D":                     # index
                    self._newline_keep_col()
                    i += 2
                elif nxt == "E":
                    self._newline()
                    i += 2
                elif nxt == "c":
                    self.clear_all()
                    self.style = PLAIN
                    i += 2
                elif nxt == "7":
                    self.saved = (self.row, self.col, self.style)
                    i += 2
                elif nxt == "8":
                    self.row, self.col, self.style = self.saved
                    self._ensure(self.row)
                    i += 2
                else:                                # =, >, \, etc.
                    i += 2
            elif ch == "\n" or ch == "\x0b" or ch == "\x0c":
                self._newline_keep_col()
                i += 1
            elif ch == "\r":
                self.col = 0
                self.pending_wrap = False
                i += 1
            elif ch == "\b":
                self.col = max(0, self.col - 1)
                self.pending_wrap = False
                i += 1
            elif ch == "\t":
                self.col = min(self.cols - 1, (self.col // 8 + 1) * 8)
                i += 1
            elif ch < " " or ch == "\x7f":
                i += 1                               # BEL and friends
            else:
                self._put(ch)
                i += 1
        self._clamp_view()

    def _newline_keep_col(self):
        col = self.col
        self._newline()
        self.col = col


# ---------------------------------------------------------------- glyphs
def draw_glyph(cr, glyph, cx, cy, unit):
    """Vector glyph centred exactly on (cx, cy); unit = button size / 44."""
    cr.set_source_rgba(0.92, 0.97, 1.0, 1.0)
    cr.set_line_width(2.6 * unit)
    cr.set_line_cap(1)                               # round
    u = unit
    if glyph == "minus":
        cr.move_to(cx - 9 * u, cy); cr.line_to(cx + 9 * u, cy); cr.stroke()
    elif glyph == "max":
        cr.rectangle(cx - 8 * u, cy - 8 * u, 16 * u, 16 * u); cr.stroke()
    elif glyph == "restore":
        cr.rectangle(cx - 4 * u, cy - 10 * u, 14 * u, 14 * u); cr.stroke()
        cr.rectangle(cx - 10 * u, cy - 4 * u, 14 * u, 14 * u); cr.stroke()
    elif glyph == "close":
        cr.move_to(cx - 8 * u, cy - 8 * u); cr.line_to(cx + 8 * u, cy + 8 * u)
        cr.move_to(cx + 8 * u, cy - 8 * u); cr.line_to(cx - 8 * u, cy + 8 * u); cr.stroke()
    elif glyph == "plus":
        cr.move_to(cx - 9 * u, cy); cr.line_to(cx + 9 * u, cy)
        cr.move_to(cx, cy - 9 * u); cr.line_to(cx, cy + 9 * u); cr.stroke()
    elif glyph == "search":
        cr.arc(cx - 3 * u, cy - 3 * u, 8 * u, 0, 6.2832); cr.stroke()
        cr.move_to(cx + 3 * u, cy + 3 * u); cr.line_to(cx + 11 * u, cy + 11 * u); cr.stroke()
    elif glyph == "copy":
        cr.rectangle(cx - 3 * u, cy - 11 * u, 14 * u, 14 * u); cr.stroke()
        cr.rectangle(cx - 11 * u, cy - 3 * u, 14 * u, 14 * u); cr.stroke()
    elif glyph == "paste":
        cr.rectangle(cx - 9 * u, cy - 11 * u, 18 * u, 23 * u); cr.stroke()
        cr.rectangle(cx - 5 * u, cy - 14 * u, 10 * u, 6 * u); cr.fill()
        for dy in (-2, 3, 8):
            cr.move_to(cx - 5 * u, cy + dy * u); cr.line_to(cx + 5 * u, cy + dy * u); cr.stroke()
    elif glyph == "clear":
        cr.move_to(cx - 11 * u, cy + 8 * u); cr.line_to(cx + 2 * u, cy - 10 * u)
        cr.line_to(cx + 11 * u, cy - 1 * u); cr.line_to(cx + 1 * u, cy + 8 * u)
        cr.close_path(); cr.stroke()
        cr.move_to(cx - 11 * u, cy + 12 * u); cr.line_to(cx + 11 * u, cy + 12 * u); cr.stroke()
    elif glyph == "split":
        cr.rectangle(cx - 12 * u, cy - 10 * u, 24 * u, 20 * u); cr.stroke()
        cr.move_to(cx, cy - 10 * u); cr.line_to(cx, cy + 10 * u); cr.stroke()
    elif glyph == "prev":
        cr.move_to(cx + 6 * u, cy - 9 * u); cr.line_to(cx - 6 * u, cy)
        cr.line_to(cx + 6 * u, cy + 9 * u); cr.stroke()
    elif glyph == "next":
        cr.move_to(cx - 6 * u, cy - 9 * u); cr.line_to(cx + 6 * u, cy)
        cr.line_to(cx - 6 * u, cy + 9 * u); cr.stroke()


def square_button(glyph, size, tooltip, callback, css_class="sqbtn"):
    """Square glass button; the glyph is drawn around the exact centre."""
    button = Gtk.Button(tooltip_text=tooltip)
    button.get_style_context().add_class(css_class)
    button.set_size_request(size, size)
    button.set_can_focus(False)
    area = Gtk.DrawingArea()
    area.set_size_request(size, size)

    def paint(_widget, cr):
        alloc = area.get_allocation()
        draw_glyph(cr, glyph, alloc.width / 2, alloc.height / 2, size / 44.0)
        return False

    area.connect("draw", paint)
    button.add(area)
    button.glyph_area = area
    button.glyph_name = glyph
    if callback:
        button.connect("clicked", lambda *_: callback())
    return button


def set_glyph(button, glyph):
    button.glyph_name = glyph
    area = button.glyph_area
    for handler in list(getattr(area, "_paint_handlers", [])):
        area.disconnect(handler)
    size = area.get_size_request()[0]

    def paint(_widget, cr):
        alloc = area.get_allocation()
        draw_glyph(cr, glyph, alloc.width / 2, alloc.height / 2, size / 44.0)
        return False

    area.connect("draw", paint)
    area.queue_draw()


# ---------------------------------------------------------------- session
class Session:
    """One PTY shell + its TextView."""

    def __init__(self, app, cwd, command=None):
        self.app = app
        self.cwd = cwd
        self.command = command
        self.shell_name = Path(command[0]).name if command else Path(app.shell).name
        self.title = ""
        self.exited = False
        self.child = None
        self.master = None
        self.watch = None
        self.render_pending = False
        self.cursor_on = True
        self.grid = Grid(on_title=self._on_title, on_cwd=self._on_cwd,
                         on_reply=lambda s: self.write(s.encode()))

        self.view = Gtk.TextView(name="term", editable=False, cursor_visible=False,
                                 wrap_mode=Gtk.WrapMode.NONE, can_focus=True)
        self.view.set_left_margin(round(32 * app.scale))
        self.view.set_right_margin(round(18 * app.scale))
        self.view.set_top_margin(round(22 * app.scale))
        self.view.set_bottom_margin(round(18 * app.scale))
        self.view.set_pixels_above_lines(max(1, round(2 * app.scale)))
        self.view.set_pixels_below_lines(max(2, round(5 * app.scale)))
        self.buffer = self.view.get_buffer()
        self.tags = {}
        self.scroller = Gtk.ScrolledWindow()
        self.scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.scroller.set_overlay_scrolling(False)
        self.scroller.add(self.view)
        self.pane = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, name="pane")
        self.pane.pack_start(self.scroller, True, True, 0)
        self.view.connect("size-allocate", self._allocated)
        self.view.connect("focus-in-event", self._focused)
        self.view.connect("button-press-event", self._button)
        self.apply_font()
        self.spawn()

    # -- process ------------------------------------------------------
    def spawn(self):
        self.exited = False
        master, slave = pty.openpty()
        self.master = master
        env = dict(os.environ)
        env.update(TERM="xterm-256color", COLORTERM="truecolor")
        if self.command:
            argv = self.command
        elif Path(self.app.shell).name == "bash":
            argv = [self.app.shell, "--rcfile", str(self.app.rcfile()), "-i"]
        else:
            argv = [self.app.shell, "-i"]

        def preexec():
            os.setsid()
            fcntl.ioctl(slave, termios.TIOCSCTTY, 0)

        try:
            self.child = subprocess.Popen(
                argv, stdin=slave, stdout=slave, stderr=slave, cwd=self.cwd,
                env=env, preexec_fn=preexec, close_fds=True)
        except OSError as exc:
            self.grid.feed(("\r\n\x1b[1;31mShell start nahi hua: %s\x1b[0m\r\n" % exc).encode())
            self.exited = True
        os.close(slave)
        os.set_blocking(master, False)
        self._winsize()
        if self.watch:
            GLib.source_remove(self.watch)
        self.watch = GLib.io_add_watch(
            master, GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, self._readable)
        if not self.command:
            welcome = ("\x1b[1;38;5;81mSadiqueOS Terminal\x1b[0m  ·  %s  ·  "
                       "Ctrl+Shift+T naya tab, Ctrl+L clear\r\n\r\n" % self.shell_name)
            self.grid.feed(welcome.encode())
        self.schedule_render()

    def respawn(self):
        # Purana pty/child band karo, warna har respawn par fd leak.
        if self.watch:
            GLib.source_remove(self.watch);self.watch=None
        if self.master is not None:
            try:os.close(self.master)
            except OSError:pass
            self.master=None
        if self.child is not None:
            self.child.poll()  # zombie reap
            self.child=None
        self.command = None
        self.shell_name = Path(self.app.shell).name
        self.grid.clear_all()
        self.grid.style = PLAIN
        self.spawn()
        self.app.refresh_chrome()

    def kill(self):
        if self.watch:
            GLib.source_remove(self.watch)
            self.watch = None
        if self.child and self.child.poll() is None:
            try:
                os.killpg(self.child.pid, signal.SIGHUP)
            except (ProcessLookupError, PermissionError):
                pass
        if self.master is not None:
            try:
                os.close(self.master)
            except OSError:
                pass
            self.master = None

    def write(self, data):
        if self.master is None or self.exited:
            return
        try:
            os.write(self.master, data)
        except OSError:
            pass

    def _readable(self, _fd, condition):
        try:
            data = os.read(self.master, 65536)
        except (BlockingIOError, InterruptedError):
            return True
        except OSError:
            data = b""
        if data:
            self.grid.feed(data)
            self.schedule_render()
            return True
        self.watch = None
        self._mark_exited()
        return False

    def _mark_exited(self):
        if self.exited:
            return
        self.exited = True
        self.grid.feed(("\r\n\x1b[38;5;110m[Process exited · "
                        "Enter dabayein, naya shell khul jayega]\x1b[0m\r\n").encode())
        self.schedule_render()
        self.app.refresh_chrome()

    def poll_exit(self):
        if self.child and not self.exited and self.child.poll() is not None:
            self._mark_exited()

    # -- geometry -----------------------------------------------------
    def apply_font(self):
        desc = Pango.FontDescription("DejaVu Sans Mono")
        desc.set_absolute_size(int(self.app.font_px * Pango.SCALE))
        self.view.override_font(desc)
        self._metrics()

    def _metrics(self):
        layout = self.view.create_pango_layout("M")
        self.char_w = max(1, layout.get_pixel_size()[0])
        self.line_h = max(1, layout.get_pixel_size()[1]
                          + self.view.get_pixels_above_lines()
                          + self.view.get_pixels_below_lines())

    def _allocated(self, _widget, alloc):
        self._metrics()
        usable_w = alloc.width - self.view.get_left_margin() - self.view.get_right_margin() - 14
        usable_h = alloc.height - self.view.get_top_margin() - self.view.get_bottom_margin()
        cols = max(20, int(usable_w // self.char_w))
        rows = max(5, int(usable_h // self.line_h))
        if (cols, rows) != (self.grid.cols, self.grid.rows):
            self.grid.cols, self.grid.rows = cols, rows
            self.grid._clamp_view()
            self._winsize()
            self.schedule_render()
            if self is self.app.active_session:
                self.app.refresh_chrome()

    def _winsize(self):
        if self.master is not None:
            try:
                fcntl.ioctl(self.master, termios.TIOCSWINSZ,
                            struct.pack("HHHH", self.grid.rows, self.grid.cols, 0, 0))
            except OSError:
                pass

    # -- callbacks ----------------------------------------------------
    def _on_title(self, title):
        self.title = title.strip()
        self.app.refresh_chrome()

    def _on_cwd(self, cwd):
        if cwd and os.path.isdir(cwd):
            self.cwd = cwd
            self.app.refresh_chrome()

    def _focused(self, *_):
        self.app.set_active_session(self)
        return False

    def _button(self, _widget, event):
        self.app.set_active_session(self)
        if event.button == 3:
            self.app.context_menu(event)
            return True
        if event.button == 2:
            self.app.paste(primary=True)
            return True
        return False

    # -- rendering ----------------------------------------------------
    def schedule_render(self):
        if not self.render_pending:
            self.render_pending = True
            GLib.timeout_add(16, self._render_now)

    def _tag(self, style):
        tag = self.tags.get(style)
        if tag is not None:
            return tag
        fg, bg, bold, italic, under, dim, strike, rev, hidden = style
        if rev:
            fg, bg = bg or "#060d2b", fg or DEFAULT_FG
        if hidden:
            fg = bg
        props = {}
        if fg:
            props["foreground"] = fg
        if bg:
            props["background"] = bg
        if bold:
            props["weight"] = Pango.Weight.BOLD
        if italic:
            props["style"] = Pango.Style.ITALIC
        if under:
            props["underline"] = Pango.Underline.SINGLE
        if strike:
            props["strikethrough"] = True
        if dim and not fg:
            props["foreground"] = "#93a9d4"
        tag = self.buffer.create_tag(None, **props)
        self.tags[style] = tag
        return tag

    def _render_now(self):
        self.render_pending = False
        grid = self.grid
        adj = self.scroller.get_vadjustment()
        at_bottom = adj.get_value() >= adj.get_upper() - adj.get_page_size() - 4
        old_value = adj.get_value()
        self.buffer.set_text("")
        end = self.buffer.get_end_iter()
        show_cursor = grid.cursor_visible and self.cursor_on and not self.exited
        for r, line in enumerate(grid.lines):
            cells = list(line)
            if r == grid.row and show_cursor:
                while len(cells) < grid.col:
                    cells.append((" ", PLAIN))
                if grid.col < len(cells):
                    ch = cells[grid.col][0] or " "
                    cells[grid.col] = (ch, CURSOR_STYLE)
                else:
                    cells.append((" ", CURSOR_STYLE))
            # trim trailing plain spaces (keep styled/cursor cells)
            last = len(cells)
            while last > 0 and cells[last - 1] == (" ", PLAIN):
                last -= 1
            cells = cells[:last]
            run_text, run_style = "", None
            for ch, style in cells:
                if style != run_style and run_text:
                    self._insert(end, run_text, run_style)
                    run_text = ""
                run_style = style
                run_text += ch
            if run_text:
                self._insert(end, run_text, run_style)
            if r < len(grid.lines) - 1:
                self.buffer.insert(end, "\n")
        self.buffer.place_cursor(self.buffer.get_end_iter())

        def restore_scroll():
            if at_bottom:
                adj.set_value(adj.get_upper() - adj.get_page_size())
            else:
                adj.set_value(min(old_value, adj.get_upper() - adj.get_page_size()))
            return False

        GLib.idle_add(restore_scroll)
        return False

    def _insert(self, end, text, style):
        if style == PLAIN:
            self.buffer.insert(end, text)
        else:
            self.buffer.insert_with_tags(end, text, self._tag(style))

    def plain_text(self):
        return self.buffer.get_text(*self.buffer.get_bounds(), False)


# ---------------------------------------------------------------- tab
class Tab:
    def __init__(self, app, cwd, command=None):
        self.app = app
        self.sessions = []
        self.paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL, name="splitpane")
        session = Session(app, cwd, command)
        self.sessions.append(session)
        self.paned.pack1(session.pane, True, False)
        # tab strip widget: embossed box, dot + label + square close
        self.box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, name="tab",
                           spacing=round(10 * app.scale))
        self.box.set_size_request(round(300 * app.scale), round(44 * app.scale))
        self.dot = Gtk.Label(label="●", name="tabdot")
        self.dot.set_margin_start(round(16 * app.scale))
        self.label = Gtk.Label(label="bash", name="tablabel", xalign=0)
        self.label.set_ellipsize(Pango.EllipsizeMode.END)
        close = square_button("close", round(28 * app.scale), "Tab band karein",
                              lambda: app.close_tab(self), css_class="tabclose")
        close.set_margin_end(round(8 * app.scale))
        self.box.pack_start(self.dot, False, False, 0)
        self.box.pack_start(self.label, True, True, 0)
        self.box.pack_end(close, False, False, 0)
        self.event = Gtk.EventBox()
        self.event.add(self.box)
        self.event.connect("button-press-event", self._clicked)

    def _clicked(self, _widget, event):
        if event.button == 1:
            self.app.select_tab(self)
        elif event.button == 2:
            self.app.close_tab(self)
        return False

    @property
    def session(self):
        return self.sessions[0]

    def short_cwd(self, session=None):
        cwd = (session or self.session).cwd
        home = str(Path.home())
        if cwd == home:
            return "~"
        if cwd.startswith(home + "/"):
            return "~" + cwd[len(home):]
        return cwd

    def refresh(self, active):
        session = self.session
        name = session.shell_name
        self.label.set_text("%s  —  %s" % (name, self.short_cwd()))
        self.box.set_name("tabActive" if active else "tab")
        self.dot.set_name("tabdotActive" if active and not session.exited else "tabdot")


# ---------------------------------------------------------------- app
class TerminalApp(Gtk.Window):
    def __init__(self, cwd=None, command=None):
        super().__init__(title="SadiqueOS Terminal")
        # Apni pehchan: picom presets sirf external apps par
        # lagen, terminal par genie ke saath double-open na ho.
        self.set_wmclass("sadique-app", "sadique-app")
        screen = Gdk.Screen.get_default()
        sw, sh = screen.get_width(), screen.get_height()
        self.scale = max(0.72, min(1.35, sw / 1672.0, sh / 941.0 * 1.15))
        s = self.scale
        self.font_px = 19 * s
        self.base_font_px = self.font_px
        self.shell = os.environ.get("SHELL") or "/bin/bash"
        if not os.path.exists(self.shell):
            self.shell = "/bin/sh"
        self.tabs = []
        self.active_tab = None
        self.active_session = None
        self.search_from = 0
        self.closed_tabs=[]
        self.session_file=Path.home()/'.config/sadique/terminal-session.json'

        self.set_decorated(False)
        self._round_edges()
        self.set_default_size(round(sw * 0.916), round(sh * 0.842))
        self.set_position(Gtk.WindowPosition.NONE)
        self._placed = False
        self.connect("map", self._place)
        self._install_css()
        self._build_chrome()
        self.connect("destroy", self._destroy)
        self.connect("key-press-event", self._key)
        self.connect("button-press-event", self._window_button)
        self.connect("window-state-event", self._state_changed)
        try:
            import midnight as _ui
            _ui.install_transitions(self)
            self._ui = _ui
        except Exception:
            self._ui = None
        self.new_tab(cwd or str(Path.home()), command)
        GLib.timeout_add(1500, self._poll)
        GLib.timeout_add(560, self._blink)

    def _round_edges(self):
        """Shared midnight glass: outer paint floor + rounded shape.

        Pehle apna clear-backing handler tha: app-paintable window par
        CSS outer glass paint hi nahi hota tha, sirf inner .16 reh
        jata tha aur terminal zyada transparent tha (build 238).
        ui.round_edges wahi paint floor deta hai jo baqi apps ko
        milta hai; midnight na mile to purana shape fallback hai."""
        try:
            import midnight as _ui
            _ui.round_edges(self, round(24 * self.scale))
            return
        except Exception:
            pass
        screen = self.get_screen()
        visual = screen.get_rgba_visual() if screen else None
        if visual is not None and screen.is_composited():
            self.set_visual(visual)
            self.set_app_paintable(True)
            def clear_backing(_widget, cr):
                cr.save()
                cr.set_operator(cairo.OPERATOR_SOURCE)
                cr.set_source_rgba(0, 0, 0, 0)
                cr.paint()
                cr.restore()
                return False
            self.connect("draw", clear_backing)
        self._shape_size = None
        def allocated(widget, *_):
            window = widget.get_window()
            if window is None:
                return
            width, height = window.get_width(), window.get_height()
            state = (width, height, self.is_maximized())
            if state == self._shape_size or min(width, height) < 80:
                return
            self._shape_size = state
            if self.is_maximized():
                window.shape_combine_region(None, 0, 0)
                return
            radius = round(24 * self.scale)
            shape = cairo.Region(cairo.RectangleInt(0, radius, width, height - 2 * radius))
            for y in range(radius):
                inset = round(radius - math.sqrt(radius ** 2 - (radius - 1 - y) ** 2))
                for v in (y, height - y - 1):
                    shape.union(cairo.RectangleInt(inset, v, width - inset * 2, 1))
            window.shape_combine_region(shape, 0, 0)
        self.connect("size-allocate", allocated)
        self.connect("map", allocated)

    def _place(self, *_):
        """Centre horizontally, sit above the dock like the other apps."""
        if self._placed:
            return False
        self._placed = True
        screen = Gdk.Screen.get_default()
        width, height = self.get_size()
        x = max(0, (screen.get_width() - width) // 2)
        dock = round(100 * self.scale)
        y = max(8, (screen.get_height() - height - dock) // 2)
        self.move(x, y)
        return False

    # -- setup --------------------------------------------------------
    def rcfile(self):
        cache = Path.home() / ".cache" / "sadique-terminal"
        cache.mkdir(parents=True, exist_ok=True)
        rc = cache / "bashrc"
        rc.write_text(
            "[ -f ~/.bashrc ] && . ~/.bashrc\n"
            "PS1='\\[\\e[1;38;5;81m\\]\\u\\[\\e[0;38;5;110m\\]@"
            "\\[\\e[1;38;5;84m\\]\\h\\[\\e[0;38;5;110m\\]:"
            "\\[\\e[1;38;5;141m\\]\\w\\[\\e[1;38;5;255m\\]\\$ \\[\\e[0m\\]'\n"
            "__sadique_osc7() { printf '\\033]7;file://%s%s\\007' \"$HOSTNAME\" \"$PWD\"; }\n"
            "PROMPT_COMMAND=\"__sadique_osc7${PROMPT_COMMAND:+;$PROMPT_COMMAND}\"\n"
            "alias ls >/dev/null 2>&1 || alias ls='ls --color=auto'\n"
            "export TERM=xterm-256color COLORTERM=truecolor\n")
        return rc

    def _install_css(self):
        # Glass family alphas from the midnight API (outer .40, header .14,
        # inner .16, search/entry .22); fallbacks match the approved
        # values if midnight is unavailable.  The terminal body is an
        # inner tint over the outer glass, so shell text keeps contrast
        # over a bright wallpaper streak.
        alphas={}
        try:
            import midnight as _ui
            for name,fallback in [('glass_alpha',.55),('inner_alpha',0.0),
                                  ('entry_alpha',0.0),('header_alpha',0.0)]:
                fn=getattr(_ui,name,None)
                alphas[name]=float(fn()) if callable(fn) else fallback
        except Exception:
            alphas={'glass_alpha':.55,'inner_alpha':0.0,'entry_alpha':0.0,'header_alpha':0.0}
        OUTER,INNER,ENTRY,HEAD_A=(alphas['glass_alpha'],alphas['inner_alpha'],
                                  alphas['entry_alpha'],alphas['header_alpha'])
        # midnight.py already returns the approved light levels; no
        # second scale-down here.  Shared surfaces also carry contrast
        # and frost parity with the shell.
        try:
            outer_bg=_ui.outer_surface();inner_bg=_ui.inner_surface()
            entry_bg=_ui.entry_surface();header_bg=_ui.header_surface()
            dialog_bg=_ui.glass_gradient(False,_ui.dialog_alpha())
            max_bg=_ui.maximized_surface()
            border=_ui.TOKENS['glass_border_alpha']
            highlight=_ui.TOKENS['glass_highlight_alpha']
            glow=_ui.TOKENS['glass_glow_alpha']
        except Exception:
            outer_bg=(f'linear-gradient(128deg,rgba(52,96,190,{OUTER}),'
                      f'rgba(30,58,140,{OUTER}),rgba(52,66,160,{OUTER}))')
            inner_bg=(f'linear-gradient(128deg,rgba(52,96,190,{INNER}),'
                      f'rgba(30,58,140,{INNER}),rgba(52,66,160,{INNER}))')
            entry_bg=(f'linear-gradient(128deg,rgba(52,96,190,{ENTRY}),'
                      f'rgba(30,58,140,{ENTRY}),rgba(52,66,160,{ENTRY}))')
            header_bg=(f'linear-gradient(145deg,rgba(16,34,84,0),rgba(10,22,60,0)),'
                       f'linear-gradient(128deg,rgba(52,96,190,{HEAD_A}),'
                       f'rgba(30,58,140,{HEAD_A}),rgba(52,66,160,{HEAD_A}))')
            dialog_bg='linear-gradient(128deg,rgba(52,96,190,.55),rgba(30,58,140,.55),rgba(52,66,160,.55))'
            max_bg='rgba(30,58,140,.55)';border=.30;highlight=.22;glow=.08
        s = self.scale
        def px(v):
            return str(round(v * s))
        css = f"""
        window {{ background:linear-gradient(128deg,#183a76,#060d2b 55%,#131748);
          color:white; font-family:Lato; font-size:{px(20)}px;
          border:1px solid #45c8f2; border-top:2px solid #7ff4ff;
          border-radius:{px(24)}px;
          box-shadow:inset 0 1px 10px rgba(69,200,242,.38),0 0 18px rgba(0,174,255,.16); }}
        #header {{ padding:{px(12)}px {px(24)}px 0 {px(28)}px; }}
        #logo {{ color:#00def8; font-weight:bold; font-size:{px(40)}px;
          text-shadow:2px 2px 0 rgba(140,110,255,.55); }}
        #title {{ font-weight:bold; font-size:{px(26)}px; color:white; }}
        #divider {{ background:rgba(110,150,210,.35); min-width:1px; margin:{px(6)}px {px(18)}px; }}
        #chip {{ background:linear-gradient(145deg,rgba(44,74,140,.85),rgba(18,32,78,.9));
          border:1px solid #5c80be; border-radius:{px(12)}px; padding:{px(8)}px {px(16)}px;
          box-shadow:inset 0 1px 0 rgba(190,240,255,.35),inset 0 -6px 12px rgba(0,10,40,.35); }}
        #chipGlyph {{ color:#6eeBff; font-family:"DejaVu Sans Mono"; font-weight:bold; }}
        #chipText {{ color:#dceBff; }}
        #tabbar {{ padding:{px(12)}px {px(24)}px; border-top:1px solid rgba(90,160,220,.18); }}
        #tab, #tabActive {{ border-radius:{px(13)}px; padding:{px(6)}px 0;
          box-shadow:inset 0 1px 0 rgba(190,240,255,.32),inset 0 -8px 14px rgba(0,10,40,.38),
                     0 4px 12px rgba(0,8,36,.35); }}
        #tab {{ background:linear-gradient(145deg,rgba(48,78,140,.8),rgba(18,30,72,.88));
          border:1px solid #5476b4; }}
        #tabActive {{ background:linear-gradient(145deg,rgba(18,110,175,{ui.glass_alpha():.2f}),rgba(10,52,118,{ui.glass_alpha():.2f}));
          border:1px solid #6eeBff;
          box-shadow:inset 0 1px 0 rgba(210,250,255,.55),inset 0 -8px 14px rgba(0,20,70,.4),
                     0 0 14px rgba(0,210,255,.35); }}
        #tablabel {{ color:#e8f2ff; font-size:{px(20)}px; }}
        #tabdot {{ color:#829bc8; font-size:{px(13)}px; }}
        #tabdotActive {{ color:#50f0aa; font-size:{px(13)}px; }}
        button.sqbtn {{ background:linear-gradient(145deg,rgba(52,82,146,{ui.glass_alpha():.2f}),rgba(20,32,76,{ui.glass_alpha():.2f}));
          border:1px solid #5c80be; border-radius:{px(12)}px; padding:0;
          box-shadow:inset 0 1px 0 rgba(190,240,255,.35),inset 0 -6px 12px rgba(0,10,40,.35),
                     0 4px 12px rgba(0,8,36,.35); }}
        button.sqbtn:hover {{ background:linear-gradient(145deg,rgba(70,140,230,.75),rgba(20,50,130,.85));
          border-color:#45c8f2; box-shadow:inset 0 1px 0 rgba(210,250,255,.5),
                     0 0 14px rgba(0,205,255,.4); }}
        button.sqbtn:active {{ background:linear-gradient(145deg,rgba(10,80,150,{ui.glass_alpha():.2f}),rgba(8,44,104,{ui.glass_alpha():.2f})); }}
        button.sqbtn.closebtn:hover {{ background:linear-gradient(145deg,#b33868,#7d1f4c);
          border-color:#ff8fab; }}
        button.tabclose {{ background:transparent; border:1px solid transparent;
          border-radius:{px(9)}px; padding:0; box-shadow:none; }}
        button.tabclose:hover {{ background:rgba(120,190,255,.25); border-color:#6eeBff; }}
        #bodyWrap {{ margin:0 {px(24)}px; background:linear-gradient(160deg,rgba(10,20,58,{ui.glass_alpha():.2f}),rgba(4,8,34,{ui.glass_alpha():.2f}) 70%);
          border:1px solid #3e6eb4; border-radius:{px(18)}px;
          box-shadow:inset 0 2px 14px rgba(0,4,24,.75),inset 0 1px 0 rgba(140,220,255,.18); }}
        #pane {{ border:1px solid transparent; border-radius:{px(16)}px; }}
        #paneActive {{ border:1px solid rgba(110,235,255,.65); border-radius:{px(16)}px;
          box-shadow:inset 0 0 12px rgba(0,200,255,.18); }}
        scrolledwindow, viewport, #splitpane {{ background:transparent; }}
        textview#term, textview#term text {{ background:transparent; color:#eef6ff;
          font-family:"DejaVu Sans Mono"; }}
        textview#term text selection {{ background:#6346cf; color:white; }}
        scrollbar {{ background:transparent; border:0; }}
        scrollbar slider {{ background:linear-gradient(180deg,#1e8cc8,#105a96);
          border:1px solid rgba(127,244,255,.5); border-radius:999px;
          min-width:{px(11)}px; min-height:{px(40)}px; }}
        scrollbar slider:hover {{ background:#20d8f2; }}
        paned separator {{ background:rgba(90,150,220,.35); min-width:2px; }}
        #searchbar {{ margin:0 {px(24)}px {px(10)}px {px(24)}px; padding:{px(8)}px {px(12)}px;
          background:linear-gradient(145deg,rgba(36,62,122,{ui.glass_alpha():.2f}),rgba(14,26,66,{ui.glass_alpha():.2f}));
          border:1px solid #5c80be; border-radius:{px(14)}px;
          box-shadow:inset 0 1px 0 rgba(190,240,255,.3); }}
        #searchbar entry {{ background:rgba(10,21,57,{ui.glass_alpha():.2f}); color:white; border:1px solid #40588a;
          border-radius:{px(11)}px; padding:{px(7)}px {px(12)}px; }}
        #searchbar entry:focus {{ border-color:#00def8; }}
        #status {{ padding:0 {px(24)}px; }}
        #statusText, #statusKeys {{ color:#e6f0ff; font-size:{px(19)}px; }}
        #statusKeys {{ color:#c9dcff; }}
        #statusDot {{ color:#50f0aa; font-size:{px(13)}px; }}
        #zoomLabel {{ color:#eBf8ff; font-weight:bold; font-size:{px(19)}px; }}
        menu {{ background-image:{ui.glass_gradient()}; color:white;
          border:1px solid #45d9f5; border-radius:{px(16)}px; padding:{px(8)}px; }}
        menuitem {{ border-radius:{px(11)}px; padding:{px(8)}px {px(14)}px; color:white; }}
        menuitem:hover {{ background:linear-gradient(130deg,#008fd2,#00c8ec); }}
        /* Glass family (see _install_css): outer/header/inner/entry. */
        window {{ background-image:{outer_bg};
          border:1px solid rgba(69,200,242,{border}); }}
        #header {{ background-image:{header_bg};
          border-radius:{px(24)}px {px(24)}px 0 0;
          box-shadow:inset 0 1px 0 rgba(190,240,255,{highlight}); }}
        label {{ text-shadow:0 1px 3px rgba(0,4,24,.55); }}
        #chip, #tab {{ background-image:{inner_bg};
          border:1px solid rgba(140,205,255,.20);
          box-shadow:inset 0 1px 0 rgba(190,240,255,{highlight}); }}
        button.sqbtn {{ background-image:{inner_bg};
          border:1px solid rgba(140,205,255,.20); }}
        button.sqbtn:hover {{ background-image:{entry_bg}; }}
        #bodyWrap {{ background-image:{inner_bg};
          border:1px solid rgba(140,205,255,.20); }}
        #searchbar {{ background-image:{inner_bg}; }}
        #searchbar entry {{ background-image:{entry_bg};
          border:1px solid rgba(92,140,205,{border}); color:white; }}
        menu {{ background-image:{dialog_bg}; }}
        window.maximized, window.fullscreen {{ background-color:{max_bg};border:0;border-radius:0;box-shadow:none; }}
        window.maximized #header, window.fullscreen #header {{ border-radius:0; }}
        """
        provider = Gtk.CssProvider()
        provider.load_from_data(css.encode())
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), provider, 740)  # above midnight glass (730)

    def _build_chrome(self):
        s = self.scale
        def px(v):
            return round(v * s)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, name="shell")
        self.add(root)

        # header ------------------------------------------------------
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, name="header",
                         spacing=px(14))
        header.set_size_request(-1, px(68))
        logo = Gtk.Label(label="S", name="logo")
        title = Gtk.Label(label="SadiqueOS Terminal", name="title")
        divider = Gtk.Box(name="divider")
        divider.set_size_request(1, px(36))
        chip = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, name="chip", spacing=px(10))
        chip.pack_start(Gtk.Label(label=">_", name="chipGlyph"), False, False, 0)
        self.chip_text = Gtk.Label(label="bash  ·  ~", name="chipText")
        chip.pack_start(self.chip_text, False, False, 0)
        for widget in (logo, title, divider, chip):
            header.pack_start(widget, False, False, 0)
        header.pack_start(Gtk.Box(), True, True, 0)          # spacer
        self.min_btn = square_button("minus", px(44), "Minimize",
                                     lambda: self._ui.animate_minimize(self) if self._ui else self.iconify())
        self.max_btn = square_button("max", px(44), "Maximize", self._toggle_max)
        self.close_btn = square_button("close", px(44), "Band karein",
                                       lambda: self._ui.animate_close(self) if self._ui else self.close())
        self.close_btn.get_style_context().add_class("closebtn")
        for btn in (self.min_btn, self.max_btn, self.close_btn):
            btn.set_valign(Gtk.Align.CENTER)
            header.pack_start(btn, False, False, 0)
        root.pack_start(header, False, False, 0)

        # tab bar -----------------------------------------------------
        tabbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, name="tabbar",
                         spacing=px(12))
        tabbar.set_size_request(-1, px(70))
        self.tab_strip = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=px(12))
        tabbar.pack_start(self.tab_strip, False, False, 0)
        plus = square_button("plus", px(44), "Naya tab (Ctrl+Shift+T)",
                             lambda: self.new_tab(self._current_cwd()))
        plus.set_valign(Gtk.Align.CENTER)
        tabbar.pack_start(plus, False, False, 0)
        tabbar.pack_start(Gtk.Box(), True, True, 0)
        for glyph, tip, action in (
                ("search", "Search (Ctrl+Shift+F)", self.toggle_search),
                ("copy", "Copy (Ctrl+Shift+C)", self.copy_selection),
                ("paste", "Paste (Ctrl+Shift+V)", lambda: self.paste()),
                ("clear", "Clear (Ctrl+L)", self.clear_active),
                ("split", "Split pane", self.toggle_split)):
            btn = square_button(glyph, px(44), tip, action)
            btn.set_valign(Gtk.Align.CENTER)
            tabbar.pack_start(btn, False, False, 0)
        root.pack_start(tabbar, False, False, 0)

        # search bar (hidden) ----------------------------------------
        self.searchbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,
                                 name="searchbar", spacing=px(10))
        self.search_entry = Gtk.Entry(placeholder_text="Terminal mein search…")
        self.search_entry.connect("changed", lambda *_: self.find(1, restart=True))
        self.search_entry.connect("activate", lambda *_: self.find(1))
        self.searchbar.pack_start(self.search_entry, True, True, 0)
        for glyph, tip, action in (("prev", "Pichla", lambda: self.find(-1)),
                                   ("next", "Agla", lambda: self.find(1)),
                                   ("close", "Search band", self.toggle_search)):
            btn = square_button(glyph, px(38), tip, action)
            btn.set_valign(Gtk.Align.CENTER)
            self.searchbar.pack_start(btn, False, False, 0)
        self.searchbar.set_no_show_all(True)
        root.pack_start(self.searchbar, False, False, 0)

        # body --------------------------------------------------------
        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, name="bodyWrap")
        overlay = Gtk.Overlay()
        watermark = Gtk.DrawingArea()
        watermark.set_hexpand(True)
        watermark.set_vexpand(True)
        watermark.connect("draw", self._draw_watermark)
        overlay.add(watermark)
        self.stack = Gtk.Stack()
        try:
            import midnight as _motion_ui
            _motion=bool(_motion_ui.options.get('motion',True)) and bool(_motion_ui.options.get('effects',True))
        except Exception:
            _motion=True
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE if _motion else Gtk.StackTransitionType.NONE)
        self.stack.set_transition_duration(120 if _motion else 0)
        overlay.add_overlay(self.stack)
        self.body.pack_start(overlay, True, True, 0)
        root.pack_start(self.body, True, True, 0)

        # status bar --------------------------------------------------
        status = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, name="status",
                         spacing=px(12))
        status.set_size_request(-1, px(64))
        self.status_dot = Gtk.Label(label="●", name="statusDot")
        self.status_text = Gtk.Label(label="bash  ·  ~  ·  UTF-8", name="statusText")
        keys = Gtk.Label(label="Ctrl+Shift+T  New tab      Ctrl+Shift+C  Copy",
                         name="statusKeys")
        status.pack_start(self.status_dot, False, False, 0)
        status.pack_start(self.status_text, False, False, 0)
        status.pack_start(Gtk.Box(), True, True, 0)
        status.pack_start(keys, False, False, 0)
        minus = square_button("minus", px(36), "Font chhota", lambda: self.zoom(-1))
        self.zoom_label = Gtk.Label(label="100%", name="zoomLabel")
        self.zoom_label.set_size_request(px(56), -1)
        plus = square_button("plus", px(36), "Font bara", lambda: self.zoom(1))
        for widget in (minus, self.zoom_label, plus):
            widget.set_valign(Gtk.Align.CENTER)
            status.pack_start(widget, False, False, 0)
        root.pack_start(status, False, False, 0)

    def _draw_watermark(self, area, cr):
        alloc = area.get_allocation()
        size = 260 * self.scale
        cr.select_font_face("Lato", 0, 1)            # bold
        cr.set_font_size(size)
        ext = cr.text_extents("S")
        cr.set_source_rgba(0.35, 0.63, 1.0, 0.10)
        cr.move_to(alloc.width - ext.width - 90 * self.scale,
                   alloc.height - 46 * self.scale)
        cr.show_text("S")
        return False

    # -- tabs / panes -------------------------------------------------
    def _current_cwd(self):
        if self.active_session:
            return self.active_session.cwd
        return str(Path.home())

    def new_tab(self, cwd, command=None):
        tab = Tab(self, cwd, command)
        self.tabs.append(tab)
        self.tab_strip.pack_start(tab.event, False, False, 0)
        self.stack.add_named(tab.paned, str(id(tab)))
        tab.event.show_all()
        tab.paned.show_all()
        self.select_tab(tab)
        return tab

    def select_tab(self, tab):
        self.active_tab = tab
        self.stack.set_visible_child(tab.paned)
        self.set_active_session(tab.session)
        self.refresh_chrome()
        tab.session.view.grab_focus()

    def close_tab(self, tab):
        cwds=[session.cwd for session in tab.sessions if session.cwd]
        if cwds:
            self.closed_tabs.insert(0,cwds[0])
            del self.closed_tabs[10:]
        for session in tab.sessions:
            session.kill()
        self.tabs.remove(tab)
        self.tab_strip.remove(tab.event)
        self.stack.remove(tab.paned)
        if not self.tabs:
            self.close()
            return
        if self.active_tab is tab:
            self.select_tab(self.tabs[-1])
        else:
            self.refresh_chrome()

    def set_active_session(self, session):
        self.active_session = session
        for tab in self.tabs:
            for sess in tab.sessions:
                split = len(tab.sessions) > 1
                sess.pane.set_name("paneActive" if split and sess is session else "pane")
        self.refresh_chrome()

    def toggle_split(self):
        tab = self.active_tab
        if tab is None:
            return
        if len(tab.sessions) == 1:
            session = Session(self, self._current_cwd())
            tab.sessions.append(session)
            tab.paned.pack2(session.pane, True, False)
            session.pane.show_all()
            width = tab.paned.get_allocation().width
            if width > 100:
                tab.paned.set_position(width // 2)
            self.set_active_session(session)
            session.view.grab_focus()
        else:
            extra = tab.sessions.pop()
            extra.kill()
            tab.paned.remove(extra.pane)
            self.set_active_session(tab.session)
            tab.session.view.grab_focus()
        self.refresh_chrome()

    # -- chrome -------------------------------------------------------
    def refresh_chrome(self):
        session = self.active_session
        for tab in self.tabs:
            tab.refresh(tab is self.active_tab)
        if session is None or self.active_tab is None:
            return
        cwd = self.active_tab.short_cwd(session)
        self.chip_text.set_text("%s  ·  %s" % (session.shell_name, cwd))
        self.status_text.set_text(
            "%s  ·  %s  ·  UTF-8  ·  %d × %d"
            % (session.shell_name, cwd, session.grid.cols, session.grid.rows))
        self.status_dot.set_name("statusDot")
        self.set_title("SadiqueOS Terminal — %s" % cwd)

    def _toggle_max(self):
        if self._ui:
            self._ui.animate_toggle_maximize(self)
        elif self.is_maximized():
            self.unmaximize()
        else:
            self.maximize()

    def _state_changed(self, *_):
        set_glyph(self.max_btn, "restore" if self.is_maximized() else "max")
        return False

    def _window_button(self, _widget, event):
        if event.button != 1:
            return False
        target = event.get_event_widget()
        if isinstance(target, Gtk.Button) or isinstance(target, Gtk.Entry):
            return False
        width, height = self.get_size()
        edge = None
        if not self.is_maximized():
            x, y = event.x, event.y
            horiz = "WEST" if x < 7 else "EAST" if x > width - 7 else ""
            vert = "NORTH" if y < 7 else "SOUTH" if y > height - 7 else ""
            if horiz or vert:
                edge = getattr(Gdk.WindowEdge, (vert + "_" + horiz).strip("_")
                               if vert and horiz else vert or horiz)
        if edge is not None:
            self.begin_resize_drag(edge, event.button,
                                   int(event.x_root), int(event.y_root), event.time)
            return True
        if event.y < 68 * self.scale:                # header drag / dblclick
            if event.type == Gdk.EventType.DOUBLE_BUTTON_PRESS:
                self._toggle_max()
            else:
                self.begin_move_drag(event.button, int(event.x_root),
                                     int(event.y_root), event.time)
            return True
        return False

    # -- actions ------------------------------------------------------
    def copy_selection(self):
        session = self.active_session
        if session is None:
            return
        bounds = session.buffer.get_selection_bounds()
        text = (session.buffer.get_text(bounds[0], bounds[1], False)
                if bounds else session.plain_text().rstrip())
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(text, -1)

    def paste(self, primary=False):
        session = self.active_session
        if session is None:
            return
        text = Gtk.Clipboard.get(
            Gdk.SELECTION_PRIMARY if primary else Gdk.SELECTION_CLIPBOARD).wait_for_text()
        if not text:
            return
        if session.grid.bracketed_paste:
            session.write(b"\x1b[200~" + text.encode() + b"\x1b[201~")
        else:
            session.write(text.replace("\r\n", "\r").replace("\n", "\r").encode())

    def clear_active(self):
        if self.active_session:
            self.active_session.write(b"\x0c")        # Ctrl+L, shell clears

    def toggle_search(self):
        if self.searchbar.get_visible():
            self.searchbar.hide()
            if self.active_session:
                self.active_session.view.grab_focus()
        else:
            self.searchbar.show_all()
            self.search_entry.grab_focus()
            self.search_entry.select_region(0, -1)

    def find(self, direction, restart=False):
        session = self.active_session
        needle = self.search_entry.get_text()
        if session is None or not needle:
            return
        text = session.plain_text()
        if restart:
            self.search_from = 0
        if direction > 0:
            idx = text.find(needle, self.search_from)
            if idx == -1:
                idx = text.find(needle)
        else:
            idx = text.rfind(needle, 0, max(0, self.search_from - 1))
            if idx == -1:
                idx = text.rfind(needle)
        if idx == -1:
            return
        self.search_from = idx + len(needle)
        start = session.buffer.get_iter_at_offset(idx)
        end = session.buffer.get_iter_at_offset(idx + len(needle))
        session.buffer.select_range(start, end)
        session.view.scroll_to_iter(start, 0.1, True, 0, 0.5)

    def zoom(self, step):
        if step == 0:
            self.font_px = self.base_font_px
        else:
            self.font_px = max(10, min(34, self.font_px + step * 1.5))
        self.zoom_label.set_text("%d%%" % round(self.font_px / self.base_font_px * 100))
        for tab in self.tabs:
            for session in tab.sessions:
                session.apply_font()
                alloc = session.view.get_allocation()
                if alloc.width > 1:
                    session._allocated(session.view, alloc)

    def context_menu(self, event):
        menu = Gtk.Menu()
        for label, action in (
                ("Copy", self.copy_selection),
                ("Paste", lambda: self.paste()),
                ("Select All", self._select_all),
                ("Clear", self.clear_active),
                ("Naya Tab", lambda: self.new_tab(self._current_cwd())),
                ("Split Pane", self.toggle_split)):
            item = Gtk.MenuItem(label=label)
            item.connect("activate", lambda _i, a=action: a())
            menu.append(item)
        menu.show_all()
        menu.popup_at_pointer(event)

    def _select_all(self):
        session = self.active_session
        if session:
            session.buffer.select_range(*session.buffer.get_bounds())

    # -- keyboard -----------------------------------------------------
    def _key(self, _widget, event):
        session = self.active_session
        state = event.state
        ctrl = bool(state & Gdk.ModifierType.CONTROL_MASK)
        shift = bool(state & Gdk.ModifierType.SHIFT_MASK)
        alt = bool(state & Gdk.ModifierType.MOD1_MASK)
        key = event.keyval
        searching = self.searchbar.get_visible() and self.search_entry.has_focus()

        if ctrl and shift and key in (Gdk.KEY_T, Gdk.KEY_t):
            if getattr(self,'closed_tabs',[]):
                cwd=self.closed_tabs.pop(0)
                self.new_tab(cwd if Path(cwd).is_dir() else str(Path.home()))
            else:
                self.new_tab(self._current_cwd())
            return True
        if ctrl and shift and key in (Gdk.KEY_W, Gdk.KEY_w):
            if self.active_tab:
                self.close_tab(self.active_tab)
            return True
        if ctrl and shift and key in (Gdk.KEY_C, Gdk.KEY_c):
            self.copy_selection(); return True
        if ctrl and shift and key in (Gdk.KEY_V, Gdk.KEY_v):
            self.paste(); return True
        if ctrl and shift and key in (Gdk.KEY_F, Gdk.KEY_f):
            self.toggle_search(); return True
        if ctrl and key in (Gdk.KEY_plus, Gdk.KEY_equal, Gdk.KEY_KP_Add):
            self.zoom(1); return True
        if ctrl and key in (Gdk.KEY_minus, Gdk.KEY_KP_Subtract):
            self.zoom(-1); return True
        if ctrl and key == Gdk.KEY_0:
            self.zoom(0); return True
        if ctrl and key == Gdk.KEY_Page_Down:
            self._cycle_tab(1); return True
        if ctrl and key == Gdk.KEY_Page_Up:
            self._cycle_tab(-1); return True
        if alt and Gdk.KEY_1 <= key <= Gdk.KEY_9:
            idx = key - Gdk.KEY_1
            if idx < len(self.tabs):
                self.select_tab(self.tabs[idx])
            return True
        if searching:
            if key == Gdk.KEY_Escape:
                self.toggle_search(); return True
            return False
        if session is None:
            return False
        if session.exited:
            if key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
                session.respawn()
            return True

        app_keys = session.grid.app_cursor_keys
        special = {
            Gdk.KEY_Return: b"\r", Gdk.KEY_KP_Enter: b"\r",
            Gdk.KEY_BackSpace: b"\x7f", Gdk.KEY_Tab: b"\t",
            Gdk.KEY_ISO_Left_Tab: b"\x1b[Z", Gdk.KEY_Escape: b"\x1b",
            Gdk.KEY_Up: b"\x1bOA" if app_keys else b"\x1b[A",
            Gdk.KEY_Down: b"\x1bOB" if app_keys else b"\x1b[B",
            Gdk.KEY_Right: b"\x1bOC" if app_keys else b"\x1b[C",
            Gdk.KEY_Left: b"\x1bOD" if app_keys else b"\x1b[D",
            Gdk.KEY_Home: b"\x1bOH" if app_keys else b"\x1b[H",
            Gdk.KEY_End: b"\x1bOF" if app_keys else b"\x1b[F",
            Gdk.KEY_Delete: b"\x1b[3~", Gdk.KEY_Insert: b"\x1b[2~",
            Gdk.KEY_Page_Up: b"\x1b[5~", Gdk.KEY_Page_Down: b"\x1b[6~",
            Gdk.KEY_F1: b"\x1bOP", Gdk.KEY_F2: b"\x1bOQ",
            Gdk.KEY_F3: b"\x1bOR", Gdk.KEY_F4: b"\x1bOS",
            Gdk.KEY_F5: b"\x1b[15~", Gdk.KEY_F6: b"\x1b[17~",
            Gdk.KEY_F7: b"\x1b[18~", Gdk.KEY_F8: b"\x1b[19~",
            Gdk.KEY_F9: b"\x1b[20~", Gdk.KEY_F10: b"\x1b[21~",
            Gdk.KEY_F11: b"\x1b[23~", Gdk.KEY_F12: b"\x1b[24~",
        }
        if shift and key in (Gdk.KEY_Page_Up, Gdk.KEY_Page_Down):
            adj = session.scroller.get_vadjustment()
            step = adj.get_page_size() * (0.9 if key == Gdk.KEY_Page_Down else -0.9)
            adj.set_value(max(0, min(adj.get_upper(), adj.get_value() + step)))
            return True
        if key in special:
            session.write(special[key])
            return True
        if ctrl:
            ch = chr(Gdk.keyval_to_unicode(key)).lower() if Gdk.keyval_to_unicode(key) else ""
            if ch and "a" <= ch <= "z":
                session.write(bytes([ord(ch) - 96]))
                return True
            ctrl_map = {Gdk.KEY_space: b"\x00", Gdk.KEY_bracketleft: b"\x1b",
                        Gdk.KEY_backslash: b"\x1c", Gdk.KEY_bracketright: b"\x1d",
                        Gdk.KEY_asciicircum: b"\x1e", Gdk.KEY_underscore: b"\x1f"}
            if key in ctrl_map:
                session.write(ctrl_map[key])
                return True
            return True
        unicode_ch = Gdk.keyval_to_unicode(key)
        if unicode_ch:
            data = chr(unicode_ch).encode()
            session.write(b"\x1b" + data if alt else data)
            return True
        return False

    def _cycle_tab(self, step):
        if not self.tabs or self.active_tab is None:
            return
        idx = (self.tabs.index(self.active_tab) + step) % len(self.tabs)
        self.select_tab(self.tabs[idx])

    # -- timers -------------------------------------------------------
    def _poll(self):
        for tab in self.tabs:
            for session in tab.sessions:
                session.poll_exit()
        return True

    def _blink(self):
        # Blink sirf focused+mapped window par: peeche wali
        # terminal idle mein repaint na kare.  Unfocused par
        # cursor aik baar ON kar ke ruk jao.
        session = self.active_session
        if not session:
            return True
        if not (self.get_mapped() and self.is_active()):
            if not session.cursor_on:
                session.cursor_on = True
                session.schedule_render()
            return True
        if not session.buffer.get_selection_bounds():
            session.cursor_on = not session.cursor_on
            session.schedule_render()
        return True

    def _destroy(self, *_):
        for tab in self.tabs:
            for session in tab.sessions:
                session.kill()
        Gtk.main_quit()


def main(argv):
    cwd, command = None, None
    i = 1
    while i < len(argv):
        arg = argv[i]
        if arg in ("--working-directory", "--cwd") and i + 1 < len(argv):
            cwd = argv[i + 1]
            i += 2
        elif arg == "-e" and i + 1 < len(argv):
            command = argv[i + 1:]
            break
        elif arg == "--":
            command = argv[i + 1:] or None
            break
        elif os.path.isdir(arg):
            cwd = arg
            i += 1
        else:
            i += 1
    app = TerminalApp(cwd=cwd, command=command)
    app.show_all()
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
