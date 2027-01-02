#!/usr/bin/python3
"""One mpv backend, one queue and transport for both music and video."""
import gi, os, sys, subprocess, tempfile, socket, json, threading, queue as fifo
from pathlib import Path
from pathlib import Path
gi.require_version('Gtk','3.0')
gi.require_version('GdkX11','3.0')
from gi.repository import Gtk,Gdk,GdkX11,GLib,GdkPixbuf
import midnight as ui
ui.install()

def _alpha(name,fallback):
    fn=getattr(ui,name,None)
    try:return float(fn()) if callable(fn) else fallback
    except Exception:return fallback
OUTER=_alpha('glass_alpha',.55);INNER=0.0  # ek hi transparency: andar alag layer nahi
ENTRY=0.0;SIDE_A=0.0;HEAD_A=0.0
# Frosted, not slab (user 2026-12-26: peeche se kuch nazar nahi ata):
# midnight.py already owns the approved light levels (outer .40,
# inner .16, entry .22, sidebar .12, header .14); do not scale them
# down again here or the material drifts from the shell. Picom blur
# 14 shows the wallpaper streak softly through; text stays white
# with shadow, secondary text near-white.
def _glass(css):
    provider=Gtk.CssProvider();provider.load_from_data(css.encode())
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),provider,740)
win=Gtk.Window(title='Sadique Player',name='playerWin')
bounds=Gdk.Display.get_default().get_monitor(0).get_geometry()
def px(n):return ui.px(n,bounds.width,bounds.height)
def ref_px(n):return ui.ref_px(n,bounds.width,bounds.height)
win.set_default_size(min(1160,bounds.width-80),min(648,bounds.height-170))
ui.place(win,.78,.44,.42,header=74)
ui.round_edges(win)
head=Gtk.HeaderBar(title='Sadique Player',show_close_button=True)
ui.window_controls(head,win)
head.set_size_request(-1,round(bounds.height*.088))
head.pack_start(ui.icon('logo',round(bounds.height*.049)))
music_title=Gtk.Label(label='Music',name='caption')
music_title.set_no_show_all(True)
head.pack_start(music_title)
music_menu=Gtk.MenuButton(tooltip_text='Open, volume and more')
music_menu.add(ui.symbol('open-menu',22))
head.pack_end(music_menu)
music_menu.get_child().show()
music_menu.hide()  # demo header has no hamburger; menu opens via Ctrl+O/right-click
music_menu.set_no_show_all(True)
music_tools=Gtk.Popover.new(music_menu)
more=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(8),border_width=px(10))
music_tools.add(more)
music_menu.set_popover(music_tools)
area=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=0,border_width=0)
win.add(area)
ui.integrate_header(win,head)
body=Gtk.Box(spacing=px(8) if bounds.width<900 else 12)
overlay=Gtk.Overlay()
overlay.add(body)
area.pack_start(overlay,True,True,0)
footer=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(4),margin_start=px(14),margin_end=px(14),margin_top=px(10),margin_bottom=px(14))
area.add(footer)
caption=Gtk.Box(name='movieCaption',spacing=ref_px(18),margin=ref_px(28),halign=Gtk.Align.START,valign=Gtk.Align.START)
back=Gtk.Button(tooltip_text='Exit full screen')
back.set_name('movieBack')
back.add(ui.icon('arrow-left',ref_px(32)))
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
brand=Gtk.Box(spacing=round(bounds.width*.017),valign=Gtk.Align.START,border_width=px(10),margin_top=px(16),margin_start=px(14))
art=ui.icon('logo',round(bounds.width*.165))
art.set_name('cover')
art.set_halign(Gtk.Align.START);art.set_valign(Gtk.Align.START)
art.set_size_request(round(bounds.width*.209),round(bounds.width*.209))
brand.add(art)
info=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,name='nowPlaying',spacing=round(bounds.height*.018),valign=Gtk.Align.START,margin_top=px(6))
now_label=Gtk.Label(label='Player',name='muted',xalign=0)
info.add(now_label)
brand.pack_start(info,True,True,0)
title=Gtk.Label(label='Sadique Player',name='hero',xalign=0,ellipsize=3)
info.add(title)
details=Gtk.Label(label='Open audio or video files',name='muted')
details.set_xalign(0)
details.set_ellipsize(3)
info.add(details)
waveform=Gtk.DrawingArea()
waveform.set_size_request(-1,round(bounds.height*.064))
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
    cr.set_line_width(max(2.5,step*.42))
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    for i,value in enumerate(peaks):
        x=step*(i+.5)
        cr.move_to(x,h-2)
        cr.line_to(x,h-2-max(3,h*.92*value))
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
        stride=len(samples)//64
        levels=[max(map(abs,samples[i*stride:(i+1)*stride])) for i in range(64)]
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
queue_history_file=Path.home()/'.config/sadique/player-history.json'
queue_paths=[]
side=Gtk.ScrolledWindow()
side.set_overlay_scrolling(False)
side.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
side.set_size_request(round(bounds.width*(.17 if bounds.width<900 else .245)),-1)
side.set_min_content_height(0)
side.set_propagate_natural_height(False)
side.add(queue)
playlist=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,name='queue',spacing=px(10))
playlist_style=Gtk.CssProvider()
playlist_style.load_from_data(b'''
window#playerWin {border:1px solid rgba(69,200,242,.55);border-top:1px solid rgba(127,244,255,.8);box-shadow:inset 0 1px 8px rgba(69,200,242,.22),0 0 14px rgba(0,174,255,.12);}
#queue {padding:14px 14px 10px 16px;border-left:1px solid rgba(64,83,135,.8);}
#queue list {background:transparent;}
#queue list row {margin:0 2px 9px 2px;border-radius:16px;background:linear-gradient(145deg,rgba(24,44,92,.72),rgba(10,20,50,.78));border:1px solid rgba(80,120,190,.45);box-shadow:inset 0 1px 0 rgba(190,240,255,.28),inset 0 -8px 16px rgba(0,10,40,.35),0 6px 18px rgba(0,8,36,.4);}
#queue list row:selected {background:linear-gradient(145deg,rgba(14,83,144,.9),rgba(10,40,90,.9));border:1px solid #45c8f2;border-radius:16px;box-shadow:0 0 0 1px rgba(69,200,242,.35),inset 0 1px 0 rgba(220,252,255,.35);}
#queue #card {padding:12px 14px;background:transparent;border:0;box-shadow:none;}
#cover {padding:0;border-radius:20px;border:1px solid rgba(90,160,220,.6);}
#movieCaption {background:transparent;border:0;box-shadow:none;}
#movieBack {min-width:70px;min-height:64px;padding:0;border-radius:16px;background:linear-gradient(145deg,rgba(20,40,84,.85),rgba(8,18,46,.85));border:1px solid rgba(90,150,210,.65);box-shadow:inset 0 1px 0 rgba(190,240,255,.35),inset 0 -8px 16px rgba(0,10,40,.4),0 6px 18px rgba(0,8,36,.45);}
#movieBack image {margin:0;padding:0;}
#movieTitle {font-size:1.55em;font-weight:500;}
#playerWin #hero {font-size:2.55em;} #playerWin #caption {font-size:1.6em;font-weight:500;} #queue #heading {font-size:1.55em;}
#seek trough, #volume trough {min-height:9px;border-radius:5px;}
#seek highlight, #volume highlight {min-height:9px;border-radius:5px;}
#seek slider, #volume slider {min-width:24px;min-height:24px;margin:-7px;}
#transport button, #song button {box-shadow:inset 0 1px 0 rgba(190,240,255,.35),inset 0 -8px 16px rgba(0,10,40,.4),0 6px 18px rgba(0,8,36,.45);}
#transport button image, #song button image, #fullscreenBar button image {margin:0;padding:0;}
#fullscreenBar {min-height:116px;padding:0 22px;border-radius:38px;border:1px solid rgba(160,235,255,.95);border-bottom-color:rgba(20,70,140,.9);background:linear-gradient(180deg,rgba(52,96,164,.55) 0%,rgba(24,58,116,.60) 22%,rgba(12,34,78,.65) 58%,rgba(6,16,44,.70) 100%);box-shadow:inset 0 2px 0 rgba(225,250,255,.85),inset 0 8px 16px rgba(170,225,255,.18),inset 0 -12px 22px rgba(0,4,24,.68),inset 0 -2px 0 rgba(0,0,20,.75),inset 2px 0 0 rgba(190,240,255,.28),inset -2px 0 0 rgba(0,10,40,.4),0 0 20px rgba(0,190,255,.30),0 12px 34px rgba(0,0,0,.6);}
#fullscreenBar label {font-size:1.08em;font-weight:400;}
#fullscreenBar button {background:transparent;border:0;box-shadow:none;padding:0;min-width:54px;min-height:64px;border-radius:16px;}
#fullscreenBar separator {min-width:1px;min-height:58px;margin:0 14px;background:rgba(165,205,240,.55);}
#fullscreenBar button:hover {background:rgba(70,140,230,.35);border:1px solid rgba(98,216,255,.6);}
#fullscreenBar #play {min-width:78px;min-height:78px;background:radial-gradient(circle at 35% 30%,#65f2ff,#00b7e8 48%,#0077d8);border:1px solid #7ff4ff;border-radius:50%;box-shadow:0 0 18px rgba(0,205,255,.55),inset 0 1px 8px rgba(255,255,255,.55);}

''')
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),playlist_style,674)
# Glass family override.  Now Playing text sits on a feathered inner
# tint (radial gradient fading to transparent at every edge) so a bright
# wallpaper streak can never cut through the title/details text, and
# there is no hard-edged panel either.  Queue sidebar is flush right.
_glass(f'''
window#playerWin {{background-image:{ui.outer_surface()};border:1px solid rgba(69,200,242,{ui.TOKENS['glass_border_alpha']});box-shadow:inset 0 1px 0 rgba(190,240,255,{ui.TOKENS['glass_highlight_alpha']}),0 0 12px rgba(0,174,255,{ui.TOKENS['glass_glow_alpha']});}}
#playerWin headerbar {{background-image:{ui.header_surface()};border:0;border-bottom:1px solid rgba(69,200,242,.14);box-shadow:inset 0 1px 0 rgba(190,240,255,{ui.TOKENS['glass_highlight_alpha']});}}
#playerWin label {{text-shadow:0 1px 3px rgba(0,4,24,.60);}}
#nowPlaying {{background-image:radial-gradient(ellipse at 38% 42%,rgba(16,38,96,{min(1,INNER+.22)}) 0%,rgba(10,24,68,{INNER}) 52%,rgba(10,24,68,0) 78%);border:0;box-shadow:none;padding:{px(18)}px {px(26)}px {px(18)}px {px(18)}px;border-radius:{ref_px(24)}px;}}
#queue {{background-image:{ui.sidebar_surface()};border:0;border-left:1px solid rgba(120,200,255,.20);border-radius:0;box-shadow:none;}}
#queue list row {{background-image:{ui.inner_surface()};border:1px solid rgba(140,205,255,.20);box-shadow:inset 0 1px 0 rgba(190,240,255,{ui.TOKENS['glass_highlight_alpha']});}}
#queue list row:selected {{background-image:linear-gradient(145deg,rgba(14,83,144,.55),rgba(10,40,90,.55));border:1px solid #45c8f2;border-radius:{ref_px(16)}px;box-shadow:0 0 0 1px rgba(69,200,242,.35),inset 0 1px 0 rgba(220,252,255,.35);}}
#transport {{background-image:{ui.inner_surface()};border:1px solid rgba(140,205,255,.20);border-radius:{ref_px(18)}px;padding:{px(8)}px {px(12)}px;}}
#movieCaption {{background-image:radial-gradient(ellipse at 30% 50%,rgba(8,18,56,.66) 0%,rgba(8,18,56,0) 75%);border:0;box-shadow:none;padding:{px(14)}px {px(24)}px;border-radius:{ref_px(24)}px;}}
#playerWin #muted,#playerWin .dim-label,#playerWin label:disabled {{color:#e6f0ff;}}
#queueEmpty {{background-image:{ui.inner_surface()};border:1px solid rgba(140,205,255,.20);border-radius:{ref_px(16)}px;padding:{px(18)}px {px(14)}px;}}
window#playerWin.maximized,window#playerWin.fullscreen {{background-color:{ui.maximized_surface()};border:0;border-radius:0;box-shadow:none;}}
window#playerWin.maximized headerbar,window#playerWin.fullscreen headerbar {{border-radius:0;}}
''')
playlist.add(Gtk.Label(label='Up Next',name='heading',xalign=0))
# Empty queue state: Up Next must not be a blank slab before any file
# is opened. Separate box (not a ListBox row) so queue indices stay
# aligned with tracks; hidden on first enqueue.
queue_empty=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,name='queueEmpty',
                    spacing=px(8),valign=Gtk.Align.START)
