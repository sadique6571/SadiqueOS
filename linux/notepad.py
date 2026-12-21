#!/usr/bin/python3
"""SadiqueOS plain-text editor."""
import sys
from pathlib import Path
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, Gio

CSS = b"""
window, headerbar, #tools {background: #101937; color: #eef5ff;}
headerbar {border-bottom: 1px solid #334575;}
headerbar label.title, #status {color: #66edff;}
#tools button, headerbar button {background: #23335e; color: white;
 border: 1px solid #394d7a; border-radius: 8px; box-shadow: none; text-shadow: none;}
#tools button#save {background: linear-gradient(110deg,#3e49cc,#782fd4);}
#tools button:hover, headerbar button:hover {background: #5046a3;}
textview text {background: #f5f7ff; color: #152345; caret-color: #5135bb;}
textview text selection {background: #6346cf; color: white;}
#status {padding: 7px 16px;}
"""

class Editor(Gtk.Window):
    def __init__(self):
        super().__init__(title="Sadique Notepad")
        self.set_default_size(860, 540)
        self.path = None
        self.etag = None
        self.header = Gtk.HeaderBar(title="Sadique Notepad", show_close_button=True)
        self.header.set_decoration_layout(":minimize,maximize,close")
        self.set_titlebar(self.header)
        area = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(area)
        tools = Gtk.Box(spacing=8, border_width=10, name="tools")
        area.pack_start(tools, False, False, 0)
        group = Gtk.AccelGroup()
        self.add_accel_group(group)
        for label, shortcut, action in (
            ("New", "n", self.new), ("Open", "o", self.open),
            ("Save", "s", self.save), ("Save As", "<Shift>s", lambda: self.save(True))):
            button = Gtk.Button(label=label)
            if label == "Save":
                button.set_name("save")
            button.connect("clicked", lambda _, f=action: f())
            key, mods = Gtk.accelerator_parse("<Control>" + shortcut)
            button.add_accelerator("clicked", group, key, mods, Gtk.AccelFlags.VISIBLE)
            tools.add(button)
        self.view = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=22,
            right_margin=22, top_margin=20, bottom_margin=20, pixels_below_lines=3)
        scroller = Gtk.ScrolledWindow()
        scroller.add(self.view)
        area.pack_start(scroller, True, True, 0)
        self.status = Gtk.Label(name="status", xalign=0)
        area.pack_end(self.status, False, False, 0)
        self.buf = self.view.get_buffer()
        self.buf.connect("modified-changed", self.refresh)
        self.buf.connect("notify::cursor-position", self.refresh)
        self.connect("delete-event", lambda *_: not self.confirm())
        self.refresh()
        self.view.grab_focus()

    def refresh(self, *_):
        name = self.path.name if self.path else "Untitled"
        self.header.set_subtitle(("●  " if self.buf.get_modified() else "") + name)
        pos = self.buf.get_iter_at_mark(self.buf.get_insert())
        self.status.set_text(f"Ln {pos.get_line()+1}    Col {pos.get_line_offset()+1}      ·      UTF-8")

    def confirm(self):
        if not self.buf.get_modified():
            return True
        dialog = Gtk.MessageDialog(transient_for=self, modal=True, text="Save changes before leaving?")
        dialog.add_buttons("Discard", 1, "Cancel", 2, "Save", 3)
        dialog.set_default_response(3)
        result = dialog.run()
        dialog.destroy()
        return result == 1 or (result == 3 and self.save())

    def choose(self, saving):
        action = Gtk.FileChooserAction.SAVE if saving else Gtk.FileChooserAction.OPEN
        label = "Save" if saving else "Open"
        dlg = Gtk.FileChooserDialog(title=label, transient_for=self, action=action)
        dlg.add_buttons("Cancel", 0, label, 1)
        if saving:
            dlg.set_do_overwrite_confirmation(True)
            dlg.set_current_name(self.path.name if self.path else "Note.txt")
        path = dlg.get_filename() if dlg.run() == 1 else None
        dlg.destroy()
        return Path(path) if path else None

    def error(self, exc):
        dlg = Gtk.MessageDialog(transient_for=self, modal=True, text=str(exc),
                                buttons=Gtk.ButtonsType.CLOSE, message_type=Gtk.MessageType.ERROR)
        dlg.run()
        dlg.destroy()
        return False

    def new(self):
        if self.confirm():
            self.path = self.etag = None
            self.buf.set_text("")
            self.buf.set_modified(False)
            self.refresh()

    def open(self, path=None):
        if not self.confirm():
            return False
        path = path or self.choose(False)
        if not path:
            return False
        try:
            _, data, tag = Gio.File.new_for_path(str(path)).load_contents()
            if b"\0" in data:
                raise ValueError("Please choose a plain text file.")
            self.buf.set_text(data.decode("utf-8"))
        except (gi.repository.GLib.Error, ValueError) as exc:
            return self.error(exc)
        self.path, self.etag = path, tag
        self.buf.set_modified(False)
        self.refresh()
        return True

    def save(self, save_as=False):
        path = self.choose(True) if save_as or not self.path else self.path
        if not path:
            return False
        data = self.buf.get_text(*self.buf.get_bounds(), True).encode()
        try:
            _, tag = Gio.File.new_for_path(str(path)).replace_contents(
                data, self.etag if path == self.path else None, False, Gio.FileCreateFlags.NONE)
        except gi.repository.GLib.Error as exc:
            return self.error(exc)
        self.path, self.etag = path, tag
        self.buf.set_modified(False)
        self.refresh()
        return True

def theme():
    css = Gtk.CssProvider()
    css.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, 600)

if __name__ == "__main__":
    theme()
    editor = Editor()
    editor.connect("destroy", Gtk.main_quit)
    editor.show_all()
    if len(sys.argv) > 1:
        editor.open(Path(sys.argv[1]))
    Gtk.main()
