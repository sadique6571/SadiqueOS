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
def load(name):
    return runpy.run_path('/usr/local/bin/sadique-'+name)
def settle_selection():
    done=[]
    GLib.idle_add(lambda:done.append(True))
    while not done:Gtk.main_iteration_do(True)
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
            for pkg in visible()[:4]:
                btn=buttons[pkg]
                viewport=btn.get_ancestor(Gtk.Viewport)
                assert btn.get_mapped() and viewport is not None
                x,y=btn.translate_coordinates(viewport,0,0)
                assert x>=0 and y>=0 and x+btn.get_allocated_width()<=viewport.get_allocated_width()
                assert y+btn.get_allocated_height()<=viewport.get_allocated_height(),(pkg,y,btn.get_allocated_height(),viewport.get_allocated_height())
            search.set_text('vlc')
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
    assert (ui.atlas().get_width(),ui.atlas().get_height())==(720,184)
    assert ui.reference_scale(1672,941)==1
    assert ui.ref_px(503,1672,941)==503
    assert ui.ui_scale(2560,1440)>ui.ui_scale(1920,1080)
    assert ui.pix('mail',96).get_width()==96
    for name in ui.indigo:
        icon=ui.pix(name,48)
        assert icon.get_height()==48 and icon.get_has_alpha()
    data['file_preview'](data['files_button'])
    snapshot(data['file_preview'].__globals__['preview'],'hover')
    data['hide_preview']()
    for doc in ('Expenses.xlsx','Hunza Valley.docx'):
        path=Path('/tmp/test')/doc
        assert path.is_file()
        Gtk.RecentManager.get_default().add_item(path.as_uri())
    snapshot(data['dock'],'dock')
    data['menu']()
    data['win']=data['menu'].__globals__['launcher']
    assert data['win'].get_visible()
    snapshot(data['win'],'shell')
    data['win'].destroy()
    dark=data['control'](None)
    snapshot(dark,'control')
    dark.destroy()
    ui.options['theme']=1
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
    ui.options['theme']=0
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
    data['status'].set_text('')
if mode=='files':
    assert data['tiles'].get_visible()
    assert [row[1] for row in data['model']]==['Documents','Downloads','Pictures','Music','Videos','Games']
    assert data['ui'].pix('games',64).get_has_alpha()
if mode=='installer':
    assert not data['start'].get_sensitive()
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
    for direction,index in [('back',-1),('back',-2),('forward',-1),('forward',0)]:
        data[direction].clicked()
        assert scope['page_index']==index and not data['start'].get_sensitive()
    assert data['active']()['disk']['path']=='/dev/vda'
    assert data['forward'].get_sensitive()
    # Click the first table row, exactly as a user would.
    data['part_view'].get_selection().select_path(Gtk.TreePath.new_from_string('0'))
    assert data['active']()['disk']['path']=='/dev/vda'
    assert data['part_model'][0][4]=='/' and data['part_model'][0][5]
    assert data['swap'].get_active_id()=='0'
    for field in ['password','repeat']:data[field].set_text('testPassword')
    # No typing: backup + confirm checkboxes enable Review.
    assert not data['start'].get_sensitive()
    scope['backup_check'].set_active(True)
    assert not data['start'].get_sensitive()
    data['check'].set_active(True)
    assert data['start'].get_sensitive()
    # Slider drives size; advanced exact-MB entry is optional typing.
    data['use_all'].set_active(False)
    data['size_scale'].set_value(20)
    assert data['size'].get_text()=='20000' and data['start'].get_sensitive()
    for mb,ok in [('15999',False),('24000',True),('0',False),('abc',False),('26000',False),('',True)]:
        data['size'].set_text(mb)
        assert data['start'].get_sensitive()==ok,mb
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