queue_empty.add(ui.icon('video',px(40)))
queue_empty.set_size_request(round(bounds.width*(.17 if bounds.width<900 else .245))-px(32),-1)
queue_empty.add(Gtk.Label(label='Nothing queued yet',name='heading',xalign=0,wrap=True,max_width_chars=24))
queue_empty.add(Gtk.Label(label='Open audio or video files and they will appear here.',name='muted',xalign=0,wrap=True,max_width_chars=30))
_open_btn=Gtk.Button(label='Open files…',name='subtle')
_open_btn.set_size_request(px(150),px(44))
_open_btn.connect('clicked',lambda *_:choose())
queue_empty.add(_open_btn)
queue_empty.add(Gtk.Label(label='Audio, video and playlists (MP3, MP4, MKV, M3U) play here; the queue keeps playing in order.',name='muted',xalign=0,wrap=True,max_width_chars=30))
for _w in queue_empty.get_children():_w.set_halign(Gtk.Align.START)
playlist.add(queue_empty)
playlist.pack_start(side,True,True,0)
body.add(playlist)
timeline=Gtk.Box(spacing=px(12))
footer.add(timeline)
elapsed=Gtk.Label(label='00:00')
total=Gtk.Label(label='00:00')
seek=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,0,100,1)
seek.set_name('seek')
seek.set_valign(Gtk.Align.CENTER)
elapsed.set_valign(Gtk.Align.CENTER)
total.set_valign(Gtk.Align.CENTER)
seek.set_draw_value(False)
timeline.add(elapsed)
timeline.pack_start(seek,True,True,0)
timeline.add(total)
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
playing=False
def send(*args):
    if player is None:return
    try:commands.put_nowait((player,args))
    except fifo.Full:pass

