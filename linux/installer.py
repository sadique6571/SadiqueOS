#!/usr/bin/python3
import gi, subprocess, threading, json, os, time
from pathlib import Path
gi.require_version('Gtk','3.0')
from gi.repository import Gtk,Gdk,GLib,GdkPixbuf
import midnight as ui
from disks import available, swaps, valid_size
ui.install()
win=Gtk.Window(title='SadiqueOS Installer')
ui.round_edges(win)
win.set_default_size(min(1190,Gdk.Screen.width()-50),min(754,Gdk.Screen.height()-128))
# Demo window is 1164x695 on the 1672x941 canvas and its bottom edge stays
# above the dock strip (dock top is ~816 there), so the dock never covers it.
ui.place(win,.696,.80,.487)
scale=ui.ui_scale(Gdk.Screen.width(),Gdk.Screen.height())
def px(n):return ui.px(n,Gdk.Screen.width(),Gdk.Screen.height())
def ref_px(n):return ui.ref_px(n,Gdk.Screen.width(),Gdk.Screen.height())
win.set_decorated(False)
style=Gtk.CssProvider()
style.load_from_data((b'''
/* Halka glow + embossed glass, matching the demo: a soft rim light and a
   raised top edge instead of the stronger shared window glow. */
window {border:1px solid rgba(69,200,242,.55);border-top:1px solid rgba(127,244,255,.85);box-shadow:inset 0 1px 0 rgba(190,240,255,.35),inset 0 14px 26px rgba(69,200,242,.07),inset 0 -20px 30px rgba(0,8,36,.38),0 10px 28px rgba(0,8,36,.45),0 0 14px rgba(0,174,255,.12);}
#side {background:transparent;border:0;border-right:1px solid rgba(64,96,160,.55);border-radius:0;box-shadow:none;}
#side #rail, #side #selected, #side #done {font-size:1.19em;padding:0 14px;border-radius:15px;}
#side #rail {color:#c7d6f2;background:transparent;border:0;box-shadow:none;}
#side #done {color:#eef5ff;background:transparent;border:0;box-shadow:none;}
#side #selected {color:white;background:linear-gradient(100deg,rgba(0,140,200,.85),rgba(0,190,230,.75),rgba(18,220,245,.65));border:1px solid rgba(127,244,255,.65);box-shadow:inset 0 1px 0 rgba(220,252,255,.55),inset 0 -10px 16px rgba(0,70,140,.35),0 0 12px rgba(0,205,255,.22);}
#hero {font-size:2.39em;font-weight:500;}
#drive, #driveSelected {border-radius:17px;background:linear-gradient(115deg,rgba(30,56,110,.82),rgba(13,24,60,.88) 55%,rgba(20,40,92,.82));border:1px solid rgba(92,140,205,.55);color:white;padding:0;box-shadow:inset 0 1px 0 rgba(190,240,255,.32),inset 0 12px 20px rgba(90,170,255,.10),inset 0 -14px 22px rgba(0,10,40,.42),0 6px 16px rgba(0,8,36,.40),0 0 10px rgba(0,180,255,.07);}
#drive:hover {border-color:rgba(38,234,255,.85);box-shadow:inset 0 1px 0 rgba(210,250,255,.45),inset 0 12px 20px rgba(90,170,255,.14),inset 0 -14px 22px rgba(0,10,40,.42),0 6px 16px rgba(0,8,36,.40),0 0 14px rgba(0,205,255,.20);}
#driveSelected {border-color:rgba(38,234,255,.95);background:linear-gradient(115deg,rgba(16,84,140,.88),rgba(10,44,96,.90) 55%,rgba(14,70,130,.85));box-shadow:inset 0 1px 0 rgba(220,252,255,.50),inset 0 12px 20px rgba(90,210,255,.16),inset 0 -14px 22px rgba(0,10,40,.42),0 6px 16px rgba(0,8,36,.40),0 0 16px rgba(0,205,255,.28);}
#warning, #warningCompact {min-width:__WARN_W__px;background:linear-gradient(100deg,rgba(92,58,14,.72),rgba(40,30,20,.78) 60%,rgba(24,22,40,.82));border:1px solid rgba(240,170,40,.85);border-radius:15px;padding:0;color:white;box-shadow:inset 0 1px 0 rgba(255,220,150,.35),inset 0 -14px 22px rgba(40,18,0,.45),0 6px 16px rgba(0,8,36,.40),0 0 12px rgba(240,170,40,.14);}
#toolbox button {padding:0;color:white;border-radius:15px;background:linear-gradient(145deg,rgba(38,66,124,.85),rgba(14,28,72,.90));border:1px solid rgba(92,140,205,.55);box-shadow:inset 0 1px 0 rgba(190,240,255,.32),inset 0 -8px 14px rgba(0,10,40,.40),0 4px 12px rgba(0,8,36,.38),0 0 8px rgba(0,180,255,.08);}
#toolbox button:hover {border-color:rgba(38,234,255,.85);box-shadow:inset 0 1px 0 rgba(210,250,255,.45),inset 0 -8px 14px rgba(0,10,40,.40),0 0 12px rgba(0,205,255,.20);}
#navBack, #save {padding:0;font-size:1.05em;border-radius:15px;box-shadow:inset 0 1px 0 rgba(190,240,255,.32),inset 0 -10px 16px rgba(0,10,40,.40),0 5px 14px rgba(0,8,36,.40),0 0 9px rgba(0,180,255,.08);}
#navBack {background:linear-gradient(145deg,rgba(38,66,124,.85),rgba(14,28,72,.90));border:1px solid rgba(92,140,205,.55);color:white;}
#navBack:hover {border-color:rgba(38,234,255,.85);}
#save {background:linear-gradient(130deg,rgba(0,119,200,.92),rgba(0,169,221,.90),rgba(18,198,238,.88));border:1px solid rgba(127,244,255,.75);color:white;}
entry placeholder {color:#a9c2e8;opacity:1;}
separator {background:rgba(120,170,230,.38);min-width:1px;min-height:1px;}
#drive #heading, #driveSelected #heading {font-weight:500;}
#save:disabled, #navBack:disabled {background:linear-gradient(145deg,rgba(52,66,104,.55),rgba(30,40,72,.60));border-color:rgba(92,110,155,.45);color:#8d9cb8;box-shadow:inset 0 1px 0 rgba(190,220,255,.16),inset 0 -8px 14px rgba(0,10,40,.35);}
''').replace(b'__WARN_W__',str(ref_px(742)).encode()))
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),style,677)
frame=Gtk.Box(spacing=px(12),border_width=px(12))
win.add(frame)
rail=Gtk.Box(name='side',width_request=ref_px(334),orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(13))
brand=Gtk.Box(spacing=ref_px(10),margin_top=ref_px(20),margin_left=ref_px(16),margin_bottom=ref_px(30))
logo=ui.icon('logo',ref_px(54));logo.set_valign(Gtk.Align.CENTER);brand.add(logo)
brand_text=Gtk.Label(xalign=0,valign=Gtk.Align.CENTER)
brand_text.set_markup('<span size="x-large" weight="medium">SadiqueOS</span>\n<span foreground="#c7d6f2">Installer</span>')
brand.add(brand_text)
rail.add(brand)
stages=[]
step_names=['Welcome','Language','Disk','Account','Review','Install']
for index,name in enumerate(step_names):
    # Clear breathing room between the radio-style step marker and the
    # label/pill, so the list never looks stuck to the marker.
    row=Gtk.Box(spacing=ref_px(14),margin_left=ref_px(24),margin_right=ref_px(22))
    row.set_size_request(-1,ref_px(58))
    marker=Gtk.DrawingArea()
    marker.set_size_request(ref_px(36),-1)
    marker.state='todo'
    def draw_step(widget,cr,index=index):
        width,height=widget.get_allocated_width(),widget.get_allocated_height()
        cx,cy=width/2,height/2
        radius=ref_px(16)
        # Demo markers: done = cyan ring + check, current = cyan ring with a
        # filled centre, todo = thin muted ring; a faint line joins them.
        cr.set_line_width(max(1.5,ref_px(2)))
        cr.set_source_rgba(.30,.55,.85,.55)
        if index:
            cr.move_to(cx,-ref_px(13));cr.line_to(cx,cy-radius);cr.stroke()
        if index<len(step_names)-1:
            cr.move_to(cx,cy+radius);cr.line_to(cx,height+ref_px(13));cr.stroke()
        if widget.state=='done':
            cr.set_source_rgba(0,.85,.97,.16)
            cr.arc(cx,cy,radius+ref_px(3),0,6.2832);cr.fill()
            cr.set_source_rgb(0,.85,.97)
            cr.arc(cx,cy,radius,0,6.2832);cr.stroke()
            cr.set_line_width(max(2,ref_px(3)));cr.set_line_cap(1);cr.set_line_join(1)
            cr.move_to(cx-ref_px(7),cy);cr.line_to(cx-ref_px(2),cy+ref_px(5));cr.line_to(cx+ref_px(8),cy-ref_px(6));cr.stroke()
        elif widget.state=='current':
            cr.set_source_rgba(0,.85,.97,.20)
            cr.arc(cx,cy,radius+ref_px(4),0,6.2832);cr.fill()
            cr.set_source_rgb(0,.88,.98)
            cr.arc(cx,cy,radius,0,6.2832);cr.stroke()
            cr.arc(cx,cy,ref_px(9),0,6.2832);cr.fill()
        else:
            cr.set_source_rgba(.55,.68,.92,.80)
            cr.arc(cx,cy,radius,0,6.2832);cr.stroke()
        return False
    marker.connect('draw',draw_step)
    row.add(marker)
    # The highlight pill starts beside the marker, as in the demo, instead
    # of painting the whole row including the marker.
    pill=Gtk.Box(name='rail')
    step=Gtk.Label(label=name,xalign=0,valign=Gtk.Align.CENTER,margin_left=ref_px(18))
    pill.pack_start(step,True,True,0)
    row.pack_start(pill,True,True,0)
    stages.append((pill,marker,name))
    rail.add(row)
