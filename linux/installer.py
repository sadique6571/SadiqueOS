#!/usr/bin/python3
import gi, subprocess, threading, json, os
from pathlib import Path
gi.require_version('Gtk','3.0')
from gi.repository import Gtk,Gdk,GLib,GdkPixbuf
import midnight as ui
from disks import available, swaps
ui.install()
win=Gtk.Window(title='SadiqueOS Installer')
win.set_default_size(890,525)
win.set_position(Gtk.WindowPosition.CENTER)
head=Gtk.HeaderBar(title='SadiqueOS    ·    Installer',show_close_button=True)
head.pack_start(ui.icon('logo',38))
win.set_titlebar(head)
body=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,border_width=18,spacing=8)
win.add(body)
body.add(Gtk.Label(label='Choose a drive or partition',name='heading',xalign=0))
body.add(Gtk.Label(label='English (US)    ·    Asia/Karachi    ·    Account: sadique    ·    x86-64',xalign=0))
select=Gtk.ComboBoxText()
body.add(select)
row=Gtk.Box(spacing=12)
body.add(row)
edit=Gtk.Button(label='Manual partitioning')
row.add(edit)
size=Gtk.Entry(placeholder_text='Root size in MB (empty = remaining space)',width_chars=39)
row.pack_start(size,True,True,0)
fmt=Gtk.CheckButton(label='Format root as ext4')
row.add(fmt)
line=Gtk.Box(spacing=14)
line.add(Gtk.Label(label='Swap'))
swap=Gtk.ComboBoxText()
line.add(swap)
body.add(line)
warning=Gtk.Label(label='Manual editor: create GPT, FAT32 EFI (esp), an ext4 root (16 GiB minimum) and optional swap. For BIOS also add a 2 MiB bios_grub partition. Windows dual boot requires UEFI, an existing Windows EFI partition and a separate Linux partition.',name='muted',xalign=0,wrap=True,max_width_chars=86)
body.add(warning)
password=Gtk.Entry(visibility=False,placeholder_text='New password (at least 10 characters)')
repeat=Gtk.Entry(visibility=False,placeholder_text='Confirm password')
check=Gtk.Entry(placeholder_text='Choose a target first')
for entry in (password,repeat,check):body.add(entry)
status=Gtk.Label(xalign=0,wrap=True,max_width_chars=85)
body.add(status)
start=Gtk.Button(label='Review installation',name='save')
body.add(start)
busy=False
devices=[]
live=Path('/cdrom/casper/filesystem.squashfs').is_file()
def active():
    i=select.get_active()
    return devices[i] if 0<=i<len(devices) else None
def target(plan):
    return plan['root'] or plan['disk']['path']
