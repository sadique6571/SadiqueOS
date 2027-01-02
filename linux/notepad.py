#!/usr/bin/python3
"""SadiqueOS plain-text editor."""
import sys
from pathlib import Path
import gi
import datetime
import json
import time
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, Gio, GLib

CSS = b"""
window, headerbar, #tools {background: transparent; color: #eef5ff;}
headerbar {background: linear-gradient(132deg,rgba(28,64,124,.58),rgba(8,18,58,.52));
 border-bottom: 1px solid rgba(69,200,242,.10); box-shadow: inset 0 2px 0 rgba(120,240,255,.85); padding: 8px 14px;}
headerbar label.title, #status {color: #72edff;}
headerbar label.subtitle {color: #e6f0ff;}
button {background: linear-gradient(115deg,rgba(34,59,113,.77),rgba(12,23,57,.78)); color: white; border: 1px solid #40588a;
 border-radius: 12px; box-shadow: inset 0 1px 0 rgba(190,240,255,.28),0 4px 12px rgba(0,8,36,.35); text-shadow: none; padding: 6px 13px;}
headerbar button {background: transparent; border: none; padding: 4px;}
#tools button#save {background: linear-gradient(110deg,#385ce2,#7933d4); font-weight: bold;}
button:hover, headerbar button:hover {background: linear-gradient(135deg,rgba(70,140,230,.55),rgba(20,50,130,.65)); border-color:#45c8f2;}
textview, textview text {background: transparent;
 color: #e2edff; caret-color: #54f6ff; font: 16px "DejaVu Sans";}
textview text selection {background: #6346cf; color: white;}
#paper {border: 1px solid rgba(110,190,255,.45); border-radius: 12px; background: linear-gradient(160deg,rgba(16,44,102,.55),rgba(8,22,64,.60));}
#tools button {padding: 6px 14px;} #tools button image {margin-right: 6px;}
#status {padding: 12px 20px; font-size: 12px;}
#brand {color: #85ecff; font-weight: bold; padding: 0 10px;}

dialog, messagedialog, filechooser, popover, menu, tooltip, combobox window {
 background: linear-gradient(135deg,#10275e,#060d2b 58%,#131748); color: white;
 border: 1px solid #45d9f5; border-radius: 20px;
 box-shadow: inset 0 1px 8px rgba(45,220,255,.34), 0 18px 48px rgba(0,0,0,.48);}
popover, menu {padding: 8px;}
tooltip {padding: 8px 14px; background-color: transparent; border-radius: 14px; box-shadow: inset 0 1px 0 rgba(45,220,255,.34);}
tooltip label {background: transparent;}
menuitem, popover modelbutton {border-radius: 12px; padding: 8px 12px; color: white;}
menuitem:hover, menuitem:selected, popover modelbutton:hover {
 background: linear-gradient(130deg,#008fd2,#00c8ec,#20d8f2); color: white;}
dialog .dialog-action-area, messagedialog .dialog-action-area {
 background: rgba(6,13,43,.72); border-top: 1px solid #2d487b; padding: 12px;}
button.suggested-action, button.default {
 background: linear-gradient(130deg,#008fd2,#00c8ec,#20d8f2);
 border: 1px solid #7ff4ff; color: white;}
entry, combobox button {background: #0a1539; color: white; border: 1px solid #40588a;
 border-radius: 12px; padding: 9px 13px;}
scrollbar {background: transparent; border: 0;}
scrollbar slider {background: rgba(91,139,205,.72); border-radius: 999px; min-width: 9px; min-height: 9px;}
"""