frame.add(rail)
body=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,border_width=px(12),spacing=px(12))
frame.pack_start(body,True,True,0)
heading=Gtk.Label(name='hero',xalign=0)
caption=Gtk.Box(spacing=px(7),margin_top=ref_px(18),margin_bottom=ref_px(16))
drag=Gtk.EventBox(visible_window=False)
drag.add(heading)
def move(_,event):
    if event.button!=1:return False
    win.begin_move_drag(event.button,int(event.x_root),int(event.y_root),event.time)
    return True
drag.connect('button-press-event',move)
caption.pack_start(drag,True,True,0)
# No close button in the demo; the live installer is left via Back or by
# shutting down, which also avoids an accidental exit mid-install.
body.add(caption)
stack=Gtk.Stack()
stack.set_homogeneous(False)
body.pack_start(stack,True,True,0)
pages=[]
for n in range(4):
    page=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(12),border_width=px(3))
    pages.append(page)
    sc=Gtk.ScrolledWindow()
    sc.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
    sc.add(page)
    stack.add_named(sc,str(n))
disk,account,review,copy=pages
# The live image starts at Disk with its region and keyboard already set.
for index,rows in [(-2,['SadiqueOS   ·   64-bit','Connect the computer to power and back up your files.','Review the target and type its name before installation.']),
                   (-1,['English (United States)','US keyboard','Pakistan    ·    Asia/Karachi','Change the keyboard in Settings after sign-in.'])]:
    intro=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(12))
    for value in rows:intro.add(Gtk.Label(label=value,name='card',xalign=0,wrap=True))
    stack.add_named(intro,str(index))
