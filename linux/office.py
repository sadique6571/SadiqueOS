#!/usr/bin/python3
"""Sadique Writer and Sheets, early editable OOXML workspace."""
import math, gi, sys, re, statistics, tempfile, os
from pathlib import Path
gi.require_version('Gtk','3.0')
gi.require_version('PangoCairo','1.0')
from gi.repository import Gtk, Gdk, Pango, PangoCairo, GdkPixbuf, GLib
import midnight as ui
ui.install()
sheet=sys.argv[1]=='sheets'
kind='Sheets' if sheet else 'Writer'
ext='.xlsx' if sheet else '.docx'
css=Gtk.CssProvider()
css.load_from_data(b"""
#suite headerbar {padding:4px 16px;background:linear-gradient(116deg,#102851,#070e30,#132758);border-bottom:0;}
#suite #tabs button, #suite #ribbon button, #suite #foot button, #suite #formula button {
  padding:3px 9px; min-width:16px; min-height:20px; background:transparent; border:1px solid transparent; font-size:.91em;}
#suite #tabs button {padding:4px 17px;}
#suite #foot #selected, #suite #tabs #selected, #suite #tabs button:hover, #suite #ribbon button:hover, #suite #foot button:hover, #suite #formula button:hover {
  background:linear-gradient(125deg,#094773,#08375b); border-color:#2eedfc; box-shadow:inset 0 0 9px #0787bb; border-radius:9px;}
#ribbon {padding:6px 12px; border-radius:12px; border:1px solid #3a5685; background:linear-gradient(120deg,rgba(27,53,98,.85),rgba(7,17,48,.82),rgba(20,38,83,.9));}
#suite #ribbon #style {background:rgba(10,22,56,.65);border:1px solid #456299;padding:6px 13px;}
#suite #ribbon #style:focus {border-color:#24eaff;}
#suite separator {background:#435887; margin:3px 6px;}
#suite #formula entry, #suite #formula #cell, #suite #ribbon combobox button {padding:4px 10px;border-radius:8px;border:1px solid #3f6394;background:#14284c;color:white;}
#suite #foot {padding:0 12px;font-size:.85em;}
#suite textview text {background:white;color:#0b1b40;font:20px 'Liberation Serif';caret-color:#4020bd;}
#suite textview text selection {background:#6848cf; color:white;}
#suite treeview.view {background:white;color:#131d44;border-color:#ccd3e8;}
#suite treeview header button {background:#eef1fc;color:#1a2450;padding:5px;border:1px solid #d2d8eb;border-radius:0;}
#suite #plot {background:white;}
#suite headerbar {background:linear-gradient(125deg,rgba(26,62,110,.6),rgba(7,12,43,.74),rgba(19,29,92,.62));}
#suite headerbar #caption {font-size:1.24em;}
#suite #ribbon #bold {font-weight:bold;}
#suite #ribbon #italic {font-style:italic;}

#suite #ribbon #ink {border-bottom:4px solid #ad47ff;}
#suite #ribbon #highlight {border-bottom:4px solid #fbe333;}
#suite #ribbon #styleactive {border:1px solid #16eeff;box-shadow:inset 0 0 9px #0281b9;}
#suite #ribbon #clipboard button {padding:0 3px;font-size:.81em;min-height:15px;}
#suite #ribbon #style, #suite #ribbon #styleactive {font-size:.84em;padding:3px 6px;}
#suite #tabs button {font-size:1em;padding:2px 21px;}
#suite #foot {font-size:.96em;}
#suite #ribbon button {padding:3px 7px;font-size:.99em;}
#suite #formula entry {padding:3px 12px;}
#suite #ribbon combobox button {padding:3px 6px;}
#suite #ribbon separator {margin:2px 3px;}
#suite #ribbon #aligned {background:#254475;border-color:#4f759d;border-radius:7px;}
#suite #formula button {font-size:1.08em;}
#suite #ribbon #clipboard button {font-size:.86em;}
#suite #ribbon #style, #suite #ribbon #styleactive {font-size:.9em;}
#suite #tabs button {font-size:1.08em;}
#suite headerbar #filename {font-size:1.16em;}
#suite #ribbon #sheettools button {font-size:1.08em;}
#suite #ribbon #sheettools combobox button {font-size:1em;}
#suite #tabs button {font-size:1.1em;padding:1px 24px;}
#suite #ribbon #styleactive {background:linear-gradient(140deg,#185277,#0a1842);border-radius:9px;}
#suite #ribbon #clipboard button {font-size:.93em;}
#suite #ribbon #clipboard button image {margin-right:4px;}
#suite #ribbon #emphasis button {font-size:1.11em;}
#suite #ruler {border:1px solid #2f4975;background:#0a1634;border-radius:5px;}
#suite #ribbon #sheettools #bold {font-size:1.22em;}
#suite headerbar {border:0;box-shadow:none;}
#suite headerbar #caption {font-size:1.34em;}
#suite #tabs {padding-left:12px;}
#suite #formula entry {font-size:1.05em;}
""")
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,675)
win=Gtk.Window(title='Sadique '+kind)
bounds=Gdk.Display.get_default().get_monitor(0).get_geometry()
win.set_default_size(min(1540,bounds.width-80),min(812,bounds.height-175))
ui.round_edges(win)
win.set_name('suite')
def px(n):return ui.px(n,bounds.width,bounds.height)
def ref_px(n):return ui.ref_px(n,bounds.width,bounds.height)
ui.place(win,.906,.803 if sheet else .84,.397 if sheet else .42)
header=Gtk.HeaderBar(title='Sadique '+kind,show_close_button=True)
if header.find_property('spacing'):header.set_property('spacing',px(14))
header.set_decoration_layout(':minimize,maximize,close')
win.set_titlebar(header)
header.pack_start(ui.icon('logo',px(29)))
ui.title(header,'Sheets' if sheet else 'SadiqueOS Writer')
header.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL,margin_start=px(9),margin_end=px(9)))
def document_icon():
    page=Gtk.DrawingArea()
    page.set_size_request(px(25),px(29))
    def draw(widget,cr):
        cr.scale(widget.get_allocated_width()/25,widget.get_allocated_height()/29)
        cr.move_to(4,1)
        cr.line_to(17,1)
        cr.line_to(24,8)
        cr.line_to(24,28)
        cr.line_to(4,28)
        cr.close_path()
        cr.set_source_rgb(*((.02,.72,.39) if sheet else (.03,.55,.99)))
        cr.fill()
        cr.set_source_rgba(1,1,1,.56)
        cr.move_to(17,1)
        cr.line_to(17,8)
        cr.line_to(24,8)
        cr.fill()
        cr.set_source_rgba(1,1,1,.96)
        cr.set_line_width(1.3)
        for y in (12,16,20,24):
            cr.move_to(8,y)
            cr.line_to(21 if sheet or y<24 else 16,y)
        cr.stroke()
        if sheet:
            for x in (8,14,21):
                cr.move_to(x,12)
                cr.line_to(x,24)
            cr.stroke()
            cr.set_source_rgb(.01,.42,.23)
            cr.rectangle(0,8,13,15)
            cr.fill()
            cr.set_source_rgb(1,1,1)
            cr.set_line_width(2)
            cr.move_to(3,11)
            cr.line_to(10,20)
            cr.move_to(10,11)
            cr.line_to(3,20)
            cr.stroke()
        return False
    page.connect('draw',draw)
    return page
