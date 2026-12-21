#!/usr/bin/python3
import math, cairo
import gi, subprocess, datetime, json, threading, urllib.request, shutil
from pathlib import Path
from PIL import Image, ImageFilter, ImageDraw, ImageFont, ImageOps
from zoneinfo import ZoneInfo
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf
rect=Gdk.Display.get_default().get_monitor(0).get_geometry()
scale=min(1.5,rect.width/1280,rect.height/720)
def px(n): return round(n*scale)
css = Gtk.CssProvider()
css.load_from_data(b"""
window {background: linear-gradient(115deg,#141634,#202256,#112955); color:white;}
#dock {border:1px solid #4372a4; border-radius:26px;}\n#dock button {background:rgba(50,68,123,0.18); border:0; padding:7px; border-radius:15px;}\n#dock button:hover {background:rgba(109,137,231,0.45);}\n#dock label {font-size:16px;}
button {background:#232756; border:1px solid #384177; color:white; border-radius:11px; padding:7px; box-shadow:none;}
button:hover {background:#46418c;}
headerbar {background:#231e52;color:#7eefff;}
#heading {color:#79edff; font-size:20px; font-weight:bold;}
""")
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,600)
style=Gtk.CssProvider()
style.load_from_data(f"""
window {{font-family:Lato; font-size:{px(16)}px;}}
#dock {{border-radius:{px(26)}px;}}
#dock button {{padding:{px(7)}px; border-radius:{px(14)}px;}}
#dock label {{font-size:{px(14)}px;}}
#launcher {{border:1px solid #5876aa; background:linear-gradient(130deg,#27215b,#101930);}}
#launcher entry {{background:#111b40;color:white;border:1px solid #535f96;border-radius:14px;padding:9px;}}
#app {{background:rgba(255,255,255,0.03); border:1px solid rgba(255,255,255,0.04); padding:12px;}}
#app:hover {{background:#454598;}}
#panel button {{background:rgba(35,50,100,0.48);}}
#panel scale trough {{min-height:10px;background:#34487a;}}
#panel scale slider {{background:white;min-width:18px;min-height:18px;}}
#panel scale highlight {{min-height:10px;}}
#clock {{background:transparent; padding:0;}}
#panel {{border:1px solid #5786bb; border-radius:22px;}}
#panel button {{padding:10px; border-radius:15px;}}
#panel scale highlight {{background:#44edff;}}
#panel #audio highlight {{background:#af85ff;}}
""".encode())
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),style,610)
import midnight as ui
ui.install()
dock=Gtk.Window(name="dock",decorated=False,resizable=False)
dock.set_type_hint(Gdk.WindowTypeHint.DOCK)
dock.set_keep_above(True)
dock.stick()
row=Gtk.Box(spacing=px(14),border_width=px(10))
dock.add(row)
def launch(*args):
    subprocess.Popen(args)
def pick(kind):
    dlg=Gtk.FileChooserDialog(title='Open '+kind, action=Gtk.FileChooserAction.OPEN)
    dlg.add_buttons('Cancel',0,'Open',1)
    if dlg.run()==1:
        launch({'PDF':'mupdf','Pictures':'feh','Video':'mpv'}[kind],dlg.get_filename())
    dlg.destroy()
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
    launch('sadique-center','Home')