def validate(*_):
    p=active()
    mb=size.get_text()
    size_ok=not mb or (mb.isascii() and mb.isdigit() and len(mb)<10 and
        p and 16000<=int(mb)<=(p['disk']['size']-550000000)//1000000)
    start.set_sensitive(bool(not busy and p and size_ok and swap.get_active_id() and
        check.get_text()=='INSTALL '+target(p) and len(password.get_text())>=10 and
        password.get_text()==repeat.get_text() and ':' not in password.get_text()))
def choose(*_):
    p=active()
    check.set_text('')
    size.set_text('')
    size.set_sensitive(bool(p and not p['root']))
    fmt.set_active(bool(p and not p['root']))
    fmt.set_sensitive(bool(p and p['root']))
    swap.remove_all()
    swap.append('0','No swap')
    for n in ('2','4','8'):swap.append(n,n+' GiB swap file')
    if p:
        for path in swaps(p):swap.append(path,'Existing swap '+path)
        check.set_placeholder_text('Type INSTALL '+target(p)+' to confirm')
        status.set_text('New GPT, boot partitions and ext4 root. Minimum 16000 MB.' if not p['root'] else
                        'Only empty ext4 can be reused. Formatting erases all files on '+p['root']+'. EFI will be preserved.')
        password.grab_focus()
    swap.set_active(0)
    validate()
def refresh():
    global devices
    select.remove_all()
    devices=[]
    try:
        if live:devices=available()
        for p in devices:
            d=p['disk']
            part=next((v for v in d.get('children',[]) if v['path']==p['root']),d)
            title='Windows dual boot' if p['dual'] else 'Linux partition' if p['root'] else 'Blank disk setup'
            select.append_text(f"{title}    {target(p)}    {part['size']/2**30:.1f} GiB   {d.get('model') or ''}   EFI {p['efi']}")
        choose()
        status.set_text('Select a target or open the partition editor.' if live else 'Boot the live USB to install.')
    except (OSError,ValueError,subprocess.SubprocessError,KeyError):
        status.set_text('Unable to verify disks. Installation disabled.')
        devices=[]
    edit.set_sensitive(live)
    select.grab_focus()
def done_editor(ok):
    global busy
    busy=False
    body.set_sensitive(True)
    refresh()
    if not ok:status.set_text('Partition editor unavailable. Check for mounted drives.')
def editor(_):
    global busy
    busy=True
    body.set_sensitive(False)
    def run():
        ok=subprocess.run(['sudo','-n','/usr/local/sbin/sadique-deploy'],input=b'"partition"').returncode==0
        GLib.idle_add(done_editor,ok)
    threading.Thread(target=run,daemon=True).start()
def finish(ok):
    global busy
    busy=False
    body.set_sensitive(True)
    status.set_text('Installation complete. Shut down and remove the live USB before booting.' if ok else
                    'Installation failed. Do not boot the target. Inspect /var/log/sadique-install.log.')
    start.set_sensitive(False)
    for widget in (select,size,swap,fmt,check,edit,password,repeat):widget.set_sensitive(False)
def install(_):
    global busy
    if not start.get_sensitive():return
    plan=active()
    summary='Target: '+target(plan)+'\n'
    if not plan['root']:summary+='Create GPT and new boot partitions. Root MB: '+(size.get_text() or 'remaining space')
    else:summary+='Reuse EFI '+plan['efi']+(' and add Windows Boot Manager' if plan['dual'] else '')
    summary+='\n'+('FORMAT AS EXT4. All files on the target will be lost.' if fmt.get_active() else 'Use empty ext4 without formatting.')
    summary+='\nSwap: '+swap.get_active_text()+'\nBack up important files before continuing.'
    if not Path('/sys/firmware/efi').exists():summary+='\nBIOS boot code on '+plan['disk']['path']+' will change.'
    d=Gtk.MessageDialog(transient_for=win,modal=True,text=summary,buttons=Gtk.ButtonsType.CANCEL)
    accept=d.add_button('_Install now',Gtk.ResponseType.YES)
    accept.set_use_underline(True)
    d.set_default_response(Gtk.ResponseType.CANCEL)
    ok=d.run()==Gtk.ResponseType.YES
    d.destroy()
    if not ok:return
    busy=True
    req=[plan,password.get_text(),swap.get_active_id(),'format' if fmt.get_active() else 'reuse',int(size.get_text() or 0)]
    request=json.dumps(req).encode()
    password.set_text('')
    repeat.set_text('')
    body.set_sensitive(False)
    status.set_text('Installing SadiqueOS… Keep power and USB connected.')
    def worker():
        try:
            ok=subprocess.run(['sudo','-n','/usr/local/sbin/sadique-deploy'],input=request).returncode==0
        except OSError:ok=False
        GLib.idle_add(finish,ok)
    threading.Thread(target=worker,daemon=True).start()
select.connect('changed',choose)
for w in (password,repeat,check,size,swap):w.connect('changed',validate)
start.connect('clicked',install)
edit.connect('clicked',editor)
win.connect('delete-event',lambda *_:busy)
win.connect('destroy',Gtk.main_quit)
win.show_all()
refresh()
password.connect('activate',lambda *_:repeat.grab_focus())
repeat.connect('activate',lambda *_:check.grab_focus())
check.connect('activate',lambda *_:start.clicked() if start.get_sensitive() else None)
Gtk.main()
