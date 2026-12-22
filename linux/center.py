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
win.set_default_size(min(1340,screen.width-80),min(718,screen.height-215))
def px(n):return ui.px(n,screen.width,screen.height)
def ref_px(n):return ui.ref_px(n,screen.width,screen.height)
ui.place(win,*{'Store':(.79,.745,.401),'Tasks':(.70,.668,.413),'Power':(.511,.575,.487),
              'Updates':(.68,.755,.39)}.get(mode,(.725,.786,.402)),header=72)
ui.round_edges(win)
head = Gtk.HeaderBar(show_close_button=True,has_subtitle=False)
head.set_size_request(-1,px(52))
ui.window_controls(head,win)
head.pack_start(ui.icon('logo',px(37) if mode=='Store' else 36))
win.connect('destroy', Gtk.main_quit)
root = Gtk.Box(spacing=px(15),border_width=px(13) if mode!='Store' else px(11))
style=Gtk.CssProvider()
style.load_from_data(b'''
#brandline {font-size:1.67em;font-weight:500;}
#side entry {border-radius:15px;}
#side button {border-radius:13px;}
#homeCard {border-radius:17px;}
#appname {font-weight:bold;font-size:1.12em;}
#action {font-size:1.32em;border-radius:23px;}
#action.poweroff image {color:#ff3355;} #action.poweroff {background:linear-gradient(145deg,rgba(34,59,113,.77),rgba(12,23,57,.78));}
#powerTitle {font-size:2.36em;}
#powerBrand {font-size:1.65em;}
#cancel {border-radius:30px;}
#process header button {background:#101b40;color:white;}
#process {background:#0d1735;border:1px solid #304975;}
#monitorStand {background:linear-gradient(90deg,#162753,#7588b6,#142748);border-radius:5px;}
#result {font-size:1.6em;}
#diskWarn trough, #diskWarn progress {min-height:14px;border-radius:9px;}
#diskWarn progress {background:linear-gradient(105deg,#d98a16,#ffb02e);}
#diskFull trough, #diskFull progress {min-height:14px;border-radius:9px;}
#diskFull progress {background:linear-gradient(105deg,#c81f45,#ff4d6d);}
#diskWarnLabel {color:#ffcf7d;}
#diskFullLabel {color:#ff93a6;}
''')
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),style,661)
win.add(root)
ui.integrate_header(win,head)

def box(vertical=True):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,spacing=px(10))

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
    d=Gtk.MessageDialog(transient_for=win,modal=True,text=message,buttons=Gtk.ButtonsType.OK_CANCEL);d.set_default_response(Gtk.ResponseType.CANCEL)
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
    glyphs={'High contrast':'weather-clear-night','Larger pointer':'input-mouse','Interface animations':'media-playback-start','On-screen keyboard':'input-keyboard','Screen reader':'audio-volume-high','Installed kernel':'computer','Review and install available packages':'software-update-available','Update history':'document-open-recent','Recovery':'view-refresh'}
    if title in glyphs:row.add(ui.symbol(glyphs[title],px(22)))
    row.pack_start(label(title),True,True,0)
    if extra is not None: row.add(extra)
    page.add(row)
    return row

def toggle(title,key):
    s=Gtk.Switch(active=ui.options[key],valign=Gtk.Align.CENTER)
    s.connect('notify::active',lambda w,_:ui.change(key,w.get_active()))
    card(title,s)

def slider(title,key,low,high):
    s=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,low,high,1);s.set_draw_value(False)
    s.set_value(ui.options[key])
    s.set_size_request(px(366),-1)
    value=Gtk.Label(label=str(ui.options[key])+('%' if key=='glass' else ''))
    def changed(w):
        ui.change(key,int(w.get_value()));value.set_text(str(int(w.get_value()))+('%' if key=='glass' else ''))
    s.connect('value-changed',changed)
    row=card(title,s);row.add(value)

