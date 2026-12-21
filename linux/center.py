#!/usr/bin/python3
"""Live desktop tools. Never select or write a target disk automatically."""
import gi, os, sys, subprocess, shutil, json, getpass, signal
from pathlib import Path
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf
import midnight as ui
ui.install()
mode = sys.argv[1] if len(sys.argv)>1 else 'Home'
win = Gtk.Window()
screen = Gdk.Display.get_default().get_monitor(0).get_geometry()
win.set_default_size(min(1340,screen.width-80),min(784,screen.height-176))
win.set_position(Gtk.WindowPosition.CENTER)
ui.round_edges(win)
head = Gtk.HeaderBar(show_close_button=True)
head.set_decoration_layout(':minimize,maximize,close')
head.pack_start(ui.icon('logo',36))
win.set_titlebar(head)
win.connect('destroy', Gtk.main_quit)
root = Gtk.Box(spacing=18,border_width=16)
win.add(root)

def box(vertical=True):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,spacing=10)

def label(s,name=''):
    return Gtk.Label(label=s,xalign=0,name=name,wrap=True)

def button(title,fn,name=''):
    b=Gtk.Button(label=title,name=name)
    b.connect('clicked',lambda _:fn())
    return b

def call(*argv):
    if not shutil.which(argv[0]):return ''
    try:
        return subprocess.run(argv,capture_output=True,text=True,timeout=4).stdout.strip()
    except (OSError,subprocess.TimeoutExpired):
        return ''

def launch(*args):
    subprocess.Popen(args)

def confirm(message):
    d=Gtk.MessageDialog(transient_for=win,modal=True,text=message,buttons=Gtk.ButtonsType.OK_CANCEL)
    ok=d.run()==Gtk.ResponseType.OK
    d.destroy()
    return ok

def scroll(parent,child):
    view=Gtk.ScrolledWindow()
    view.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
    view.add(child)
    parent.pack_start(view,True,True,0)

page=box()
def card(title,extra=None):
    row=box(False)
    row.set_name('card')
    row.pack_start(label(title),True,True,0)
    if extra is not None: row.add(extra)
    page.add(row)
    return row

def toggle(title,key):
    s=Gtk.Switch(active=ui.options[key],valign=Gtk.Align.CENTER)
    s.connect('notify::active',lambda w,_:ui.change(key,w.get_active()))
    card(title,s)

def slider(title,key,low,high):
    s=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,low,high,1)
    s.set_value(ui.options[key])
    s.set_size_request(280,-1)
    s.connect('value-changed',lambda w:ui.change(key,int(w.get_value())))
    card(title,s)

def appearance():
    walls=card('Wallpaper')
    from gi.repository import GdkPixbuf
    for i,name in enumerate(['Indigo','Midnight','Violet']):
        b=button(name,lambda n=i:ui.change('wallpaper',n))
        preview=GdkPixbuf.Pixbuf.new_from_file_at_scale(str(ui.assets/'wall.jpg'),112,62,True)
        if i==1:preview=preview.flip(True)
        if i==2:preview=GdkPixbuf.Pixbuf.new_from_file_at_scale(str(ui.assets/'violet.jpg'),112,62,True)
        b.set_image(Gtk.Image.new_from_pixbuf(preview))
        b.set_image_position(Gtk.PositionType.TOP)
        b.set_always_show_image(True)
        walls.add(b)
    row=card('Accent color')
    for i,color in enumerate(ui.colors):
        b=button('',lambda n=i:ui.change('accent',n))
        b.get_child().set_markup('<span foreground="'+color+'" size="large">●</span>')
        row.add(b)
    slider('Dock glass tint','glass',30,95)
    slider('Dock icon size','dock',32,52)
    toggle('Interface animations','motion')

def accessibility():
    slider('Text size','size',13,21)
    card('The quick brown fox jumps over the lazy dog.')
    toggle('High contrast panels','contrast')
    slider('Pointer size','pointer',16,64)
    toggle('Interface animations','motion')
    card('On-screen keyboard',button('Open',lambda:launch('onboard')) if shutil.which('onboard') else label('Not installed'))

