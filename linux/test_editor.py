from notepad import Editor, Gtk, Gdk, theme
from tempfile import TemporaryDirectory
from pathlib import Path
theme()
e = Editor()
e.show_all()
with TemporaryDirectory() as folder:
    p = Path(folder) / 'notes.txt'
    e.choose = lambda _: p
    e.buf.set_text('SadiqueOS — نوٹس\n')
    assert e.save() and not e.buf.get_modified()
    e.new()
    assert e.open(p) and p.read_text() == e.buf.get_text(*e.buf.get_bounds(), True)
    e.buf.insert_at_cursor('test')
    e.choose = lambda _: None
    assert not e.save(True) and e.buf.get_modified()
    e.confirm = lambda: False
    e.new()
    assert e.buf.get_modified()
    e.confirm = lambda: True
    e.error = lambda exc: False
    p.write_bytes(b'\0')
    assert not e.open(p) and e.buf.get_modified()
    e.new()
    e.buf.set_text('SadiqueOS  /  Field notes\n\nMeet the team at 6 AM.\nPack a spare battery.\nPhotograph the old station at sunrise.')
    e.path = Path('Field notes.txt')
    e.refresh()
    while Gtk.events_pending():
        Gtk.main_iteration()
    w = e.get_window()
    Gdk.pixbuf_get_from_window(w, 0, 0, w.get_width(), w.get_height()).savev('design/linux/notepad.png','png',[],[])
    print('PASS')
