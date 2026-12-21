#!/usr/bin/python3
import gi, subprocess, datetime
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf
css = Gtk.CssProvider()
css.load_from_data(b"""
window {background: linear-gradient(115deg,#141634,#202256,#112955); color:white;}
#dock {border:1px solid #4372a4;}
button {background:#232756; border:1px solid #384177; color:white; border-radius:11px; padding:7px; box-shadow:none;}
button:hover {background:#46418c;}
headerbar {background:#231e52;color:#7eefff;}
#heading {color:#79edff; font-size:20px; font-weight:bold;}
""")
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,600)
dock=Gtk.Window(name="dock",decorated=False,resizable=False)
dock.set_type_hint(Gdk.WindowTypeHint.DOCK)
dock.set_keep_above(True)
dock.stick()
row=Gtk.Box(spacing=10,border_width=9)
dock.add(row)
def launch(*args):
    subprocess.Popen(args)
def window(title):
    w=Gtk.Window(title=title)
    h=Gtk.HeaderBar(title=title,show_close_button=True)
    h.set_decoration_layout(':minimize,maximize,close')
    w.set_titlebar(h)
    w.set_position(Gtk.WindowPosition.CENTER)
    box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=16,border_width=28)
    w.add(box)
    w.set_default_size(480,310)
    return w,box
def settings():
    w,b=window("Sadique Settings")
    b.add(Gtk.Label(label="Mouse & desktop",name="heading"))
    ids=subprocess.check_output(['xinput','list','--id-only'],text=True).split()
    mice=[]
    for i in ids:
        props=subprocess.run(['xinput','list-props',i],capture_output=True,text=True).stdout
        if 'libinput Accel Speed (' in props and 'libinput Tapping Enabled' not in props:
            mice.append(i)
    b.add(Gtk.Label(label="Pointer speed" if mice else "No adjustable mouse detected"))
    scale=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,-1,1,.05)
    scale.set_sensitive(bool(mice))
    scale.set_value(0)
    def speed(s):
        for i in mice:
            subprocess.run(['xinput','set-prop',i,'libinput Accel Speed',str(s.get_value())])
    scale.connect('value-changed',speed)
    b.add(scale)
    b.add(Gtk.Label(label="SadiqueOS   •   Live Desktop"))
    w.show_all()
def menu():
    w,b=window("SadiqueOS")
    b.add(Gtk.Label(label="Desktop",name="heading"))
    for title,cmd in [('Terminal',['xterm']),('Restart',['systemctl','reboot']),('Power off',['systemctl','poweroff'])]:
        btn=Gtk.Button(label=title)
        btn.connect('clicked',lambda _,a=cmd: launch(*a))
        b.add(btn)
    w.show_all()
for name,title,action in [('logo','SadiqueOS',menu),('folder','Files',lambda:launch('pcmanfm')),('dock_writer','Notepad',lambda:launch('sadique-notepad')),('dock_control','Settings',settings)]:
    button=Gtk.Button(tooltip_text=title)
    pix=GdkPixbuf.Pixbuf.new_from_file_at_scale('/usr/local/share/sadique/'+name+'.svg',40,40,True)
    button.add(Gtk.Image.new_from_pixbuf(pix))
    button.connect('clicked',lambda _,f=action:f())
    row.add(button)
clock=Gtk.Label()
row.add(clock)
def tick():
    clock.set_text(datetime.datetime.now().strftime('  %H:%M  '))
    return True
tick()
GLib.timeout_add_seconds(10,tick)
def position(*_):
    rect=Gdk.Display.get_default().get_monitor(0).get_geometry()
    width,height=dock.get_size()
    dock.move(rect.x+(rect.width-width)//2,rect.y+rect.height-height-12)
dock.connect('size-allocate',position)
dock.show_all()
position()
Gtk.main()