# A single selection model drives both keyboard and pointer navigation.
select=Gtk.ComboBoxText()
drives=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(13))
disk.add(drives)
options=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(9))
options.set_no_show_all(True)
disk.add(options)
# One compact row, so selecting a drive never pushes the warning off-screen.
row=Gtk.Box(spacing=ref_px(14))
options.add(row)
size=Gtk.Entry(placeholder_text='Root size MB (empty = all)',width_chars=20,max_length=9)
size.set_input_purpose(Gtk.InputPurpose.DIGITS)
row.pack_start(size,True,True,0)
fmt=Gtk.CheckButton(label='Format ext4')
row.add(fmt)
row.add(Gtk.Label(label='Swap'))
swap=Gtk.ComboBoxText()
row.pack_start(swap,True,True,0)
warning=Gtk.Box(name='warning',spacing=ref_px(22),margin_top=ref_px(19))
warning.set_size_request(-1,ref_px(105));warning.set_hexpand(True)
# Demo warning mark: an amber outline triangle with a centred bang, drawn
# vectorially so it stays exact at every resolution.
warn_icon=Gtk.DrawingArea()
warn_icon.set_size_request(ref_px(58),ref_px(58));warn_icon.set_valign(Gtk.Align.CENTER)
warn_icon.set_halign(Gtk.Align.CENTER);warn_icon.set_margin_left(ref_px(24))
def draw_warning(widget,cr):
    width,height=widget.get_allocated_width(),widget.get_allocated_height()
    cx,top=width/2,ref_px(4)
    cr.set_source_rgba(1,.72,.12,.18)
    cr.move_to(cx,top-ref_px(3));cr.line_to(width-ref_px(1),height-ref_px(1));cr.line_to(ref_px(1),height-ref_px(1));cr.close_path();cr.fill()
    cr.set_source_rgb(1,.74,.14);cr.set_line_width(max(2,ref_px(3)));cr.set_line_join(1);cr.set_line_cap(1)
    cr.move_to(cx,top);cr.line_to(width-ref_px(4),height-ref_px(5));cr.line_to(ref_px(4),height-ref_px(5));cr.close_path();cr.stroke()
    cr.move_to(cx,ref_px(24));cr.line_to(cx,ref_px(39));cr.stroke()
    cr.arc(cx,ref_px(47),max(2,ref_px(2)),0,6.2832);cr.fill()
    return False
