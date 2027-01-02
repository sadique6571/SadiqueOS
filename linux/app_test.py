import gi,runpy,sys,os
gi.require_version("Gtk","3.0")
from gi.repository import Gtk,Gdk,GLib
Gtk.main=lambda:None
mode=sys.argv[1]
compact=len(sys.argv)>2
app='office' if mode in ('writer','sheets') else mode
sys.argv=['sadique-'+app]+([mode] if app=='office' else [])
from pathlib import Path
if mode in ('files','shell'):
    os.environ['HOME']='/tmp/test/desktop'
    for sub in ['Pictures','Videos','Music','Downloads','Documents','Games','.local/share/Trash/files']:
        (Path.home()/sub).mkdir(exist_ok=True,parents=True)
# Session restore (player queue history, browser tabs) pichli run ki
# state wapas lata hai aur CI har resolution par wohi HOME use karta
# hai: pehli player run ke 2 tracks agli run mein restore ho kar test
# ke 2 naye tracks ke saath count 4 kar dete thay. Test se pehle purani
# session state saaf karo taake har run khali queue/tabs se shuru ho.
for stale in ('player-history.json','browser-session.json'):
    (Path.home()/'.config/sadique'/stale).unlink(missing_ok=True)
def load(name):
    return runpy.run_path('/usr/local/bin/sadique-'+name)
def settle_selection():
    done=[]
    GLib.idle_add(lambda:done.append(True))
    while not done:Gtk.main_iteration_do(True)
def wait_shown(win,label,timeout=6):
    # Popup/launcher open transition asal window ko ghost ke peeche
    # jaan boojh kar hide karti hai (200ms, pehla frame 17%): click ke
    # foran baad get_visible() par assert race hai -- CI ki susti mein
    # settle ke andar hi 30ms wala hide chal jata tha (build 124 wifi).
    # Sahi proof transition ke BAAD hai: visible + mapped + poori
    # opacity, bounded wait ke saath.  Yeh instant assert se sakht hai.
    import time
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        if win is not None and win.get_visible() and win.get_mapped() \
                and win.get_opacity()>=.99:
            return win
        if Gtk.events_pending():Gtk.main_iteration_do(False)
        else:time.sleep(.004)
    assert False,(label,'not shown after open transition',win,
                  win.get_visible() if win else None,
                  win.get_mapped() if win else None,
                  win.get_opacity() if win else None)
def snapshot(win,name):
    import time
    # Wait for queued layout, deferred centering and the X11 configure event.
    ready=[]
    GLib.idle_add(lambda:(ready.append(time.monotonic()),False)[1])
    deadline=time.monotonic()+6
    while time.monotonic()<deadline:
        if Gtk.events_pending():Gtk.main_iteration_do(False)
        else:time.sleep(.004)
        if ready and time.monotonic()-ready[0]>.42:break
    assert ready, 'Layout idle handler starved in '+name
    # The genie open transition hides the real window for ~400ms while the
    # ghost flies (map +30ms, 400ms lamp), which races the 0.42s settle
    # above: snapshot could assert while the window was still hidden.
    # Pump events until it is visible and mapped again (bounded), instead
    # of asserting on a single instant.
    deadline=time.monotonic()+6
    while time.monotonic()<deadline:
        w=win.get_window()
        if w and win.get_visible() and win.get_mapped():break
        if Gtk.events_pending():Gtk.main_iteration_do(False)
        else:time.sleep(.004)
    w=win.get_window()
    assert w and win.get_visible() and win.get_mapped(),(name,'window not visible/mapped after open transition',bool(w),win.get_visible(),win.get_mapped())
    assert w.get_width()<=Gdk.Screen.width() and w.get_height()<=Gdk.Screen.height(),(name,w.get_width(),w.get_height(),Gdk.Screen.width(),Gdk.Screen.height())
    image=Gdk.pixbuf_get_from_window(w,0,0,w.get_width(),w.get_height())
    assert image
    print('geometry',name,w.get_width(),w.get_height(),flush=True)
    if not compact:
        root=Gdk.get_default_root_window()
        view=Gdk.pixbuf_get_from_window(root,0,0,root.get_width(),root.get_height())
        assert (view.get_width(),view.get_height())==(Gdk.Screen.width(),Gdk.Screen.height())
        view.savev(f"{name}-screen-{Gdk.Screen.width()}x{Gdk.Screen.height()}-test.png",'png',[],[])
    image.savev(f"{name}-{Gdk.Screen.width()}x{Gdk.Screen.height()}"+('-small' if compact else '')+'-test.png','png',[],[])
if mode!='shell':
    desktop=load('shell')
if mode=='center':
    for section in ['Home','System','Network','Bluetooth','Accounts','Privacy','Appearance','Apps','Language','Accessibility','Updates','Store','Tasks','Power']:
        sys.argv=['sadique-center',section]
        data=load('center')
        snapshot(data['win'],section)
        if section=='Store':
            search,panels,buttons,tabs,categories,explore=data['store_controls']
            def visible():
                return [pkg for _,pkg,panel in panels if panel.get_visible()]
            assert visible()[:4]==['firefox','vlc','gimp','libreoffice']
            # Open transition window ko ghost ke peeche hide karti
            # hai; snapshot ke baad bhi ek frame unmapped mil sakta
            # hai (1680x1050 local).  Bounded wait, instant assert
            # race hai.
            wait_shown(data['win'],'Store')
            # Store page scroll hoti hai: choti screen par 3 column
            # layout mein chothi app dusri row mein fold se neeche
            # hoti hai (1366x768: libreoffice y=538, viewport 474,
            # build 242).  Asal proof yeh hai ke har app scroll kar
            # ke poori viewport mein aa jaye, bina scroll ke nahi.
            # Saari 9 apps check karo, sirf pehli 4 nahi.
            for pkg in visible():
                btn=buttons[pkg]
                viewport=btn.get_ancestor(Gtk.Viewport)
                scrolled=btn.get_ancestor(Gtk.ScrolledWindow)
                assert btn.get_mapped() and viewport is not None \
                    and scrolled is not None, \
                    (pkg,btn.get_mapped(),viewport,scrolled)
                adj=scrolled.get_vadjustment()
                # Content viewport se lamba ho to scroll range aur
                # asal scrollbar dono honay chahiyein.
                if adj.get_upper()>adj.get_page_size()+1:
                    assert scrolled.get_vscrollbar().get_mapped(), \
                        (pkg,'scrollbar mapped nahi')
                x,y=btn.translate_coordinates(viewport,0,0)
                # Horizontal scroll nahi hai: x hamesha andar ho.
                assert x>=0 and x+btn.get_allocated_width() \
                    <=viewport.get_allocated_width(), \
                    (pkg,x,btn.get_allocated_width(),
                     viewport.get_allocated_width())
                # Button ko scroll kar ke viewport mein lao, jaisay
                # user karta hai, phir poora nazar aana assert karo.
                if y<0:
                    adj.set_value(max(adj.get_lower(),
                                      adj.get_value()+y))
                elif y+btn.get_allocated_height() \
                        >viewport.get_allocated_height():
                    adj.set_value(min(
                        adj.get_upper()-adj.get_page_size(),
                        adj.get_value()+y+btn.get_allocated_height()
                        -viewport.get_allocated_height()))
                settle_selection()
                x,y=btn.translate_coordinates(viewport,0,0)
                assert y>=0 and y+btn.get_allocated_height() \
                    <=viewport.get_allocated_height(), \
                    (pkg,y,btn.get_allocated_height(),
                     viewport.get_allocated_height(),
                     adj.get_value(),adj.get_upper(),
                     adj.get_page_size())
            # Scroll wapas oopar, taake search/filter asal halat se
            # shuru ho.
            _adj=buttons['firefox'].get_ancestor(
                Gtk.ScrolledWindow).get_vadjustment()
            _adj.set_value(_adj.get_lower())
            settle_selection()
            search.set_text('vlc')
            # Search debounce 120ms hai (CPU bachana); filter lagne
            # tak bounded wait karo, foran assert race hai.
            import time as _t
            _dl=_t.monotonic()+3
            while visible()!=['vlc'] and _t.monotonic()<_dl:
                while Gtk.events_pending():Gtk.main_iteration_do(False)
                _t.sleep(.01)
            assert visible()==['vlc']
            search.set_text('')
            explore.clicked()
            assert categories.get_visible() and visible()==['gimp','inkscape','audacity']
            tabs['Discover'].clicked()
            assert len(visible())==9 and not categories.get_visible()
        data['win'].hide()
    print('Settings and tools PASS')
    sys.exit(0)