header.pack_start(document_icon())
filename=Gtk.Label(xalign=0,ellipsize=Pango.EllipsizeMode.MIDDLE,max_width_chars=38)
filename.set_name('filename')
header.pack_start(filename)
area=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(8 if sheet else 5),border_width=px(10 if sheet else 7))
win.add(area)
tabbar=Gtk.Box(name='tabs',spacing=px(3))
area.add(tabbar)
ribbon=Gtk.Stack(name='ribbon')
ribbon_scroll=Gtk.ScrolledWindow()
ribbon_scroll.set_policy(Gtk.PolicyType.AUTOMATIC,Gtk.PolicyType.NEVER)
ribbon_scroll.set_overlay_scrolling(True)
ribbon_scroll.add(ribbon)
area.add(ribbon_scroll)
groups={}
selectors={}
def activate_tab(name):
    ribbon.set_visible_child_name(name)
    for k,b in selectors.items():b.set_name('selected' if name==k else 'tab')
for name in (['File','Home','Insert','Formulas','Data','View'] if sheet else ['File','Home','Insert','Layout','Review','View']):
    group=Gtk.Box(spacing=px((18 if bounds.width>=1700 else 12) if sheet else 12),valign=Gtk.Align.CENTER)
    groups[name]=group
    ribbon.add_named(group,name)
    selector=Gtk.Button(label=name)
    selector.connect('clicked',lambda _,n=name:activate_tab(n))
    selectors[name]=selector
    if sheet and name=='File':
        selector.set_label('☰')
        selector.set_tooltip_text('File')
        header.pack_end(selector)
    else:tabbar.add(selector)
