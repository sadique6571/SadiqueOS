#!/usr/bin/python3
"""One mpv backend, one queue and transport for both music and video."""
import gi, sys, subprocess, tempfile, socket, json, threading, queue as fifo
from pathlib import Path
gi.require_version('Gtk','3.0')
gi.require_version('GdkX11','3.0')
from gi.repository import Gtk,Gdk,GdkX11,GLib,GdkPixbuf
import midnight as ui
ui.install()
win=Gtk.Window(title='Sadique Player')
bounds=Gdk.Display.get_default().get_monitor(0).get_geometry()
def px(n):return ui.px(n,bounds.width,bounds.height)
def ref_px(n):return ui.ref_px(n,bounds.width,bounds.height)
win.set_default_size(min(1160,bounds.width-80),min(648,bounds.height-170))
ui.place(win,.779,.647,.449,header=74)
ui.round_edges(win)
head=Gtk.HeaderBar(title='Sadique Player',show_close_button=True)
ui.window_controls(head,win)
head.set_size_request(-1,round(bounds.height*.077))
head.pack_start(ui.icon('logo',round(bounds.height*.049)))
music_title=Gtk.Label(label='Music',name='caption')
music_title.set_no_show_all(True)
head.pack_start(music_title)
music_menu=Gtk.MenuButton(tooltip_text='Open, volume and more')
music_menu.add(ui.symbol('open-menu',22))
head.pack_end(music_menu)
music_menu.get_child().show()
music_menu.set_no_show_all(True)
music_tools=Gtk.Popover.new(music_menu)
more=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(8),border_width=px(10))
music_tools.add(more)
music_menu.set_popover(music_tools)
area=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(10),border_width=px(8) if bounds.width<900 else 14)
win.add(area)
ui.integrate_header(win,head)
body=Gtk.Box(spacing=px(8) if bounds.width<900 else 12)
overlay=Gtk.Overlay()
overlay.add(body)
area.pack_start(overlay,True,True,0)
footer=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(4))
area.add(footer)
caption=Gtk.Box(name='movieCaption',spacing=ref_px(18),margin=ref_px(28),halign=Gtk.Align.START,valign=Gtk.Align.START)
back=Gtk.Button(tooltip_text='Exit full screen')
back.set_name('movieBack')
back.add(ui.symbol('go-previous',ref_px(30)))
back.connect('clicked',lambda _:fullscreen())
caption.add(back)
caption.add(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
caption.add(ui.icon('logo',ref_px(44)))
movie=Gtk.Label(name="movieTitle",xalign=0,ellipsize=3,max_width_chars=42)
caption.add(movie)
caption.show_all()
caption.set_no_show_all(True)
caption.hide()
overlay.add_overlay(caption)
stack=Gtk.Stack()
body.pack_start(stack,True,True,0)
brand=Gtk.Box(spacing=round(bounds.width*.017),valign=Gtk.Align.CENTER,border_width=px(10))
art=ui.icon('logo',round(bounds.width*.165))
art.set_name('cover')
brand.add(art)
info=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=round(bounds.height*.018),valign=Gtk.Align.CENTER)
info.add(Gtk.Label(label='Now Playing',name='muted',xalign=0))
brand.pack_start(info,True,True,0)
title=Gtk.Label(label='Sadique Player',name='hero',xalign=0,ellipsize=3)
info.add(title)
details=Gtk.Label(label='Open audio or video files',name='muted')
details.set_xalign(0)
details.set_ellipsize(3)
info.add(details)
waveform=Gtk.DrawingArea()
waveform.set_size_request(-1,round(bounds.height*.072))
waveform.set_no_show_all(True)
info.add(waveform)
peaks=[]
def plot_wave(widget,cr):
    import cairo
    if not peaks:return
    w,h=widget.get_allocated_width(),widget.get_allocated_height()
    gradient=cairo.LinearGradient(0,0,w,0)
    for i,color in enumerate(((0,.96,1),(.18,.47,1),(.9,.04,1))):
        gradient.add_color_stop_rgb(i/2,*color)
    cr.set_source(gradient)
    step=w/len(peaks)
    cr.set_line_width(step*.53)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    for i,value in enumerate(peaks):
        x=step*(i+.5)
        half=h*(.025+.44*value)
        cr.move_to(x,h*.5-half)
        cr.line_to(x,h*.5+half)
    cr.stroke()