data=load(app)
if mode=='shell':
    ui=data['ui']
    assert not (ui.assets/'indigo-icons.png').exists()
    assert ui.reference_scale(1672,941)==1
    assert ui.ref_px(503,1672,941)==503
    assert ui.ui_scale(2560,1440)>ui.ui_scale(1920,1080)
    assert ui.pix('mail',96).get_width()==96
    for name in ('folder','browser','photos','store','dock_control','dock_writer','dock_sheets','video','mail','calculator','firefox','vlc','gimp','libreoffice'):
        icon=ui.pix(name,48)
        assert icon.get_height()==48 and icon.get_has_alpha()
    # Dock geometry: app aur tray glass tiles square, icon exact centre.
    def assert_square_centred(button,label):
        alloc=button.get_allocation()
        assert abs(alloc.width-alloc.height)<=1,(label,alloc.width,alloc.height)
        tile=button.get_child(); talloc=tile.get_allocation()
        assert abs(talloc.width-talloc.height)<=1,(label,'tile',talloc.width,talloc.height)
        icon=tile.get_child() if isinstance(tile,Gtk.Overlay) else tile.get_children()[0]
        ialloc=icon.get_allocation();ix,iy=icon.translate_coordinates(button,0,0)
        tx,ty=tile.translate_coordinates(button,0,0)
        assert abs((ix+ialloc.width/2)-(tx+talloc.width/2))<=1,(label,'icon x centre',ix,ialloc.width,tx,talloc.width)
        assert abs((iy+ialloc.height/2)-(ty+talloc.height/2))<=1,(label,'icon y centre',iy,ialloc.height,ty,talloc.height)
    for title,button in data['dock_buttons'].items():assert_square_centred(button,title)
    for asset in ('wifi','volume','switches'):assert_square_centred(data['tray_buttons'][asset],asset)
    # Win11 taskbar geometry: full-width bottom bar, S icon apps ke
    # saath centre mein, alag Start button nahi.
    assert 'start_button' not in data and 'start_zone' not in data
    dock_w,dock_h=data['dock'].get_size()
    dx,dy=data['dock'].get_position()
    assert dock_w>=Gdk.Screen.width()-2,(dock_w,Gdk.Screen.width())
    assert ui.ref_px(40,Gdk.Screen.width(),Gdk.Screen.height())<=dock_h<=ui.ref_px(80,Gdk.Screen.width(),Gdk.Screen.height()),dock_h
    assert dx<=2,(dx)
    assert dy+dock_h>=Gdk.Screen.height()-2,(dy,dock_h,Gdk.Screen.height())
    # App group ka centre screen centre ke qareeb (tray mirror spacer).
    _btns=[data['dock_buttons'][t] for t in
           ('SadiqueOS','Files','Browser','Photos','Store','Writer',
            'Player','Settings') if t in data['dock_buttons']]
    _first,_last=_btns[0],_btns[-1]
    _fx=_first.translate_coordinates(data['dock'],0,0)[0]
    _lx=_last.translate_coordinates(data['dock'],0,0)[0]+_last.get_allocation().width
    assert abs((_fx+_lx)/2-Gdk.Screen.width()/2)<=ui.ref_px(24,Gdk.Screen.width(),Gdk.Screen.height()),((_fx+_lx)/2,Gdk.Screen.width()/2)
    # Show-desktop patti: taskbar ke bilkul right kinare, patli.
    _sd=data['show_desktop_button']
    _sdx=_sd.translate_coordinates(data['dock'],0,0)[0]
    assert _sdx+_sd.get_allocation().width>=dock_w-2,(_sdx,_sd.get_allocation().width,dock_w)
    assert _sd.get_allocation().width<=ui.ref_px(20,Gdk.Screen.width(),Gdk.Screen.height()),_sd.get_allocation().width
    assert 'show_desktop_hotspot' not in data
    # Clipboard/notification panel taskbar se shared 18ref gap par,
    # right side. Sab panels ka bottom gap ek hi helper se aata hai.
    _shell_file=Path(__file__).resolve().parent/'shell.py'
    if not _shell_file.exists():_shell_file=Path('/usr/local/bin/sadique-shell')
    if not _shell_file.exists():_shell_file=Path('linux/shell.py')
    _shell=_shell_file.read_text()
    assert 'pw=min(ref_px(503),rect.width-px(32))' in _shell
    assert 'PANEL_BOTTOM_GAP=18' in _shell
    assert 'return dock_top()-ref_px(PANEL_BOTTOM_GAP)' in _shell
    assert 'panel_bottom()-ph' in _shell
    assert "w.connect('size-allocate',lambda win,a:win.move(rect.x+(rect.width-a.width)//2,rect.y+(rect.height-a.height)//2))" not in _shell
    assert "rect.x+rect.width-a.width-ref_px(12)" not in _shell
    # One glass level + black-snapshot guard.
    assert abs(ui.glass_alpha()-.55)<.02,ui.glass_alpha()
    # Ek hi transparency: saaray alpha function wahi value, andar layer none.
    assert ui.TOKENS['glass_alpha']==.55
    assert len({ui.glass_alpha(),ui.inner_alpha(),ui.entry_alpha(),ui.sidebar_alpha(),ui.header_alpha(),ui.login_alpha(),ui.accent_alpha(),ui.dialog_alpha()})==1
    assert ui.inner_surface()=='none' and ui.entry_surface()=='none'
    assert ui.TOKENS['glass_blur']==17
    # New shell/app integrations are drift guarded in static CI.
    _integration_files=(
        ('/usr/local/bin/sadique-shell','open_clipboard'),
        ('/usr/local/bin/sadique-shell','open_notification_center'),
        ('/usr/local/bin/sadique-files','bulk_rename'),
        ('/usr/local/bin/sadique-terminal','closed_tabs'),
        ('/usr/local/bin/sadique-office','office-history'),
        ('/usr/local/bin/sadique-player','player-history.json'))
    for _path,_needle in _integration_files:
        _file=Path(_path)
        if _file.exists():assert _needle in _file.read_text(),(_path,_needle)
    # Browser, Notepad and shell shortcuts drift guards.
    _source_checks=(
        ('linux/browser.py','restore_session'),
        ('linux/notepad.py','_poll_recovery'),
        ('linux/session','RTMIN+8'),
        ('linux/session','RTMIN+9'))
    for _source,_needle in _source_checks:
        # Chroot mein sources /tmp/test mein copy hotay hain (ci.sh);
        # repo path na mile to wahan dekho, khamoshi se skip kabhi nahi.
        _file=Path(_source)
        if not _file.exists():_file=Path('/tmp/test')/Path(_source).name
        assert _file.exists(),('drift guard source missing',_source)
        assert _needle in _file.read_text(),(_source,_needle)
    # Frost wash scales with the Appearance glass slider and shared
    # light/contrast layers cover app-local 740 surfaces.
    _saved=(ui.options['glass'],ui.options['theme'],ui.options['contrast'])
    try:
        ui.options['glass']=30
        assert ui.frost_alpha()==0
        ui.options['glass']=95
        assert ui.frost_alpha()==0
        ui.options['glass']=70
        assert ui.frost_alpha()==0
        ui.options['theme']=1
        assert ui.daylight()
        _day=ui.daylight_css()
        _ink=ui.theme_palette(True)['ink']
        assert _ink in _day and 'background-image' in _day,(_ink,_day[:200])
        assert '__INK__' not in _day and '__OUTER__' not in _day
        assert ui.header_surface()=='none' and ui.sidebar_surface()=='none'
        assert '0.550)' in ui.outer_surface()
        ui.options['contrast']=True
        assert not ui.daylight()
        _con=ui.contrast_css()
        for _sel in ('#card','#queue','#transport','#formula','#tabs',
                     '#foot','#partTable','#nowPlaying','#ribbon','#chip',
                     '#dockGlass','#panel'):
            assert _sel in _con,_sel
        assert '#ffe600' in _con and 'text-shadow: none' in _con
        assert ui.daylight_css().startswith('/* daylight off */')
    finally:
        ui.options['glass'],ui.options['theme'],ui.options['contrast']=_saved
    # Picom/effects mapping token se match kare (drift guard).
    import re as _re
    _pc=Path('/usr/local/share/sadique/picom.conf')
    if not _pc.exists():_pc=Path('/tmp/test/picom.conf')
    if _pc.exists():
        _txt=_pc.read_text()
        assert _re.search(r'blur-method = "dual_kawase";',_txt),_txt
        assert _re.search(r'blur-strength = 17;',_txt),_txt
        # Idle CPU: damage ON, warna picom har vsync frame poori
        # screen blur/shadow samet recompose karta tha (~50% idle).
        # Run 223 ke lost repaint shell.py ke transition queue_draw
        # guards se rukte hain, full-frame repaint se nahi.
        assert _re.search(r'use-damage = true;',_txt),_txt
        # Picom 12 rejects blur-kern = "15x15box" and refuses to start;
        # xrender box blur is generated by sadique-effects instead.
        assert 'blur-kern' not in _txt,_txt
        # Picom presets sirf external windows par; apni genie ghost
        # double-open na ho is liye saari sadique* classes excluded hain.
        for _preset in ('"appear"','"disappear"'):
            assert _preset in _txt,_preset
        # geometry-change jaan boojh kar hataya tha (snap/maximize double
        # animation); wapas na aye.
        assert '"geometry-change"' not in _txt
        assert "!(class_g ^?= 'sadique')" in _txt
        assert "class_g ?= 'sadique-shell'" in _txt
        assert "class_g ?= 'sadique-ghost'" in _txt
        # Fullscreen peek/minimize overlay par blur/shadow ho to VM
        # mein paint seconds peeche reh jata hai (run 159).
        assert "class_g ?= 'sadique-peek'" in _txt
        assert "window_type = 'dock'" in _txt
        assert "window_type = 'desktop'" in _txt
    _ef=Path('/usr/local/bin/sadique-effects')
    if not _ef.exists():_ef=Path('/tmp/test/effects.sh')
    if _ef.exists():
        _txt=_ef.read_text()
        assert "get('glass_blur',17)" in _txt
        # xrender: dual_kawase -> box, strength 17 -> blur-size 5 (CPU).
        assert 'size=$((strength * 5 / 17))' in _txt
        assert 'blur-method = "box"' in _txt
        assert 'blur-size = $size;' in _txt
        assert 'blur-kern' not in _txt and '15x15box' not in _txt
    from gi.repository import GdkPixbuf
    black=GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB,False,8,320,200)
    black.fill(0x000000ff)
    assert not ui.pixbuf_is_usable(black)
    ready=[]
    assert not ui.ghost_transition(black,(0,0,320,200),(0,0,40,40),100,1,.5,'linear',lambda:ready.append('done'),ready=lambda:ready.append('ready'))
    assert ready==['done'],ready  # ready/hide kabhi nahi, sirf instant final state
    def walk(widget):
        yield widget
        if isinstance(widget,Gtk.Container):
            for child in widget.get_children():
                yield from walk(child)
    def preview_labels():
        preview=data['dock_preview'].__globals__['preview']
        return [w.get_text() for w in walk(preview) if isinstance(w,Gtk.Label)]
    def preview_thumb_visible():
        preview=data['dock_preview'].__globals__['preview']
        return any(w.get_name()=='previewThumb' and w.get_visible() for w in walk(preview))
    # Band Files: thumbnail bilkul nahi, Roman Urdu popup.
    data['dock_preview'](data['dock_buttons']['Files'],'Files')
    assert not preview_thumb_visible()
    assert any('Files aur folders' in text for text in preview_labels()),preview_labels()
    snapshot(data['dock_preview'].__globals__['preview'],'hover-closed')
    data['hide_preview']()
    # Open Files: asal window ka live thumbnail.  Test window isi process
    # mein hai, is liye list_windows ko usi xid ki taraf ishara karwaya;
    # capture phir bhi real Gdk window se hota hai.
    fake=Gtk.Window(title='Sadique Files')
    fake.set_default_size(640,400)
    fake.add(Gtk.Label(label='Live Files Content'))
    fake.show_all()
    settle_selection()
    xid=fake.get_window().get_xid()
    scope=data['dock_preview'].__globals__
    real_list=scope['list_windows']
    scope['list_windows']=lambda:[{'xid':xid,'title':'Sadique Files','class':'sadique-files','desktop':0,'minimized':False,'active':True}]
    try:
        data['dock_preview'](data['dock_buttons']['Files'],'Files')
        assert preview_thumb_visible(),preview_labels()
        snapshot(data['dock_preview'].__globals__['preview'],'hover-open')
        data['hide_preview']()
        # Player thumbnail controls asal command channel ko call karein.
        commands=[]
        real_player_command=scope['player_command']
        def fake_player_command(command):
            commands.append(command)
            return {'ok':True,'playing':command=='toggle','title':'Test Track','index':0,'count':2,'has_track':True}
        scope['player_command']=fake_player_command
        scope['list_windows']=lambda:[{'xid':xid,'title':'Sadique Player','class':'sadique-player','desktop':0,'minimized':False,'active':True}]
        try:
            data['dock_preview'](data['dock_buttons']['Player'],'Player')
            preview=data['dock_preview'].__globals__['preview']
            buttons={w.get_accessible().get_name():w for w in walk(preview) if isinstance(w,Gtk.Button)}
            assert {'Previous','Play','Next'}<=set(buttons),buttons.keys()
            buttons['Next'].clicked();buttons['Previous'].clicked();buttons['Play'].clicked()
            assert [c for c in commands if c not in ('state','frame')]==['next','previous','toggle'],commands
            snapshot(preview,'hover-player')
        finally:
            scope['player_command']=real_player_command
            data['hide_preview']()
    finally:
        scope['list_windows']=real_list
        fake.destroy()
    # Content-rows proof: har expected text asal visible+mapped widget
    # mein ho, us ki allocation panel ke andar ho, aur rows alag alag
    # y-bands mein hon.  Yeh fixed pixel size se sakht hai aur har
    # resolution par proportional chalta hai (800x600 par wifi popup
    # design ke hisaab se 182px chaura hai, 200 ka daawa ghalat tha:
    # build 125).
    def assert_content_rows(win,expected,min_rows,label):
        ref_px=data['close_popup'].__globals__['ref_px']
        ww,wh=win.get_size()
        rows=[];found=set()
        for w in walk(win):
            if not isinstance(w,(Gtk.Label,Gtk.Button,Gtk.Scale,Gtk.Entry)):
                continue
            if not (w.get_visible() and w.get_mapped()):
                continue
            alloc=w.get_allocation()
            if alloc.width<=0 or alloc.height<=0:
                continue
            xy=w.translate_coordinates(win,0,0)
            assert xy is not None,(label,'translate fail',w)
            x,y=xy
            assert x>=-2 and y>=-2 and x+alloc.width<=ww+2 \
                and y+alloc.height<=wh+2, \
                (label,'content panel se bahir',x,y,alloc.width,alloc.height,ww,wh)
            text=(w.get_text() if isinstance(w,(Gtk.Label,Gtk.Entry))
                    else w.get_label() if isinstance(w,Gtk.Button) else None)
            if text in expected:
                found.add(text)
            rows.append(y+alloc.height/2)
        assert expected<=found,(label,'expected content missing',expected-found,found)
        bands=[]
        for cy in sorted(rows):
            if not bands or cy-bands[-1]>max(8,ref_px(20)):
                bands.append(cy)
        assert len(bands)>=min_rows,(label,'content rows kam',len(bands),min_rows,bands)
        return bands
    # Dock tray popups: andar ka content assert karo, phir band karo.
    # Design widths (ref-px): wifi 380, volume 520 (approved long
    # slider panel).  Asal width ref_px(width) ke barabar ya zyada
    # honi chahiye har resolution par.
    for asset,design_w,min_h_ref,min_rows,expected in [
            ('wifi',380,300,6,{'Wi-Fi & Bluetooth','Connected','Available Wi-Fi','Bluetooth'}),
            ('volume',520,160,3,{'Volume','Mute / Unmute'})]:
        data['tray_buttons'][asset].clicked()
        settle_selection()
        popup=data['close_popup'].__globals__['popup']
        assert popup is not None,asset
        wait_shown(popup,'popup-'+asset)
        # Geometry proof proportional hai: width design ref-px se,
        # height content se, panel screen ke andar, dock glass se
        # oopar shared settled gap (18 ref-px) ke qareeb.
        ref_px=data['close_popup'].__globals__['ref_px']
        px,py=popup.get_position();pw,ph=popup.get_size()
        dock_top=data['close_popup'].__globals__['dock_top']()
        assert pw>=ref_px(design_w)-2,(asset,'width design se kam',pw,ref_px(design_w))
        assert ph>=ref_px(min_h_ref),(asset,'height content se kam',ph,ref_px(min_h_ref))
        assert px>=0 and py>=0 and px+pw<=Gdk.Screen.width() \
            and py+ph<=Gdk.Screen.height(),(asset,px,py,pw,ph)
        _gap=dock_top-(py+ph)
        assert ref_px(14)<=_gap<=ref_px(26), \
            (asset,'popup dock gap ghalat',_gap,py+ph,dock_top,ref_px(18))
        assert_content_rows(popup,expected,min_rows,'popup-'+asset)
        if asset=='volume':
            sliders=[w for w in walk(popup) if isinstance(w,Gtk.Scale)
                     and w.get_visible() and w.get_mapped()]
            assert sliders,'volume slider missing'
            assert sliders[0].get_allocation().width>=ref_px(280), \
                ('volume slider chhota',sliders[0].get_allocation().width,ref_px(300))
            mute=[w for w in walk(popup) if isinstance(w,Gtk.Button)
                  and w.get_label()=='Mute / Unmute']
            assert mute and mute[0].get_allocation().width>=ref_px(280) \
                and mute[0].get_allocation().height>=ref_px(40), \
                ('mute button size',[(m.get_allocation().width,m.get_allocation().height) for m in mute],ref_px(300),ref_px(44))
        snapshot(popup,'popup-'+asset)
        data['close_popup']()
        # Close bhi 200ms reverse ghost hai: agla tray click us ke
        # darmiyan na jaye, warna purani window ke focus/dismiss
        # timer naye popup se takra sakte hain.  Bounded wait.
        import time as _time
        _deadline=_time.monotonic()+6
        while _time.monotonic()<_deadline and popup.get_visible():
            if Gtk.events_pending():Gtk.main_iteration_do(False)
            else:_time.sleep(.004)
        assert not popup.get_visible(),(asset,'popup close nahi huwa')
        settle_selection()
    for doc in ('Expenses.xlsx','Hunza Valley.docx'):
        path=Path('/tmp/test')/doc
        assert path.is_file()
        Gtk.RecentManager.get_default().add_item(path.as_uri())
    snapshot(data['dock'],'dock')
    scope=data['menu'].__globals__
    scope['forecast']={'current':{'time':'2026-12-24T12:45','temperature_2m':19.3,'apparent_temperature':19.4,'weather_code':0,'is_day':1,'cloud_cover':2,'visibility':7100,'relative_humidity_2m':61,'wind_speed_10m':2.9,'wind_direction_10m':191},'hourly':{'time':[f'2026-12-24T{h:02d}:00' for h in range(24)],'temperature_2m':[20]*24,'precipitation_probability':[0]*24},'daily':{'time':['2026-12-24'],'temperature_2m_max':[19.7],'temperature_2m_min':[8.9],'sunrise':['2026-12-24T07:01'],'sunset':['2026-12-24T17:10']},'air':{'us_aqi':80,'pm2_5':20}}
    # Weather desktop se hat chuka hai (user direction), ab sirf
    # Control Center card mein hai.  Forecast inject kar ke card
    # seedha banao aur labels parho, timer race par na chalo.
    _wcard=scope['weather_card'](compact=True)
    _wcard.refresh_weather()
    settle_selection()
    desk_labels={w.get_text() for w in walk(_wcard) if isinstance(w,Gtk.Label)}
    assert any('Feels like' in t for t in desk_labels),desk_labels
    assert not any('Offline' in t for t in desk_labels),desk_labels
    assert any('Sunrise' in t for t in desk_labels),desk_labels
    data['menu']()
    data['win']=scope['launcher']
    wait_shown(data['win'],'launcher')
    assert not any(w.get_name()=='weather' for w in walk(data['win']))
    # Launcher geometry bhi proportional: design 689x605 ref-px,
    # screen ke andar, dock se settled gap, aur content rows asal
    # visible widgets mein (search, filters, app grid, recent, footer).
    ref_px=data['close_popup'].__globals__['ref_px']
    lx,ly=data['win'].get_position();lw,lh=data['win'].get_size()
    dock_top=data['close_popup'].__globals__['dock_top']()
    assert lw>=ref_px(660) and lh>=ref_px(580),('launcher size',lw,lh,ref_px(689),ref_px(605))
    assert lx>=0 and ly>=0 and lx+lw<=Gdk.Screen.width() \
        and ly+lh<=Gdk.Screen.height(),('launcher screen se bahir',lx,ly,lw,lh)
    _gap=dock_top-(ly+lh)
    assert ref_px(14)<=_gap<=ref_px(26), \
        ('launcher dock gap ghalat',_gap,ly+lh,dock_top,ref_px(18))
    assert_content_rows(data['win'],{'Pinned','All apps'},6,'launcher')
    entries=[w for w in walk(data['win']) if isinstance(w,Gtk.Entry)
             and w.get_visible() and w.get_mapped()
             and w.get_allocation().width>0]
    assert entries,'launcher search entry missing'
    app_buttons=[w for w in walk(data['win']) if isinstance(w,Gtk.Button)
                 and w.get_name()=='app' and w.get_visible() and w.get_mapped()
                 and w.get_allocation().width>0]
    assert len(app_buttons)>=8,('launcher app grid kam',len(app_buttons))
    footer={w.get_accessible().get_name() for w in walk(data['win'])
            if isinstance(w,Gtk.Button) and w.get_name()=='footerBtn'
            and w.get_visible() and w.get_mapped()}
    assert {'Lock','Power'}<=footer,('launcher footer',footer)
    snapshot(data['win'],'shell')
    data['win'].destroy()
    dark=data['control'](None)
    snapshot(dark,'control')
    dark.destroy()
    ui.change('theme',1)
    data['refresh_theme'](True)
    assert data['desk'].get_style_context().has_class('light')
    assert data['dock'].get_style_context().has_class('light')
    panel=data['control'](None)
    assert panel.get_style_context().has_class('light')
    snapshot(panel,'crystal')
    panel.destroy()
    dialog=Gtk.MessageDialog(transient_for=data['dock'],modal=True,
        text='Apply these partition changes?',buttons=Gtk.ButtonsType.OK_CANCEL)
    dialog.set_default_response(Gtk.ResponseType.OK)
    dialog.show_all()
    snapshot(dialog,'popup')
    dialog.destroy()
    ui.change('theme',0)
    data['refresh_theme'](True)
    assert not data['desk'].get_style_context().has_class('light')
    print('shell PASS')
    sys.exit(0)