launcher=None
def menu():
    global launcher
    if launcher:
        launcher.destroy()
        return
    w=Gtk.Window(name='launcher',decorated=False,resizable=False)
    launcher=w
    def clear(*_):
        global launcher
        launcher=None
    w.connect('destroy',clear)
    w.set_keep_above(True)
    w.set_skip_taskbar_hint(True)
    w.connect('key-press-event',lambda _,e:w.destroy() if e.keyval==Gdk.KEY_Escape else False)
    body=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(7),border_width=px(12))
    w.add(body)
    head=Gtk.Box(spacing=px(15))
    body.add(head)
    head.add(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(str(base/'logo.svg'),px(38),px(38),True)))
    head.add(Gtk.Label(label='SadiqueOS',name='heading'))
    search=Gtk.SearchEntry(placeholder_text='Search apps and folders')
    head.pack_start(search,True,True,0)
    close=Gtk.Button(label='×')
    close.connect('clicked',lambda _:w.destroy())
    head.add(close)
    shortcuts=apps[1:]+[
        ('dock_sheets','Sheets',lambda:launch('sadique-office','sheets')),
        ('dock_pdf','PDF',lambda:pick('PDF')),
        ('drive','Tasks',lambda:launch('sadique-center','Tasks')),
        ('drive','Install',lambda:launch('sadique-installer')),
        ('page','Notepad',lambda:launch('sadique-notepad')),('switches','Controls',lambda:control(None)),('drive','Terminal',lambda:launch('xterm')),('folder','Documents',lambda:launch('sadique-files',str(Path.home()/'Documents')))]
    grid=Gtk.Grid(column_spacing=px(10),row_spacing=px(10),column_homogeneous=True)
    body.add(grid)
    def run(fn):
        w.destroy()
        fn()
    def fill(*_):
        for item in grid.get_children():grid.remove(item)
        visible=[a for a in shortcuts if search.get_text().lower().strip() in a[1].lower()]
        for i,(n,title,fn) in enumerate(visible):
            button=Gtk.Button(name='app')
            col=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(6))
            col.add(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(str(base/(n+'.svg')),px(32),px(32),True)))
            col.add(Gtk.Label(label=title))
            button.add(col)
            button.connect('clicked',lambda _,f=fn:run(f))
            grid.attach(button,i%5,i//5,1,1)
        if not visible:grid.attach(Gtk.Label(label='No matching applications'),0,0,4,1)
        grid.show_all()
    fill()
    search.connect('search-changed',fill)
    search.connect('activate',lambda _:next((b.clicked() for b in reversed(grid.get_children()) if isinstance(b,Gtk.Button)),None))
    bottom=Gtk.Box(spacing=px(12))
    body.add(bottom)
    bottom.pack_start(Gtk.Label(label='SadiqueOS',xalign=0),True,True,0)
    power=Gtk.Button(label='Power')
    power.connect('clicked',lambda _:run(lambda:launch('sadique-center','Power')))
    bottom.add(power)
    w.connect('size-allocate',lambda win,a:win.move((rect.width-a.width)//2,rect.height-px(108)-a.height))
    w.show_all()
    w.present()
    search.grab_focus()
apps=[
    ('logo','SadiqueOS',menu),('folder','Files',lambda:launch('sadique-files')),
    ('dock_writer','Writer',lambda:launch('sadique-office','writer')),
    ('drive','Store',lambda:launch('sadique-center','Store')),
    ('dock_pictures','Pictures',lambda:pick('Pictures')),
    ('browser','Browser',lambda:launch(shutil.which('netsurf-gtk') or 'netsurf')),
    ('video','Player',lambda:launch('sadique-player')),('dock_control','Settings',settings)]
dock_icons=[]
for name,title,action in apps:
    button=Gtk.Button(tooltip_text=title)
    pix=GdkPixbuf.Pixbuf.new_from_file_at_scale('/usr/local/share/sadique/'+name+'.svg',px(44),px(44),True)
    icon=Gtk.Image.new_from_pixbuf(pix)
    dock_icons.append((name,icon))
    def resize(_,event,n=name,image=icon):
        size=px(ui.options['dock']+(6 if event.type==Gdk.EventType.ENTER_NOTIFY else 0))
        image.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale('/usr/local/share/sadique/'+n+'.svg',size,size,True))
        return False
    button.connect('enter-notify-event',resize)
    button.connect('leave-notify-event',resize)
    button.add(icon)
    button.connect('clicked',lambda _,f=action:f())
    row.add(button)
def control(_):
    w,b=window('Control Center')
    w.set_name('panel')
    w.set_position(Gtk.WindowPosition.NONE)
    w.set_default_size(px(345),px(255))
    w.move(rect.width-px(380),px(70))
    b.set_border_width(px(14))
    b.set_spacing(px(12))
    def pair():
        line=Gtk.Box(spacing=px(9),homogeneous=True)
        b.add(line)
        return line
    current=forecast and forecast.get('current')
    summary='Okara    ·    '+(str(round(current['temperature_2m']))+' °C' if current else 'Weather unavailable')
    weatherbar=Gtk.Box(name='card',spacing=px(16))
    art='sun' if 6<=datetime.datetime.now(zone).hour<18 else 'moon0'
    weatherbar.add(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(str(base/'nasa'/(art+'.jpg')),px(64),px(64),True)))
    weatherbar.add(Gtk.Label(label=summary))
    b.add(weatherbar)
    radios=pair()
    for kind,title in [('wlan','Wi-Fi'),('bluetooth','Bluetooth')]:
        btn=Gtk.Button(label=title)
        btn.set_image(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(str(base/('wifi.svg' if kind=='wlan' else 'bluetooth.svg')),px(23),px(23),True)))
        btn.set_always_show_image(True)
        def toggle(button,kind=kind,title=title,change=True):
            def state():
                return subprocess.run(['rfkill','-n','-o','SOFT','list',kind],capture_output=True,text=True).stdout.strip()
            mode=state()
            if mode and change:
                subprocess.run(['rfkill','unblock' if mode.startswith('blocked') else 'block',kind])
                mode=state()
            button.set_label(title+'\n'+('Unavailable' if not mode else ('Off' if mode.startswith('blocked') else 'On')))
            button.set_sensitive(bool(mode))
        toggle(btn,change=False)
        btn.connect('clicked',toggle)
        radios.add(btn)
    output=next((l.split()[0] for l in subprocess.getoutput('xrandr').splitlines() if ' connected ' in l),None)
    def brightness(n):
        if output: subprocess.run(['xrandr','--output',output,'--brightness',str(max(n,20)/100)])
    def audio(n):
        subprocess.run(['amixer','-q','sset','Master',str(n)+'%'])
    for name,icon,initial,callback in [('light','sunlight',100,brightness),('audio','volume',50,audio)]:
        line=Gtk.Box(spacing=12)
        b.add(line)
        line.add(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(str(base/(icon+'.svg')),px(21),px(21),True)))
        slider=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,0,100,1)
        slider.set_name(name)
        slider.set_draw_value(False)
        slider.set_value(initial)
        label=Gtk.Label(label=str(initial)+'%')
        def adjust(s,cb=callback,l=label):
            value=int(s.get_value())
            cb(value)
            l.set_text(str(value)+'%')
        slider.connect('value-changed',adjust)
        if name=='audio' and subprocess.run(['amixer','sget','Master'],capture_output=True).returncode:
            slider.set_sensitive(False)
            label.set_text('N/A')
        line.pack_start(slider,True,True,0)
        line.add(label)
    buttons=pair()
    awake=Gtk.ToggleButton(label='Stay awake')
    awake.connect('toggled',lambda a: launch('xset','s','off' if a.get_active() else 'default'))
    buttons.add(awake)
    dim=Gtk.ToggleButton(label='Dim desktop')
    dim.connect('toggled',lambda a: brightness(60 if a.get_active() else 100))
    buttons.add(dim)
    b.add(Gtk.Label(label=f'SadiqueOS    ·    {rect.width} × {rect.height}'))
    power=Gtk.Button(label='Power')
    power.connect('clicked',lambda _:launch('sadique-center','Power'))
    b.add(power)
    w.show_all()
    return w