waveform.connect('draw',plot_wave)
analysis=None
def sample_music(owner,path):
    # A bounded mono decode on a low-priority worker, never on the GTK or playback thread.
    global analysis
    import array
    try:
        job=subprocess.Popen(['nice','-n','15','ffmpeg','-nostdin','-loglevel','error',
            '-protocol_whitelist','file,pipe','-threads','1','-i',str(path),'-vn','-sn',
            '-t','600','-ac','1','-ar','4000','-f','s16le','pipe:1'],stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL)
        if owner is not player:job.terminate()
        analysis=job
        try:pcm=job.communicate(timeout=10)[0]
        except subprocess.TimeoutExpired:
            job.kill()
            job.communicate()
            return
        finally:
            if analysis is job:analysis=None
        if job.returncode or owner is not player or len(pcm)<192:return
        samples=array.array('h',pcm)
        stride=len(samples)//96
        levels=[max(map(abs,samples[i*stride:(i+1)*stride])) for i in range(96)]
        maximum=max(1,max(levels))
        def ready():
            if owner is player:
                peaks[:]=[v/maximum for v in levels]
                waveform.queue_draw()
            return False
        GLib.idle_add(ready)
    except OSError:pass
stack.add_named(brand,'home')
surface=Gtk.DrawingArea()
stack.add_named(surface,'play')
queue=Gtk.ListBox()
side=Gtk.ScrolledWindow()
side.set_size_request(round(bounds.width*(.17 if bounds.width<900 else .196)),-1)
side.add(queue)
playlist=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,name='queue',spacing=px(14),margin=px(4) if bounds.width<900 else 8)
playlist_style=Gtk.CssProvider()
playlist_style.load_from_data(b'''
#queue {padding:16px;border-left:1px solid #405387;}
#queue list {background:transparent;}
#queue list row {margin-bottom:10px;border-radius:15px;}
#queue list row:selected {background:#0e5390;}
#queue #card {padding:10px;}
#cover {padding:5px;border-radius:17px;border:1px solid #4574a9;}
#movieTitle {font-size:1.6em;}
#movieCaption {background:transparent;border:0;box-shadow:none;} #movieBack {min-width:70px;min-height:64px;border-radius:16px;background:rgba(8,20,48,.72);border:1px solid #4d7cae;} #movieTitle {font-size:1.55em;font-weight:500;} #fullscreenBar {padding:12px 20px;border-radius:28px;border:1px solid #6096bc;background:linear-gradient(140deg,rgba(12,29,57,.91),rgba(9,15,35,.78));}
#fullscreenBar button {background:transparent;border:0;padding:0;min-width:48px;min-height:48px;border-radius:50%;}
#fullscreenBar #play {min-width:68px;min-height:68px;background:radial-gradient(circle at 35% 30%,#65f2ff,#00b7e8 48%,#0077d8);border:1px solid #7ff4ff;border-radius:50%;box-shadow:0 0 18px rgba(0,205,255,.55);}
''')
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),playlist_style,674)
playlist.add(Gtk.Label(label='Up Next',name='heading',xalign=0))
playlist.pack_start(side,True,True,0)
body.add(playlist)
timeline=Gtk.Box(spacing=px(12))
footer.add(timeline)
elapsed=Gtk.Label(label='00:00')
total=Gtk.Label(label='00:00')
seek=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,0,100,1)
seek.set_draw_value(False)
timeline.add(elapsed)
timeline.pack_start(seek,True,True,0)
total.set_no_show_all(True)
total.hide()
controls=Gtk.Box(spacing=px(7),name='transport')
footer.add(controls)
tmp=tempfile.TemporaryDirectory()
ipc=tmp.name+'/mpv'
player=None
tracks=[]
index=0
full=False
commands=fifo.Queue(maxsize=64)
def send(*args):
    if player is None:return
    try:commands.put_nowait((player,args))
    except fifo.Full:pass