def rounded(pix,radius=20):
    try:
        import cairo
        w,h=pix.get_width(),pix.get_height()
        surf=cairo.ImageSurface(cairo.FORMAT_ARGB32,w,h)
        cr=cairo.Context(surf)
        r=min(radius,w//2,h//2)
        cr.new_sub_path();cr.arc(w-r,r,r,-1.5708,0);cr.arc(w-r,h-r,r,0,1.5708);cr.arc(r,h-r,r,1.5708,3.1416);cr.arc(r,r,r,3.1416,4.7124);cr.close_path();cr.clip()
        Gdk.cairo_set_source_pixbuf(cr,pix,0,0);cr.paint()
        return Gdk.pixbuf_get_from_surface(surf,0,0,w,h)
    except Exception:
        return pix

def fit_image(path,width,height,radius=16):
    """Center-crop to the exact demo aspect; never stretch artwork."""
    image=GdkPixbuf.Pixbuf.new_from_file(str(path))
    scale=max(width/image.get_width(),height/image.get_height())
    scaled=image.scale_simple(max(width,round(image.get_width()*scale)),max(height,round(image.get_height()*scale)),GdkPixbuf.InterpType.BILINEAR)
    x=(scaled.get_width()-width)//2;y=(scaled.get_height()-height)//2
    return rounded(scaled.new_subpixbuf(x,y,width,height),radius)

def cover():
    from gi.repository import GdkPixbuf
    if not tracks:return
    path=Path(tracks[index])
    size=round(bounds.width*.209)
    for candidate in (path.with_suffix('.jpg'),path.parent/'cover.jpg',path.parent/'folder.jpg',path.parent/'cover.png'):
        if candidate.is_file():
            try:
                art.set_size_request(size,size)
                art.set_from_pixbuf(fit_image(candidate,size,size,ref_px(20)))
                return
            except GLib.Error:pass
    art.set_from_pixbuf(ui.pix('audio',size))
def update(proc,prop,value):
    if proc is not player or player is None:return False
    if prop=='duration' and value:
        seek.set_range(0,value)
        total.set_text(clock(value))
        elapsed.set_text(clock(seek.get_value()) if music_mode else clock(seek.get_value())+' / '+clock(value))
    elif prop=='time-pos' and value is not None:
        seek.set_value(value)
        elapsed.set_text(clock(value) if music_mode else clock(value)+' / '+total.get_text())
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
    now_label.set_text('Player')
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
    # --hwdec=auto-safe: VAAPI mile to H.264 hardware decode (Haswell
    # HD 4600, i965 driver), na mile to khud software par gir jata hai.
    # HEVC/VP9 is PC par hardware nahi, woh software hi chalenge.
    player=subprocess.Popen(['mpv','--no-config','--no-osc','--no-input-default-bindings',
        '--hwdec=auto-safe',
        '--audio-display=no','--volume='+str(int(volume.get_value())),'--wid='+str(xid),
        '--input-ipc-server='+ipc,'--',str(path)])
    threading.Thread(target=observe,args=(player,ipc),daemon=True).start()
    now_label.set_text('Now Playing')
    previous.set_sensitive(True);next_track.set_sensitive(True);pause.set_sensitive(True)
    transport(True)

def save_queue_history():
    try:
        queue_history_file.parent.mkdir(parents=True,exist_ok=True)
        payload={'paths':queue_paths,'current':index if 0<=index<len(queue_paths) else 0}
        tmp=queue_history_file.with_suffix('.tmp')
        tmp.write_text(json.dumps(payload),encoding='utf-8')
        tmp.replace(queue_history_file)
    except (OSError,TypeError,ValueError):pass

def restore_queue_history():
    try:
        payload=json.loads(queue_history_file.read_text(encoding='utf-8'))
        paths=[str(Path(p)) for p in payload.get('paths',[]) if Path(p).exists()]
        if paths:
            enqueue(paths,autoplay=False)
            current=payload.get('current',0)
            play(current if isinstance(current,int) and 0<=current<len(tracks) else 0)
    except (OSError,json.JSONDecodeError,TypeError,ValueError):pass

def enqueue(paths,autoplay=True):
    queue_empty.hide();queue_empty.set_no_show_all(True)
    first=len(tracks)
    for path in paths:
        tracks.append(path)
        line=Gtk.Box(spacing=px(10),margin=px(6),name='card')
        image=None
        file=Path(path)
        for candidate in (file.with_suffix('.jpg'),file.parent/'cover.jpg',file.parent/'folder.jpg'):
            if candidate.is_file():
                try:
                    image=fit_image(candidate,ref_px(96),ref_px(77),ref_px(12))
                    break
                except GLib.Error:pass
        line.add(Gtk.Image.new_from_pixbuf(image) if image else ui.icon('audio' if file.suffix.lower() in ('.wav','.mp3','.flac','.opus','.m4a') else 'video',48))
        name=Gtk.Label(label=Path(path).stem,xalign=0,ellipsize=3,max_width_chars=19)
        name.set_valign(Gtk.Align.CENTER)
        line.pack_start(name,True,True,0)
        length=Gtk.Label(label='',name='muted')
        length.set_valign(Gtk.Align.CENTER)
        line.pack_end(length,False,False,6)
        queue.add(line)
        def probe(target=length,source=str(path)):
            try:
                out=subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',source],capture_output=True,text=True,timeout=5).stdout.strip()
                secs=float(out)
                GLib.idle_add(lambda:(target.set_text('%d:%02d'%divmod(int(secs),60)),False)[1])
            except Exception:pass
        threading.Thread(target=probe,daemon=True).start()
    queue.show_all()
    queue_paths[:]=[str(p) for p in tracks]
    save_queue_history()
    if autoplay:play(first)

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
        footer.set_margin_start(ref_px(15))
        footer.set_margin_end(ref_px(15))
        footer.set_margin_bottom(ref_px(12))
        footer.set_valign(Gtk.Align.END)
        footer.set_name('fullscreenBar')
        footer.set_size_request(-1,ref_px(102))
        footer.set_border_width(ref_px(12))
        controls.set_spacing(ref_px(22 if bounds.width>=1400 else 12))
        footer.set_orientation(Gtk.Orientation.HORIZONTAL)
        footer.set_child_packing(timeline,False,True,0,Gtk.PackType.START)
        seek.set_size_request(ref_px(460 if bounds.width>=1400 else 280),-1)
        timeline.set_margin_start(ref_px(24))
        total.hide()
        for btn in (previous,pause,next_track,mute,cc_button,settings_button,expand):
            btn.set_valign(Gtk.Align.CENTER);btn.set_halign(Gtk.Align.CENTER)
        previous.set_image(ui.icon('skip-back',ref_px(42)));previous.set_always_show_image(True)
        next_track.set_image(ui.icon('skip-forward',ref_px(42)));next_track.set_always_show_image(True)
        cc_button.set_image(ui.icon('cc-box',ref_px(52)));cc_button.set_margin_end(ref_px(32));settings_button.set_margin_end(ref_px(32));cc_button.set_always_show_image(True);cc_button.set_label('')
        expand.set_image(ui.icon('fullscreen-corners',ref_px(32)));expand.set_always_show_image(True)
        mute.set_image(ui.icon('volume',ref_px(34)));mute.set_always_show_image(True)
        controls.set_halign(Gtk.Align.FILL);controls.set_hexpand(True)
        compact=bounds.width<1400
        for btn in extra:btn.hide()
        audio_button.hide();settings_button.show()
        controls.pack_start(bar_lead,False,False,0);bar_lead.set_size_request(ref_px(12 if not compact else 8),-1);bar_lead.show()
        controls.pack_start(bar_spacer,True,True,0);bar_spacer.show()
        controls.pack_start(bar_gap,False,False,0);bar_gap.set_size_request(ref_px(75 if not compact else 8),-1);bar_gap.show()
        for sep in (bar_sep1,bar_sep2):
            if sep.get_parent() is None:controls.pack_start(sep,False,False,0)
            sep.set_valign(Gtk.Align.CENTER);sep.show()
        for i,widget in enumerate((bar_lead,previous,pause,next_track,bar_gap,bar_sep1,mute,volume,bar_spacer,bar_sep2,cc_button,settings_button,expand)):controls.reorder_child(widget,i)
        controls.set_name('compact')
        volume.set_size_request(ref_px(95 if compact else 120),-1);controls.set_child_packing(volume,False,True,0,Gtk.PackType.START)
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
        footer.set_border_width(0)
        controls.set_spacing(7)
        footer.set_margin_start(0)
        footer.set_margin_end(0)
        footer.set_margin_bottom(0)
        footer.set_valign(Gtk.Align.FILL)
        footer.set_orientation(Gtk.Orientation.VERTICAL)
        footer.set_child_packing(timeline,False,True,0,Gtk.PackType.START)
        seek.set_size_request(-1,-1);timeline.set_margin_start(0)
        controls.set_halign(Gtk.Align.FILL);controls.set_hexpand(False)
        area.add(footer)
        for btn in extra:btn.show()
        previous.set_image(ui.symbol('media-skip-backward',30));previous.set_always_show_image(True)
        next_track.set_image(ui.symbol('media-skip-forward',30));next_track.set_always_show_image(True)
        cc_button.set_image(None);cc_button.set_label('CC')
        expand.set_image(ui.symbol('view-fullscreen',30));expand.set_always_show_image(True)
        audio_button.show();settings_button.hide()
        bar_spacer.hide();controls.remove(bar_spacer)
        for sep in (bar_sep1,bar_sep2):sep.hide();controls.remove(sep)
        bar_lead.hide();controls.remove(bar_lead)
        bar_gap.hide();controls.remove(bar_gap)
        cc_button.set_margin_end(0);settings_button.set_margin_end(0)
        controls.set_child_packing(volume,True,True,0,Gtk.PackType.START)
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
    btn.set_valign(Gtk.Align.CENTER);btn.set_halign(Gtk.Align.CENTER)
    if icon:btn.add(ui.symbol(icon,30))
    else:btn.set_label(name)
    controls.add(btn)
    if action:btn.connect('clicked',lambda _:action())
    return btn

def transport(is_playing):
    global playing
    playing=bool(is_playing)
    pause.set_image(ui.symbol('media-playback-pause' if is_playing else 'media-playback-start',32 if full else 38))
    pause.set_always_show_image(True)
    label='Pause' if is_playing else 'Play'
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
volume.set_name('volume')
volume.set_valign(Gtk.Align.CENTER)
volume.set_size_request(px(90),-1)
volume.connect('value-changed',lambda s:send('set_property','volume',s.get_value()))
mute=add('Mute',lambda:send('cycle','mute'),'audio-volume-high')
mute.set_name('muteBtn')
controls.pack_start(volume,True,True,0)
bar_spacer=Gtk.Box();bar_spacer.set_no_show_all(True);bar_spacer.hide()
bar_lead=Gtk.Box();bar_lead.set_no_show_all(True);bar_lead.hide()
bar_gap=Gtk.Box();bar_gap.set_no_show_all(True);bar_gap.hide()
bar_sep1=Gtk.Separator(orientation=Gtk.Orientation.VERTICAL);bar_sep1.set_no_show_all(True);bar_sep1.hide()
bar_sep2=Gtk.Separator(orientation=Gtk.Orientation.VERTICAL);bar_sep2.set_no_show_all(True);bar_sep2.hide()
cc_button=add('CC',lambda:send('cycle','sid'))
cc_button.set_name('ccBtn')
audio_button=add('Audio',lambda:send('cycle','aid'),'audio-headphones')
settings_button=add('Settings',lambda:music_tools.popup() if hasattr(music_tools,'popup') else None,'emblem-system')
settings_button.set_image(ui.symbol('emblem-system',36));settings_button.set_always_show_image(True)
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
    music_menu.set_visible(False)
    music_title.set_visible(enabled)
    # GTK mirrors the window title into the header unless a custom title is set.
    head.set_custom_title(Gtk.Label(label='',visible=True) if enabled else None)
    win.set_title('Music' if enabled else 'Sadique Player')
    if enabled:head.set_subtitle(None)
    if enabled and not win.is_maximized() and win.get_size()[1]>bounds.height*.65:
        width=win.get_size()[0];height=round(bounds.height*.58)
        win.resize(width,height)
        GLib.timeout_add(120,lambda:(win.move(win.get_position()[0],bounds.y+round(bounds.height*.42-height/2)),False)[1])
    if not win.is_maximized():
        width,height=win.get_size()
        if abs(width-round(bounds.width*.756))<24 and abs(height-round(bounds.height*(.58 if enabled else .55))+56)<32:
            new_height=max(340,round(bounds.height*(.55 if enabled else .58))-56)
            win.resize(width,new_height)
            win.move(win.get_position()[0],bounds.y+round(bounds.height*(.42 if enabled else .449)-new_height/2))
    for child in (timeline,controls):
        child.get_parent().remove(child)
        (info if enabled else footer).add(child)
    waveform.set_visible(enabled)
    total.set_visible(enabled)
    if enabled:elapsed.set_text(elapsed.get_text().split(' / ')[0])
    elif ' / ' not in elapsed.get_text():elapsed.set_text(elapsed.get_text()+' / '+total.get_text())
    controls.set_name('song' if enabled else 'transport')
    controls.set_halign(Gtk.Align.CENTER if enabled else Gtk.Align.FILL)
    controls.set_spacing(round(bounds.width*.016) if enabled else 7)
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
    if key in (Gdk.KEY_o,Gdk.KEY_O) and event.state&Gdk.ModifierType.CONTROL_MASK:
        if music_mode:music_tools.popup()
        else:choose()
        return True
    if key==Gdk.KEY_Escape and full:fullscreen()
    elif key in (Gdk.KEY_f,Gdk.KEY_F11):fullscreen()
    elif key==Gdk.KEY_space:toggle()
    elif key in (Gdk.KEY_n,Gdk.KEY_N):skip(1)
    elif key in (Gdk.KEY_p,Gdk.KEY_P):skip(-1)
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
# Dock thumbnail transport: the shell must control this actual queue,
# not a guessed mpv playlist.  A tiny per-user Unix socket exposes
# state/toggle/previous/next; commands run on the GTK thread.
control_path=Path(os.environ.get('XDG_RUNTIME_DIR') or '/tmp')/f"sadique-player-{os.getuid()}.sock"
control_server=None
control_ready=threading.Event()
def player_state():
    return {'ok':True,'playing':bool(playing and player),'title':title.get_text(),
            'index':index,'count':len(tracks),'has_track':bool(tracks)}

def control_command(command):
    if command=='frame':
        # mpv embedded surface X snapshot mein black aa sakti hai; mpv
        # khud current video frame de, shell usay 10fps preview mein lagaye.
        frame_path=str(Path(tempfile.gettempdir())/f'sadique-player-frame-{os.getuid()}.jpg')
        if player:
            try:Path(frame_path).unlink()
            except OSError:pass
            send('screenshot-to-file',frame_path,'video')
            import time
            deadline=time.monotonic()+.45
            while time.monotonic()<deadline and not Path(frame_path).is_file():
                time.sleep(.015)
            if Path(frame_path).is_file():
                result=player_state();result['frame']=frame_path;return result
        return {'ok':False,'error':'no frame'}
    if command=='toggle':toggle()
    elif command=='next':skip(1)
    elif command=='previous':skip(-1)
    elif command=='state':pass
    else:return {'ok':False,'error':'unknown command'}
    return player_state()

def serve_control():
    global control_server
    import time
    # XDG_RUNTIME_DIR chroot/VM mein maujood nahi hota; pehle directory
    # banao warna bind FileNotFound se khamoshi se fail ho jata tha aur
    # shell/test ko socket kabhi milta hi nahi tha.
    try:
        control_path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    except OSError:
        pass
    # Stale socket file (pichli process ki) hata kar bind retry karo;
    # ek hi koshish par haar manna race tha.
    for _ in range(50):
        try:
            control_path.unlink()
        except OSError:
            pass
        try:
            control_server=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
            control_server.bind(str(control_path))
            control_server.listen(4)
            control_server.settimeout(1)
            break
        except OSError:
            if control_server is not None:
                try:control_server.close()
                except OSError:pass
            control_server=None
            time.sleep(.1)
    control_ready.set()
    if control_server is None:
        return
    while control_server is not None:
        try:
            conn,_=control_server.accept()
        except socket.timeout:
            continue
        except OSError:
            break
        with conn:
            try:
                conn.settimeout(1)
                raw=conn.recv(4096)
                request=json.loads(raw.decode() or '{}')
                done=threading.Event();result={}
                def run():
                    result.update(control_command(str(request.get('command','state'))))
                    done.set()
                    return False
                GLib.idle_add(run)
                done.wait(2)
                conn.sendall((json.dumps(result or {'ok':False})+'\n').encode())
            except (OSError,ValueError):
                pass

def close_control():
    global control_server
    server,control_server=control_server,None
    if server is not None:
        try:server.close()
        except OSError:pass
    try:control_path.unlink()
    except OSError:pass
threading.Thread(target=serve_control,daemon=True).start()
win.connect('destroy',lambda *_:(close_control(),stop(),Gtk.main_quit()))
previous.set_sensitive(bool(tracks));next_track.set_sensitive(bool(tracks))
# Black flash khatam: pehla frame paint honay tak window invisible,
# phir aik saath content. Fallback timer lazmi hai taake atke nahi.
win.set_opacity(0)
win.show_all()
def _reveal_player():
    win.queue_draw();win.set_opacity(1);return False
GLib.idle_add(_reveal_player)
GLib.timeout_add(400,_reveal_player)
pause.grab_focus()
GLib.timeout_add(550,poll)
GLib.timeout_add_seconds(10,lambda:(save_queue_history(),True)[1])
if len(sys.argv)>1:
    enqueue(sys.argv[1:])
else:
    restore_queue_history()
Gtk.main()