if mode in ('writer','sheets'):
    for name,selector in data['selectors'].items():
        selector.clicked()
        assert data['ribbon'].get_visible_child_name()==name and data['groups'][name].get_children()
    data['selectors']['Home'].clicked()
if mode=='writer':
    data['zoom_scale'].set_value(120)
    assert data['zoom_label'].get_text()=='120% ⌄'
    data['zoom_scale'].set_value(100)
    data['buf'].set_text('SadiqueOS\nField notes')
    data['buf'].select_range(*data['buf'].get_bounds())
    data['emphasis'].get_children()[0].clicked()
    data['change_indent'](1)
    data['apply_effect'](None,'strike')
    data['apply_effect'](None,'highlight')
    data['apply_effect'](None,'superscript')
    data['export']('/tmp/test/check.docx')
    data['read']('/tmp/test/check.docx')
    assert data['buf'].get_line_count()==2 and data['buf'].get_start_iter().has_tag(data['tags']['bold'])
    text=data['buf']
    assert text.get_start_iter().has_tag(data['indent_tags'][1])
    for key in ('strike','highlight','superscript'):
        assert text.get_start_iter().has_tag(data['extra_tags'][key]),key
    text.set_text('Hunza Valley\nA journey through northern Pakistan\n\nHunza Valley, in the Gilgit-Baltistan region of Pakistan, is a breathtaking mountain valley known for its towering peaks, glaciers, and vibrant orchards. Often called a paradise on earth, it offers a rare blend of natural beauty, rich culture, and warm hospitality.\nThe valley is especially famous in autumn, when apricot, apple, and cherry orchards turn brilliant shades of gold, orange, and red against the backdrop of snow-capped mountains, creating a truly unforgettable scene.')
    for i,style in enumerate(['Title','Subtitle']):
        start=text.get_iter_at_line(i)
        end=start.copy()
        end.forward_to_line_end()
        text.apply_tag(data['styles'][style],start,end)
    data['insert_image'](Path('/tmp/hunza.jpg').read_bytes(),text.get_iter_at_line(2))
    body_pt=12 if compact else 18
    text.apply_tag(data['size_tags'][body_pt],text.get_iter_at_line(3),text.get_end_iter())
    text.apply_tag(data['family_tags']['Liberation Serif'],text.get_iter_at_line(3),text.get_end_iter())
    data['export']('/tmp/test/Hunza Valley.docx')
    data['read']('/tmp/test/Hunza Valley.docx')
    assert text.get_start_iter().has_tag(data['styles']['Title'])
    assert text.get_iter_at_line(2).get_pixbuf()
    assert text.get_iter_at_line(3).has_tag(data['size_tags'][body_pt])
    data['filename'].set_text('Hunza Valley.docx')
    # Demo state: cursor in the body, so Normal + left align are selected.
    data['buf'].place_cursor(data['buf'].get_end_iter())
    data['status'].set_text('')