warn_icon.connect('draw',draw_warning)
warning.add(warn_icon)
warn_divider=Gtk.Separator(orientation=Gtk.Orientation.VERTICAL,margin_top=ref_px(18),margin_bottom=ref_px(18));warning.add(warn_divider)
warn_text=Gtk.Label(xalign=0,wrap=True,valign=Gtk.Align.CENTER,margin_right=ref_px(24))
warn_text.set_markup('<span foreground="#ffc233" weight="bold" size="large">Back up your files before installing.</span>\n<span foreground="#f2f6ff">No changes have been made.</span>')
warning.add(warn_text)
disk.add(warning)
tools=Gtk.Box(spacing=ref_px(10),name='toolbox')
# Square glass buttons with centred glyphs; the long label lives in the
# tooltip and accessible name so the nav row stays like the demo.
edit=Gtk.Button(tooltip_text='Manual partitioning');edit.set_size_request(ref_px(58),ref_px(58));edit.set_valign(Gtk.Align.CENTER)
edit_icon=ui.drive_image(ref_px(36));edit_icon.set_halign(Gtk.Align.CENTER);edit_icon.set_valign(Gtk.Align.CENTER);edit.add(edit_icon)
edit.get_accessible().set_name('Manual partitioning')
tools.add(edit)
rescan=Gtk.Button(tooltip_text='Refresh drives');rescan.set_size_request(ref_px(58),ref_px(58));rescan.set_valign(Gtk.Align.CENTER)
refresh_icon=ui.symbol('view-refresh',ref_px(22));refresh_icon.set_halign(Gtk.Align.CENTER);refresh_icon.set_valign(Gtk.Align.CENTER);rescan.add(refresh_icon)
rescan.get_accessible().set_name('Refresh drives')
tools.add(rescan)
tools.set_no_show_all(True)
edit.show_all()
rescan.show_all()
account.add(ui.icon('logo',88))
account.add(Gtk.Label(label='Sadique',name='heading'))
account.add(Gtk.Label(label='English (US)   ·   Asia/Karachi   ·   64-bit',name='muted'))
password=Gtk.Entry(visibility=False,placeholder_text='New password (at least 10 characters)')
repeat=Gtk.Entry(visibility=False,placeholder_text='Confirm password')
for field in (password,repeat):
    field.set_input_purpose(Gtk.InputPurpose.PASSWORD)
    account.add(field)