def cover():
    from gi.repository import GdkPixbuf
    if not tracks:return
    path=Path(tracks[index])
    size=round(bounds.width*.209)
    for candidate in (path.with_suffix('.jpg'),path.parent/'cover.jpg',path.parent/'folder.jpg',path.parent/'cover.png'):
        if candidate.is_file():
            try:
                image=GdkPixbuf.Pixbuf.new_from_file_at_scale(str(candidate),size*3,size*3,True)
                w,h=image.get_width(),image.get_height()
                side=min(w,h)
                square=image.new_subpixbuf((w-side)//2,(h-side)//2,side,side)
                art.set_from_pixbuf(square.scale_simple(size,size,GdkPixbuf.InterpType.BILINEAR))
                return
            except GLib.Error:pass
    art.set_from_pixbuf(ui.pix('audio',size))
def update(proc,prop,value):
    if proc is not player or player is None:return False
    if prop=='duration' and value:
        seek.set_range(0,value)
        total.set_text(clock(value))
        elapsed.set_text(clock(seek.get_value())+' / '+clock(value))
    elif prop=='time-pos' and value is not None:
        seek.set_value(value)
        elapsed.set_text(clock(value)+' / '+total.get_text())
    elif prop=='pause':
        transport(not value)
    elif prop=='vid':
        video=type(value) is int and value>0
        stack.set_visible_child_name('play' if video else 'home')
        if not video:
            cover()
            if not music_mode:
                music_layout(True)
                threading.Thread(target=sample_music,args=(proc,Path(tracks[index]).resolve()),daemon=True).start()
        elif music_mode:music_layout(False)
    elif prop=='metadata' and isinstance(value,dict):
        tags={k.lower():v for k,v in value.items()}
        if tags.get('title'):title.set_text(str(tags['title']))
        if tags.get('artist'):details.set_text(str(tags['artist'])[:64])
    return False

def observe(proc,path):
    import time
    with socket.socket(socket.AF_UNIX) as sock:
        for _ in range(200):
            if proc is not player or proc.poll() is not None:return
            try:sock.connect(path);break
            except OSError:time.sleep(.03)
        else:return
        def issue(args,request=0):
            sock.sendall((json.dumps({'command':args,'request_id':request})+'\n').encode())
        try:
            for i,name in enumerate(['duration','time-pos','pause','vid','metadata']):
                issue(['observe_property',i,name])
            buffer=b''
            sock.settimeout(.08)
            last=0
            refresh_until=0
            query_at=0
            paused=False
            position=0
            while proc is player:
                while proc is player:
                    try:owner,args=commands.get_nowait()
                    except fifo.Empty:break
                    if owner is proc:
                        issue(args)
                        if args[0]=='seek':
                            refresh_until=time.monotonic()+1.2
                            query_at=0
                now=time.monotonic()
                if query_at<=now<refresh_until:
                    issue(['get_property','time-pos'],75)
                    query_at=now+.15
                try:data=sock.recv(16384)
                except socket.timeout:continue
                if not data:return
                buffer+=data
                while b'\n' in buffer:
                    line,buffer=buffer.split(b'\n',1)
                    msg=json.loads(line)
                    if msg.get('request_id')==75 and msg.get('error')=='success':
                        GLib.idle_add(update,proc,'time-pos',msg.get('data'))
                        continue
                    if msg.get('event')=='playback-restart':
                        issue(['get_property','time-pos'],75)
                    if msg.get('event')!='property-change':continue
                    if msg['name']=='pause':paused=bool(msg.get('data'))
                    if msg['name']=='time-pos':
                        value=msg.get('data') or 0
                        if not paused and time.monotonic()-last<.18 and abs(value-position)<.44:continue
                        last=time.monotonic()
                        position=value
                    GLib.idle_add(update,proc,msg['name'],msg.get('data'))
        except (OSError,ValueError):return

def stop(*_):
    global player
    task=analysis
    if task and task.poll() is None:task.terminate()
    if player and player.poll() is None:
        player.terminate()
        try:player.wait(timeout=1)
        except subprocess.TimeoutExpired:
            player.kill()
            player.wait()
    player=None
    music_layout(False)
    peaks.clear()
    stack.set_visible_child_name('home')
    reveal()
    title.set_text('Sadique Player')
    art.set_from_pixbuf(ui.pix('logo',round(bounds.width*.165)))
    head.set_subtitle(None)
    details.set_text('Open audio or video files')
    seek.set_value(0)
    elapsed.set_text('00:00')
    total.set_text('00:00')
    transport(False)

def play(i):
    global player,index
    if not 0<=i<len(tracks):return
    stop()
    index=i
    path=Path(tracks[i]).resolve()
    queue.select_row(queue.get_row_at_index(i))
    title.set_text(path.stem)
    movie.set_text(path.stem)
    details.set_text(f'{path.suffix[1:].upper()}    ·    Track {i+1} of {len(tracks)}')
    head.set_subtitle(path.name[:65])
    stack.set_visible_child_name('play')
    surface.realize()
    xid=surface.get_window().get_xid()
    player=subprocess.Popen(['mpv','--no-config','--no-osc','--no-input-default-bindings',
        '--audio-display=no','--volume='+str(int(volume.get_value())),'--wid='+str(xid),
        '--input-ipc-server='+ipc,'--',str(path)])
    threading.Thread(target=observe,args=(player,ipc),daemon=True).start()
    transport(True)

def enqueue(paths):
    first=len(tracks)
    for path in paths:
        tracks.append(path)
        line=Gtk.Box(spacing=px(10),margin=px(6),name='card')
        image=None
        file=Path(path)
        for candidate in (file.with_suffix('.jpg'),file.parent/'cover.jpg',file.parent/'folder.jpg'):
            if candidate.is_file():
                try:
                    image=GdkPixbuf.Pixbuf.new_from_file_at_scale(str(candidate),82,58,False)
                    break
                except GLib.Error:pass
        line.add(Gtk.Image.new_from_pixbuf(image) if image else ui.icon('audio' if file.suffix.lower() in ('.wav','.mp3','.flac','.opus','.m4a') else 'video',48))
        line.add(Gtk.Label(label=Path(path).stem,xalign=0,ellipsize=3,max_width_chars=19))
        queue.add(line)
    queue.show_all()
    play(first)

def choose():
    dlg=Gtk.FileChooserDialog(title='Open audio or video',transient_for=win,action=Gtk.FileChooserAction.OPEN)
    dlg.set_select_multiple(True)
    dlg.add_buttons('Cancel',0,'Open',1)
    paths=dlg.get_filenames() if dlg.run()==1 else []
    dlg.destroy()
    for p in paths:Gtk.RecentManager.get_default().add_item(Path(p).resolve().as_uri())
    if paths:enqueue(paths)

restore=None
def fullscreen():
    global full,restore
    if music_mode:return
    full=not full
    playlist.set_visible(not full)
    if full:
        restore=(*win.get_position(),*win.get_size())
        area.remove(footer)
        overlay.add_overlay(footer)
        footer.set_margin_start(ref_px(28))
        footer.set_margin_end(ref_px(28))
        footer.set_margin_bottom(round(bounds.height*.028))
        footer.set_valign(Gtk.Align.END)
        footer.set_name('fullscreenBar')
        footer.set_size_request(-1,round(bounds.height*.112))
        controls.set_spacing(round(bounds.width*.013))
        footer.set_orientation(Gtk.Orientation.HORIZONTAL)
        footer.set_child_packing(timeline,True,True,0,Gtk.PackType.START)
        controls.set_halign(Gtk.Align.CENTER)
        compact=bounds.width<1400
        for btn in extra:btn.hide()
        audio_button.hide();settings_button.show()
        for i,widget in enumerate((previous,pause,next_track,mute,volume,cc_button,settings_button,expand)):controls.reorder_child(widget,i)
        controls.set_name('compact')
        volume.set_size_request(px(118 if compact else 174),-1)
        # Remove client-side titlebar space before allocating the full-size canvas.
        head.hide()
        win.set_decorated(False)
        win.fullscreen()
        if not Gdk.Screen.get_default().supports_net_wm_hint(Gdk.Atom.intern('_NET_WM_STATE_FULLSCREEN',False)):
            win.move(0,0)
            win.resize(bounds.width-2,bounds.height-2)
    else:
        win.unfullscreen()
        win.set_decorated(False)
        head.show()
        overlay.remove(footer)
        footer.set_name('bottom')
        footer.set_size_request(-1,-1)
        controls.set_spacing(7)
        footer.set_margin_start(0)
        footer.set_margin_end(0)
        footer.set_margin_bottom(0)
        footer.set_valign(Gtk.Align.FILL)
        footer.set_orientation(Gtk.Orientation.VERTICAL)
        footer.set_child_packing(timeline,False,True,0,Gtk.PackType.START)
        controls.set_halign(Gtk.Align.FILL)
        area.add(footer)
        for btn in extra:btn.show()
        audio_button.show();settings_button.hide()
        for i,widget in enumerate(control_order):controls.reorder_child(widget,i)
        controls.set_name('transport')
        volume.set_size_request(px(90),-1)
        if restore:
            win.resize(*restore[2:])
            win.move(*restore[:2])
    area.set_border_width(0 if full else (8 if bounds.width<900 else 14))
    reveal()

def clock(n):
    return '%02d:%02d'%divmod(int(n or 0),60)

def poll():
    if player is None:return True
    if player.poll() is not None:
        failed=player.returncode!=0
        stop()
        if failed:details.set_text('Playback failed. Check the file or audio device.')
        else:skip(1)
        return True
    return True

def skip(step):
    if not tracks:return
    if shuffle.get_active() and len(tracks)>1:
        import random
        play((index+random.randint(1,len(tracks)-1))%len(tracks))
    elif 0<=index+step<len(tracks):play(index+step)
    elif repeat.get_active():play((index+step)%len(tracks))

def add(name,action=None,icon=None):
    btn=Gtk.Button() if action else Gtk.ToggleButton()
    btn.set_tooltip_text(name)
    btn.get_accessible().set_name(name)
    if icon:btn.add(ui.symbol(icon,23))
    else:btn.set_label(name)
    controls.add(btn)
    if action:btn.connect('clicked',lambda _:action())
    return btn

def transport(playing):
    pause.set_image(ui.symbol('media-playback-pause' if playing else 'media-playback-start',30))
    pause.set_always_show_image(True)
    label='Pause' if playing else 'Play'
    pause.set_tooltip_text(label)
    pause.get_accessible().set_name(label)
def toggle():
    if player:send('cycle','pause')
    elif tracks:play(index)
    else:choose()
extra=[add('Open',choose,'folder-open')]
shuffle=add('Shuffle',icon='media-playlist-shuffle')
previous=add('Previous',lambda:skip(-1),'media-skip-backward')
extra.append(add('−10s',lambda:send('seek',-10)))
pause=add('Play',toggle,'media-playback-start')
pause.set_name('play')
transport(False)
extra.append(add('+10s',lambda:send('seek',10)))
next_track=add('Next',lambda:skip(1),'media-skip-forward')
repeat=add('Repeat queue',icon='media-playlist-repeat')
extra.extend([shuffle,repeat,add('Stop',stop,'media-playback-stop')])
volume=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,0,100,1)
volume.set_value(75)
volume.set_draw_value(False)
volume.set_tooltip_text('Volume')
volume.set_size_request(px(90),-1)
volume.connect('value-changed',lambda s:send('set_property','volume',s.get_value()))
mute=add('Mute',lambda:send('cycle','mute'),'audio-volume-high')
controls.pack_start(volume,True,True,0)
cc_button=add('CC',lambda:send('cycle','sid'))
audio_button=add('Audio',lambda:send('cycle','aid'),'audio-headphones')
settings_button=add('Settings',lambda:music_tools.popup() if hasattr(music_tools,'popup') else None,'emblem-system')
settings_button.set_no_show_all(True)
settings_button.hide()
expand=add('Full screen',fullscreen,'view-fullscreen')
music_mode=False
control_order=controls.get_children()
main_buttons=(shuffle,previous,pause,next_track,repeat)
music_rows=[Gtk.Box(spacing=px(8),halign=Gtk.Align.CENTER) for _ in range(2)]
for line in music_rows:more.add(line)
def music_layout(enabled):
    global music_mode
    if enabled==music_mode:return
    if full:fullscreen()
    music_mode=enabled
    music_menu.set_active(False)
    music_menu.set_visible(enabled)
    music_title.set_visible(enabled)
    # GTK mirrors the window title into the header unless a custom title is set.
    head.set_custom_title(Gtk.Label(label='',visible=True) if enabled else None)
    win.set_title('Music' if enabled else 'Sadique Player')
    if enabled:head.set_subtitle(None)
    if not win.is_maximized():
        width,height=win.get_size()
        if abs(width-round(bounds.width*.784))<24 and abs(height-round(bounds.height*(.66 if enabled else .566))+56)<32:
            new_height=max(340,round(bounds.height*(.566 if enabled else .66))-56)
            win.resize(width,new_height)
            win.move(win.get_position()[0],bounds.y+round(bounds.height*(.377 if enabled else .435)-new_height/2))
    for child in (timeline,controls):
        child.get_parent().remove(child)
        (info if enabled else footer).add(child)
    waveform.set_visible(enabled)
    controls.set_name('song' if enabled else 'transport')
    controls.set_halign(Gtk.Align.CENTER if enabled else Gtk.Align.FILL)
    controls.set_spacing(round(bounds.width*.012) if enabled else 7)
    if enabled:
        for i,widget in enumerate(control_order):
            if widget in main_buttons:continue
            controls.remove(widget)
            music_rows[0 if i<9 else 1].add(widget)
        more.show_all()
        expand.hide()
        volume.set_size_request(px(145),-1)
    else:
        for i,widget in enumerate(control_order):
            if widget not in main_buttons:
                widget.get_parent().remove(widget)
                controls.pack_start(widget,widget==volume,True,0)
            controls.reorder_child(widget,i)
        expand.show()
        volume.set_size_request(px(90),-1)
    footer.set_visible(not enabled)