header.set_size_request(-1,px(47 if sheet else 38))
tabbar.set_size_request(-1,px(32 if sheet else 28))
ribbon.set_size_request(-1,px(50 if sheet else 80))
ribbon_scroll.set_size_request(-1,px(50 if sheet else 80))
tools=groups['File']
home=groups['Home']
scroll=Gtk.ScrolledWindow()
area.pack_start(scroll,True,True,0)
foot=Gtk.Box(name='foot',spacing=px(10))
status=Gtk.Label(xalign=0,ellipsize=Pango.EllipsizeMode.END)
foot.pack_start(status,True,True,0)
area.add(foot)
def divider(parent):
    parent.add(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
dirty=False
def changed(*_):
    global dirty
    dirty=True
    status.set_text('Unsaved changes')
def button(label,fn,parent=None,icon=None):
    b=Gtk.Button(label=label)
    if icon:
        b.set_image(ui.symbol(icon,px(17)))
        b.set_always_show_image(True)
    b.connect('clicked',fn)
    (tools if parent is None else parent).add(b)
    return b
def dialog(text,buttons=Gtk.ButtonsType.OK):
    d=Gtk.MessageDialog(transient_for=win,modal=True,text=text,buttons=buttons)
    result=d.run()
    d.destroy()
    return result
def choose(save):
    d=Gtk.FileChooserDialog(title='Save a copy' if save else 'Open',transient_for=win,action=Gtk.FileChooserAction.SAVE if save else Gtk.FileChooserAction.OPEN)
    d.add_buttons('Cancel',0,'Save' if save else 'Open',1)
    if save:d.set_current_name(kind+ext)
    path=d.get_filename() if d.run()==1 else None
    d.destroy()
    return path
def save(*_):
    global dirty
    path=choose(True)
    if not path:return
    if not path.lower().endswith(ext):path+=ext
    if Path(path).exists() and dialog('Replace '+path+'?',Gtk.ButtonsType.YES_NO)!=Gtk.ResponseType.YES:return
    try:
        with tempfile.NamedTemporaryFile(dir=Path(path).parent,delete=False) as tmp:
            name=tmp.name
        export(name)
        os.replace(name,path)
        Gtk.RecentManager.get_default().add_item(Path(path).resolve().as_uri())
        dirty=False
        filename.set_text(Path(path).name)
        status.set_text('Saved   ·   '+path)
    except Exception as exc:dialog(str(exc))
def load(path):
    global dirty
    if not path:return
    try:
        read(path)
        filename.set_text(Path(path).name)
        dirty=False
        status.set_text('Preview import   ·   Save a copy to preserve unsupported features in the original.')
    except Exception as exc:dialog(str(exc))
button('Open',lambda _:load(choose(False)) if not dirty or dialog('Discard changes?',Gtk.ButtonsType.YES_NO)==Gtk.ResponseType.YES else None)
button('Save as',save).set_name('save')
def shortcut(_,event):
    if not event.state & Gdk.ModifierType.CONTROL_MASK:return False
    key=Gdk.keyval_name(event.keyval).lower()
    if key not in ('s','o'):return False
    tools.get_children()[int(key=='s')].clicked()
    return True
win.connect('key-press-event',shortcut)
if not sheet:
    from docx import Document
    text=Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR,left_margin=px(66),right_margin=px(65),top_margin=px(16),bottom_margin=48)
    ruler=Gtk.DrawingArea(name='ruler')
    ruler.set_size_request(-1,px(16))
    def draw_ruler(widget,cr):
        width=widget.get_allocated_width()
        cr.set_source_rgba(.8,.88,1,.9)
        cr.set_font_size(px(9))
        for i in range(181):
            x=px(6)+(width-px(12))*i/180
            cr.rectangle(x,px(12 if i%5 else 9),1,px(3 if i%5 else 6))
            if i%10==0 and 0<i<180:
                cr.move_to(x+3,px(9))
                cr.show_text(str(i//10))
        cr.fill()
        for x in (text.get_left_margin(),width-text.get_right_margin()):
            for y,dy in [(1,px(6)),(px(15),-px(6))]:
                cr.move_to(x-px(4),y)
                cr.line_to(x+px(4),y)
                cr.line_to(x,y+dy)
                cr.close_path()
                cr.fill()
    ruler.connect('draw',draw_ruler)
    area.add(ruler)
    area.reorder_child(ruler,2)
    ruler.set_margin_start(round(bounds.width*.079))
    ruler.set_margin_end(ruler.get_margin_start())
    scroll.add(text)
    scroll.set_margin_start(max(8,round(bounds.width*.079)))
    scroll.set_margin_end(scroll.get_margin_start())
    text.set_pixels_below_lines(px(5))
    filename.set_text('Untitled document   ·   DOCX')
    buf=text.get_buffer()
    tags={'bold':buf.create_tag('bold',weight=Pango.Weight.BOLD),'italic':buf.create_tag('italic',style=Pango.Style.ITALIC),'underline':buf.create_tag('underline',underline=Pango.Underline.SINGLE)}
    def style(_,tag):
        sel=buf.get_selection_bounds()
        if not sel:
            status.set_text('Select text to format it.')
            return
        (buf.remove_tag if sel[0].has_tag(tag) else buf.apply_tag)(tag,*sel)
        changed()
    extra_tags={
        'strike':buf.create_tag('strike',strikethrough=True),
        'subscript':buf.create_tag('subscript',rise=-4500,scale=.74),
        'superscript':buf.create_tag('superscript',rise=7500,scale=.74),
        'highlight':buf.create_tag('highlight',background='#ffef48'),
        'ink':buf.create_tag('ink',foreground='#8b1fec')}
    def apply_effect(_,name):
        sel=buf.get_selection_bounds()
        if sel and name in ('subscript','superscript'):
            buf.remove_tag(extra_tags['subscript' if name=='superscript' else 'superscript'],*sel)
        style(_,extra_tags[name])
    copied_format=None
    def paint_format(b):
        global copied_format
        sel=buf.get_selection_bounds()
        if not sel:
            status.set_text('Select a text range first.')
            return
        choices=[*tags.values(),*extra_tags.values(),*family_tags.values(),*size_tags.values()]
        if copied_format is None:
            copied_format=[t for t in choices if sel[0].has_tag(t)]
            b.set_label('Apply format')
            status.set_text('Select the destination text and click Apply format.')
        else:
            for t in choices:buf.remove_tag(t,*sel)
            for t in copied_format:buf.apply_tag(t,*sel)
            copied_format=None
            b.set_label('Format Painter')
            changed()
    paste=button('Paste',lambda _:text.emit('paste-clipboard'),home,'edit-paste')
    paste.set_image_position(Gtk.PositionType.TOP)
    def pair():
        col=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(3))
        home.add(col)
        return col
    clipboard=pair()
    for op in ['Cut','Copy']:
        button(op,lambda _,k=op:text.emit(k.lower()+'-clipboard'),clipboard,'edit-'+op.lower())
    painter=button('Format Painter',paint_format,clipboard,'draw-brush')
    clipboard.set_name('clipboard')
    for control in clipboard.get_children():control.set_halign(Gtk.Align.START)
    divider(home)
    fontbox=pair()
    formats=Gtk.Box(spacing=px(7))
    fontbox.add(formats)
    emphasis=Gtk.Box(name='emphasis',spacing=px(11 if bounds.width>1650 else 6))
    fontbox.add(emphasis)
    for key,tag in tags.items():
        b=button(key[0].upper(),lambda b,t=tag:style(b,t),emphasis)
        b.set_name(key)
        if key=='underline':b.get_child().set_markup('<u>U</u>')
        b.set_tooltip_text(key.title())
    def clear(_):
        sel=buf.get_selection_bounds()
        if sel:buf.remove_all_tags(*sel);changed()
    for glyph,effect in [('S','strike'),('x₂','subscript'),('x²','superscript'),('A','ink'),('▰','highlight')]:
        b=button(glyph,lambda w,k=effect:apply_effect(w,k),emphasis)
        b.set_tooltip_text(effect.title())
        b.set_name(effect)
        if effect=='strike':b.get_child().set_markup('<s>S</s>')
    button('Clear formatting',clear,groups['Review'])
    for title,layout in [('English','us'),('Urdu','pk')]:
        def keyboard(_,lang=layout):
            import subprocess
            subprocess.Popen(['setxkbmap','-layout',lang])
            text.set_direction(Gtk.TextDirection.RTL if lang=='pk' else Gtk.TextDirection.LTR)
            text.grab_focus()
        button(title,keyboard,groups['Review'])
    def zoom(delta):
        global points
        points=max(12,min(40,points+delta))
        css_zoom.load_from_data(f'#suite textview text {{font-size:{round(points*bounds.height/960)}px;}}'.encode())
        zoom_label.set_text(f'{points*5}%')
        zoom_scale.set_value(points*5)
    css_zoom=Gtk.CssProvider()
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css_zoom,680)
    points=20
    button('−',lambda _:zoom(-2),foot)
    zoom_scale=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,60,200,10)
    zoom_scale.set_size_request(px(110),-1)
    zoom_scale.set_value(100)
    zoom_scale.set_draw_value(False)
    zoom_scale.connect('value-changed',lambda w:zoom(round(w.get_value()/5)-points))
    foot.add(zoom_scale)
    button('+',lambda _:zoom(2),foot)
    zoom_label=Gtk.Label(label='100%')
    foot.add(zoom_label)
    zoom(0)
    button('Actual size',lambda _:zoom(20-points),groups['View'])
    button('Toggle ruler',lambda _:ruler.set_visible(not ruler.get_visible()),groups['View'])
    button('Word count',lambda _:status.set_text(str(len(buf.get_text(*buf.get_bounds(),True).split()))+' words'),groups['Review'])
    import io
    from docx.shared import Inches
    from docx.oxml.ns import qn
    import math
    images={}
    styles={
        'Title':buf.create_tag('Title',weight=Pango.Weight.BOLD,scale=3.71,family='Liberation Serif',pixels_below_lines=px(6),justification=Gtk.Justification.CENTER),
        'Subtitle':buf.create_tag('Subtitle',style=Pango.Style.ITALIC,family='Liberation Serif',scale=1.32,pixels_below_lines=px(9),justification=Gtk.Justification.CENTER),
        'Heading 2':buf.create_tag('Heading 2',weight=Pango.Weight.BOLD,scale=1.26),
        'Heading 1':buf.create_tag('Heading 1',weight=Pango.Weight.BOLD,scale=1.45)}
    def subtitle_rules(view,cr):
        # Limit decoration to visible single-line, centered subtitle paragraphs.
        visible=view.get_visible_rect()
        it=view.get_line_at_y(visible.y)[0]
        it.set_line_offset(0)
        for _ in range(80):
            start=view.get_iter_location(it)
            if start.y>visible.y+visible.height:break
            if it.has_tag(styles['Subtitle']):
                end=it.copy()
                end.forward_to_line_end()
                last=view.get_iter_location(end)
                if last.y==start.y and last.x>start.x:
                    y=start.y-visible.y+start.height*.55
                    left,right=start.x-visible.x,last.x-visible.x
                    gap=px(16)
                    length=min(px(82),left-view.get_left_margin()-gap,visible.width-right-view.get_right_margin()-gap)
                    if length>px(12):
                        cr.set_line_width(1.6)
                        cr.set_source_rgb(.28,.39,.66)
                        cr.move_to(left-gap-length,y)
                        cr.line_to(left-gap,y)
                        cr.move_to(right+gap,y)
                        cr.line_to(right+gap+length,y)
                        cr.stroke()
            if not it.forward_line():break
        return False
    text.connect_after('draw',subtitle_rules)
    def format_paragraph(name):
        it=buf.get_iter_at_mark(buf.get_insert())
        a=buf.get_iter_at_line(it.get_line())
        b=a.copy()
        b.forward_to_line_end()
        for t in styles.values():buf.remove_tag(t,a,b)
        if name in styles:buf.apply_tag(styles[name],a,b)
        show_style()
        changed()
    def insert_image(data,at=None):
        decode=GdkPixbuf.PixbufLoader.new()
        def fit(loader,w,h):
            if w<=0 or h<=0:return
            maxw=max(230,round(bounds.width*.635))
            scale=min(maxw/w,round(bounds.height*.42)/h,1.02)
            loader.set_size(max(1,int(w*scale)),max(1,int(h*scale)))
        decode.connect('size-prepared',fit)
        decode.write(data)
        decode.close()
        photo=decode.get_pixbuf()
        if not photo:raise ValueError('Unsupported image format')
        images[photo]=data
        buf.insert_pixbuf(at if at is not None else buf.get_iter_at_mark(buf.get_insert()),photo)
    def choose_image(_):
        d=Gtk.FileChooserDialog(title='Insert picture',transient_for=win,action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel',0,'Insert',1)
        f=Gtk.FileFilter()
        f.set_name('JPEG and PNG')
        for fmt in ['image/jpeg','image/png']:f.add_mime_type(fmt)
        d.add_filter(f)
        path=d.get_filename() if d.run()==1 else None
        d.destroy()
        if path:
            try:insert_image(Path(path).read_bytes())
            except (OSError,ValueError,GLib.Error) as exc:dialog(str(exc))
    button('Picture',choose_image,groups['Insert'],'insert-image')
    divider(home)
    paragraph=pair()
    alignbar=Gtk.Box(spacing=px(12))
    paragraph.add(alignbar)
    listbar=Gtk.Box(spacing=px(16 if bounds.width>=1700 else 6))
    paragraph.add(listbar)
    def prefix_lines(marker):
        selection=buf.get_selection_bounds()
        a,b=selection or (buf.get_iter_at_mark(buf.get_insert()),)*2
        first,last=a.get_line(),b.get_line()
        if last>first and b.starts_line():last-=1
        buf.begin_user_action()
        for n in range(last,first-1,-1):
            buf.insert(buf.get_iter_at_line(n),marker if marker else str(n-first+1)+'. ')
        buf.end_user_action()
    button('• ☰',lambda _:prefix_lines('• '),listbar).set_tooltip_text('Bulleted list')
    button('1 ☰',lambda _:prefix_lines(''),listbar).set_tooltip_text('Numbered list')
    indent_tags={i:buf.create_tag('indent-'+str(i),indent=px(24*i)) for i in range(1,7)}
    def change_indent(delta):
        a,b=buf.get_selection_bounds() or (buf.get_iter_at_mark(buf.get_insert()),)*2
        first,last=a.get_line(),b.get_line()
        if last>first and b.starts_line():last-=1
        for line in range(first,last+1):
            start=buf.get_iter_at_line(line)
            if start.ends_line():continue
            end=start.copy()
            end.forward_to_line_end()
            level=next((i for i,tag in indent_tags.items() if start.has_tag(tag)),0)
            if level:buf.remove_tag(indent_tags[level],start,end)
            level=max(0,min(6,level+delta))
            if level:buf.apply_tag(indent_tags[level],start,end)
        changed()
    for delta,direction in [(-1,'less'),(1,'more')]:
        button('',lambda _,v=delta:change_indent(v),listbar,'format-indent-'+direction).set_tooltip_text('Decrease indent' if delta<0 else 'Increase indent')
    button('¶',lambda _:text.set_pixels_below_lines(0 if text.get_pixels_below_lines() else px(5)),listbar).set_tooltip_text('Toggle paragraph spacing')
    divider(home)
    home.pack_start(Gtk.Box(),True,True,0)
    style_buttons={}
    for name in ['Normal','Heading 1','Heading 2','Title']:
        b=button('AaBbCc\n'+name,lambda _,k=name:format_paragraph(k),home)
        b.get_child().set_justify(Gtk.Justification.CENTER)
        b.set_name('style')
        b.set_size_request(ref_px(110 if bounds.width>=1500 else 84),ref_px(74 if bounds.width>=1500 else 62))
        b.set_no_show_all(bounds.width<1100)
        b.set_visible(bounds.width>=1100)
        style_buttons[name]=b
    button('Subtitle',lambda _:format_paragraph('Subtitle'),groups['Layout'])
    def show_style(*_):
        start=buf.get_iter_at_mark(buf.get_insert())
        start.set_line_offset(0)
        active=next((key for key,t in styles.items() if start.has_tag(t)),'Normal')
        if 'writer_align' in globals():
            direction=next((i for i,t in justification.items() if start.has_tag(t)),1 if active in ('Title','Subtitle') else 0)
            for index,tool in enumerate(writer_align):tool.set_name('aligned' if index==direction else 'align')
        for key,widget in style_buttons.items():
            widget.set_name('styleactive' if key==active else 'style')
    buf.connect('notify::cursor-position',show_style)
    show_style()
    for i in range(4):
        tool=Gtk.Button(tooltip_text=['Left','Center','Right','Justify'][i])
        tool.add(ui.symbol('format-justify-'+['left','center','right','fill'][i],px(15)))
        tool.connect('clicked',lambda b,v=i:align(b,v))
        groups['Layout'].add(tool)
    for spacing in (0,5,10,15):
        button('Spacing '+str(spacing),lambda _,v=spacing:text.set_pixels_below_lines(v),groups['Layout'])
    fonts=['Lato','Liberation Serif','Liberation Sans','Liberation Mono','DejaVu Sans']
    sizes=[10,11,12,14,16,18,20,24,28,32,40]
    family_tags={family:buf.create_tag('font-'+family,family=family) for family in fonts}
    size_tags={pt:buf.create_tag('pt-'+str(pt),size_points=float(pt)) for pt in sizes}
    def apply_choice(widget,lookup):
        selected=buf.get_selection_bounds()
        if not selected:
            status.set_text('Select text before changing its font.')
            return
        for tag in lookup.values():buf.remove_tag(tag,*selected)
        buf.apply_tag(list(lookup.values())[widget.get_active()],*selected)
        changed()
    for lookup,initial in [(family_tags,0),(size_tags,2)]:
        combo=Gtk.ComboBoxText()
        for val in lookup:combo.append_text(str(val))
        combo.set_active(initial)
        combo.connect('changed',apply_choice,lookup)
        formats.add(combo)
    def step_size(delta):
        i=combo.get_active()+delta
        if 0<=i<len(sizes):combo.set_active(i)
    for glyph,d in [('A⁺',1),('A⁻',-1)]:
        button(glyph,lambda _,v=d:step_size(v),formats).set_tooltip_text('Change font size')
    writer_align=[]
    def align(_,code):
        a=buf.get_iter_at_mark(buf.get_insert())
        a.set_line_offset(0)
        end=a.copy()
        end.forward_to_line_end()
        for tag in justification.values():buf.remove_tag(tag,a,end)
        buf.apply_tag(justification[code],a,end)
        for index,widget in enumerate(writer_align):widget.set_name('aligned' if index==code else 'align')
        changed()
    justification={}
    for i,code in enumerate(['left','center','right','fill']):
        justification[i]=buf.create_tag('align-'+code,justification=getattr(Gtk.Justification,code.upper()))
        tool=Gtk.Button(tooltip_text=code.title())
        tool.add(ui.symbol('format-justify-'+code,px(16)))
        tool.connect('clicked',align,i)
        writer_align.append(tool)
        alignbar.add(tool)
    count=Gtk.Label(name='tag')
    foot.pack_start(count,False,False,0)
    foot.reorder_child(count,0)
    for i,(icon,tip,callback) in enumerate([
            ('document-new','Restore page width',lambda _:zoom(20-points)),
            ('view-dual','Toggle ruler',lambda _:ruler.set_visible(not ruler.get_visible())),
            ('view-fullscreen','Toggle enlarged view',lambda _:win.unmaximize() if win.is_maximized() else win.maximize())]):
        tool=button('',callback,foot,icon)
        tool.set_tooltip_text(tip)
        foot.reorder_child(tool,2+i)
    stats_pending=False
    def update_stats():
        global stats_pending
        count.set_text(str(len(buf.get_text(*buf.get_bounds(),True).split()))+' words')
        stats_pending=False
        return False
    def text_stats(*_):
        global stats_pending
        if not stats_pending:
            stats_pending=True
            GLib.idle_add(update_stats)
    buf.connect('changed',text_stats)
    text_stats()
    def export(path):
        from docx.shared import Pt
        doc=Document()
        for i in range(buf.get_line_count()):
            a=buf.get_iter_at_line(i)
            p=doc.add_paragraph()
            for sty,tag in styles.items():
                if a.has_tag(tag):p.style=sty
            for level,tag in indent_tags.items():
                if a.has_tag(tag):p.paragraph_format.first_line_indent=Inches(level*.25)
            for i_align,tag in justification.items():
                if a.has_tag(tag):p.alignment=i_align
            while not a.ends_line() and not a.is_end():
                image=a.get_pixbuf()
                if image:
                    p.add_run().add_picture(io.BytesIO(images[image]),width=Inches(6.0))
                    a.forward_char()
                    continue
                b=a.copy()
                while not b.ends_line() and not b.is_end():
                    b.forward_char()
                    if b.toggles_tag(None) or b.get_pixbuf():break
                run=p.add_run(buf.get_text(a,b,True))
                for key,tag in tags.items():setattr(run,key,a.has_tag(tag))
                for name in ('strike','subscript','superscript'):
                    if a.has_tag(extra_tags[name]):setattr(run.font,name,True)
                if a.has_tag(extra_tags['highlight']):
                    from docx.enum.text import WD_COLOR_INDEX
                    run.font.highlight_color=WD_COLOR_INDEX.YELLOW
                if a.has_tag(extra_tags['ink']):
                    from docx.shared import RGBColor
                    run.font.color.rgb=RGBColor.from_string('8B1FEC')
                for font,tag in family_tags.items():
                    if a.has_tag(tag):run.font.name=font
                for pt,tag in size_tags.items():
                    if a.has_tag(tag):run.font.size=Pt(pt)
                a=b
        doc.save(path)
    def read(path):
        doc=Document(path)
        buf.set_text('')
        images.clear()
        for i,p in enumerate(doc.paragraphs):
            if i:buf.insert(buf.get_end_iter(),'\n')
            for r in p.runs:
                flags=[t for k,t in tags.items() if getattr(r,k)]
                flags.extend(extra_tags[k] for k in ('strike','subscript','superscript') if getattr(r.font,k))
                if r.font.highlight_color is not None and int(r.font.highlight_color)==7:flags.append(extra_tags['highlight'])
                if str(r.font.color.rgb)=='8B1FEC':flags.append(extra_tags['ink'])
                indent=p.paragraph_format.first_line_indent
                if indent and indent.inches>0:flags.append(indent_tags[min(6,max(1,round(indent.inches*4)))])
                if p.style and p.style.name in styles:flags.append(styles[p.style.name])
                if r.font.name in family_tags:flags.append(family_tags[r.font.name])
                if r.font.size and r.font.size.pt in size_tags:flags.append(size_tags[r.font.size.pt])
                if p.alignment is not None and int(p.alignment) in justification:flags.append(justification[int(p.alignment)])
                buf.insert_with_tags(buf.get_end_iter(),r.text,*flags)
                for node in r._r.xpath('.//a:blip'):
                    rel=node.get(qn('r:embed'))
                    if rel:insert_image(doc.part.related_parts[rel].blob,buf.get_end_iter())
        buf.place_cursor(buf.get_start_iter())
    buf.connect('changed',changed)
    text.grab_focus()
    status.set_text('Select text to format    ·    DOCX')
else:
    from openpyxl import Workbook,load_workbook
    from openpyxl.utils import get_column_letter
    book=Workbook()
    cells=book.active
    grid=Gtk.TreeView()
    scroll.add(grid)
    grid.set_grid_lines(Gtk.TreeViewGridLines.BOTH)
    model=Gtk.ListStore(*([str]*17))
    grid.set_model(model)
    field=Gtk.Entry(placeholder_text='Enter a value or =SUM(A1:A5)')
    address=Gtk.Entry(text='A1',width_chars=5,max_length=4)
    grid.set_fixed_height_mode(False)
    formula=Gtk.Box(spacing=px(14),name='formula')
    address.set_name('cell')
    address.set_size_request(px(102),-1)
    formula.set_size_request(-1,px(29))
    formula.add(address)
    button('×',lambda _:cursor(grid),formula)
    button('✓',lambda _:field.emit('activate'),formula)
    formula.add(Gtk.Label(label='ƒx'))
    formula.pack_start(field,True,True,0)
    area.add(formula)
    area.reorder_child(formula,2)
    filename.set_text('Untitled workbook   ·   XLSX')
    home.set_name('sheettools')
    formatbar=home
    clipboard=Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
    def paste_cell(*_):
        def receive(_,value,pos):
            if value is not None:edit(*pos,value)
        clipboard.request_text(receive,tuple(selected))
    def copy_cell(cut):
        value=cells.cell(*selected).value
        clipboard.set_text('' if value is None else str(value),-1)
        if cut:edit(*selected,'')
    button('Paste',paste_cell,home,'edit-paste')
    for op in ['Cut','Copy']:
        button('',lambda _,k=op:copy_cell(k=='Cut'),home,'edit-'+op.lower()).set_tooltip_text(op)
    divider(home)
    def set_font(widget,prop):
        from copy import copy
        cell=cells.cell(*selected)
        f=copy(cell.font)
        val=widget.get_active_text()
        setattr(f,prop,float(val) if prop=='sz' else val)
        cell.font=f
        grid.queue_draw()
        changed()
    for prop,options in [('name',['Lato','Liberation Sans','Liberation Serif','DejaVu Sans']),('sz',['11','12','14','16','18','20','24'])]:
        combo=Gtk.ComboBoxText()
        for item in options:combo.append_text(item)
        combo.set_active(0)
        combo.connect('changed',set_font,prop)
        home.add(combo)
    def change_format(_,attr):
        from copy import copy
        cell=cells.cell(*selected)
        font=copy(cell.font)
        if attr=='underline':font.underline=None if font.underline else 'single'
        else:setattr(font,attr,not bool(getattr(font,attr)))
        cell.font=font
        grid.queue_draw()
        changed()
    for text,attr in [('B','bold'),('I','italic'),('U','underline'),('S','strike')]:
        tool=Gtk.Button(label=text)
        tool.set_name(attr)
        if attr=='underline':tool.get_child().set_markup('<u>U</u>')
        if attr=='strike':tool.get_child().set_markup('<s>S</s>')
        tool.connect('clicked',change_format,attr)
        formatbar.add(tool)
    def toggle_color(_,fill):
        from openpyxl.styles import PatternFill
        from copy import copy
        cell=cells.cell(*selected)
        if fill:
            cell.fill=PatternFill() if cell.fill.patternType=='solid' else PatternFill('solid',fgColor='FFFFEF48')
        else:
            f=copy(cell.font)
            f.color='FF172149' if f.color and f.color.type=='rgb' and f.color.rgb=='FF8B1FEC' else 'FF8B1FEC'
            cell.font=f
        grid.queue_draw()
        changed()
    for glyph,fill in [('A',False),('▰',True)]:
        button(glyph,lambda b,flag=fill:toggle_color(b,flag),home).set_name('highlight' if fill else 'ink')
    divider(home)
    alignment_buttons={}
    def indicate_alignment(cell):
        side=cell.alignment.horizontal or ('right' if cell.value is not None and cell.data_type in ('n','f') else 'left')
        for direction,btn in alignment_buttons.items():
            btn.set_name('aligned' if side==direction else 'align')
    def align_cell(_,code):
        from copy import copy
        cell=cells.cell(*selected)
        a=copy(cell.alignment)
        a.horizontal=code
        cell.alignment=a
        indicate_alignment(cell)
        grid.queue_draw()
        changed()
    for side in ['left','center','right']:
        alignment_buttons[side]=button('',lambda _,k=side:align_cell(_,k),home,'format-justify-'+side)
        alignment_buttons[side].set_tooltip_text(side)
    divider(home)
    def border_cell(_):
        from openpyxl.styles import Side,Border
        cell=cells.cell(*selected)
        line=Side(style='thin',color='FF415785')
        cell.border=Border() if cell.border.left and cell.border.left.style else Border(left=line,right=line,top=line,bottom=line)
        grid.queue_draw()
        changed()
    button('',border_cell,home,'view-grid').set_tooltip_text('Toggle outside borders')
    def number(_,style):
        cells.cell(*selected).number_format=style
        refresh()
        changed()
    divider(home)
    for text,style in [('%','0%'),(',','#,##0'),('.00','0.00')]:
        tool=Gtk.Button(label=text)
        tool.connect('clicked',number,style)
        formatbar.add(tool)
    button('General',lambda b:number(b,'General'),groups['Data'])
    button('Thousands',lambda b:number(b,'#,##0'),groups['Data'])
    button('Percent',lambda b:number(b,'0%'),groups['Data'])
    graph_area=Gtk.DrawingArea()
    graph_area.set_no_show_all(True)
    graph_area.set_halign(Gtk.Align.END)
    graph_area.set_valign(Gtk.Align.START)
    graph_area.set_tooltip_text('Double-click to hide chart. Use View to show it again.')
    graph_area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
    def hide_chart(_,event):
        if event.type==Gdk.EventType.DOUBLE_BUTTON_PRESS:graph_area.hide()
        return False
    graph_area.connect('button-press-event',hide_chart)
    split=Gtk.Overlay()
    split.set_name('plot')
    area.remove(scroll)
    split.add(scroll)
    split.add_overlay(graph_area)
    def fit_chart(_,a):
        # Proportions of the chart within the sheet, independent of display DPI.
        w=max(1,round(a.width*.53))
        h=max(1,round(a.height*.772))
        graph_area.set_margin_end(round(a.width*.041))
        graph_area.set_margin_top(round(a.height*.109))
        if graph_area.get_size_request()!=(w,h):graph_area.set_size_request(w,h)
    split.connect('size-allocate',fit_chart)
    area.pack_start(split,True,True,0)
    area.reorder_child(foot,-1)
    def heading_row():
        # A title above a table occupies A1 alone, followed by text headings.
        return 2 if (isinstance(cells['A1'].value,str) and cells['B1'].value is None and
                     isinstance(cells['A2'].value,str) and isinstance(cells['B2'].value,str)) else 1
    def extent():
        populated=[cell for row in cells.iter_rows(min_row=1,max_row=100,max_col=16) for cell in row if cell.value is not None]
        return max((c.row for c in populated),default=0),max((c.column for c in populated),default=0)
    palette=['00BAC5','3237DF','7221F1','DE367A','26A866','FA8E32']
    def draw(widget,context):
        import cairo
        width,height=790,354
        context.scale(widget.get_allocated_width()/width,widget.get_allocated_height()/height)
        def rounded(x,y,w,h,r):
            r=max(0,min(r,w/2,h/2))
            context.new_sub_path()
            for i,(cx,cy) in enumerate(((x+w-r,y+r),(x+w-r,y+h-r),(x+r,y+h-r),(x+r,y+r))):
                context.arc(cx,cy,r,(i-1)*math.pi/2,i*math.pi/2)
            context.close_path()
        rounded(1,1,width-2,height-2,19)
        context.set_source_rgb(1,1,1)
        context.fill_preserve()
        context.set_source_rgb(.78,.81,.9)
        context.set_line_width(1.7)
        context.stroke()
        last,cols=extent()
        if last<2 or cols<2:return
        def caption(x,y,text,size=18,limit=160,bold=False):
            context.save()
            context.select_font_face('Lato',cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
            context.set_source_rgb(.04,.06,.14)
            context.set_font_size(size)
            text=str(text).replace(chr(0),'')[:96]
            while text and context.text_extents(text)[2]>limit:text=text[:-1]
            context.move_to(x-context.text_extents(text)[2]*.5,y)
            context.show_text(text)
            context.restore()
        def calc(r,c):
            try:
                num=float(display(cells.cell(r,c).value))
                return num if math.isfinite(num) else 0
            except (ValueError,TypeError):return 0
        first=heading_row()
        rows=list(range(first+1,last+1))
        if not rows:return
        values=[[calc(r,c) for c in range(2,cols+1)] for r in rows]
        low=min(0,min(min(row) for row in values))
        high=max(0,max(max(row) for row in values))
        if high>0:
            quantum=10**math.floor(math.log10(high))/2
            high=math.ceil(high/quantum)*quantum
        span=high-low or 1
        caption(width/2,34,cells.title+' by '+str(cells.cell(first,1).value or 'category'),24,740,True)
        start=104
        bottom=273
        step=(width-start-26)/len(rows)
        def y(v):return bottom-219*(v-low)/span
        ticks=9
        for tick in range(ticks+1):
            value=low+span*tick/ticks
            yy=y(value)
            caption(60,yy+6,f'{value:,.0f}' if span>=9 else f'{value:.2g}',17,86)
            context.set_source_rgb(.87,.89,.95)
            context.rectangle(start,yy,width-start-26,1.5)
            context.fill()
        context.set_source_rgb(.63,.69,.79)
        context.rectangle(start,54,1.6,219)
        context.rectangle(start,y(0),width-start-26,1.6)
        context.fill()
        def color(j):
            c=palette[j%len(palette)]
            return tuple(int(c[i:i+2],16)/255 for i in (0,2,4))
        for i,row in enumerate(values):
            bar=step*.79/len(row)
            for j,value in enumerate(row):
                x=start+step*(i+.10)+j*bar
                top=min(y(value),y(0))
                h=abs(y(0)-y(value))
                if not h:continue
                gradient=cairo.LinearGradient(x,top,x,top+h)
                rgb=color(j)
                gradient.add_color_stop_rgb(0,*[min(1,v*1.13) for v in rgb])
                gradient.add_color_stop_rgb(1,*rgb)
                context.set_source(gradient)
                rounded(x,top,bar*.94,h,4)
                context.fill()
            if step>=44 or i%max(1,math.ceil(64/step))==0:
                caption(start+step*(i+.5),301,cells.cell(i+first+1,1).value or i+1,18,max(40,step-6))
        count=min(cols-1,6)
        stride=min(104,710/count)
        for j in range(count):
            left=(width-stride*count)/2+j*stride+9
            context.set_source_rgb(*color(j))
            rounded(left,322,17,17,3)
            context.fill()
            caption(left+54,336,cells.cell(first,j+2).value or '',18,stride-31)
    graph_area.connect('draw',draw)
    def chart(_):
        from openpyxl.chart import BarChart, Reference
        last,cols=extent()
        first=heading_row()
        if last<=first or cols<2:
            dialog('Use column A for labels and row 1 for headings.')
            return
        graph=BarChart()
        graph.type='col'
        graph.title=cells.title+' by '+str(cells.cell(first,1).value or 'category')
        graph.add_data(Reference(cells,min_col=2,max_col=cols,min_row=first,max_row=last),titles_from_data=True)
        graph.width=21
        graph.height=9.4
        graph.legend.position='b'
        graph.gapWidth=80
        for i,series in enumerate(graph.series):
            series.graphicalProperties.solidFill=palette[i%len(palette)]
            series.graphicalProperties.line.noFill=True
        graph.set_categories(Reference(cells,min_col=1,min_row=first+1,max_row=last))
        cells.add_chart(graph,get_column_letter(cols+2)+'2')
        changed()
        graph_area.show()
        graph_area.queue_draw()
        status.set_text('Chart added to '+cells.title+'.')
    button('Add chart',chart,groups['Insert'],'view-grid')
    divider(home)
    chart_button=Gtk.Button(tooltip_text='Insert column chart')
    chart_button.get_accessible().set_name('Insert column chart')
    bars=Gtk.DrawingArea()
    bars.set_size_request(px(26),px(22))
    def chart_symbol(widget,context):
        context.scale(widget.get_allocated_width()/26,widget.get_allocated_height()/22)
        context.set_line_width(1.35)
        context.set_source_rgb(.96,.98,1)
        for i,h in enumerate((12,19,15)):context.rectangle(2+i*7,21-h,6,h)
        context.stroke()
        return False
    bars.connect('draw',chart_symbol)
    chart_button.add(bars)
    chart_button.connect('clicked',chart)
    home.add(chart_button)
    def toggle_plot(_):
        graph_area.set_visible(not graph_area.get_visible())
    button('Show or hide chart',toggle_plot,groups['View'])
    button('',toggle_plot,foot,'view-grid').set_tooltip_text('Show or hide chart')
    selected=[1,1]
    def calculate(_,function):
        r,c=selected
        if r<=1:
            status.set_text('Choose an empty cell under the numbers.')
            return
        col=get_column_letter(c)
        field.set_text(f'={function}({col}1:{col}{r-1})')
        field.grab_focus()
    for name in ['SUM','AVERAGE','COUNT','MIN','MAX']:
        btn=Gtk.Button(label=name.title())
        btn.connect('clicked',calculate,name)
        groups['Formulas'].add(btn)
    tabs=Gtk.ComboBoxText()
    def switch(tab):
        global cells
        if tab.get_active_id():
            cells=book[tab.get_active_id()]
            refresh()
            graph_area.set_visible(bool(cells._charts))
            graph_area.queue_draw()
            for b in sheet_buttons.get_children():
                b.set_name('selected' if b.get_label()==cells.title else 'tab')
            go_to(1,1)
            status.set_text(cells.title)
    tabs.connect('changed',switch)
    sheet_buttons=Gtk.Box(spacing=px(5))
    def sync_tabs():
        for b in sheet_buttons.get_children():b.destroy()
        for name in book.sheetnames[:3]:
            b=button(name,lambda _,n=name:tabs.set_active_id(n),sheet_buttons)
            b.set_name('selected' if name==cells.title else 'tab')
        sheet_buttons.show_all()
        tabs.remove_all()
        for title in book.sheetnames:tabs.append(title,title)
        tabs.set_active_id(cells.title)
    def new_sheet(_):
        global cells
        cells=book.create_sheet()
        sync_tabs()
        changed()
    new=Gtk.Button(label='+',tooltip_text='New sheet')
    new.connect('clicked',new_sheet)
    foot.add(new)
    foot.add(tabs)
    foot.reorder_child(new,0)
    foot.reorder_child(tabs,0)
    foot.add(sheet_buttons)
    foot.reorder_child(sheet_buttons,0)
    def adjacent_sheet(delta):
        pos=tabs.get_active()+delta
        if 0<=pos<len(book.sheetnames):tabs.set_active(pos)
    for arrow,delta in [('›',1),('‹',-1)]:
        b=button(arrow,lambda _,step=delta:adjacent_sheet(step),foot)
        foot.reorder_child(b,0)
    foot.remove(tabs)
    groups['View'].add(tabs)
    button('New sheet',new_sheet,groups['Insert'])
    sheet_zoom=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,70,160,10)
    sheet_zoom.set_value(100)
    sheet_zoom.set_draw_value(False)
    sheet_zoom.set_size_request(px(118),-1)
    scale_label=Gtk.Label(label='100%')
    def rescale(widget):
        scale_label.set_text(str(round(widget.get_value()))+'%')
        for col in grid.get_columns():col.queue_resize()
        grid.queue_draw()
    sheet_zoom.connect('value-changed',rescale)
    button('−',lambda _:sheet_zoom.set_value(sheet_zoom.get_value()-10),foot)
    foot.add(sheet_zoom)
    button('+',lambda _:sheet_zoom.set_value(sheet_zoom.get_value()+10),foot)
    foot.add(scale_label)
    def display(value):
        if value is None:return ''
        m=re.fullmatch(r'=(SUM|AVERAGE|MIN|MAX|COUNT)\(([A-P][1-9][0-9]{0,2}):([A-P][1-9][0-9]{0,2})\)',str(value).upper())
        if not m:return str(value)
        values=[c.value for row in cells[m[2]+':'+m[3]] for c in row if isinstance(c.value,(int,float))]
        return str(dict(SUM=sum,AVERAGE=statistics.mean,MIN=min,MAX=max,COUNT=len)[m[1]](values)) if values else '0'
    formulas=set()
    def formatted(cell):
        text=display(cell.value)
        try:value=float(text)
        except (ValueError,TypeError):return text
        return {'#,##0':f'{value:,.0f}','0.00':f'{value:.2f}','0%':f'{value:.0%}'}.get(cell.number_format,text)
    table_header=1
    def refresh():
        global table_header
        table_header=heading_row()
        formulas.clear()
        for r in range(1,101):
            formulas.update((r,c) for c in range(1,17) if cells.cell(r,c).data_type=='f')
            row=[str(r)]+[formatted(cells.cell(r,c)) for c in range(1,17)]
            if len(model)<r:model.append(row)
            else:model[r-1]=row
    def edit(r,c,v):
        global table_header
        try:n=float(v)
        except ValueError:n=v or None
        cell=cells.cell(r,c)
        cell.value=n
        if r<=2 and c<=2:table_header=heading_row()
        formulas.discard((r,c))
        if cell.data_type=='f':formulas.add((r,c))
        for row,col in formulas | {(r,c)}:
            model[row-1][col]=formatted(cells.cell(row,col))
        changed()
        graph_area.queue_draw()
        field.set_text(v)
    def title_overflow():
        if table_header!=2 or cells['B1'].value is not None:return False
        cell=cells['A1']
        font=cell.font
        return bool(font.bold and not font.italic and not font.underline and not font.strike and
                    not (font.color and font.color.type=='rgb') and cell.alignment.horizontal in (None,'left','general'))
    for c in range(17):
        renderer=Gtk.CellRendererText(editable=bool(c),ypad=px(4),xpad=px(8))
        renderer.connect('edited',lambda _,p,v,j=c:edit(int(p)+1,j,v))
        col=Gtk.TreeViewColumn(get_column_letter(c) if c else '',renderer,text=c)
        col.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        col.set_fixed_width(ref_px(145 if c==1 else 125 if c<=4 else 105) if c else ref_px(54))
        col.set_min_width(px(32))
        col.set_resizable(True)
        col.set_alignment(.5)
        def paint(column,cell,rows,it,idx):
            n=rows.get_path(it).get_indices()[0]
            header=n+1==table_header and bool(rows[it][idx]) and idx!=0
            focus=idx and selected==[n+1,idx]
            cell.set_property('cell-background','#c5f2ff' if focus else '#24217b' if header else '#eaeaf9' if (n%2==0 and rows[it][idx]) or not idx else 'white')
            cell.set_property('foreground','white' if header and not focus else '#172149')
            font=cells.cell(n+1,idx).font if idx else None
            if idx:
                fill=cells.cell(n+1,idx).fill
                if fill.patternType=='solid' and fill.fgColor.type=='rgb':
                    cell.set_property('cell-background','#'+fill.fgColor.rgb[-6:])
                if font.color and font.color.type=='rgb':
                    cell.set_property('foreground','#'+font.color.rgb[-6:])
            # The first heading may extend across empty cells like a spreadsheet title.
            # Hide the native A1 text after applying its font color; mark_selection()
            # draws the full title once across A1:B1.
            if idx==1 and n==0 and title_overflow():
                cell.set_property('text','' if not cell.get_property('editing') else rows[it][idx])
            if idx==2 and n==0 and title_overflow():
                cell.set_property('cell-background','#eaeaf9')
            alignment=cells.cell(n+1,idx).alignment.horizontal if idx else 'center'
            if not alignment:
                if header and idx>1:alignment='center'
                elif idx and cells.cell(n+1,idx).data_type in ('n','f'):alignment='right'
            cell.set_property('ypad',px(10 if table_header==2 and n==0 else 4 if rows[it][idx] else 1))
            cell.set_property('xpad',px(4 if table_header==2 and n==0 else 7))
            cell.set_property('xalign',{'center':.5,'right':1.0}.get(alignment,0.0))
            cell.set_property('family',font.name if font and font.name and font.name!='Calibri' else 'Lato')
            cell.set_property('size-points',float(font.sz if font and font.sz else 11)*px(100)/100*sheet_zoom.get_value()/100)
            cell.set_property('underline',Pango.Underline.SINGLE if font and font.underline else Pango.Underline.NONE)
            cell.set_property('strikethrough',bool(font and font.strike))
            cell.set_property('weight',700 if header or font and font.bold else 400)
            cell.set_property('style',Pango.Style.ITALIC if font and font.italic else Pango.Style.NORMAL)
        col.set_cell_data_func(renderer,paint,c)
        grid.append_column(col)
    def mark_selection(view,cr):
        if not view.get_realized():return False
        visible=view.get_visible_range()
        if visible:
            if title_overflow() and visible[0].get_indices()[0]==0:
                path=Gtk.TreePath.new_from_indices([0])
                col=view.get_columns()[1]
                area=view.get_background_area(path,col)
                x,y=view.convert_bin_window_to_widget_coords(area.x,area.y)
                first=cells['A1']
                desc=Pango.FontDescription()
                desc.set_family(first.font.name if first.font.name and first.font.name!='Calibri' else 'Lato')
                desc.set_weight(Pango.Weight.BOLD if first.font.bold else Pango.Weight.NORMAL)
                desc.set_absolute_size(px(max(15,(first.font.sz or 11)*1.55))*Pango.SCALE*sheet_zoom.get_value()/100)
                layout=view.create_pango_layout(str(first.value))
                layout.set_font_description(desc)
                layout.set_ellipsize(Pango.EllipsizeMode.END)
                layout.set_width(max(1,area.width+view.get_columns()[2].get_width()-px(17))*Pango.SCALE)
                # Keep the native editor, cell backgrounds, selection and grid accessible.
                if not col.get_cells()[0].get_property('editing') and y>=0:
                    cr.save()
                    cr.rectangle(x,y,area.width+view.get_columns()[2].get_width(),area.height)
                    cr.clip()
                    cr.set_source_rgb(.05,.07,.14)
                    cr.move_to(x+px(11),y+(area.height-layout.get_pixel_size()[1])/2)
                    PangoCairo.show_layout(cr,layout)
                    cr.restore()
            for rid in range(visible[0].get_indices()[0],visible[1].get_indices()[0]+1):
                path=Gtk.TreePath.new_from_indices([rid])
                for j,column in enumerate(view.get_columns()[1:],1):
                    border=cells.cell(rid+1,j).border
                    if not any(side and side.style for side in (border.left,border.right,border.top,border.bottom)):continue
                    box=view.get_background_area(path,column)
                    x,y=view.convert_bin_window_to_widget_coords(box.x,box.y)
                    if y<0:continue
                    cr.set_source_rgb(.25,.34,.52)
                    cr.set_line_width(1.5)
                    for side,a,b,c,d in [(border.left,0,0,0,1),(border.top,0,0,1,0),(border.right,1,0,1,1),(border.bottom,0,1,1,1)]:
                        if side and side.style:
                            cr.move_to(x+a*box.width,y+b*box.height)
                            cr.line_to(x+c*box.width,y+d*box.height)
                    cr.stroke()
        row,col=selected
        rect=view.get_background_area(Gtk.TreePath.new_from_indices([row-1]),view.get_columns()[col])
        x,y=view.convert_bin_window_to_widget_coords(rect.x,rect.y)
        if y<0 or rect.width<=0:return False
        cr.set_source_rgb(.0,.76,.91)
        cr.set_line_width(2.5)
        cr.rectangle(x+1,y+1,rect.width-2,rect.height-2)
        cr.stroke()
        cr.rectangle(x+rect.width-5,y+rect.height-5,7,7)
        cr.fill()
        return False
    grid.connect_after('draw',mark_selection)
    def display_cell(row,column):
        selected[:]=[row,max(1,column)]
        if column>4 and graph_area.get_visible():graph_area.hide()
        grid.queue_draw()
        cell=cells.cell(*selected)
        indicate_alignment(cell)
        address.set_text(cell.coordinate)
        field.set_text('' if cell.value is None else str(cell.value))
        status.set_text(cell.coordinate+'    ·    '+cells.title)
    def cursor(_):
        p,col=grid.get_cursor()
        if p is not None and col is not None:
            display_cell(p.get_indices()[0]+1,grid.get_columns().index(col))
    def go_to(row,column):
        grid.set_cursor(Gtk.TreePath.new_from_indices([row-1]),grid.get_columns()[column],False)
        display_cell(row,column)
    def jump(entry):
        match=re.fullmatch(r'([A-P])([1-9][0-9]?|100)',entry.get_text().strip().upper())
        if not match:
            entry.set_text(cells.cell(*selected).coordinate)
            status.set_text('Enter a cell from A1 to P100.')
            return
        grid.grab_focus()
        go_to(int(match[2]),ord(match[1])-64)
    address.connect('activate',jump)
    # GTK can emit cursor-changed after setting the row but before setting
    # the focus column. Read the final pair once the event has finished.
    pending_cursor=0
    def settle_cursor():
        global pending_cursor
        pending_cursor=0
        cursor(grid)
        return False
    def schedule_cursor(*_):
        global pending_cursor
        if not pending_cursor:
            pending_cursor=GLib.idle_add(settle_cursor,priority=GLib.PRIORITY_HIGH_IDLE)
    grid.connect('cursor-changed',schedule_cursor)
    field.connect('activate',lambda _:edit(*selected,field.get_text()))
    def export(path):
        book.active=book.sheetnames.index(cells.title)
        book.save(path)
    def read(path):
        global book,cells
        book=load_workbook(path)
        cells=book.active
        sync_tabs()
    sync_tabs()
    status.set_text('A1   ·   A1:P100')
win.connect('delete-event',lambda *_:dirty and dialog('Discard unsaved changes?',Gtk.ButtonsType.YES_NO)!=Gtk.ResponseType.YES)
win.connect('destroy',Gtk.main_quit)
win.show_all()
activate_tab('Home')
if len(sys.argv)>2:load(sys.argv[2])
Gtk.main()