class Editor(Gtk.Window):
    def __init__(self):
        super().__init__(title="Sadique Notepad", name="notepad")
        self.set_default_size(min(860, Gdk.Screen.width()-32), min(540, Gdk.Screen.height()-32))
        self.path = None
        self.etag = None
        self.header = Gtk.HeaderBar(title="Sadique Notepad", show_close_button=True)
        self.header.set_decoration_layout(":minimize,maximize,close")
        self.set_titlebar(self.header)
        self.header.pack_start(Gtk.Image.new_from_file("/usr/local/share/sadique/note-icon.png"))
        area = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(area)
        tools = Gtk.Box(spacing=9, border_width=14, name="tools")
        area.pack_start(tools, False, False, 0)
        group = Gtk.AccelGroup()
        self.add_accel_group(group)
        for label, shortcut, action in (
            ("New", "n", self.new), ("Open", "o", self.open),
            ("Save", "s", self.save), ("Save As", "<Shift>s", lambda: self.save(True))):
            button = Gtk.Button(label=label)
            icon = {"New":"document-new", "Open":"document-open", "Save":"document-save", "Save As":"document-save-as"}[label]
            button.set_image(Gtk.Image.new_from_icon_name(icon+"-symbolic", Gtk.IconSize.BUTTON))
            button.set_always_show_image(True)
            if label == "Save":
                button.set_name("save")
            button.connect("clicked", lambda _, f=action: f())
            key, mods = Gtk.accelerator_parse("<Control>" + shortcut)
            button.add_accelerator("clicked", group, key, mods, Gtk.AccelFlags.VISIBLE)
            tools.add(button)
        ai_btn = Gtk.Button(label="✦ AI")
        ai_btn.set_tooltip_text("Local AI: summary, keywords, action items (offline)")
        ai_btn.connect("clicked", lambda _b: self.local_ai())
        tools.pack_end(ai_btn, False, False, 0)
        focus = Gtk.ToggleButton(label="Focus")
        focus.connect("toggled", lambda b: self.set_focus_mode(b.get_active()))
        tools.pack_end(focus, False, False, 0)
        self.view = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=22,
            right_margin=22, top_margin=20, bottom_margin=20, pixels_below_lines=3)
        scroller = Gtk.ScrolledWindow(name="paper", margin_start=14, margin_end=14)
        scroller.add(self.view)
        area.pack_start(scroller, True, True, 0)
        self.status = Gtk.Label(name="status", xalign=0)
        area.pack_end(self.status, False, False, 0)
        self.buf = self.view.get_buffer()
        self.buf.connect("modified-changed", self.refresh)
        self.buf.connect("notify::cursor-position", self.refresh)
        self.connect("delete-event", lambda *_: False if self._transition_closing() else not self.confirm())
        self.refresh()
        self.view.grab_focus()
        self._recovery_dir = Path.home()/'.config/sadique/notepad-recovery'
        self._recovery_dir.mkdir(parents=True, exist_ok=True)
        self._recovery_file = self._recovery_dir/'open-buffer.json'
        self._last_recovery_write = 0
        self._recovery_source = None
        self.buf.connect('changed', self._queue_recovery)
        GLib.timeout_add(500, self._poll_recovery)

    def _transition_closing(self):
        try:
            import midnight as ui
            return ui.transition_closing(self)
        except Exception:
            return False

    def _queue_recovery(self, *_):
        # Har keystroke par naya timer nahi: aik hi debounce source.
        if self._recovery_source is not None:
            GLib.source_remove(self._recovery_source)
        self._recovery_source = GLib.timeout_add(700, self._schedule_recovery)

    def _schedule_recovery(self):
        self._recovery_source = None
        self._write_recovery()
        return False

    def _write_recovery(self):
        self._last_recovery_write=time.monotonic()
        if not self.buf.get_modified() and not self.buf.get_char_count():
            return
        try:
            data=self.buf.get_text(*self.buf.get_bounds(),True)
            payload={'path':str(self.path) if self.path else None,
                     'text':data,'saved':bool(not self.buf.get_modified()),
                     'saved_at':datetime.datetime.now().isoformat()}
            tmp=self._recovery_file.with_suffix('.tmp')
            tmp.write_text(json.dumps(payload),encoding='utf-8')
            tmp.replace(self._recovery_file)
        except (OSError,UnicodeError,TypeError):
            pass

    def _poll_recovery(self):
        # Sirf launch par aik dafa: baar baar poll user ke khaali
        # kiye huwe buffer mein purana text wapas bhar deta tha.
        if self.path is not None:
            return False
        if self._recovery_file.exists() and not self.buf.get_char_count():
            try:
                payload=json.loads(self._recovery_file.read_text(encoding='utf-8'))
                text=payload.get('text','')
                if text:
                    self.buf.set_text(text)
                    self.buf.set_modified(True)
                    self.refresh()
                    self.header.set_subtitle('●  Recovered unsaved text')
            except (OSError,json.JSONDecodeError,TypeError,AttributeError):
                pass
        return False

    def local_ai(self):
        import localai
        localai.learn('app:Notes')
        text = self.buf.get_text(self.buf.get_start_iter(),
                                 self.buf.get_end_iter(), True)
        localai.show_panel(self, "Sadique Local AI — Notes",
                           localai.analyze_text(text),
                           lambda t: self.buf.insert_at_cursor("\n" + t + "\n"))

    def set_focus_mode(self, active):
        margin = max(22, (self.get_allocated_width()-600)//2) if active else 22
        self.view.set_left_margin(margin)
        self.view.set_right_margin(margin)
        self.status.set_visible(not active)
        self.view.grab_focus()

    def refresh(self, *_):
        name = self.path.name if self.path else "Untitled"
        self.header.set_subtitle(("●  " if self.buf.get_modified() else "") + name)
        pos = self.buf.get_iter_at_mark(self.buf.get_insert())
        self.status.set_text(f"SadiqueOS       ·       Ln {pos.get_line()+1}    Col {pos.get_line_offset()+1}      ·      UTF-8")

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
            try:
                self._recovery_file.unlink(missing_ok=True)
            except OSError:
                pass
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
        try:
            self._recovery_file.unlink(missing_ok=True)
        except OSError:
            pass
        self.refresh()
        return True

def theme():
    # Glass family: outer .40 / header .14 / inner .16 / entry .22
    # from the midnight API. Editor surface par inner layer STACK
    # nahi hoti (outer paint floor .62 + inner .16 + header frost
    # .42 mil kar solid slab ban jata tha): editor seedha outer
    # glass par hai, header sirf header wash par, buttons inner
    # par. Provider 740 sits above midnight's shared glass (730).
    alphas={}
    try:
        import midnight as ui;ui.install()
        for name,fallback in [('glass_alpha',.40),('inner_alpha',.16),
                              ('entry_alpha',.22),('header_alpha',.14)]:
            fn=getattr(ui,name,None)
            alphas[name]=float(fn()) if callable(fn) else fallback
    except Exception:
        alphas={'glass_alpha':.40,'inner_alpha':.16,'entry_alpha':.22,'header_alpha':.14}
    outer,inner,entry,head=(alphas['glass_alpha'],alphas['inner_alpha'],
                            alphas['entry_alpha'],alphas['header_alpha'])
    # Shared surfaces keep app glass on the same palette/frost/contrast
    # path as midnight.py; literal fallbacks cover a stripped environment.
    try:
        outer_bg=ui.outer_surface();inner_bg=ui.inner_surface()
        entry_bg=ui.entry_surface()
        # header_surface() frost (.42) + header wash stack karta
        # hai; Notepad header sirf header wash hai taake solid na ho.
        header_bg=ui.glass_gradient(ui.daylight(),head)
        dialog_bg=ui.glass_gradient(False,ui.dialog_alpha())
        max_bg=ui.maximized_surface()
        border=ui.TOKENS['glass_border_alpha']
        highlight=ui.TOKENS['glass_highlight_alpha']
    except Exception:
        outer_bg=(f'linear-gradient(128deg,rgba(52,96,190,{outer}),'
                  f'rgba(30,58,140,{outer}),rgba(52,66,160,{outer}))')
        inner_bg=(f'linear-gradient(128deg,rgba(52,96,190,{inner}),'
                  f'rgba(30,58,140,{inner}),rgba(52,66,160,{inner}))')
        entry_bg=(f'linear-gradient(128deg,rgba(52,96,190,{entry}),'
                  f'rgba(30,58,140,{entry}),rgba(52,66,160,{entry}))')
        header_bg=(f'linear-gradient(128deg,rgba(52,96,190,{head}),'
                   f'rgba(30,58,140,{head}),rgba(52,66,160,{head}))')
        dialog_bg='linear-gradient(135deg,rgba(16,39,94,.92),rgba(6,13,43,.92))'
        max_bg='rgba(7,14,48,.94)';border=.30;highlight=.22
    css = Gtk.CssProvider()
    css.load_from_data(CSS + f"""
window {{background-image:{outer_bg};border:1px solid rgba(69,200,242,{border});border-radius:24px;box-shadow:inset 0 1px 0 rgba(190,240,255,{highlight});}}
window#notepad {{background-image:none;background-color:transparent;}}
headerbar {{background-image:{header_bg};border:0;border-bottom:1px solid rgba(69,200,242,.14);border-radius:24px 24px 0 0;box-shadow:inset 0 1px 0 rgba(190,240,255,{highlight});}}
#tools {{background:transparent;background-image:none;}}
button {{background-image:{inner_bg};border:1px solid rgba(140,205,255,.20);}}
button:hover {{background-image:{entry_bg};}}
headerbar button {{background:transparent;background-image:none;border:0;box-shadow:none;}}
#tools button#save {{background-image:linear-gradient(110deg,#385ce2,#7933d4);color:white;}}
textview, textview text {{background:transparent;background-image:none;color:#eef5ff;text-shadow:none;}}
#paper {{border:1px solid rgba(120,200,255,.17);border-radius:12px;background:transparent;background-image:none;}}
#tools, #status {{background:transparent;background-image:none;}}
dialog, messagedialog, filechooser, popover, menu, tooltip {{background-image:{dialog_bg};}}
entry, combobox button {{background-image:{entry_bg};border:1px solid rgba(92,140,205,{border});color:white;}}
label {{text-shadow:0 1px 3px rgba(0,4,24,.55);}}
.dim-label,label:disabled {{color:#e6f0ff;}}
window.maximized,window.fullscreen {{background-color:{max_bg};border:0;border-radius:0;box-shadow:none;}}
window.maximized headerbar,window.fullscreen headerbar {{border-radius:0;}}
""".encode())
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, 740)

if __name__ == "__main__":
    theme()
    editor = Editor()
    try:
        import midnight as ui
        ui.round_edges(editor)
        ui.install_transitions(editor)
    except Exception:
        pass
    editor.connect("destroy", Gtk.main_quit)
    editor.show_all()
    if len(sys.argv) > 1:
        editor.open(Path(sys.argv[1]))
    Gtk.main()


