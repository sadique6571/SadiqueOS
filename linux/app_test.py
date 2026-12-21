import gi, runpy, sys
gi.require_version("Gtk","3.0")
from gi.repository import Gtk,Gdk
Gtk.main=lambda:None
mode=sys.argv[1]
app='office' if mode in ('writer','sheets') else mode
data=runpy.run_path('/usr/local/bin/sadique-'+app)
if mode=='shell':
    data['menu']()
    data['win']=data['menu'].__globals__['launcher']
    assert data['win'].get_visible()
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
for _ in range(100):
    if Gtk.events_pending():Gtk.main_iteration()
w=data['win'].get_window()
Gdk.pixbuf_get_from_window(w,0,0,w.get_width(),w.get_height()).savev(mode+'-test.png','png',[],[])
print(mode,'PASS')