details=Gtk.Label(name='card',xalign=0,wrap=True,max_width_chars=62)
review.add(details)
review.add(Gtk.Label(label='Back up important files. Verify the device path before continuing.',xalign=0,name='warning',wrap=True))
backup_check=Gtk.CheckButton(label='I have _backed up important files from this drive (or there is nothing on it to keep).')
backup_check.set_use_underline(True)
backup_check.set_active(False)
review.add(backup_check)
check=Gtk.Entry(placeholder_text='Choose a target first')
review.add(check)
copy.add(ui.icon('logo',120))
progress=Gtk.ProgressBar(show_text=True)
copy.add(progress)
elapsed=Gtk.Label(name='muted')
copy.add(elapsed)
status=Gtk.Label(xalign=0,wrap=True,max_width_chars=76)
body.add(status)
nav=Gtk.Box(spacing=px(12))
nav.pack_start(tools,False,False,0)
back=Gtk.Button(name='navBack',label='←    Back')
nav.pack_end(Gtk.Label(),False,False,0)
start=Gtk.Button(name='save',label='_Review installation')
start.set_use_underline(True)
forward=Gtk.Button(name='save',label='Next    →')
for b in (start,forward,back):
    b.set_size_request(ref_px(194),ref_px(65))
    b.set_no_show_all(True)
    nav.pack_end(b,False,False,0)
body.add(nav)
busy=False
page_index=0
cards=[]
def stage(n):
    global page_index
    page_index=n
    for i,(row,marker,title) in enumerate(stages,-2):
        marker.state='done' if i<n else 'current' if i==n else 'todo'
        marker.queue_draw()
        row.set_name('selected' if i==n else 'done' if i<n else 'rail')
    # Disk page keeps the demo's clean spacing: guidance text stays in the
    # status label for tests/screen readers but only errors are shown.
    status.set_visible(n>0)
    if n<0:
        heading.set_text('Welcome to SadiqueOS' if n==-2 else 'Language and region')
        stack.set_visible_child_name(str(n))
        tools.hide()
        back.set_visible(n==-1)
        start.hide()
        forward.show()
        forward.set_sensitive(True)
        forward.grab_focus()
        return
    heading.set_text(['Choose a drive.','Set your password','Review installation','Installing SadiqueOS'][n])
    stack.set_visible_child_name(str(n))
    tools.set_visible(n==0)
    back.set_visible(-2<n<3)
    start.set_visible(n==2)
    forward.set_visible(n<2)
    if n<3:
        validate()
        if n==1:password.grab_focus()
        if n==2:
            p=active()
            boot='Preserve EFI  '+p['efi'] if p['root'] else 'Create GPT, BIOS and EFI partitions'
            root=(size.get_text()+' MB' if size.get_text() else 'All remaining space') if not p['root'] else p['root']
            drive=p['disk']
            model=(drive.get('model') or 'Unknown model').strip()
            details.set_text('Drive    '+drive['path']+'    ·    '+model+'    ·    '+f"{drive['size']/2**30:.1f} GiB"+'\nTarget    '+target(p)+'\n\n'+boot+('\nAdd Windows Boot Manager' if p['dual'] else '')+
                '\nLinux root    '+root+'\n'+('Format as ext4 and erase the target' if fmt.get_active() else 'Reuse empty ext4 without formatting')+
                '\nSwap    '+swap.get_active_text()+'\nAccount    sadique   ·   Asia/Karachi')
            check.grab_focus()
def advance(*_):
    if busy or not forward.get_sensitive():return
    if page_index<0:stage(page_index+1)
    elif page_index==0:stage(1)
    elif page_index==1:stage(2)
def previous(*_):
    if busy or page_index not in (-1,0,1,2):return
    check.set_text('')
    backup_check.set_active(False)
    stage(page_index-1)
def navigate(_,event):
    if busy:return False
    if event.keyval==Gdk.KEY_Escape and page_index in (-1,0,1,2):
        previous()
        return True
    if page_index==0 and event.keyval==Gdk.KEY_Down and select.get_active()<0 and devices:
        select.set_active(0)
        return True
    if event.state & Gdk.ModifierType.MOD1_MASK and event.keyval==Gdk.KEY_n:
        advance()
        return True
    return False
win.connect('key-press-event',navigate)
forward.connect('clicked',advance)
back.connect('clicked',previous)
rescan.connect('clicked',lambda *_:refresh())
devices=[]
live=Path('/cdrom/casper/filesystem.squashfs').is_file()
def active():
    i=select.get_active()
    return devices[i] if 0<=i<len(devices) else None
