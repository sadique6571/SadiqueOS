import gi,runpy,sys,os
gi.require_version("Gtk","3.0")
from gi.repository import Gtk,Gdk
Gtk.main=lambda:None
mode=sys.argv[1]
compact=len(sys.argv)>2
app='office' if mode in ('writer','sheets') else mode
sys.argv=['sadique-'+app]+([mode] if app=='office' else [])
from pathlib import Path
if mode=='files':
    os.environ['HOME']='/tmp/test/desktop'
    for sub in ['Pictures','Videos','Music','Downloads','Documents','Projects','.local/share/Trash/files']:
        (Path.home()/sub).mkdir(exist_ok=True,parents=True)
def load(name):
    return runpy.run_path('/usr/local/bin/sadique-'+name)
def snapshot(win,name):
    import time
    until=time.monotonic()+.28
    while time.monotonic()<until:
        if Gtk.events_pending():Gtk.main_iteration()
        else:time.sleep(.004)
    w=win.get_window()
    assert w and win.get_visible()
    image=Gdk.pixbuf_get_from_window(w,0,0,min(w.get_width(),Gdk.Screen.width()),min(w.get_height(),Gdk.Screen.height()))
    assert image
    print('geometry',name,w.get_width(),w.get_height(),flush=True)
    if not compact:
        root=Gdk.get_default_root_window()
        view=Gdk.pixbuf_get_from_window(root,0,0,root.get_width(),root.get_height())
        view.savev(name+'-screen-test.png','png',[],[])
    image.savev(name+('-small' if compact else '')+'-test.png','png',[],[])
if mode!='shell':
    desktop=load('shell')
if mode=='center':
    for section in ['Home','System','Network','Bluetooth','Accounts','Privacy','Appearance','Apps','Language','Accessibility','Updates','Store','Tasks','Power']:
        sys.argv=['sadique-center',section]
        data=load('center')
        snapshot(data['win'],section)
        data['win'].hide()
    print('Settings and tools PASS')
    sys.exit(0)
data=load(app)
if mode=='shell':
    snapshot(data['dock'],'dock')
    data['menu']()
    data['win']=data['menu'].__globals__['launcher']
    assert data['win'].get_visible()
    snapshot(data['win'],'shell')
    data['win'].destroy()
    snapshot(data['control'](None),'control')
    print('shell PASS')
    sys.exit(0)
if mode=='writer':
    data['buf'].set_text('SadiqueOS\nField notes')
    data['export']('/tmp/test/check.docx')
    data['read']('/tmp/test/check.docx')
    assert data['buf'].get_line_count()==2
if mode=='sheets':
    for row,val in enumerate(['Units','3','4','=SUM(A2:A3)'],1):data['edit'](row,1,val)
    data['export']('/tmp/test/check.xlsx')
    data['read']('/tmp/test/check.xlsx')
    assert float(data['model'][3][1])==7
    data['edit'](2,1,'8')
    assert float(data['model'][3][1])==12
    data['new_sheet'](None)
    from openpyxl import load_workbook
    data['export']('/tmp/test/tabs.xlsx')
    assert len(load_workbook('/tmp/test/tabs.xlsx').worksheets)==2
    data['tabs'].set_active(0)
    assert float(data['model'][3][1])==12
if mode=='installer':
    assert not data['start'].get_sensitive()
    data['devices'].append(dict(root='',efi='',dual=False,disk=dict(path='/dev/vda',size=24*1024**3)))
    data['select'].append_text('Unused test device')
    data['select'].set_active(0)
    assert data['swap'].get_active_id()=='0'
    for field in ['password','repeat']:data[field].set_text('testPassword')
    data['check'].set_text('INSTALL /dev/vda')
    for mb,ok in [('15999',False),('24000',True),('0',False),('abc',False),('26000',False),('',True)]:
        data['size'].set_text(mb)
        assert data['start'].get_sensitive()==ok,mb
    data['select'].set_active(-1)
    for field in ['password','repeat','check']:data[field].set_text('')
if mode=='player':
    assert data['clock'](90)=='01:30'
snapshot(data['win'],mode)
print(mode,'PASS')