timer=None
def reveal(*_):
    global timer
    caption.set_visible(full)
    footer.set_visible(not music_mode)
    if timer:GLib.source_remove(timer)
    def hide():
        global timer
        timer=None
        if full and player and stack.get_visible_child_name()=='play' and pause.get_tooltip_text()=='Pause':
            caption.hide()
            footer.hide()
        return False
    timer=GLib.timeout_add(3200,hide) if full else None
    return False
def keyboard(_,event):
    key=event.keyval
    if key==Gdk.KEY_Escape and full:fullscreen()
    elif key in (Gdk.KEY_f,Gdk.KEY_F11):fullscreen()
    elif key==Gdk.KEY_space:toggle()
    elif key==Gdk.KEY_Left:send('seek',-10)
    elif key==Gdk.KEY_Right:send('seek',10)
    else:return False
    reveal()
    return True
win.add_events(Gdk.EventMask.POINTER_MOTION_MASK)
win.connect('motion-notify-event',reveal)
win.connect('key-press-event',keyboard)
seek.connect('change-value',lambda _,kind,n:bool(send('seek',n,'absolute')))
queue.connect('row-activated',lambda _,r:play(r.get_index()))
win.connect('destroy',lambda *_:(stop(),Gtk.main_quit()))
win.show_all()
GLib.timeout_add(550,poll)
if len(sys.argv)>1:enqueue(sys.argv[1:])
Gtk.main()