def target(plan):
    return plan['root'] or plan['disk']['path']
def validate(*_):
    if busy:return
    p=active()
    mb=size.get_text()
    size_ok=not mb or (mb.isascii() and mb.isdigit() and len(mb)<10 and
        p and int(mb)>0 and valid_size(p,int(mb)))
    ready=bool(p and size_ok and swap.get_active_id())
    pwd=password.get_text()
    credentials=bool(len(pwd)>=10 and pwd==repeat.get_text() and not any(c in pwd for c in ':\n\r'))
    if page_index==0:
        # Only a real error breaks the demo spacing on the disk page.
        status.set_visible(bool(p and not size_ok))
    if page_index==0 and p:
        if not size_ok:status.set_text('Enter 16000 to '+str((p['disk']['size']-550000000)//1000000)+' MB.')
        elif not p['root']:status.set_text('Create GPT and ext4. Leave size empty to use all remaining space.')
        elif p['dual']:status.set_text('Windows dual boot   ·   Keep '+p['efi']+'   ·   Linux root '+p['root'])
        else:status.set_text('Only empty ext4 can be reused. Formatting erases the selected Linux partition.')
    if page_index==1:
        status.set_text('Passwords match.' if credentials else 'Use at least 10 characters without a colon. Enter the same password twice.')
    if page_index==2 and p:status.set_text('Confirm your backup, then type INSTALL '+target(p)+' exactly to continue.')
    forward.set_sensitive(ready and (page_index==0 or credentials))
    start.set_sensitive(bool(ready and credentials and backup_check.get_active() and check.get_text()=='INSTALL '+target(p)))
def drive_size(n):
    # Demo units: 256 GB, 1 TB (whole numbers, no decimal noise).
    if n>=2**40:
        value=n/2**40
        return f"{value:.0f} TB" if abs(value-round(value))<.05 else f"{value:.1f} TB"
    return f"{round(n/2**30)} GB"
def drive_card(i,p,title,part):
    card=Gtk.Button(name='drive')
    card.set_size_request(ref_px(742),ref_px(125))
    model=(p['disk'].get('model') or '').strip()
    card.get_accessible().set_name((model or title)+' '+target(p)+' '+drive_size(part['size']))
    line=Gtk.Box(spacing=ref_px(26),border_width=ref_px(26))
    kind='drive-hdd' if 'HDD' in model.upper() else 'drive'
    drive_icon=ui.drive_image(ref_px(112),kind);drive_icon.set_valign(Gtk.Align.CENTER);line.add(drive_icon)
    line.add(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
    col=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(5),valign=Gtk.Align.CENTER)
    col.add(Gtk.Label(label=model or title,name='heading',xalign=0,wrap=True))
    detail=drive_size(part['size'])+'    ·    '+target(p)
    if model:detail+='    ·    '+title
    if p['efi']:detail+='    ·    EFI '+p['efi']
    col.add(Gtk.Label(label=detail,xalign=0,name='muted',wrap=True))
    line.pack_start(col,True,True,0)
    # Square radio allocation with the circle drawn at its exact centre;
    # selected gets a filled centre and a halka cyan glow, like the demo.
    dot=Gtk.DrawingArea()
    dot.set_size_request(ref_px(42),ref_px(42))
    dot.set_valign(Gtk.Align.CENTER);dot.set_halign(Gtk.Align.CENTER)
    dot.selected=False
    def draw_radio(widget,cr):
        width,height=widget.get_allocated_width(),widget.get_allocated_height()
        cx,cy,radius=width/2,height/2,ref_px(15)
        if widget.selected:
            cr.set_source_rgba(0,.85,.97,.18)
            cr.arc(cx,cy,radius+ref_px(5),0,6.2832);cr.fill()
            cr.set_source_rgb(0,.88,.98);cr.set_line_width(max(2,ref_px(2)))
            cr.arc(cx,cy,radius,0,6.2832);cr.stroke()
            cr.arc(cx,cy,ref_px(7),0,6.2832);cr.fill()
        else:
            cr.set_source_rgba(.92,.96,1,.90);cr.set_line_width(max(1.5,ref_px(2)))
            cr.arc(cx,cy,radius,0,6.2832);cr.stroke()
        return False
    dot.connect('draw',draw_radio)
    line.add(dot)
    card.add(line)
    card.connect('clicked',lambda *_:select.set_active(i))
    cards.append((card,dot))
    drives.add(card)
    card.show_all()
def choose(*_):
    p=active()
    check.set_text('')
    backup_check.set_active(False)
    for i,(card,dot) in enumerate(cards):
        selected=i==select.get_active()
        card.set_name('driveSelected' if selected else 'drive')
        dot.selected=selected
        dot.queue_draw()
    options.set_no_show_all(False)
    options.show_all()
    options.set_visible(bool(p))
    warning.set_name('warningCompact' if p else 'warning')
    warning.set_size_request(ref_px(742),ref_px(64) if p else ref_px(105))
    warning.set_margin_top(ref_px(10) if p else ref_px(19))
    options.set_no_show_all(True)
    size.set_text('')
    size.set_sensitive(bool(p and not p['root']))
    fmt.set_active(bool(p and not p['root']))
    fmt.set_sensitive(bool(p and p['root']))
    swap.remove_all()
    swap.append('0','No swap')
    for n in ('2','4','8'):swap.append(n,n+' GiB swap file')
    if p:
        if p['root']:
            root=next(v for v in p['disk']['children'] if v['path']==p['root'])
            required=root.get('fstype')!='ext4'
            fmt.set_active(required)
            fmt.set_sensitive(not required)
        for path in swaps(p):swap.append(path,'Existing swap '+path)
        check.set_placeholder_text('Type INSTALL '+target(p)+' to confirm')
        status.set_text('New GPT, boot partitions and ext4 root. Minimum 16000 MB.' if not p['root'] else
                        'Only empty ext4 can be reused. Formatting erases all files on '+p['root']+'. EFI will be preserved.')
    size.set_visible(not p or not p['root'])
    swap.set_active(0)
    validate()
    if p:(swap if p['root'] else size).grab_focus()
    else:status.set_text('Select a target or open the partition editor.' if devices else 'No drive selected.')
def refresh():
    global devices
    for c in drives.get_children():drives.remove(c)
    cards.clear()
    select.remove_all()
    devices=[]
    try:
        if live:devices=available()
        for p in devices:
            d=p['disk']
            part=next((v for v in d.get('children',[]) if v['path']==p['root']),d)
            title='Windows dual boot' if p['dual'] else 'Linux partition' if p['root'] else 'Blank disk setup'
            drive_card(len(cards),p,title,part)
            select.append_text(f"{title}    {target(p)}    {part['size']/2**30:.1f} GiB   {d.get('model') or ''}   EFI {p['efi']}")
        choose()
        if not live:status.set_text('Boot the live USB to install.')
        elif devices:status.set_text('Select a target or open the partition editor.')
        else:
            layout=subprocess.run(['lsblk','-nlo','NAME,FSTYPE,MOUNTPOINTS'],capture_output=True,text=True).stdout
            summary='   '.join(' '.join(l.split()) for l in layout.splitlines() if l.startswith(('sd','nvme','vd')))
            status.set_text('No eligible target. Check partition types and mounted volumes. '+summary[:165])
    except (OSError,ValueError,subprocess.SubprocessError,KeyError):
        devices=[]
        for c in drives.get_children():c.destroy()
        cards.clear()
        select.remove_all()
        choose()
        status.set_text('Unable to verify disks. Installation disabled.')
    stage(0)
    if not live or not devices:status.set_visible(True)
    edit.set_sensitive(live)
    rescan.set_sensitive(live)
def done_editor(ok):
    global busy
    busy=False
    body.set_sensitive(True)
    refresh()
    if not ok:
        status.set_text('Partition editor unavailable. Check for mounted drives.')
        status.set_visible(True)
def editor(_):
    global busy
    busy=True
    body.set_sensitive(False)
    def run():
        ok=subprocess.run(['sudo','-n','/usr/local/sbin/sadique-deploy'],input=b'"partition"').returncode==0
        GLib.idle_add(done_editor,ok)
    threading.Thread(target=run,daemon=True).start()
def finish(ok,reason=''):
    global busy
    busy=False
    body.set_sensitive(True)
    heading.set_text('Installation complete' if ok else 'Installation failed')
    progress.set_text('Complete' if ok else 'Stopped')
    if ok:progress.set_fraction(1)
    status.set_text('Installation complete. Shut down and remove the live USB before booting.' if ok else
                    'Installation failed. '+reason+' Do not boot the target. Inspect /var/log/sadique-install.log.')
    start.set_label('Restart now' if ok else 'Try again');start.set_sensitive(True)
    for widget in (select,size,swap,fmt,check,backup_check,edit,password,repeat):widget.set_sensitive(False)
def install(_):
    global busy
    if start.get_label()=='Restart now':
        subprocess.Popen(['systemctl','reboot']);return
    if start.get_label()=='Try again':
        start.set_label('Install now');stage(0);return
    if busy or page_index!=2 or not live or not start.get_sensitive() or not backup_check.get_active():return
    plan=active()
    drive=plan['disk']
    model=(drive.get('model') or 'Unknown model').strip()
    part=next((v for v in drive.get('children',[]) if v['path']==plan['root']),drive)
    summary=('Wrong-drive check — read this before continuing.\n\n'
             'Drive: '+drive['path']+'  ('+model+', '+f"{drive['size']/2**30:.1f} GiB"+')\n'
             'Target: '+target(plan)+'  ('+f"{part['size']/2**30:.1f} GiB"+')\n'
             'If this is not the drive you meant, cancel now. '
             'Installing on the wrong drive will destroy the data on it.\n'
             'Backup: you confirmed important files are backed up.\n\n')
    if not plan['root']:summary+='Create GPT and new boot partitions. Root MB: '+(size.get_text() or 'remaining space')
    else:summary+='Reuse EFI '+plan['efi']+(' and add Windows Boot Manager' if plan['dual'] else '')
    summary+='\n'+('FORMAT AS EXT4. All files on the target will be lost.' if fmt.get_active() else 'Use empty ext4 without formatting.')
    summary+='\nSwap: '+swap.get_active_text()
    if not Path('/sys/firmware/efi').exists():summary+='\nBIOS boot code on '+drive['path']+' will change.'
    d=Gtk.MessageDialog(transient_for=win,modal=True,text=summary,buttons=Gtk.ButtonsType.CANCEL)
    accept=d.add_button('_Install on '+drive['path'],Gtk.ResponseType.YES)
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
    stage(3)
    started=time.monotonic()
    def clock():
        seconds=round(time.monotonic()-started)
        elapsed.set_text('Elapsed    %02d:%02d'%divmod(seconds,60))
        return busy
    GLib.timeout_add_seconds(1,clock)
    progress.show()
    status.set_text('Installing SadiqueOS… Keep power and USB connected.')
    def update(n,caption):
        progress.set_fraction(n/6)
        progress.set_text(f'{n} / 6     {caption}')
        return False
    def worker():
        reason=''
        try:
            with subprocess.Popen(['sudo','-n','/usr/local/sbin/sadique-deploy'],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
                proc.stdin.write(request)
                proc.stdin.close()
                for line in proc.stdout:
                    if line.startswith(b'FAIL '):reason=line[5:].decode().strip()
                    if line.startswith(b'STAGE '):
                        _,n,caption=line.decode().strip().split(' ',2)
                        GLib.idle_add(update,int(n),caption)
                ok=proc.wait()==0
        except OSError:ok=False
        GLib.idle_add(finish,ok,reason)
    threading.Thread(target=worker,daemon=True).start()
select.connect('changed',choose)
for w in (password,repeat,check,size,swap):w.connect('changed',validate)
backup_check.connect('toggled',validate)
start.connect('clicked',install)
edit.connect('clicked',editor)
win.connect('delete-event',lambda *_:busy)
win.connect('destroy',Gtk.main_quit)
ui.install_transitions(win)
win.show_all()
refresh()
size.connect('activate',advance)
password.connect('activate',lambda *_:repeat.grab_focus())
repeat.connect('activate',advance)
check.connect('activate',lambda *_:start.clicked() if start.get_sensitive() else None)
Gtk.main()