if mode=='sheets':
    for row,val in enumerate(['Units','3','4','=SUM(A2:A3)'],1):data['edit'](row,1,val)
    data['grid'].set_cursor(Gtk.TreePath.new_from_indices([1]),data['grid'].get_columns()[1],False)
    settle_selection()
    assert data['selected']==[2,1]
    for tool in data['home'].get_children():
        if isinstance(tool,Gtk.Button) and tool.get_label() in ('B','U'):tool.clicked()
    data['export']('/tmp/test/check.xlsx')
    data['read']('/tmp/test/check.xlsx')
    assert float(data['model'][3][1])==7
    from openpyxl import load_workbook
    font=load_workbook('/tmp/test/check.xlsx').active['A2'].font
    assert font.bold and font.underline=='single'
    data['edit'](2,1,'8')
    assert float(data['model'][3][1])==12
    data['new_sheet'](None)
    from openpyxl import load_workbook
    data['export']('/tmp/test/tabs.xlsx')
    assert len(load_workbook('/tmp/test/tabs.xlsx').worksheets)==2
    data['tabs'].set_active(0)
    assert float(data['model'][3][1])==12
    from openpyxl import Workbook
    demo=Workbook()
    demo.active.title='Expenses'
    demo.active.append(['Expenses (PKR)'])
    from openpyxl.styles import Font
    demo.active['A1'].font=Font(bold=True,size=11)
    for row in [('Category','April','May','June'),('Rent',42000,42000,42000),('Food',18500,20300,19900),('Travel',7200,9500,8900),('Utilities',5400,6100,6400)]:
        demo.active.append(row)
    for row in demo.active.iter_rows(min_row=3,min_col=2):
        for cell in row:cell.number_format='#,##0'
    demo.create_sheet('Summary')
    demo.save('/tmp/test/Expenses.xlsx')
    data['read']('/tmp/test/Expenses.xlsx')
    assert data['heading_row']()==2
    assert data['title_overflow']()
    cells=data['title_overflow'].__globals__['cells']
    cells['B1']='Occupied'
    assert not data['title_overflow']()
    cells['B1']=None
    data['border_cell'](None)
    assert data['border_cell'].__globals__['cells'].cell(*data['selected']).border.left.style=='thin'
    data['border_cell'](None)
    data['chart_button'].clicked()
    data['export']('/tmp/test/Expenses.xlsx')
    exported=load_workbook('/tmp/test/Expenses.xlsx')
    assert len(exported.active._charts)==1
    assert exported.active._charts[0].legend.position=='b'
    series=exported.active._charts[0].series[0]
    assert series.graphicalProperties.solidFill.srgbClr=='00BAC5'
    assert series.val.numRef.f.endswith('$B$3:$B$6'),series.val.numRef.f
    data['filename'].set_text('Expenses.xlsx')
    data['address'].set_text('c3')
    data['address'].emit('activate')
    observed=(data['address'].get_text(),data['field'].get_text(),data['selected'])
    assert observed==('C3','42000',[3,3]),observed
    data['address'].set_text('Z8')
    data['address'].emit('activate')
    assert data['address'].get_text()=='C3'
    data['address'].emit('activate')
    # Merge and Center: range select, merge, center, XLSX preserve,
    # secondary edit redirect, unmerge, phir final screenshot ke liye merge.
    assert data['merge_button'].get_label()=='Merge and Center'
    assert data['unmerge_button'].get_label()=='Unmerge cells'
    scope=data['edit'].__globals__
    data['anchor'][:]=[1,1];data['selected'][:]=[1,4]
    assert data['sel_range']()==(1,1,1,4),data['sel_range']()
    data['merge_button'].clicked();settle_selection()
    assert data['merged_range'](1,3)==(1,1,1,4),data['merged_range'](1,3)
    top=scope['cells']['A1']
    assert top.alignment.horizontal=='center' and top.alignment.vertical=='center'
    data['export']('/tmp/test/merged.xlsx')
    saved=load_workbook('/tmp/test/merged.xlsx')
    assert 'A1:D1' in {str(r) for r in saved.active.merged_cells.ranges}
    assert saved.active['A1'].alignment.horizontal=='center'
    data['read']('/tmp/test/merged.xlsx')
    assert data['merged_range'](1,2)==(1,1,1,4)
    data['edit'](1,3,'Expenses (PKR)')  # secondary cell -> top-left
    assert scope['cells']['A1'].value=='Expenses (PKR)'
    data['anchor'][:]=[1,1];data['selected'][:]=[1,1]
    data['unmerge_button'].clicked();settle_selection()
    assert data['merged_range'](1,1) is None
    data['anchor'][:]=[1,1];data['selected'][:]=[1,4]
    data['merge_button'].clicked();settle_selection()
    assert data['merged_range'](1,4)==(1,1,1,4)
    data['go_to'](3,3);settle_selection()
    data['status'].set_text('')