clock=Gtk.Label()
clockbtn=Gtk.Button(name='clock',tooltip_text='Control Center')
clockbtn.add(clock)
clockbtn.connect('clicked',control)
row.add(clockbtn)
rect=Gdk.Display.get_default().get_monitor(0).get_geometry()
base=Path('/usr/local/share/sadique')
zone=ZoneInfo('Asia/Karachi')
forecast=None
def weather():
    def fetch():
        global forecast
        url='https://api.open-meteo.com/v1/forecast?latitude=30.81&longitude=73.45&current=temperature_2m,weather_code&hourly=temperature_2m,weather_code&timezone=Asia%2FKarachi&forecast_days=2'
        try:
            with urllib.request.urlopen(url,timeout=10) as response:
                data=json.load(response)
            data['current']['temperature_2m']
            forecast=data
            GLib.idle_add(paint)
        except (OSError,ValueError,KeyError,TypeError):
            GLib.timeout_add_seconds(60, retry)
    threading.Thread(target=fetch,daemon=True).start()
    return True
def retry():
    if forecast is None:
        weather()
    return False
glass=Gtk.CssProvider()
dock.get_style_context().add_provider(glass,700)
def paint():
    now=datetime.datetime.now(zone)
    canvas=ImageOps.fit(Image.open(base/'wall.jpg').convert('RGB'),(rect.width,rect.height))
    if ui.options['wallpaper']==1:canvas=ImageOps.mirror(canvas)
    if ui.options['wallpaper']==2:canvas=Image.blend(canvas,Image.new('RGB',canvas.size,'#570a97'),.35)
    width,height=dock.get_size()
    if width>100:
        x=(rect.width-width)//2
        y=rect.height-height-px(14)
        sample=canvas.crop((x,y,x+width,y+height)).filter(ImageFilter.GaussianBlur(9))
        glassfile=Path.home()/'.sadique-glass.png'
        Image.blend(sample,Image.new('RGB',sample.size,'#091535'),ui.options['glass']/100).save(glassfile)
        glass.load_from_data(('#dock { background-image:url("'+glassfile.as_uri()+'"); background-size:cover; }').encode())
        halo=Image.new('L',canvas.size)
        ImageDraw.Draw(halo).rounded_rectangle((x,y,x+width,y+height),px(26),fill=82)
        canvas.paste((57,183,255),(0,0,*canvas.size),halo.filter(ImageFilter.GaussianBlur(14)))
    draw=ImageDraw.Draw(canvas)
    def label(x,y,t,size,color='white'):
        font=ImageFont.truetype('/usr/share/fonts/truetype/lato/Lato-'+('Light' if size>40 else 'Regular')+'.ttf',px(size))
        draw.text((rect.width-px(400-x),px(y)),t,font=font,anchor='mm',fill=color)
    def sky(x,y,w,hour,code=0):
        w=px(w)
        y=px(y)
        name='sun' if 6<=hour<18 else 'moon0'
        art=Image.open(base/'nasa'/(name+'.jpg')).convert('RGB').resize((w,w))
        mask=Image.new('L',(w,w))
        ImageDraw.Draw(mask).ellipse((1,1,w-2,w-2),fill=255)
        canvas.paste(art,(rect.width-px(400-x)-w//2,y-w//2),mask)
        if code>=2:
            label(x,round(y/scale)+4,'☁' if code<51 else '☂',max(18,round(w/scale/2)))
    mark=Image.open(base/'mark.png').convert('RGBA').resize((px(48),px(48)))
    canvas.paste(mark,(px(34),px(24)),mark)
    for x,y,caption,size in [(91,48,'SadiqueOS',25),(36,113,now.strftime('%I:%M %p'),60),(39,169,now.strftime('%A, %d %B'),20)]:
        face='Light' if size>40 else 'Regular'
        font=ImageFont.truetype('/usr/share/fonts/truetype/lato/Lato-'+face+'.ttf',px(size))
        draw.text((px(x),px(y)),caption,font=font,anchor='lm',fill='white')
    if forecast: sky(300,71,86,now.hour,forecast['current']['weather_code'] if forecast else 0)
    if forecast:
        data=forecast['hourly']
        label(125,133,'Okara    '+str(round(forecast['current']['temperature_2m']))+'°C',22)
        start=data['time'].index(now.strftime('%Y-%m-%dT%H:00'))+1 if now.strftime('%Y-%m-%dT%H:00') in data['time'] else 0
        for i in range(6):
            k=start+i
            if k>=len(data['time']): break
            x=56+i*57
            hour=int(data['time'][k][11:13])
            label(x,166,str(hour%12 or 12)+(' PM' if hour>=12 else ' AM'),12)
            sky(x,191,26,hour,data['weather_code'][k])
            label(x,216,str(round(data['temperature_2m'][k]))+'°',14)
        label(200,242,'Open-Meteo   ·   '+datetime.datetime.fromisoformat(forecast['current']['time']).strftime('%I:%M %p').lstrip('0'),12,'#bfcbeb')
    else:
        label(200,120,'Okara',16)
        label(200,145,'Weather unavailable   ·   Retrying',13,'#c5dbff')
    target=Path.home()/'.sadique-desktop.png'
    canvas.save(target,compress_level=1)
    subprocess.run(['feh','--no-fehbg','--bg-fill',str(target)])
    return False
last=None
def tick():
    global last
    t=datetime.datetime.now(zone).strftime('%I:%M %p').lstrip('0')
    if last!=t:
        clock.set_text(' '+t+' ')
        last=t
        paint()
    return True
def position(*_):
    width,height=dock.get_size()
    if dock.get_window() and width>60 and height>50:
        shape=cairo.Region()
        for y in range(height):
            radius=px(25)
            dy=max(0,radius-y,y-height+radius+1)
            inset=round(radius-math.sqrt(radius**2-dy*dy))
            shape.union(cairo.RectangleInt(inset,y,width-2*inset,1))
        dock.get_window().shape_combine_region(shape,0,0)
    dock.move(rect.x+(rect.width-width)//2,rect.y+rect.height-height-px(14))
dock.connect('size-allocate',position)
dock.show_all()
position()
def refresh_theme(force=False):
    if ui.read() or force:
        ui.apply()
        for name,img in dock_icons:
            size=px(max(32,min(52,ui.options['dock'])))
            img.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(str(base/(name+'.svg')),size,size,True))
        GLib.timeout_add(180,paint)
    return True
refresh_theme(True)
GLib.timeout_add_seconds(2,refresh_theme)
GLib.timeout_add(500,lambda: (tick(),False)[1])
weather()
GLib.timeout_add_seconds(5,tick)
GLib.timeout_add_seconds(1800,weather)
Gtk.main()
