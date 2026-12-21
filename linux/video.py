#!/usr/bin/python3
import gi,sys,subprocess,tempfile,socket,json
gi.require_version('Gtk','3.0')
gi.require_version('GdkX11','3.0')
from gi.repository import Gtk,Gdk,GdkX11,GLib,GdkPixbuf
css=Gtk.CssProvider()
css.load_from_data(b"""
window,headerbar {background:linear-gradient(125deg,#292064,#101832);color:white;font:18px Lato;}
button {background:#382e89;color:white;border:1px solid #524aaa;border-radius:10px;padding:10px 18px;box-shadow:none;}
button:hover {background:#6546de;}
#brand {font: bold 36px Lato;color:#86eaff;}
""")
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,600)
win=Gtk.Window(title='Sadique Video')
win.set_default_size(1030,620)
win.set_position(Gtk.WindowPosition.CENTER)
head=Gtk.HeaderBar(title='Sadique Video',show_close_button=True)
head.set_decoration_layout(':minimize,maximize,close')
win.set_titlebar(head)
area=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10,border_width=16)
win.add(area)
stack=Gtk.Stack()
area.pack_start(stack,True,True,0)
brand=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=18,valign=Gtk.Align.CENTER)
brand.add(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale('/usr/local/share/sadique/logo.svg',110,110,True)))
brand.add(Gtk.Label(label='Sadique Video',name='brand'))
stack.add_named(brand,'home')
surface=Gtk.DrawingArea()
stack.add_named(surface,'play')
controls=Gtk.Box(spacing=10)
area.add(controls)
tmp=tempfile.TemporaryDirectory()
ipc=tmp.name+'/mpv'
player=None
def stop(*_):
    global player
    if player and player.poll() is None:
        player.terminate()
        player.wait()
    player=None
    stack.set_visible_child_name('home')
def play(path):
    global player
    stop()
    stack.set_visible_child_name('play')
    surface.realize()
    xid=surface.get_window().get_xid()
    player=subprocess.Popen(['mpv','--no-config','--no-osc','--wid='+str(xid),'--input-ipc-server='+ipc,'--',path])
def choose(_):
    d=Gtk.FileChooserDialog(title='Open video',transient_for=win,action=Gtk.FileChooserAction.OPEN)
    d.add_buttons('Cancel',0,'Play',1)
    path=d.get_filename() if d.run()==1 else None
    d.destroy()
    if path:play(path)
def send(*args):
    if not player:return
    try:
        with socket.socket(socket.AF_UNIX) as s:
            s.connect(ipc)
            s.sendall((json.dumps({'command':args})+'\n').encode())
    except OSError:pass
def poll():
    if player and player.poll() is not None:stop()
    return True
for title,cb in [('Open video',choose),('−10 s',lambda _:send('seek',-10)),('Play / Pause',lambda _:send('cycle','pause')),('+10 s',lambda _:send('seek',10)),('Mute',lambda _:send('cycle','mute')),('Stop',stop)]:
    btn=Gtk.Button(label=title)
    btn.connect('clicked',cb)
    controls.add(btn)
win.connect('destroy',lambda *_:(stop(),Gtk.main_quit()))
win.show_all()
GLib.timeout_add(500,poll)
if len(sys.argv)>1:play(sys.argv[1])
Gtk.main()