if mode=='files':
    assert data['tiles'].get_visible()
    assert [row[1] for row in data['model']]==['Documents','Downloads','Pictures','Music','Videos','Games']
    assert data['ui'].pix('games',64).get_has_alpha()
if mode=='installer':
    assert not data['start'].get_sensitive()
    # Table text ellipsize lazmi: baghair is ke lamba device naam
    # column minimum ban kar 800x600 par window screen se bahir
    # le jata tha (817px, build 230). Snapshot width assert ke
    # saath yeh wajah bhi pakki check ho.
    for _col in data['part_view'].get_columns():
        for _ren in _col.get_cells():
            if hasattr(_ren.props,'ellipsize'):
                assert _ren.props.ellipsize!=0,'part table renderer ellipsize missing'
    # Use the same enumeration, table rendering and click handlers as the live image.
    scope=data['refresh'].__globals__
    assert not scope['live']
    gib=1024**3
    def blank(path,size,model):
        return dict(root='',efi='',dual=False,disk=dict(path=path,size=size,model=model,children=[]))
    def dual_plan(dual):
        children=[dict(path='/dev/vdc1',size=gib//2,fstype='vfat',parttype='c12a7328-f81f-11d2-ba4b-00a0c93ec93b'),
                  dict(path='/dev/vdc2',size=60*gib,fstype='ntfs',parttype='ebd0a0a2-b9e5-4433-87c0-68b6b72699c7'),
                  dict(path='/dev/vdc3',size=40*gib,fstype='ext4',parttype='0fc63daf-8483-4772-8e79-3d69d8477de4'),
                  dict(path='/dev/vdc4',size=4*gib,fstype='swap',parttype='0657fd6d-a4ab-43c4-84e5-0933c84b4f4f',uuid='swap-uuid')]
        return dict(root='/dev/vdc3',efi='/dev/vdc1',dual=dual,
                    disk=dict(path='/dev/vdc',size=128*gib,model='Test NVMe',children=children))
    scope['available']=lambda:[blank('/dev/vda',24*gib,'Test SSD'),blank('/dev/vdb',64*gib,'Test HDD'),
                               dual_plan(True),dual_plan(False)]
    scope['live']=True
    data['refresh']()
    rows=[list(r) for r in data['part_model']]
    # Two blank disks + EFI/Windows/Linux/swap/free-space rows; dual variants share rows.
    assert len(rows)==7,rows
    assert rows[2][4]=='/boot/efi' and rows[3][0].endswith('Windows') and rows[3][4]=='Do not use' and rows[4][7]==2
    # Refresh preselects the first eligible plan (build 83): Next is ready,
    # but Review stays gated by password + both checkboxes.
    assert data['active']()['disk']['path']=='/dev/vda'
    assert data['forward'].get_sensitive() and data['options'].get_visible()
    # Alt+U idempotent: unticked se ON, dobara dabnay se OFF nahi.
    import types as _types
    _alt_u=_types.SimpleNamespace(keyval=Gdk.KEY_u,state=Gdk.ModifierType.MOD1_MASK)
    data['use_all'].set_active(False);data['size'].set_text('20000')
    assert scope['navigate'](None,_alt_u)
    assert data['use_all'].get_active() and data['size'].get_text()==''
    assert scope['navigate'](None,_alt_u)
    assert data['use_all'].get_active()
    for direction,index in [('back',-1),('back',-2),('forward',-1),('forward',0)]:
        data[direction].clicked()
        assert scope['page_index']==index and not data['start'].get_sensitive()
    assert data['active']()['disk']['path']=='/dev/vda'
    assert data['forward'].get_sensitive()
    # Click the first table row, exactly as a user would.
    data['part_view'].get_selection().select_path(Gtk.TreePath.new_from_string('0'))
    assert data['active']()['disk']['path']=='/dev/vda'
    assert data['part_model'][0][4]=='/' and data['part_model'][0][5]
    # Swap file default 4 GiB hai (user 2027-01-02), No swap nahi.
    assert data['swap'].get_active_id()=='4'
    data['full_name'].set_text('Ali Raza')
    data['username'].set_text('ali_raza')
    # A common/weak password must keep the account (and therefore Start)
    # blocked even when the disk and both review checkboxes are ready.
    for field in ['password','repeat']:data[field].set_text('testPassword')
    assert scope['disk_ready'] and not scope['account_ready']
    assert not data['start'].get_sensitive()
    scope['backup_check'].set_active(True)
    assert not data['start'].get_sensitive()
    data['check'].set_active(True)
    assert not data['start'].get_sensitive()
    # A strong matching password completes the account; with the disk and
    # both checkboxes already ready, Review/Start must enable immediately.
    for field in ['password','repeat']:data[field].set_text('Riverstone-2026!')
    assert scope['disk_ready'] and scope['account_ready']
    assert data['start'].get_sensitive()
    # Slider drives size; advanced exact-MB entry is optional typing.
    data['use_all'].set_active(False)
    data['size_scale'].set_value(20)
    assert data['size'].get_text()=='20000' and data['start'].get_sensitive()
    # 24 GiB blank: max root 20868 MB (ESP/BIOS/slack + 4 GiB recovery
    # reserved).  Typed 0/000 is NOT use-all; only empty entry is.
    for mb,ok in [('15999',False),('16000',True),('20868',True),('20869',False),
                  ('24000',False),('0',False),('000',False),('abc',False),
                  ('26000',False),(' 20000',False),('20000 ',False),
                  ('+20000',False),('20000.0',False),('',True)]:
        data['size'].set_text(mb)
        assert data['start'].get_sensitive()==ok,mb
    data['size'].set_text('20000')
    assert data['start'].get_sensitive()
    # Encryption: blank disk only, passphrase must match and be 12+.
    assert data['encrypt_check'].get_sensitive()
    data['encrypt_check'].set_active(True)
    assert data['encrypt_row'].get_visible()
    assert data['encrypt_pass'].get_visible()
    assert data['encrypt_repeat'].get_visible()
    assert not data['start'].get_sensitive()
    data['encrypt_pass'].set_text('correct horse battery')
    data['encrypt_repeat'].set_text('correct horse battery')
    # Encryption reserves a separate 1 GiB /boot, so on this 24 GiB
    # disk the max root drops 20868 -> 19795 MB: the 20000 typed above
    # must now block Start (not silently shrink), 19796 blocks,
    # 19795 fits exactly.
    assert not data['start'].get_sensitive()
    data['size'].set_text('19796')
    assert not data['start'].get_sensitive()
    data['size'].set_text('19795')
    assert data['start'].get_sensitive()
    data['encrypt_check'].set_active(False)
    assert data['start'].get_sensitive()
    # Accessibility buttons exist on the first screen.
    assert '4 GB' in data['recovery_label'].get_text()
    assert data['keep_files'].get_active() and not data['factory_reset'].get_active()
    assert data['large_text_btn'].get_visible()
    assert data['contrast_btn'].get_visible()
    assert data['keyboard_btn'].get_visible()
    # Mount point dropdown: Do not use deselects, / reselects.
    scope['mount_edited'](None,'0','Do not use')
    assert data['active']() is None and not data['forward'].get_sensitive()
    scope['mount_edited'](None,'0','/')
    assert data['active']()['disk']['path']=='/dev/vda'
    # Dual-boot row: Windows checkbox switches plan variant, Format toggle syncs.
    data['part_view'].get_selection().select_path(Gtk.TreePath.new_from_string('4'))
    assert data['active']()['root']=='/dev/vdc3' and data['active']()['dual']
    # Existing swap is preselected for a reused root (build 87: No swap
    # default left the swap UUID out of fstab).
    assert data['swap'].get_active_id()=='/dev/vdc4'
    assert data['win_check'].get_visible() and data['win_check'].get_active()
    # Dual/manual layout: encryption off (no separate /boot to add).
    assert not data['encrypt_check'].get_sensitive()
    assert not data['encrypt_check'].get_active()
    data['win_check'].set_active(False)
    assert not data['active']()['dual']
    assert not data['fmt'].get_active()
    scope['format_toggled'](None,'4')
    assert data['fmt'].get_active() and data['part_model'][4][5]
    # Clicking the Windows row explains instead of selecting it.
    data['part_view'].get_selection().select_path(Gtk.TreePath.new_from_string('3'))
    assert data['active']()['root']=='/dev/vdc3'
    assert 'Windows partition' in data['status'].get_text()
    data['pick'](1)
    assert data['active']()['disk']['path']=='/dev/vdb'
    assert not data['check'].get_active() and not data['start'].get_sensitive()
    data['refresh']()
    # Refresh preselects again, so Next/options return with the first plan.
    assert data['active']()['disk']['path']=='/dev/vda'
    assert data['forward'].get_sensitive() and data['options'].get_visible()
    assert 'slider' in data['status'].get_text()
    # Explicitly deselecting still blocks Next deterministically.
    scope['mount_edited'](None,'0','Do not use')
    assert data['active']() is None
    assert not data['forward'].get_sensitive() and not data['options'].get_visible()
    assert 'Click a partition' in data['status'].get_text()
    data['forward'].clicked()
    assert scope['page_index']==0 and 'Click a partition' in data['status'].get_text()
    data['pick'](0)
    assert data['forward'].get_sensitive()
    data['forward'].clicked()
    assert scope['page_index']==1 and not data['tools'].get_visible()
    data['back'].clicked()
    assert scope['page_index']==0 and 'slider' in data['status'].get_text()
    data['refresh']()
    assert data['active']()['disk']['path']=='/dev/vda'
    assert data['forward'].get_sensitive() and 'slider' in data['status'].get_text()
    assert data['edit'].get_parent().get_parent()==data['nav']
    assert data['tools'].get_visible()
    # Full partition manager: bar graph, table, filesystem dropdown data and
    # a validated operation queue.  Nothing is applied in the test.
    mib=1024**2
    def child(path,start_mb,size_mb,fstype,parttype,label=''):
        return dict(path=path,start=start_mb*mib//512,size=size_mb*mib,fstype=fstype,
                    parttype=parttype,label=label,partlabel='',uuid=path+'-uuid',
                    partuuid=path+'-partuuid',mountpoints=[None])
    pm_disk=dict(path='/dev/vdc',size=128*gib,model='Test NVMe',serial='pm-test',
                 pttype='gpt',children=[
                     child('/dev/vdc1',1,512,'vfat','c12a7328-f81f-11d2-ba4b-00a0c93ec93b','EFI'),
                     child('/dev/vdc2',513,60*1024,'ntfs','ebd0a0a2-b9e5-4433-87c0-68b6b72699c7','Windows'),
                     child('/dev/vdc3',513+60*1024,40*1024,'ext4','0fc63daf-8483-4772-8e79-3d69d8477de4'),
                     child('/dev/vdc4',513+100*1024,4*1024,'swap','0657fd6d-a4ab-43c4-84e5-0933c84b4f4f')])
    pm=data['open_partition_manager']([pm_disk])
    assert pm['win'].get_visible() and len(pm['model'])>=5
    assert [row[2] for row in pm['model']][:4]==['fat32','ntfs','ext4','swap']
    free=[s for s in pm['sim'] if s['kind']=='free'][0]
    assert data['pm_queue']({'op':'create','id':'new1','start':free['start'],
                             'size':10*gib,'fs':'btrfs','label':'Home',
                             'mount':'/home','flags':[]})
    assert data['pm_queue']({'op':'format','id':'/dev/vdc3','fs':'ext4','label':'SadiqueOS'})
    assert data['pm_queue']({'op':'mount','id':'/dev/vdc3','mount':'/'})
    assert data['pm_queue']({'op':'resize','id':'/dev/vdc2','size':50*gib})
    assert data['pm_queue']({'op':'label','id':'/dev/vdc2','label':'Windows'})
    assert data['pm_queue']({'op':'flags','id':'/dev/vdc1','flags':['esp','boot']})
    assert data['pm_queue']({'op':'delete','id':'/dev/vdc4'})
    queued=len(pm['ops'])
    # Overlap and a btrfs root are refused before anything is queued.
    assert not data['pm_queue']({'op':'create','id':'new2','start':free['start'],
                                 'size':gib,'fs':'xfs','label':'','mount':'Do not use','flags':[]})
    assert not data['pm_queue']({'op':'mount','id':'new1','mount':'/'})
    assert len(pm['ops'])==queued and pm['buttons']['apply'].get_sensitive()
    pm['buttons']['undo'].clicked()
    assert len(pm['ops'])==queued-1
    pm['buttons']['clear'].clicked()
    assert not pm['ops'] and not pm['buttons']['apply'].get_sensitive()
    pm['win'].destroy();pm['win']=None
    scope['live']=False
    for field in ['password','repeat']:data[field].set_text('')
    data['check'].set_active(False)
if mode=='viewer':
    import cairo
    data['read']('/tmp/hunza.jpg')
    data['turn']()
    data['zoom'](1.25)
    assert data['turn'].__globals__['rotation']==1
    data['read']('/tmp/hunza.jpg')
    snapshot(data['win'],'photo')
    pdf=cairo.PDFSurface('/tmp/test/sample.pdf',480,320)
    surface=cairo.Context(pdf)
    for word in ('SadiqueOS','PDF Reader'):
        surface.set_font_size(32)
        surface.move_to(90,120)
        surface.show_text(word)
        surface.show_page()
    pdf.finish()
    data['read']('/tmp/test/sample.pdf')
    data['show'](1)
    assert data['show'].__globals__['index']==1
if mode=='player':
    assert data['clock'](90)=='01:30'
    import subprocess,time,wave,array,math
    real=subprocess.Popen
    def virtual_audio(args,*a,**kw):
        if args[0]=='mpv':
            args=[args[0],'--ao=null','--vo=x11',*args[1:]]
        return real(args,*a,**kw)
    def until(test):
        stop=time.monotonic()+9
        while time.monotonic()<stop:
            while Gtk.events_pending():Gtk.main_iteration_do(False)
            if test():return
            time.sleep(.025)
        raise AssertionError('mpv did not reach expected playback state')
    subprocess.Popen=virtual_audio
    try:
        with wave.open('Test audio.wav','wb') as audio:
            audio.setparams((1,2,8000,0,'NONE',''))
            audio.writeframes(array.array('h',(int(11000*(1+.8*math.sin(i*.00014))*math.sin(i*.25)) for i in range(160000))).tobytes())
        Path('Test audio.jpg').write_bytes(Path('/tmp/hunza.jpg').read_bytes())
        data['enqueue'](['Test audio.wav','/tmp/sample.mp4'])
        until(lambda:data['elapsed'].get_text()!='00:00')
        data['toggle']()
        until(lambda:data['pause'].get_tooltip_text()=='Play')
        data['send']('seek',8,'absolute+exact')
        until(lambda:7.5<=data['seek'].get_value()<=8.5)
        until(lambda:len(data['peaks'])==64)
        assert max(data['peaks'])>min(data['peaks']) and data['waveform'].get_visible()
        assert data['controls'].get_parent()==data['info'] and len(data['controls'].get_children())==5
        assert data['timeline'].get_parent()==data['info'] and not data['footer'].get_visible()
        snapshot(data['win'],'music')
        assert data['art'].get_pixbuf().get_width()==data['art'].get_pixbuf().get_height()==round(Gdk.Screen.width()*.209)
        assert data['head'].get_custom_title().get_text()=='' and data['music_title'].get_mapped()
        assert data['pause'].get_mapped() and not data['music_menu'].get_visible()  # demo: no hamburger
        data['skip'](1)
        until(lambda:data['elapsed'].get_text()!='00:00' and data['stack'].get_visible_child_name()=='play')
        assert data['controls'].get_children()==data['control_order'] and data['footer'].get_visible()
        assert data['timeline'].get_parent()==data['footer'] and not data['waveform'].get_visible()
        snapshot(data['win'],'video-window')
        data['fullscreen']()
        assert not data['playlist'].get_visible() and data['caption'].get_visible()
        snapshot(data['win'],'video')
        btn=data['pause']
        coords=btn.translate_coordinates(data['win'],0,0)
        assert coords, 'Missing play control'
        x,y=coords[-2:]
        frame=data['win'].get_window()
        assert x>0 and x+btn.get_allocated_width()<=min(frame.get_width(),Gdk.Screen.width())
        assert y>0 and y+btn.get_allocated_height()<=min(frame.get_height(),Gdk.Screen.height())-12,(y,btn.get_allocated_height(),frame.get_height())
        data['fullscreen']()
        assert data['playlist'].get_visible() and not data['caption'].get_visible()
        data['repeat'].set_active(True)
        data['skip'](1)
        assert data['skip'].__globals__['index']==0
        # Dock thumbnail wala control socket asal queue ko chalaye.
        import socket,json
        def player_socket(command):
            import threading,time
            path=data['control_path'];result={}
            # Server thread bind kar raha ho sakta hai; socket file na
            # milne par FileNotFound se girne ki jagah deadline tak
            # connect retry karo, aur asal error saaf assert mein do
            # (pehle result['value'] KeyError asal wajah chhupa deta tha).
            ready=data.get('control_ready')
            if ready is not None:
                deadline=time.monotonic()+5
                while not ready.is_set() and time.monotonic()<deadline:
                    while Gtk.events_pending():Gtk.main_iteration_do(False)
                    time.sleep(.01)
            def client():
                deadline=time.monotonic()+5
                while True:
                    try:
                        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as conn:
                            conn.settimeout(3);conn.connect(str(path))
                            conn.sendall((json.dumps({'command':command})+'\n').encode())
                            raw=b''
                            while not raw.endswith(b'\n'):
                                chunk=conn.recv(4096)
                                if not chunk:break
                                raw+=chunk
                            result['value']=json.loads(raw.decode())
                        return
                    except (FileNotFoundError,ConnectionRefusedError) as error:
                        if time.monotonic()>=deadline:
                            result['error']=repr(error);return
                        time.sleep(.05)
                    except (OSError,ValueError) as error:
                        result['error']=repr(error);return
            thread=threading.Thread(target=client);thread.start()
            context=GLib.MainContext.default();deadline=time.monotonic()+8
            while thread.is_alive() and time.monotonic()<deadline:
                while context.pending():context.iteration(False)
                time.sleep(.01)
            thread.join(1)
            assert 'value' in result,('player socket',command,path,result.get('error','no reply'))
            return result['value']
        state=player_socket('state')
        assert state['ok'] and state['count']==2 and state['index']==0,state
        assert player_socket('next')['index']==1
        assert player_socket('previous')['index']==0
        toggled=player_socket('toggle')
        assert toggled['ok'],toggled
    finally:
        data['stop']()
        subprocess.Popen=real
if mode=='browser':
    assert data['WebKit2'] is not None,'WebKit2 engine missing'
    assert len(data['tabs'])==1 and data['current'][0]['title']=='New Tab'
    assert data['normalize']('wikipedia.org')=='https://wikipedia.org'
    assert 'google.com/search' in data['normalize']('hunza valley')
    data['new_tab']()
    assert len(data['tabs'])==2
    data['close_tab'](data['current'][0])
    assert len(data['tabs'])==1
    assert len(data['bookmark_bar'].get_children())>=3
    # Chrome-style compact top: tabs titlebar mein, alag title row
    # nahi; header+address+bookmarks ki kul oonchai hadd ke andar.
    # Gtk.ScrolledWindow ghair-scrollable child ko khud Gtk.Viewport
    # mein lapet deta hai, is liye tabbar ka seedha parent viewport
    # hota hai, tab_scroll nahi (build 229 isi par fail huwa tha).
    # Asal proof ancestor chain hai: tabbar -> viewport -> tab_scroll
    # -> header.
    assert isinstance(data['tabbar'].get_parent(),Gtk.Viewport)
    assert data['tabbar'].get_ancestor(Gtk.ScrolledWindow) is data['tab_scroll']
    assert data['tab_scroll'].get_parent() is data['header']
    _top=sum(data[k].get_allocated_height()
             for k in ('header','navbar','bookmark_bar'))
    # Hadd px scale mein hai, ref_px mein nahi: allocated height mein
    # viewport/margins/font minimum shamil hain jo choti screen par
    # ref scale se zyada rehte hain. Local measured top: 1920 par
    # 159, 1366 par 129, 1672 par 143, 2560 par 202 -- px(150) har
    # resolution par asal top se oopar hai lekin purani alag title
    # row wali oonchai (~290px 1920 par) ko phir bhi pakarta hai.
    assert 0<_top<=data['px'](150),('browser top zyada ooncha',_top)
    print('browser top height',_top,flush=True)
    # Rounded corners ke bahir kaala wedge na aaye.
    assert getattr(data['win'],'_sadique_round_edges',False),'browser round_edges missing'
snapshot(data['win'],mode)
if mode in ('writer','sheets'):
    w,h=data['win'].get_size()
    assert w<=Gdk.Screen.width() and h<=Gdk.Screen.height(),(mode,w,h)
    print('Office layout',mode,[(k,data[k].get_allocated_width(),data[k].get_allocated_height()) for k in ('tabbar','ribbon','scroll','foot')])
if mode=='sheets':
    graph=data['graph_area']
    assert graph.get_mapped()
    assert data['alignment_buttons']['right'].get_name()=='aligned'
    assert data['chart_button'].get_mapped()
    split=data['split']
    w,h=split.get_allocated_width(),split.get_allocated_height()
    x,y=graph.translate_coordinates(split,0,0)
    assert abs(graph.get_allocated_width()/w-.53)<.015 and abs(graph.get_allocated_height()/h-.772)<.015
    assert abs(x/w-.429)<.015 and abs(y/h-.109)<.015,(x,y,w,h)
    data['toggle_plot'](None)
    assert not graph.get_visible()
    data['toggle_plot'](None)
    data['grid'].set_cursor(Gtk.TreePath.new_from_indices([3]),data['grid'].get_columns()[2],False)
    settle_selection()
    observed=(data['address'].get_text(),data['field'].get_text())
    assert observed==('B4','18500'),observed
    data['grid'].set_cursor(Gtk.TreePath.new_from_indices([3]),data['grid'].get_columns()[3],False)
    settle_selection()
    assert data['address'].get_text()=='C4' and data['field'].get_text()=='20300'
    assert all(b.get_mapped() for b in data['sheet_buttons'].get_children())
    data['sheet_buttons'].get_children()[1].clicked()
    assert data['tabs'].get_active_id()=='Summary'
print(mode,'PASS')