def appearance():
    walls=card('Wallpaper')
    choices=[]
    def pick(n):
        if ui.daylight():select_style(0)
        ui.change('wallpaper',n)
        for j,widget in enumerate(choices):widget.set_name('selected' if j==n else 'wall')
    for i,name in enumerate(['Indigo','Midnight','Violet']):
        b=Gtk.Button(name='selected' if ui.options['wallpaper']==i and not ui.daylight() else 'wall',tooltip_text=name+' · Dark theme')
        b.connect('clicked',lambda _,n=i:pick(n))
        preview=GdkPixbuf.Pixbuf.new_from_file_at_scale(str(ui.assets/('crystal.jpg' if i==2 else 'creative.jpg' if i==1 else 'wall.jpg')),px(138),px(68),True)
        b.add(Gtk.Image.new_from_pixbuf(preview))
        choices.append(b)
        walls.add(b)
    theme=card('Theme')
    style_buttons=[]
    def select_style(key):
        ui.change('theme',key)
        for j,choice in enumerate(choices):choice.set_name('selected' if not ui.daylight() and ui.options['wallpaper']==j else 'wall')
        for j,button in enumerate(style_buttons):button.set_name('selected' if j==key else 'theme')
    for i,name in enumerate(['Dark','Light','Auto']):
        b=button(name,lambda n=i:select_style(n),'selected' if ui.options['theme']==i else 'theme')
        b.set_image(ui.symbol(['weather-clear-night','weather-clear','preferences-desktop-display'][i],px(17)))
        b.set_always_show_image(True)
        b.set_tooltip_text('Cyan Crystal wallpaper' if i==1 else name)
        b.set_size_request(px(126),-1)
        theme.add(b)
        style_buttons.append(b)
    row=card('Accent color')
    accents=[]
    def swatch(n):
        ui.change('accent',n)
        for i,widget in enumerate(accents):widget.set_label('✓' if i==n else '')
    for i,color in enumerate(ui.colors):
        b=button('✓' if i==ui.options['accent'] else '',lambda n=i:swatch(n))
        b.set_size_request(px(36),px(36))
        paint=Gtk.CssProvider()
        paint.load_from_data(('button {background:'+color+';border-radius:8px;padding:2px;color:#041132;}').encode())
        b.get_style_context().add_provider(paint,730)
        row.add(b)
        accents.append(b)
    slider('Glass transparency','glass',30,95)
    toggle('Reduce motion','motion')
    card('Dock',label('Centered, medium size','badge'))

