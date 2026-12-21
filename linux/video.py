#!/usr/bin/python3
"""One mpv backend, one queue and transport for both music and video."""
import gi, sys, subprocess, tempfile, socket, json
from pathlib import Path
gi.require_version('Gtk','3.0')
gi.require_version('GdkX11','3.0')
from gi.repository import Gtk,Gdk,GdkX11,GLib
import midnight as ui
ui.install()
win=Gtk.Window(title='Sadique Player')
bounds=Gdk.Display.get_default().get_monitor(0).get_geometry()
win.set_default_size(min(1160,bounds.width-80),min(648,bounds.height-170))
win.set_position(Gtk.WindowPosition.CENTER)
head=Gtk.HeaderBar(title='Sadique Player',show_close_button=True)
head.set_decoration_layout(':minimize,maximize,close')
head.pack_start(ui.icon('logo',34))
win.set_titlebar(head)
area=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10,border_width=14)
win.add(area)
body=Gtk.Box(spacing=12)
area.pack_start(body,True,True,0)
stack=Gtk.Stack()
body.pack_start(stack,True,True,0)
brand=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=18,valign=Gtk.Align.CENTER)
brand.add(ui.icon('logo',132))
title=Gtk.Label(label='Sadique Player',name='heading',ellipsize=3)
brand.add(title)
details=Gtk.Label(label='Open audio or video files',name='muted')
brand.add(details)
stack.add_named(brand,'home')
surface=Gtk.DrawingArea()
stack.add_named(surface,'play')
queue=Gtk.ListBox()
side=Gtk.ScrolledWindow()
side.set_size_request(248,-1)
side.add(queue)
body.add(side)
timeline=Gtk.Box(spacing=12)
area.add(timeline)
elapsed=Gtk.Label(label='00:00')
total=Gtk.Label(label='00:00')
seek=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,0,100,1)
seek.set_draw_value(False)
timeline.add(elapsed)
timeline.pack_start(seek,True,True,0)
timeline.add(total)
controls=Gtk.Box(spacing=8)
area.add(controls)
tmp=tempfile.TemporaryDirectory()
ipc=tmp.name+'/mpv'
player=None
tracks=[]
index=0
full=False
def send(*args):
    if player is None:return
    try:
        with socket.socket(socket.AF_UNIX) as s:
            s.settimeout(.08)
            s.connect(ipc)
            s.sendall((json.dumps({'command':args})+'\n').encode())
            with s.makefile('rb') as stream:
                for line in stream:
                    msg=json.loads(line)
                    if 'error' in msg:return msg.get('data')
    except (OSError,ValueError):pass

def stop(*_):
    global player
    if player and player.poll() is None:
        player.terminate()
        try:player.wait(timeout=1)
        except subprocess.TimeoutExpired:
            player.kill()
            player.wait()
    player=None
    stack.set_visible_child_name('home')
    title.set_text('Sadique Player')
    details.set_text('Open audio or video files')
    seek.set_value(0)
    elapsed.set_text('00:00')
    total.set_text('00:00')
    pause.set_label('Play')

def play(i):
    global player,index
    if not 0<=i<len(tracks):return
    stop()
    index=i
    path=Path(tracks[i])
    queue.select_row(queue.get_row_at_index(i))
    title.set_text(path.stem)
    details.set_text(f'Now playing    ·    {i+1} / {len(tracks)}')
    head.set_subtitle(path.name[:65])
    stack.set_visible_child_name('play')
    surface.realize()
    xid=surface.get_window().get_xid()
    player=subprocess.Popen(['mpv','--no-config','--no-osc','--no-input-default-bindings',
        '--audio-display=no','--volume='+str(int(volume.get_value())),'--wid='+str(xid),
        '--input-ipc-server='+ipc,'--',str(path)])
    pause.set_label('Pause')

def enqueue(paths):
    first=len(tracks)
    for path in paths:
        tracks.append(path)
        queue.add(Gtk.Label(label=Path(path).name,xalign=0,margin=10,ellipsize=3,max_width_chars=24))
    queue.show_all()
    play(first)

def choose():
    dlg=Gtk.FileChooserDialog(title='Open audio or video',transient_for=win,action=Gtk.FileChooserAction.OPEN)
    dlg.set_select_multiple(True)
    dlg.add_buttons('Cancel',0,'Open',1)
    paths=dlg.get_filenames() if dlg.run()==1 else []
    dlg.destroy()
    if paths:enqueue(paths)

def fullscreen():
    global full
    full=not full
    side.set_visible(not full)
    if full:win.fullscreen()
    else:win.unfullscreen()

def clock(n):
    return '%02d:%02d'%divmod(int(n or 0),60)

def poll():
    if player is None:return True
    if player.poll() is not None:
        failed=player.returncode!=0
        stop()
        if failed:details.set_text('Playback failed. Check the file or audio device.')
        elif index+1<len(tracks):play(index+1)
        return True
    duration=send('get_property','duration')
    if duration:
        pos=send('get_property','time-pos') or 0
        seek.set_range(0,duration)
        seek.set_value(pos)
        elapsed.set_text(clock(pos))
        total.set_text(clock(duration))
        pause.set_label('Play' if send('get_property','pause') else 'Pause')
        video=send('get_property','vid')
        if video is not None:stack.set_visible_child_name('play' if isinstance(video,int) and video else 'home')
    return True

def add(name,action):
    btn=Gtk.Button(label=name)
    controls.add(btn)
    btn.connect('clicked',lambda _:action())
    return btn

def toggle():
    if player:send('cycle','pause')
    elif tracks:play(index)
    else:choose()
add('Open',choose)
add('Previous',lambda:play(index-1))
add('−10s',lambda:send('seek',-10))
pause=add('Play',toggle)
pause.set_name('save')
add('+10s',lambda:send('seek',10))
add('Next',lambda:play(index+1))
add('Stop',stop)
volume=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,0,100,1)
volume.set_value(75)
volume.set_draw_value(False)
volume.set_tooltip_text('Volume')
volume.set_size_request(90,-1)
volume.connect('value-changed',lambda s:send('set_property','volume',s.get_value()))
controls.pack_start(volume,True,True,0)
add('CC',lambda:send('cycle','sid'))
add('Audio',lambda:send('cycle','aid'))
add('Full screen',fullscreen)
seek.connect('change-value',lambda _,kind,n:bool(send('seek',n,'absolute')))
queue.connect('row-activated',lambda _,r:play(r.get_index()))
win.connect('key-press-event',lambda _,e:fullscreen() if full and e.keyval==Gdk.KEY_Escape else False)
win.connect('destroy',lambda *_:(stop(),Gtk.main_quit()))
win.show_all()
GLib.timeout_add(550,poll)
if len(sys.argv)>1:enqueue(sys.argv[1:])
Gtk.main()
