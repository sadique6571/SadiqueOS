#!/usr/bin/python3
"""Controls for the live host. No host drives or credentials are passed into QEMU."""
import gi
import os
import subprocess as sp
from pathlib import Path
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, GLib, Gdk

window = Gtk.Window(title='SadiqueOS • Hardware')
window.set_decorated(False)
window.fullscreen()
style = Gtk.CssProvider()
style.load_from_data(b"""
window { background: #101334 url("file:///usr/share/sadique/desktop.png") center / cover; }
#glass { background: rgba(12,20,63,0.88); border: 1px solid #7aaeff; border-radius: 24px; padding: 22px; }
label { color: #eff6ff; font: 15px Sans; }
#heading { font: bold 25px Sans; }
#status { color: #85e9ff; }
button { color: white; background: rgba(74,100,186,0.45); border: 1px solid #5672b1; border-radius: 12px; padding: 9px 13px; }
button:hover,button:focus { background: #4841be; }
""")
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),style,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=13)
box.set_name('glass')
box.set_halign(Gtk.Align.CENTER)
box.set_valign(Gtk.Align.CENTER)
window.add(box)
def label(value,name):
    item=Gtk.Label(label=value)
    item.set_name(name)
    box.add(item)
    return item
label('SadiqueOS   /   Live USB','heading')
memory=int(Path('/proc/meminfo').read_text().split()[1])/1048576
fast=os.access('/dev/kvm',os.R_OK|os.W_OK)
status=label('','status')
status.set_max_width_chars(56)
status.set_line_wrap(True)
def explain():
    mode='Hardware acceleration' if fast else 'Software mode · slow startup'
    status.set_text(f'{memory:.1f} GiB RAM   ·   {mode}')
explain()
row=Gtk.Box(spacing=9)
box.add(row)
def button(title,fn):
    item=Gtk.Button(label=title)
    item.connect('clicked',lambda widget:fn())
    row.pack_start(item,True,True,0)
    return item
def launch(*args):
    sp.Popen(args)
def report():
    launch('xterm','-T','SadiqueOS hardware check','-geometry','94x30','-bg','#0b143b','-fg','white','-e','bash','-c',
           'echo "Hardware and active drivers"; lspci -nnk; lsusb; nmcli device status; rfkill list; aplay -l; echo; read -rp "Press Enter to return"')
proc=None
def monitor():
    global proc
    if proc.poll() is None:
        serial=Path('/run/sadique/guest.log')
        if serial.exists() and GLib.get_monotonic_time() < proc.deadline and not getattr(proc,'booted',False):
            with serial.open('rb') as f:
                if b'SAD_MAP: sda5 mapped to dm-3' in f.read(4194304):
                    proc.booted=True
                    print('SAD_COMPAT_DISK_READY',flush=True)
        return True
    print("SAD_GUEST_EXIT",proc.returncode,flush=True)
    status.set_text('Session ended. You may restart the desktop.' if proc.returncode==0 else 'Start failed. Try software mode or check hardware.')
    proc=None
    return False
def start(software=False):
    global proc
    if proc is not None:
        status.set_text('Desktop already running. Use Alt + Tab to switch.')
    elif memory<5.4:
        status.set_text('Not enough RAM for the desktop. Hardware checks are available.')
    else:
        status.set_text('Starting desktop. Ctrl + Alt + F leaves full screen.')
        Path('/run/sadique/guest.log').unlink(missing_ok=True)
        proc=sp.Popen(['/usr/local/bin/compat-guest']+(['software'] if software else []))
        proc.deadline=GLib.get_monotonic_time()+240000000
        GLib.timeout_add_seconds(1,monitor)
    return False
button('Start desktop',start).grab_focus()
button('Software mode',lambda:start(True))
button('Hardware',report)
row=Gtk.Box(spacing=9)
box.add(row)
button('Wi-Fi / LAN',lambda:launch('xterm','-e','nmtui'))
button('Sound',lambda:launch('pavucontrol'))
button('Bluetooth',lambda:launch('blueman-manager'))
button('Power off',Gtk.main_quit)
label('Temporary session   ·   Changes are discarded on restart','note')
window.connect('destroy',Gtk.main_quit)
window.show_all()
def painted():
    print("SAD_COMPAT_READY",flush=True)
    return False
GLib.timeout_add(2500,painted)
if fast and memory>=5.4 and 'sadique.check' not in Path('/proc/cmdline').read_text().split():
    GLib.timeout_add_seconds(10,start)
Gtk.main()