def home():
    cpu=next((l.split(':')[-1].strip() for l in Path('/proc/cpuinfo').read_text().splitlines() if l.startswith('model name')),'x86-64')
    mem=int(Path('/proc/meminfo').read_text().split()[1])/1048576
    banner=card('SadiqueOS PC   ·   '+os.uname().machine+'\n'+cpu+f'   ·   {mem:.1f} GiB RAM')
    preview=Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(str(ui.assets/'wall.jpg'),206,106,True))
    banner.add(preview)
    banner.reorder_child(preview,0)
    banner.add(ui.icon('logo',64))
    total,used,free=shutil.disk_usage(Path.home())
    bar=Gtk.ProgressBar(fraction=used/total)
    card(f'Session storage     {free/2**30:.1f} GiB free',bar)
    grid=Gtk.Grid(column_spacing=12,row_spacing=12,column_homogeneous=True)
    page.add(grid)
    art=["dock_control","wifi","dock_pictures","switches","drive","logo"]
    for i,(title,target) in enumerate([('Display & sound','System'),('Network','Network'),('Appearance','Appearance'),('Accessibility','Accessibility'),('Apps','Apps'),('System updates','Updates')]):
        b=button(title,lambda t=target:show(t))
        b.set_image(ui.icon(art[i],34))
        b.set_always_show_image(True)
        b.set_size_request(-1,70)
        grid.attach(b,i%2,i//2,1,1)

def system():
    card(f'Display    {screen.width} × {screen.height}',button('Configure',lambda:launch('arandr') if shutil.which('arandr') else launch('xterm','-hold','-e','xrandr')))
    card('Sound',button('Mixer',lambda:launch('xterm','-e','alsamixer')))
    card('Processes and memory',button('Task Manager',lambda:launch('sadique-center','Tasks')))
    card('Power',button('Options',lambda:launch('sadique-center','Power')))
    card('Disk setup',button('Review disks',lambda:launch('sadique-installer')))

def network():
    import threading
    addresses=label('Reading network interfaces…')
    page.add(addresses)
    def query():
        result=call('ip','-brief','address')
        GLib.idle_add(addresses.set_text,result or 'No network interfaces found.')
    threading.Thread(target=query,daemon=True).start()
    card('Wi-Fi and wired connections',button('Manage',lambda:launch('xterm','-e','nmtui')))

def updates():
    badge=ui.icon('store',86)
    page.add(badge)
    page.add(Gtk.Label(label='System Updates',name='heading'))
    page.add(Gtk.Label(label='Check for available updates to this installation.',name='muted'))
    card('Refresh package lists and review available updates',
         button('Check for updates',lambda:launch('xterm','-hold','-e','sh','-c','sudo apt-get update && apt list --upgradable')))
    card('Installed kernel   '+os.uname().release)
    card('Review recent package changes',button('History',lambda:launch('xterm','-hold','-e','tail','-80','/var/log/apt/history.log')))

def store():
    import threading
    catalog=[('GIMP','Photo editor','gimp','photos'),('Inkscape','Vector graphics','inkscape','images'),
             ('LibreOffice','Office suite','libreoffice','dock_writer'),('Onboard','Keyboard','onboard','switches'),
             ('VLC','Audio and video','vlc','video'),('Audacity','Sound editor','audacity','audio')]
    search=Gtk.SearchEntry(placeholder_text='Search apps')
    page.add(search)
    hero=card('Creative tools     ·     Design, edit and create.',ui.icon('store',80))
    if 'boot=casper' in Path('/proc/cmdline').read_text():hero.add(label('Live session changes are temporary.'))
    grid=Gtk.Grid(column_homogeneous=True,column_spacing=14,row_spacing=14)
    page.add(grid)
    buttons={}
    panels=[]
    for i,(title,description,pkg,icon) in enumerate(catalog):
        panel=box()
        panel.set_name('card')
        panel.add(ui.icon(icon,64))
        panel.add(Gtk.Label(label=title,name='heading'))
        panel.add(Gtk.Label(label=description,name='muted'))
        def install(p=pkg):
            if confirm('Review installation of '+p+' in the terminal?'):
                launch('xterm','-hold','-e','sh','-c','sudo apt-get update && sudo apt-get install "$1"','store',p)
        buttons[pkg]=button('Install',install,'save')
        panel.add(buttons[pkg])
        panels.append((title+' '+description,panel))
        grid.attach(panel,i%3,i//3,1,1)
    def filter_apps(entry):
        for title,panel in panels:
            panel.set_visible(entry.get_text().casefold() in title.casefold())
    search.connect('search-changed',filter_apps)
    def refresh():
        packages=call('dpkg-query','-W','-f=${Package} ${Status}\n',*buttons.keys())
        def ready():
            for pkg,b in buttons.items():
                if b.get_parent() and pkg+' install ok installed' in packages:
                    b.set_label('Installed')
                    b.set_sensitive(False)
            return False
        GLib.idle_add(ready)
    threading.Thread(target=refresh,daemon=True).start()

def keyboard():
    for name,layout,variant in [('English (US)','us',''),('Urdu (Pakistan)','pk','')]:
        card(name,button('Use keyboard',lambda l=layout,v=variant:call('setxkbmap','-layout',l,'-variant',v)))
    card('Time zone    Asia/Karachi')

pages={'Home':home,'System':system,'Network':network,'Appearance':appearance,
       'Apps':store,'Language':keyboard,'Accessibility':accessibility,'Updates':updates}
links={}
def show(name):
    for child in page.get_children():child.destroy()
    for key,b in links.items():b.set_name('selected' if key==name else 'section')
    page.add(label('Welcome, '+getpass.getuser().title() if name=='Home' else name,'heading'))
    pages[name]()
    page.show_all()

def settings():
    nav=box()
    nav.set_name('side')
    nav.set_size_request(218,-1)
    search=Gtk.SearchEntry(placeholder_text='Search settings')
    nav.add(search)
    for key,icon in zip(pages,['logo','dock_control','wifi','images','store','page','switches','drive']):
        links[key]=button(key,lambda k=key:show(k))
        links[key].set_image(ui.icon(icon,22))
        links[key].set_always_show_image(True)
        links[key].set_alignment(0,.5)
        nav.add(links[key])
    def filter_pages(entry):
        for k,b in links.items():b.set_visible(entry.get_text().casefold() in k.casefold())
    search.connect('search-changed',filter_pages)
    scroll(root,nav)
    root.set_child_packing(root.get_children()[0],False,True,0,Gtk.PackType.START)
    scroll(root,page)
    show(mode)

def tasks():
    model=Gtk.ListStore(int,str,float,float)
    tree=Gtk.TreeView(model=model,name='process')
    summary=box(False)
    summary.set_homogeneous(True)
    page.add(summary)
    meters=[]
    for name in ['CPU','Memory','Disk space']:
        panel=box()
        panel.set_name('card')
        panel.add(label(name,'muted'))
        meter=Gtk.ProgressBar(show_text=True)
        panel.add(meter)
        summary.add(panel)
        meters.append(meter)
    previous=[None]
    def measure():
        if not win.get_visible() and previous[0]:return False
        ticks=list(map(int,Path('/proc/stat').read_text().splitlines()[0].split()[1:9]))
        total,idle=sum(ticks),ticks[3]+ticks[4]
        t0,i0=previous[0] or (0,0)
        previous[0]=(total,idle)
        mem={l.split(':')[0]:int(l.split()[1]) for l in Path('/proc/meminfo').read_text().splitlines()}
        usage=shutil.disk_usage(Path.home())
        for bar,value in zip(meters,[1-(idle-i0)/max(1,total-t0),1-mem['MemAvailable']/mem['MemTotal'],usage.used/usage.total]):
            bar.set_fraction(max(0,min(1,value)))
            bar.set_text(f'{value:.0%}')
        return True
    measure()
    GLib.timeout_add_seconds(3,measure)
    for i,title in enumerate(['PID','Process','CPU %','Memory %']):
        col=Gtk.TreeViewColumn(title,Gtk.CellRendererText(ypad=6,xpad=12),text=i)
        col.set_sort_column_id(i)
        col.set_expand(i==1)
        tree.append_column(col)
    def update():
        import threading
        def collect():
            rows=call('ps','-u',str(os.getuid()),'-o','pid=,pcpu=,pmem=,comm=','--sort=-pcpu').splitlines()
            def render():
                model.clear()
                for row in rows:
                    pid,cpu,mem,name=row.split(None,3)
                    model.append([int(pid),name,float(cpu),float(mem)])
                return False
            GLib.idle_add(render)
        threading.Thread(target=collect,daemon=True).start()
    def end():
        rows,it=tree.get_selection().get_selected()
        if it is None:return
        pid,name=rows[it][:2]
        if pid>1 and pid!=os.getpid() and confirm(f'End {name} ({pid})? Unsaved work may be lost.'):
            try:os.kill(pid,signal.SIGTERM)
            except OSError:pass
            update()
    card('Current user   ·   '+getpass.getuser(),button('Refresh',update)).add(button('End task',end,'danger'))
    scroll(page,tree)
    update()

def power():
    win.set_default_size(min(720,screen.width-60),250)
    page.add(ui.icon('logo',60))
    page.add(Gtk.Label(label='Power',name='heading'))
    row=box(False)
    row.set_homogeneous(True)
    page.add(row)
    for title,action in [('Sleep','suspend'),('Restart','reboot'),('Shut down','poweroff')]:
        def run(t=title,a=action):
            if confirm(t+' now? Save open documents first.'):
                launch('systemctl',a)
                win.destroy()
        b=button(title,run,'danger' if action=='poweroff' else '')
        b.set_image(Gtk.Image.new_from_icon_name({'poweroff':'system-shutdown-symbolic','reboot':'system-reboot-symbolic','suspend':'weather-clear-night-symbolic'}[action],Gtk.IconSize.DIALOG))
        b.set_always_show_image(True)
        b.set_image_position(Gtk.PositionType.TOP)
        b.set_size_request(-1,88)
        row.add(b)
    if 'boot=casper' not in Path('/proc/cmdline').read_text():
        row.add(button('Lock',lambda:launch('dm-tool','lock')))
    page.add(button('Cancel',win.destroy))

if mode in pages:
    head.set_title('Settings')
    settings()
else:
    scroll(root,page)
    head.set_title({'Tasks':'Task Manager','Power':'Power','Store':'App Store'}[mode])
    {'Tasks':tasks,'Power':power,'Store':store}[mode]()
win.show_all()
Gtk.main()