def accessibility():
    page.add(label('Make SadiqueOS easier to see, hear and use.','muted'))
    textrow=box(False)
    textrow.set_name('card')
    textcol=box()
    textcol.add(label('Text size','appname'))
    textcol.add(label('Make text easier to read','tag'))
    size=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,13,21,1)
    size.set_value(ui.options['size'])
    size.set_draw_value(False)
    sample=label('The quick brown fox jumps over the lazy dog.')
    sample.set_max_width_chars(24)
    def resize_size(widget):
        value=int(widget.get_value())
        sample.set_markup('<span size="'+str(value*800)+'">The quick brown fox jumps over the lazy dog.</span>')
        ui.change('size',value)
    size.connect('value-changed',resize_size)
    textcol.add(size)
    textrow.add(ui.symbol('format-text-bold',px(25)))
    textrow.pack_start(textcol,True,True,0)
    textrow.add(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
    preview=box()
    preview.add(label('Sample text','appname'))
    preview.add(sample)
    textrow.add(preview)
    page.add(textrow)
    toggle('High contrast','contrast')
    slider('Larger pointer','pointer',16,64)
    toggle('Reduce motion','motion')
    for title,command in [('On-screen keyboard','onboard'),('Screen reader','orca')]:
        def tool(program=command):
            if shutil.which(program):launch(program)
            elif confirm('Review installation of '+program+'?'):
                launch('xterm','-hold','-e','sh','-c','sudo apt-get update && sudo apt-get install "$1"','accessibility',program)
        card(title,button('Open' if shutil.which(command) else 'Install',tool))

def banner_pc():
    cpu=next((l.split(':')[-1].strip() for l in Path('/proc/cpuinfo').read_text().splitlines() if l.startswith('model name')),'x86-64')
    mem=int(Path('/proc/meminfo').read_text().split()[1])/1048576
    banner=box(False)
    banner.set_name('card')
    banner.set_spacing(px(32))
    banner.set_size_request(-1,px(189))
    monitor=box()
    monitor.set_spacing(0)
    preview=Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(str(ui.assets/'wall.jpg'),px(213),px(119),True))
    preview.set_name('monitor')
    monitor.add(preview)
    for width,height in [(31,12),(98,4)]:
        base=Gtk.Box(name='monitorStand',halign=Gtk.Align.CENTER)
        base.set_size_request(px(width),px(height))
        monitor.add(base)
    monitor.set_valign(Gtk.Align.CENTER)
    banner.pack_start(monitor,True,False,0)
    banner.add(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
    desc=box()
    desc.set_valign(Gtk.Align.CENTER)
    brand=box(False)
    brand.add(ui.icon('logo',px(33)))
    brand.add(label('SadiqueOS PC','heading'))
    desc.add(brand)
    desc.add(label(cpu[:45]+f'\n64-bit     •     {mem:.1f} GiB RAM','tag'))
    about=button('ⓘ   About',lambda:show('System'))
    about.set_halign(Gtk.Align.START)
    desc.add(about)
    banner.pack_start(desc,True,True,0)
    page.add(banner)

def home():
    banner_pc()
    total,used,free=shutil.disk_usage(Path.home())
    grid=Gtk.Grid(column_spacing=px(12),row_spacing=px(12),column_homogeneous=True)
    page.add(grid)
    net=any(p.read_text().strip()=='up' for p in Path('/sys/class/net').glob('*/operstate'))
    disk_fraction=used/total if total else 0
    storage_caption=f'{used/2**30:.1f} GiB of {total/2**30:.1f} GiB used'
    if disk_fraction>0.90:storage_caption+=f'  ·  {disk_fraction:.0%} — drive almost full'
    elif disk_fraction>0.75:storage_caption+=f'  ·  {disk_fraction:.0%} — drive filling up'
    cards=[
        ('Display','Resolution, scale, brightness','display',lambda:show('System')),
        ('Network','Connected' if net else 'Check connections','network',lambda:show('Network')),
        ('Sound','Output, input, volume','speaker',lambda:launch('xterm','-e','alsamixer')),
        ('Power','Sleep, restart and lock','power',lambda:launch('sadique-center','Power')),
        ('Storage',storage_caption,'drive',lambda:launch('sadique-files')),
        ('System updates','Check for updates','update',lambda:show('Updates'))]
    for i,(title,caption,art,fn) in enumerate(cards):
        b=Gtk.Button()
        b.connect('clicked',lambda _,f=fn:f())
        line=box(False)
        line.set_spacing(px(14))
        line.add(ui.icon(art,px(43)))
        details=box()
        details.set_spacing(3)
        details.add(label(title,'appname'))
        b.set_name('homeCard')
        caption_name='tag'
        if title=='Storage' and disk_fraction>0.90:caption_name='diskFullLabel'
        elif title=='Storage' and disk_fraction>0.75:caption_name='diskWarnLabel'
        details.add(label(caption,caption_name))
        if title=='Storage':
            bar_name='diskFull' if disk_fraction>0.90 else 'diskWarn' if disk_fraction>0.75 else 'diskbar'
            details.add(Gtk.ProgressBar(fraction=disk_fraction,name=bar_name))
        line.pack_start(details,True,True,0)
        line.add(label('›','heading'))
        b.add(line)
        b.set_size_request(-1,px(72))
        grid.attach(b,i%2,i//2,1,1)

def system():
    card('SadiqueOS PC    •    '+os.uname().machine+'    •    Linux '+os.uname().release,ui.icon('logo',42))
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
    page.add(ui.icon('update',px(82)))
    result=Gtk.Label(label='Review available updates',name='result')
    page.add(result)
    check=button('Check for updates',lambda:launch('xterm','-hold','-e','sh','-c','sudo apt-get update && apt list --upgradable'),'save')
    check.set_halign(Gtk.Align.CENTER)
    check.set_size_request(px(170),px(36))
    page.add(check)
    card('Installed kernel   '+os.uname().release,ui.symbol('computer'))
    card('Review and install available packages',button('Review',lambda:launch('xterm','-hold','-e','sh','-c','sudo apt-get update && sudo apt-get upgrade')))
    card('Update history',button('History',lambda:launch('xterm','-hold','-e','tail','-80','/var/log/apt/history.log')))
    card('Recovery',button('Boot options',lambda:show('System')))

def store():
    import threading
    catalog=[('Firefox','A fast, private web browser','firefox','firefox'),
             ('VLC','Play almost any media','vlc','vlc'),('GIMP','Powerful image editing','gimp','gimp'),
             ('LibreOffice','A complete office suite','libreoffice','libreoffice'),
             ('Inkscape','Vector graphics','inkscape','images'),('Onboard','Keyboard','onboard','switches'),
             ('Audacity','Sound editor','audacity','audio'),('Thunderbird','Email','thunderbird','mail'),
             ('Calculator','Calculations','galculator','calculator')]
    groups={'Internet':{'firefox','thunderbird'},'Creative':{'gimp','inkscape','audacity'},
            'Office':{'libreoffice','galculator'},'Media':{'vlc','audacity'},'Accessibility':{'onboard'}}
    compact=screen.height<900
    style=Gtk.CssProvider()
    style.load_from_data(b'''
    #market {border:1px solid #426ab0;border-radius:21px;padding:9px;background:linear-gradient(140deg,#20396d,#0b1537,#132045);}
    #market #tag {font-size:.82em;}
    #market #save, #creative #save {border-radius:24px;padding:5px 18px;background:linear-gradient(155deg,#0752ae,#01a9ca,#0a5dd1);}
    #market #save:disabled {background:#24375a;}
    #creative {border:1px solid #714cce;padding:22px 46px;background-position:center 20%;}
    #creative #hero {font-size:2.5em;font-weight:bold;}
    #market #caption {font-size:1.36em;font-weight:500;}
    #market {border-color:#325994;box-shadow:inset 0 1px 10px rgba(76,143,232,.24);}
    #market #save {border-radius:23px;box-shadow:inset 0 1px 9px #09c5ef;}
    #creative #hero {font-size:2.92em;font-weight:500;}
    #creative {background-position:center 20%;border-radius:24px;}
    #side button {font-size:1.19em;}
    headerbar entry {border-radius:24px; padding:9px 18px;}
    #market #tag {font-size:.90em;}
    '''+(b'''
    #market {padding:6px;}
    #market #caption {font-size:1.12em;}
    #creative {padding:12px 24px;}
    #creative #hero {font-size:2.15em;}
    ''' if compact else b''))
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),style,675)
    search=Gtk.SearchEntry(placeholder_text='Search apps, tools, and more',width_chars=54)
    if mode=='Store':
        head.set_custom_title(search)
        head.set_size_request(-1,px(57))
        search.set_size_request(px(480),-1)
    else:page.add(search)
    hero=box()
    hero.set_name('creative')
    hero.set_size_request(-1,px(193 if compact else 222))
    hero.set_spacing(px(7 if compact else 11))
    hero_title=label('Creative tools','hero')
    hero_title.set_margin_top(px(7 if compact else 15))
    hero.add(hero_title)
    hero.add(label('Design, create, and bring your\nideas to life with powerful apps.'))
    explore=button('Explore',lambda:(categories.set_active(1),filter_apps('Categories')),'save')
    explore.set_size_request(px(116),px(37))
    explore.set_halign(Gtk.Align.START)
    hero.add(explore)
    page.add(hero)
    group=label('Essential apps','heading')
    group.set_margin_top(ref_px(19))
    page.add(group)
    categories=Gtk.ComboBoxText()
    for name in groups:categories.append_text(name)
    categories.set_active(0)
    categories.set_no_show_all(True)
    page.add(categories)
    grid=Gtk.Grid(column_homogeneous=True,column_spacing=px(11),row_spacing=px(42))
    page.add(grid)
    buttons={}
    panels=[]
    installed=set()
    active=['Discover']
    def filter_apps(which):
        active[0]=which
        query=search.get_text().casefold().strip()
        n=0
        for title,pkg,panel in panels:
            show_it=query in (title+' '+pkg).casefold() and (which=='Discover' or which=='Installed' and pkg in installed or which=='Categories' and pkg in groups[categories.get_active_text()])
            panel.set_visible(show_it)
            if show_it:
                grid.child_set_property(panel,'left-attach',n%4)
                grid.child_set_property(panel,'top-attach',n//4)
                n+=1
        categories.set_visible(which=='Categories')
        hero.set_visible(which=='Discover' and not query)
        group.set_text(('Essential apps' if which=='Discover' else which) if n else 'No matching applications')
        for key,b in tabs.items():b.set_name('selected' if which==key else 'section')
    categories.connect('changed',lambda _:filter_apps('Categories'))
    tabs={}
    update_badge=None
    if mode=='Store':
        nav=box()
        nav.set_name('side')
        nav.set_size_request(ref_px(279),-1)
        nav.set_spacing(px(6))
        nav.set_margin_top(px(13))
        for title,art in [('Discover','non-starred'),('Categories','view-app-grid'),('Installed','folder-download'),('Updates','view-refresh')]:
            btn=button('',lambda t=title:launch('sadique-center','Updates') if t=='Updates' else filter_apps(t))
            btn.set_size_request(-1,ref_px(50))
            if btn.get_child():btn.remove(btn.get_child())
            line=Gtk.Box(spacing=px(12))
            line.add(ui.symbol(art,px(22)))
            line.pack_start(Gtk.Label(label=title,xalign=0),title!='Updates',True,0)
            if title=='Updates':
                # Real count only: stays hidden until apt reports one.
                update_badge=Gtk.Label(label='',name='badge')
                update_badge.set_size_request(px(24),px(24))
                update_badge.set_no_show_all(True)
                update_badge.hide()
                line.add(update_badge)
            btn.add(line)
            nav.add(btn)
            tabs[title]=btn
        root.pack_start(nav,False,True,0)
        root.reorder_child(nav,0)
    for i,(title,description,pkg,icon) in enumerate(catalog):
        panel=box()
        panel.set_name('market')
        panel.set_spacing(px(3 if compact else 4))
        panel.set_size_request(-1,px(176 if compact else 189))
        panel.add(ui.icon(icon,px(66 if compact else 72)))
        panel.add(Gtk.Label(label=title,name='caption'))
        panel.add(Gtk.Label(label=description,name='tag',ellipsize=3))
        def install(p=pkg):
            note='Live session changes are temporary. ' if 'boot=casper' in Path('/proc/cmdline').read_text() else ''
            if p in ('firefox','thunderbird'):note+='Ubuntu may require Snap support. '
            if confirm(note+'Review installation of '+p+' in the terminal?'):
                launch('xterm','-hold','-e','sh','-c','sudo apt-get update && sudo apt-get install "$1"','store',p)
        buttons[pkg]=button('Install',install,'save')
        buttons[pkg].set_size_request(ref_px(125),ref_px(43))
        buttons[pkg].set_halign(Gtk.Align.CENTER)
        panel.pack_end(buttons[pkg],False,False,px(4))
        panels.append((title+' '+description,pkg,panel))
        grid.attach(panel,i%4,i//4,1,1)
    search.connect('changed',lambda _:filter_apps(active[0]))
    if mode=='Store':
        global store_controls
        store_controls=(search,panels,buttons,tabs,categories,explore)
        tabs['Discover'].grab_focus()
        if len(sys.argv)>2:GLib.idle_add(lambda:search.set_text(sys.argv[2]))
    def refresh():
        packages=call('dpkg-query','-W','-f=${Package} ${Status}\n',*buttons.keys())
        if update_badge is not None:
            # Cached package lists only; never run apt-get update or sudo here.
            listing=call('apt','list','--upgradable')
            count=sum(1 for row in listing.splitlines() if '[upgradable from' in row)
            def show_badge():
                if count>0:
                    update_badge.set_text(str(count) if count<100 else '99+')
                    update_badge.set_tooltip_text(f'{count} package update{"s" if count!=1 else ""} available')
                    update_badge.show()
                else:
                    update_badge.hide()
                return False
            GLib.idle_add(show_badge)
        def ready():
            for pkg,b in buttons.items():
                if b.get_parent() and pkg+' install ok installed' in packages:
                    installed.add(pkg)
                    b.set_label('Installed')
                    b.set_sensitive(False)
            if grid.get_visible():filter_apps(active[0])
            return False
        GLib.idle_add(ready)
    threading.Thread(target=refresh,daemon=True).start()

def bluetooth():
    card('Bluetooth devices',button('Manage',lambda:launch('xterm','-hold','-e','bluetoothctl')) if shutil.which('bluetoothctl') else label('Service unavailable'))
    card('Wireless adapters',button('Show status',lambda:launch('xterm','-hold','-e','rfkill','list')))

def accounts():
    card('Signed in as   '+getpass.getuser(),ui.symbol('avatar-default',38))
    if 'boot=casper' not in Path('/proc/cmdline').read_text():
        card('Password',button('Change password',lambda:launch('xterm','-hold','-e','passwd')))
        card('Leave this session running',button('Lock',lambda:launch('dm-tool','lock')))

def privacy():
    mgr=Gtk.RecentManager.get_default()
    def clear():
        if confirm('Remove the recent file list? Files on disk will remain.'):mgr.purge_items()
    card('Recent files',button('Clear history',clear))
    card('Review network connections',button('Network',lambda:show('Network')))
    card('Review your running applications',button('Task Manager',lambda:launch('sadique-center','Tasks')))

def keyboard():
    for name,layout,variant in [('English (US)','us',''),('Urdu (Pakistan)','pk','')]:
        card(name,button('Use keyboard',lambda l=layout,v=variant:call('setxkbmap','-layout',l,'-variant',v)))
    card('Time zone    Asia/Karachi')

pages={'Home':home,'System':system,'Network':network,'Bluetooth':bluetooth,'Appearance':appearance,
       'Apps':store,'Accounts':accounts,'Language':keyboard,'Accessibility':accessibility,'Privacy':privacy,'Updates':updates}
links={}
def show(name):
    for child in page.get_children():child.destroy()
    for key,b in links.items():b.set_name('selected' if key==name else 'section')
    title='Welcome, '+getpass.getuser().title()+'.' if name=='Home' else 'System Updates' if name=='Updates' else name
    page.add(label(title,'brandline'))
    pages[name]()
    page.show_all()

def settings():
    nav=box()
    nav.set_name('side')
    nav.set_size_request(px(209),-1)
    nav.set_spacing(px(2))
    search=Gtk.SearchEntry(placeholder_text='Search settings')
    nav.add(search)
    for key,icon in zip(pages,['go-home','computer','network-wireless','bluetooth','applications-graphics','view-grid','avatar-default','preferences-desktop-keyboard','preferences-desktop-accessibility','changes-prevent','view-refresh']):
        links[key]=button(key,lambda k=key:show(k))
        links[key].set_image(ui.symbol(icon,px(18)))
        links[key].set_size_request(-1,px(27))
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
    links[mode].grab_focus()

def tasks():
    # Keep a short history in memory. Only the current user's own tasks can be stopped.
    from collections import deque
    import threading
    nav=box()
    nav.set_name('side')
    nav.set_size_request(px(192),-1)
    nav.set_spacing(px(11))
    root.pack_start(nav,False,True,0)
    root.reorder_child(nav,0)
    summary=box(False)
    summary.set_size_request(-1,px(73))
    summary.set_homogeneous(True)
    page.add(summary)
    panels={}
    content=Gtk.Stack()
    content.set_homogeneous(False)
    page.pack_start(content,True,True,0)
    def section(title):
        panel=box()
        content.add_named(panel,title)
        panels[title]=panel
        return panel
    proc=section('Processes')
    charts=section('Performance')
    startup=section('Startup apps')
    services=section('Services')
    samples=[deque(maxlen=45) for _ in range(3)]
    palette=[(.04,.91,1),(.64,.39,.99),(.03,.94,.8)]
    def plot(widget,cr,index):
        w,h=widget.get_allocated_width(),widget.get_allocated_height()
        values=samples[index]
        cr.set_source_rgba(.6,.8,1,.12)
        cr.set_line_width(1)
        for y in range(1,5):
            cr.move_to(0,h*y/5)
            cr.line_to(w,h*y/5)
        cr.stroke()
        if not values:return
        cr.set_source_rgb(*palette[index])
        cr.set_line_width(2.6)
        pts=list(values)
        if len(pts)==1:pts*=2
        for j,v in enumerate(pts):cr.line_to(w*j/(len(pts)-1),h-4-(h-8)*v)
        cr.stroke()
    meters=[]
    for i,name in enumerate(['CPU','Memory','Disk']):
        panel=box(False)
        panel.set_name('card')
        desc=box()
        desc.set_spacing(2)
        desc.add(label(name,'tag'))
        num=label('…','heading')
        desc.add(num)
        panel.add(desc)
        small=Gtk.DrawingArea()
        small.set_size_request(px(53),px(35))
        small.connect('draw',plot,i)
        panel.pack_start(small,True,True,0)
        summary.add(panel)
        detail=Gtk.DrawingArea()
        detail.set_size_request(-1,px(67))
        detail.connect('draw',plot,i)
        charts.add(label(name,'muted'))
        charts.pack_start(detail,True,True,0)
        meters.append((num,small,detail))
    previous=[None]
    def measure():
        if not win.get_visible() and previous[0]:return False
        ticks=list(map(int,Path('/proc/stat').read_text().splitlines()[0].split()[1:9]))
        total,idle=sum(ticks),ticks[3]+ticks[4]
        t0,i0=previous[0] or (0,0)
        previous[0]=(total,idle)
        mem={l.split(':')[0]:int(l.split()[1]) for l in Path('/proc/meminfo').read_text().splitlines()}
        usage=shutil.disk_usage(Path.home())
        for i,value in enumerate([1-(idle-i0)/max(1,total-t0),1-mem['MemAvailable']/mem['MemTotal'],usage.used/usage.total]):
            samples[i].append(max(0,min(1,value)))
            num,small,detail=meters[i]
            num.set_text(f'{value:.0%}')
            small.queue_draw()
            detail.queue_draw()
        return True
    measure()
    GLib.timeout_add(1600,measure)
    model=Gtk.ListStore(int,str,float,float,GdkPixbuf.Pixbuf,str)
    tree=Gtk.TreeView(model=model,name='process')
    for i,title in [(1,'Name'),(2,'CPU'),(3,'Memory')]:
        col=Gtk.TreeViewColumn(title)
        renderer=Gtk.CellRendererText(ypad=px(9),xpad=12)
        if i==1:
            img=Gtk.CellRendererPixbuf()
            col.pack_start(img,False)
            col.add_attribute(img,'pixbuf',4)
        col.pack_start(renderer,True)
        if i<2:col.add_attribute(renderer,'text',i)
        else:
            def number(column,cell,rows,it,index):
                cell.set_property('text',f'{rows[it][index]:.1f}'+('%' if index==2 else ' MB'))
            col.set_cell_data_func(renderer,number,i)
        col.set_sort_column_id(i)
        col.set_expand(i==1)
        tree.append_column(col)
    scroll(proc,tree)
    def marker(pid):
        try:return Path('/proc',str(pid),'stat').read_text().rsplit(')',1)[1].split()[19]
        except (IndexError,OSError):return ''
    def update():
        def collect():
            rows=call('ps','-u',str(os.getuid()),'-o','pid=,pcpu=,rss=,comm=','--sort=-pcpu').splitlines()
            def render():
                if not tree.get_parent():return False
                model.clear()
                for row in rows:
                    fields=row.split(None,3)
                    if len(fields)!=4:continue
                    pid,cpu,rss,name=fields
                    icon=next((asset for text,asset in [('files','folder'),('office','dock_writer'),('player','video'),('mpv','video'),('netsurf','browser'),('shell','logo'),('center','dock_control')] if text in name.lower()),'page')
                    model.append([int(pid),name,float(cpu),float(rss)/1024,ui.pix(icon,px(27)),marker(pid)])
                return False
            GLib.idle_add(render)
        threading.Thread(target=collect,daemon=True).start()
    def end():
        rows,it=tree.get_selection().get_selected()
        if it is None:return
        pid,name=rows[it][:2]
        key=rows[it][5]
        if pid>1 and pid!=os.getpid() and key and confirm(f'End {name} ({pid})? Unsaved work may be lost.'):
            if key==marker(pid):
                try:os.kill(pid,signal.SIGTERM)
                except OSError:pass
            update()
    footer=box(False)
    footer.pack_start(label('Current user   ·   '+getpass.getuser(),'tag'),True,True,0)
    footer.add(button('Refresh',update))
    footer.add(button('End task',end,'save'))
    proc.add(footer)
    links={}
    svc=label('Reading services…')
    scroll(services,svc)
    def switch(name):
        for title,link in links.items():link.set_name('selected' if name==title else 'section')
        content.set_visible_child_name(name)
        if name=='Services':
            def read():
                names=call('systemctl','list-units','--type=service','--plain','--no-pager','--no-legend')
                GLib.idle_add(svc.set_text,'\n'.join('   '.join(line.split()[:4]) for line in names.splitlines()) or 'No services reported.')
            threading.Thread(target=read,daemon=True).start()
    for title,sym in zip(panels,['view-list','utilities-system-monitor','system-run','preferences-system']):
        b=button(title,lambda t=title:switch(t))
        b.set_image(ui.symbol(sym,px(24)))
        b.set_size_request(-1,px(48))
        b.set_always_show_image(True)
        b.set_alignment(0,.5)
        links[title]=b
        nav.add(b)
    startup.add(label('Desktop session','heading'))
    startup.add(label('Openbox\nSadiqueOS desktop shell\nOkara weather service','card'))
    startup.add(label('The installer opens only when selected in the live boot menu.','muted'))
    links['Processes'].set_name('selected')
    update()

def power():
    win.set_decorated(False)
    brand=box(False)
    brand.set_halign(Gtk.Align.CENTER)
    brand.add(ui.icon('logo',px(44)))
    brand.add(label('SadiqueOS','powerBrand'))
    page.add(brand)
    page.add(Gtk.Label(label='Power',name='powerTitle'))
    root.set_border_width(px(19))
    page.set_valign(Gtk.Align.CENTER)
    page.set_spacing(px(16))
    win.connect('key-press-event',lambda _,e:win.destroy() if e.keyval==Gdk.KEY_Escape else False)
    row=box(False)
    row.set_spacing(px(13))
    row.set_homogeneous(True)
    page.add(row)
    for title,action in [('Sleep','suspend'),('Restart','reboot'),('Shut down','poweroff')]:
        def run(t=title,a=action):
            if confirm(t+' now? Save open documents first.'):
                launch('systemctl',a)
                win.destroy()
        b=button(title,run,'action')
        if action=='poweroff':b.get_style_context().add_class('poweroff')
        b.set_image(ui.symbol({'poweroff':'system-shutdown','reboot':'view-refresh','suspend':'weather-clear-night'}[action],px(38)))
        b.set_always_show_image(True)
        b.set_image_position(Gtk.PositionType.TOP)
        b.set_size_request(-1,px(128))
        row.add(b)
    if 'boot=casper' not in Path('/proc/cmdline').read_text():
        lock=button('Lock',lambda:(launch('dm-tool','lock'),win.destroy()))
        lock.set_name('action')
        lock.set_always_show_image(True)
        lock.set_image_position(Gtk.PositionType.TOP)
        lock.set_image(ui.symbol('system-lock-screen',px(38)))
        row.add(lock)
        out=button('Log out',lambda:(launch('openbox','--exit'),win.destroy()) if confirm('Log out now? Save open documents first.') else None)
        out.set_name('action');out.set_always_show_image(True);out.set_image_position(Gtk.PositionType.TOP);out.set_image(ui.symbol('system-log-out',px(38)));row.add(out)
    cancel=button('Cancel',win.destroy,'cancel')
    cancel.set_halign(Gtk.Align.CENTER)
    cancel.set_size_request(px(172),px(45))
    page.add(cancel)

if mode in pages:
    head.set_title('Settings')
    ui.title(head,'Settings')
    settings()
else:
    scroll(root,page)
    head.set_title({'Tasks':'Task Manager','Power':'Power','Store':'App Store'}[mode])
    if mode=='Store':
        brand=Gtk.Label(xalign=0)
        brand.set_markup('<span size="x-large">SadiqueOS</span>\n<small>App Store</small>')
        head.pack_start(brand)
    else:ui.title(head,'SadiqueOS    │    Task Manager' if mode=='Tasks' else head.get_title())
    {'Tasks':tasks,'Power':power,'Store':store}[mode]()
# Fade in only when interface motion is enabled; Reduce motion shows the
# window at full opacity immediately.  (options['motion'] is the existing
# animations-enabled flag used by midnight/shell.)
if ui.options.get('motion',True):win.set_opacity(0)
win.show_all()
if ui.options.get('motion',True):
    fade_step=[0]
    def fade_in():
        fade_step[0]+=1
        win.set_opacity(min(1,fade_step[0]/12))
        return fade_step[0]<12
    GLib.timeout_add(16,fade_in)
if mode=='Power':head.hide()
if mode=='Store':store_controls[3]['Discover'].grab_focus()
elif mode in pages:links[mode].grab_focus()
Gtk.main()
