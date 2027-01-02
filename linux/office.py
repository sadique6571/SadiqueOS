#!/usr/bin/python3
"""Sadique Writer and Sheets, early editable OOXML workspace."""
import math, gi, sys, re, statistics, tempfile, os, datetime, shutil, time, hashlib
from pathlib import Path
gi.require_version('Gtk','3.0')
gi.require_version('PangoCairo','1.0')
from gi.repository import Gtk, Gdk, Pango, PangoCairo, GdkPixbuf, GLib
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
sheet=sys.argv[1]=='sheets'
kind='Sheets' if sheet else 'Writer'
ext='.xlsx' if sheet else '.docx'
css=Gtk.CssProvider()
# Demo rule: plain glyphs/text everywhere; square glass only on the selected
# tab/align/view button, the style cards and the font/size combos. The global
# button shadow must be reset explicitly or every plain button keeps a pill.
css.load_from_data(b"""
#suite headerbar {padding:4px 16px;background:linear-gradient(125deg,rgba(26,62,110,.6),rgba(7,12,43,.74),rgba(19,29,92,.62));border-bottom:0;box-shadow:inset 0 1px 10px rgba(69,200,242,.30);}
#suite headerbar #caption {font-size:1.3em;font-weight:bold;}
#suite headerbar #filename {font-size:1.14em;}
#suite #tabs button, #suite #ribbon button, #suite #foot button, #suite #formula button {
  padding:0; min-width:16px; min-height:20px; background:transparent; background-image:none;
  border:1px solid transparent; box-shadow:none; border-radius:9px; font-size:1em;}
#suite #tabs button {font-size:1.08em;padding:2px 10px;}
#suite #tabs #selected, #suite #foot #selected {
  background:linear-gradient(125deg,#094773,#08375b); border-color:#2eedfc;
  box-shadow:inset 0 0 9px #0787bb; border-radius:10px;}
#suite headerbar button {padding:0;background:transparent;background-image:none;border:1px solid transparent;box-shadow:none;border-radius:9px;}
#suite headerbar button:hover {background:linear-gradient(145deg,rgba(58,108,180,.82),rgba(16,38,92,.88));border-color:rgba(120,215,255,.72);box-shadow:inset 0 1px 0 rgba(215,248,255,.5);}
#suite #formula button {
  background:linear-gradient(145deg,rgba(42,78,140,.72),rgba(10,24,64,.82));
  border:1px solid rgba(105,170,230,.42); border-radius:10px;
  box-shadow:inset 0 1px 0 rgba(200,240,255,.38),inset 0 -6px 10px rgba(0,8,36,.42),inset 0 6px 10px rgba(100,180,255,.14),0 3px 7px rgba(0,8,36,.38);}
#suite #ribbon button {background:transparent;border:1px solid transparent;box-shadow:none;border-radius:8px;}
#suite #ribbon button:active, #suite #formula button:active, #suite #foot button:active {
  box-shadow:inset 0 2px 7px rgba(0,8,36,.55),inset 0 -1px 0 rgba(160,225,255,.25);}
#suite #tabs button:hover, #suite #ribbon button:hover, #suite #foot button:hover, #suite #formula button:hover {
  background:linear-gradient(145deg,rgba(58,108,180,.82),rgba(16,38,92,.88)); border-color:rgba(120,215,255,.72);
  box-shadow:inset 0 1px 0 rgba(215,248,255,.5),inset 0 -6px 10px rgba(0,8,36,.4),0 0 9px rgba(0,190,255,.22);}
#suite #tabs #selected:hover, #suite #foot #selected:hover {
  background:linear-gradient(125deg,#0b568a,#0a4470); border-color:#2eedfc; box-shadow:inset 0 0 9px #0787bb;}
#ribbon {padding:4px 12px; border-radius:14px; border:1px solid #3a5685;
  background:linear-gradient(120deg,rgba(27,53,98,.85),rgba(7,17,48,.82),rgba(20,38,83,.9));
  box-shadow:inset 0 1px 8px rgba(90,190,245,.18);}
#suite separator {background:#435887; margin:4px 5px;}
#suite #ribbon separator {margin:6px 4px;}
#suite #ribbon combobox button {padding:3px 10px;border-radius:9px;border:1px solid #3f6394;
  background:linear-gradient(120deg,#162c55,#101f45);color:white;box-shadow:inset 0 1px 5px rgba(120,200,250,.16);}
#suite #ribbon #style, #suite #ribbon #styleactive {font-size:.95em;padding:4px 6px;border-radius:10px;}
#suite #ribbon #style {background:rgba(10,22,56,.65);border:1px solid #456299;box-shadow:inset 0 1px 6px rgba(120,200,250,.14);}
#suite #ribbon #styleactive {background:linear-gradient(140deg,#185277,#0a1842);border:1px solid #16eeff;box-shadow:inset 0 0 9px #0281b9;}
#suite #ribbon #aligned {background:linear-gradient(140deg,#2a4d82,#1a3468);border:1px solid #5b86b8;border-radius:8px;box-shadow:inset 0 1px 6px rgba(140,210,255,.25);}
#suite #ribbon #bold {font-weight:bold;}
#suite #ribbon #italic {font-style:italic;}
#suite #ribbon #ink {border-bottom:4px solid #ad47ff;border-radius:0;}
#suite #ribbon #highlight {border-bottom:4px solid #fbe333;border-radius:0;}
#suite #ribbon #emphasis button {font-size:1.12em;}
#suite #ribbon #sheettools button {font-size:1.1em;}
#suite #ribbon #sheettools #bold {font-size:1.24em;}
#suite #ribbon #clipboard button {font-size:.98em;}
#suite #ruler {border:1px solid #2f4975;background:#0a1634;border-radius:6px;}
#suite #foot {padding:4px 8px;font-size:1.06em;border-top:1px solid rgba(84,130,190,.35);}
#suite #foot scale trough {min-height:6px;}
#suite #foot scale highlight {min-height:6px;}
#suite #foot scale slider {min-width:20px;min-height:20px;margin:-7px;border-width:1px;}
#suite #formula entry {padding:3px 14px;border-radius:10px;border:1px solid #3f6394;background:#14284c;color:white;font-size:1.05em;box-shadow:none;}
#suite #formula #cellpill, #suite #formula #seg {background:#14284c;border:1px solid #3f6394;border-radius:10px;padding:0 6px;}
#suite #formula #cellpill entry {border:0;background:transparent;padding:3px 4px;box-shadow:none;}
#suite #formula #seg button {padding:2px 8px;font-size:1.08em;}
#suite #formula #seg separator {margin:5px 2px;}
#suite textview text {background:white;color:#0b1b40;font:20px 'Liberation Serif';caret-color:#4020bd;}
#suite textview text selection {background:#6848cf; color:white;}
#suite.sheets treeview.view {background:transparent;color:#eef5ff;border-color:rgba(140,205,255,.18);}
#suite.sheets treeview header button {background:rgba(20,42,102,.55);color:#e8f4ff;padding:5px;border:1px solid rgba(140,205,255,.22);border-radius:0;box-shadow:none;text-shadow:none;}
#suite.sheets treeview header button#colsel {background:rgba(0,150,210,.45);color:white;border-bottom:2px solid #0bbcd8;}
#suite #plot {background:transparent;}
/* Writer demo (16-Writer.jpg): type is ~19px on the 1920 canvas, not the
   24px base em; plain glyphs in the ribbon, embossed glass only on the
   selected tab/align/view, the font/size combos, style cards and the
   title buttons.  Sheets keeps its own sizing. */
#suite.writer headerbar {padding:4px 32px 4px 22px;}
#suite.writer headerbar #caption {font-size:.92em;font-weight:600;}
#suite.writer headerbar #filename {font-size:.86em;}
/* Sheets ki tarah: plain glyphs, koi embossed box nahi; hover par halka glass. */
#suite.writer headerbar button.titlebutton {min-width:0;min-height:0;margin-left:9px;padding:0;border-radius:10px;
  background:transparent;background-image:none;border:1px solid transparent;box-shadow:none;}
#suite.writer headerbar button.titlebutton:hover {background:linear-gradient(145deg,rgba(58,108,180,.82),rgba(16,38,92,.88));border-color:rgba(120,215,255,.72);box-shadow:inset 0 1px 0 rgba(215,248,255,.5);}
#suite.writer headerbar button.titlebutton.close:hover {background:linear-gradient(145deg,#b33868,#7d1f4c);border-color:#ff8fab;}
#suite.writer headerbar button.titlebutton image {margin:0;padding:0;}
#suite.writer #tabs button {font-size:.80em;padding:2px 6px;}
#suite.writer #tabs #selected, #suite.writer #foot #selected {
  background:linear-gradient(140deg,#0a4a6e,#072f52);border-color:#2eedfc;
  box-shadow:inset 0 1px 0 rgba(190,250,255,.45),inset 0 0 10px rgba(0,200,240,.45),0 0 10px rgba(0,220,255,.35);}
#suite.writer #ribbon {padding:6px 12px;border-radius:16px;border:1px solid #46679c;
  background:linear-gradient(118deg,rgba(38,66,118,.88),rgba(10,22,58,.86) 55%,rgba(26,46,98,.9));
  box-shadow:inset 0 1px 0 rgba(190,235,255,.4),inset 0 0 14px rgba(70,170,245,.16),inset 0 -10px 16px rgba(0,6,30,.35);}
#suite.writer #ribbon button {font-size:.78em;}
#suite.writer #ribbon #clipboard button {font-size:.72em;}
#suite.writer #ribbon #emphasis button, #suite.writer #ribbon #formats button {font-size:.88em;}
#suite.writer #ribbon combobox button {font-size:.72em;padding:2px 10px;border-color:#4a6ea3;
  background:linear-gradient(120deg,#1a3464,#12234c);
  box-shadow:inset 0 1px 0 rgba(190,235,255,.3),inset 0 -6px 10px rgba(0,8,36,.35);}
#suite.writer #ribbon #style, #suite.writer #ribbon #styleactive {font-size:.66em;padding:3px 4px;border-radius:12px;}
#suite.writer #ribbon #style {background:linear-gradient(145deg,rgba(24,44,90,.85),rgba(10,20,52,.9));border:1px solid #4a6396;
  box-shadow:inset 0 1px 0 rgba(190,235,255,.28),inset 0 -8px 12px rgba(0,6,30,.4);}
#suite.writer #ribbon #styleactive {background:linear-gradient(145deg,#103a5e,#0a1c44);border:1px solid #16eeff;
  box-shadow:inset 0 1px 0 rgba(190,250,255,.4),inset 0 0 12px rgba(0,190,235,.5),0 0 10px rgba(0,220,255,.3);}
#suite.writer #ribbon #aligned {background:linear-gradient(140deg,#0d4a70,#083058);border:1px solid #2eedfc;border-radius:9px;
  box-shadow:inset 0 1px 0 rgba(190,250,255,.4),inset 0 0 9px rgba(0,200,240,.5),0 0 8px rgba(0,220,255,.3);}
#suite.writer #ribbon #ink, #suite.writer #ribbon #highlight {border-bottom:0;}
#suite.writer #ruler {border:1px solid #3a5a8c;background:linear-gradient(180deg,#12264e,#0a1736);border-radius:7px;}
#suite.writer #foot {padding:2px 19px 2px 37px;font-size:.78em;}
#suite.writer #foot button {font-size:.78em;}
#suite.writer #foot scale trough {min-height:4px;}
#suite.writer #foot scale highlight {min-height:4px;}
#suite.writer #foot scale slider {min-width:18px;min-height:18px;margin:-7px;}
""")
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,675)
# Glass family override (740 > midnight 730).  Writer/Sheets chrome is
# outer/header/inner/entry glass.  Writer document page stays white
# paper; Sheets grid is Midnight Indigo glass like every other app
# (safed slab khatam): translucent indigo cells over the outer glass,
# white text, explicit cell fills/font colours from the file kept.
# Sheets column headers re-assert glass + white text (label included)
# above midnight's shared button glass.
_glass(f'''
#suite {{background-image:{ui.outer_surface()};}}
#suite headerbar {{background-image:{ui.header_surface()};border:0;border-bottom:1px solid rgba(69,200,242,.14);box-shadow:inset 0 1px 0 rgba(190,240,255,{ui.TOKENS['glass_highlight_alpha']});}}
#suite label {{color:white;opacity:1;text-shadow:0 1px 5px rgba(0,4,28,.72);}}
#suite #ribbon {{background-image:{ui.inner_surface()};border:1px solid rgba(140,205,255,.20);box-shadow:inset 0 1px 0 rgba(190,240,255,{ui.TOKENS['glass_highlight_alpha']});}}
#suite #ribbon button,#suite #tabs button,#suite #foot button,#suite headerbar button {{background:transparent;background-image:none;border:1px solid transparent;box-shadow:none;}}
#suite #ribbon button:hover,#suite #tabs button:hover,#suite #foot button:hover,#suite headerbar button:hover {{background-image:{ui.entry_surface()};border-color:rgba(127,244,255,{ui.TOKENS['glass_border_alpha']});}}
#suite #tabs #selected,#suite #foot #selected,#suite #ribbon #aligned {{background-image:linear-gradient(140deg,#0a4a6e,#072f52);border-color:#2eedfc;color:white;}}
#suite #ribbon combobox button,#suite #ribbon #style {{background-image:{ui.inner_surface()};border:1px solid rgba(140,205,255,.20);color:white;}}
#suite #ribbon #styleactive {{background-image:linear-gradient(140deg,#103a5e,#0a1c44);border-color:#16eeff;}}
#suite #formula {{background-image:{ui.inner_surface()};border-radius:{12}px;padding:4px 8px;}}
#suite #formula entry {{background-image:{ui.entry_surface()};border:1px solid rgba(92,140,205,{ui.TOKENS['glass_border_alpha']});color:white;box-shadow:none;}}
#suite entry placeholder {{color:#ffffff;opacity:1;text-shadow:0 1px 4px rgba(0,4,28,.85);}}
#suite #formula #cellpill,#suite #formula #seg {{background-image:{ui.entry_surface()};border:1px solid rgba(92,140,205,{ui.TOKENS['glass_border_alpha']});}}
#suite #formula #cellpill entry {{background:transparent;background-image:none;border:0;}}
#suite #formula button {{background-image:{ui.inner_surface()};border:1px solid rgba(140,205,255,.20);}}
#suite #foot {{background-image:{ui.inner_surface()};border:0;border-top:1px solid rgba(120,200,255,.20);border-radius:0 0 24px 24px;}}
#suite.sheets treeview.view {{background-image:{ui.inner_surface()};color:#eef5ff;border-color:rgba(140,205,255,.18);}}
#suite.sheets treeview header button,#suite.sheets treeview header button#colhead {{background-image:{ui.entry_surface()};color:#e8f4ff;border:1px solid rgba(140,205,255,.22);border-radius:0;box-shadow:none;text-shadow:none;font-weight:600;}}
#suite.sheets treeview header button label {{color:#e8f4ff;text-shadow:none;}}
#suite.sheets treeview header button#colsel {{background-image:linear-gradient(140deg,rgba(0,119,200,.72),rgba(0,169,221,.66));color:white;border-bottom:2px solid #0bbcd8;}}
#suite.sheets treeview header button#colsel label {{color:white;text-shadow:none;}}
#suite.sheets treeview.view:selected {{background:transparent;background-image:none;color:white;}}
#suite textview text {{text-shadow:none;}}
#suite #muted,#suite .dim-label,#suite label:disabled {{color:#e6f0ff;}}
#suite.maximized,#suite.fullscreen {{background-color:{ui.maximized_surface()};border:0;border-radius:0;box-shadow:none;}}
#suite.maximized headerbar,#suite.fullscreen headerbar,#suite.maximized #foot,#suite.fullscreen #foot {{border-radius:0;}}
''')
win=Gtk.Window(title='Sadique '+kind)
bounds=Gdk.Display.get_default().get_monitor(0).get_geometry()
win.set_default_size(min(1540,bounds.width-80),min(812,bounds.height-175))
ui.round_edges(win)
win.set_name('suite')
win.get_style_context().add_class('sheets' if sheet else 'writer')
def px(n):return ui.px(n,bounds.width,bounds.height)
def ref_px(n):return ui.ref_px(n,bounds.width,bounds.height)
ui.place(win,.87 if sheet else .906,.803 if sheet else .831,.397 if sheet else .445,header=True)
header=Gtk.HeaderBar(title='Sadique '+kind,show_close_button=True)
if header.find_property('spacing'):header.set_property('spacing',px(14) if sheet else ref_px(14))
ui.window_controls(header,win,glyph=22 if sheet else 30)
for _b in header.get_children():
    if _b.get_name()=='titlebutton':_b.set_size_request(ref_px(40 if sheet else 43),ref_px(32 if sheet else 37))
_logo=ui.icon('logo',px(29) if sheet else ref_px(38));_logo.set_valign(Gtk.Align.CENTER);header.pack_start(_logo)
ui.title(header,'Sheets' if sheet else 'SadiqueOS Writer')
header.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL,margin_start=px(9) if sheet else ref_px(12),margin_end=px(9) if sheet else ref_px(12)))
def document_icon():
    page=Gtk.DrawingArea()
    page.set_size_request(px(25) if sheet else ref_px(28),px(29) if sheet else ref_px(32))
    page.set_halign(Gtk.Align.CENTER);page.set_valign(Gtk.Align.CENTER)
    def draw(widget,cr):
        # HeaderBar may stretch the DrawingArea vertically; preserve the
        # demo page aspect and centre it instead of stretching the icon.
        scale=min(widget.get_allocated_width()/25,widget.get_allocated_height()/29)
        cr.translate((widget.get_allocated_width()-25*scale)/2,
                     (widget.get_allocated_height()-29*scale)/2)
        cr.scale(scale,scale)
        # Demo document: rounded broad page, pale folded corner, gradient,
        # two long text lines and one short line.
        import cairo
        cr.move_to(5.5,1)
        cr.line_to(16.5,1)
        cr.line_to(22.5,7)
        cr.line_to(22.5,25)
        cr.arc(19.5,25,3,0,1.5708)
        cr.line_to(5.5,28)
        cr.arc(5.5,25,3,1.5708,3.1416)
        cr.line_to(2.5,4)
        cr.arc(5.5,4,3,3.1416,4.7124)
        cr.close_path()
        grad=cairo.LinearGradient(0,0,0,29)
        if sheet:
            grad.add_color_stop_rgb(0,.08,.85,.48);grad.add_color_stop_rgb(1,.01,.55,.30)
        else:
            grad.add_color_stop_rgb(0,.10,.72,1);grad.add_color_stop_rgb(1,.02,.42,.96)
        cr.set_source(grad);cr.fill()
        cr.set_source_rgba(.82,.96,1,.92)
        cr.move_to(16.5,1)
        cr.line_to(16.5,7)
        cr.line_to(22.5,7)
        cr.close_path()
        cr.fill()
        cr.set_source_rgba(1,1,1,.96)
        cr.set_line_cap(1)
        cr.set_line_width(1.55)
        for y,end in ((12.5,18.5),(16.5,18.5),(20.5,15.5)):
            cr.move_to(6.5,y)
            cr.line_to(end,y)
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
filename=Gtk.Label(xalign=0,ellipsize=Pango.EllipsizeMode.MIDDLE,max_width_chars=38)
filename.set_name('filename')
if sheet:
    # Demo header has no extra ... button: the file name itself opens File.
    filemenu=Gtk.MenuButton(tooltip_text='File')
    filebox=Gtk.Box(spacing=px(8),valign=Gtk.Align.CENTER)
    filebox.add(document_icon());filebox.add(filename);filemenu.add(filebox)
    header.pack_start(filemenu)
else:
    header.pack_start(document_icon());header.pack_start(filename)
area=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(8) if sheet else ref_px(2),border_width=0)
win.add(area)
ui.integrate_header(win,header)
tabbar=Gtk.Box(name='tabs',spacing=ref_px(10 if sheet else 22))
tabbar.set_margin_start(ref_px(8 if sheet else 29))
if not sheet:tabbar.set_margin_top(ref_px(4))
area.add(tabbar)
ribbon=Gtk.Stack(name='ribbon')
# Size the stack to the visible tab only: homogeneous sizing made the ribbon
# as wide as the widest hidden tab, pushing its rounded right edge off-screen.
ribbon.set_hhomogeneous(False)
ribbon.set_vhomogeneous(False)
ribbon_scroll=Gtk.ScrolledWindow()
ribbon_scroll.set_policy(Gtk.PolicyType.AUTOMATIC,Gtk.PolicyType.NEVER)
ribbon_scroll.set_overlay_scrolling(False)
ribbon_scroll.set_margin_start(ref_px(6 if sheet else 10))
ribbon_scroll.set_margin_end(ref_px(6 if sheet else 10))
if not sheet:ribbon_scroll.set_margin_top(ref_px(3))
ribbon_scroll.add(ribbon)
area.add(ribbon_scroll)
groups={}
selectors={}
def activate_tab(name):
    ribbon.set_visible_child_name(name)
    for k,b in selectors.items():b.set_name('selected' if name==k else 'tab')
for name in (['Home','Insert','Formulas','Data','AI','View'] if sheet else ['File','Home','Insert','Layout','Review','AI','View']):
    group=Gtk.Box(spacing=ref_px(4 if sheet else 7),valign=Gtk.Align.CENTER,halign=Gtk.Align.FILL)
    groups[name]=group
    ribbon.add_named(group,name)
    selector=Gtk.Button(label=name);selector.set_halign(Gtk.Align.CENTER);selector.set_valign(Gtk.Align.CENTER)
    tab_w={'File':54,'Home':92,'Insert':72,'Layout':80,'Review':80,'AI':54,'View':64}
    selector.set_size_request(ref_px(72 if sheet and name=='Home' else 34+9*len(name) if sheet else tab_w[name]),ref_px(34))
    selector.get_child().set_xalign(.5);selector.get_child().set_yalign(.5)
    selector.connect('clicked',lambda _,n=name:activate_tab(n))
    selectors[name]=selector
    tabbar.pack_start(selector,False,False,0)
header.set_size_request(-1,px(38))
tabbar.set_size_request(-1,ref_px(38 if sheet else 34))
ribbon.set_size_request(-1,ref_px(54 if sheet else 102))
ribbon_scroll.set_size_request(-1,ref_px(54 if sheet else 102))
tools=groups.get('File') or Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(4),valign=Gtk.Align.CENTER)
if sheet:
    pop=Gtk.Popover();pop.add(tools);filemenu.set_popover(pop)
home=groups['Home']
scroll=Gtk.ScrolledWindow()
scroll.set_overlay_scrolling(False)
area.pack_start(scroll,True,True,0)
foot=Gtk.Box(name='foot',spacing=ref_px(8))
status=Gtk.Label(xalign=0,ellipsize=Pango.EllipsizeMode.END)
foot.pack_start(status,True,True,0)
area.add(foot)
def divider(parent):
    parent.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL,valign=Gtk.Align.FILL),False,False,ref_px(3))
dirty=False
def changed(*_):
    global dirty
    dirty=True
    status.set_text('Unsaved changes')
def button(label,fn,parent=None,icon=None,icon_size=None):
    b=Gtk.Button(label=label)
    if icon:
        img=ui.symbol(icon,icon_size or px(17));img.set_halign(Gtk.Align.CENTER);img.set_valign(Gtk.Align.CENTER)
        b.set_image(img)
        b.set_always_show_image(True)
    child=b.get_child()
    if isinstance(child,Gtk.Alignment):child=child.get_child()
    if isinstance(child,Gtk.Box):
        # Icon+label buttons (Paste): centre the whole box and both parts.
        child.set_halign(Gtk.Align.CENTER);child.set_valign(Gtk.Align.CENTER)
        child.set_spacing(px(4))
        for part in child.get_children():
            part.set_halign(Gtk.Align.CENTER);part.set_valign(Gtk.Align.CENTER)
            if isinstance(part,Gtk.Label):
                part.set_justify(Gtk.Justification.CENTER);part.set_xalign(.5);part.set_yalign(.5)
    elif isinstance(child,Gtk.Label):
        child.set_justify(Gtk.Justification.CENTER);child.set_xalign(.5);child.set_yalign(.5)
        child.set_halign(Gtk.Align.CENTER);child.set_valign(Gtk.Align.CENTER)
    # Plain glyphs keep a square hit area (glass only when selected, per the
    # demo); text buttons keep the same height and only widen for their label.
    side=ref_px(38 if parent is foot else 38 if sheet else 40)
    if len(label)<=3:b.set_size_request(side,side)
    else:b.set_size_request(max(side,min(ref_px(118),ref_px(28+10*len(label)))),side)
    b.set_halign(Gtk.Align.CENTER);b.set_valign(Gtk.Align.CENTER)
    b.connect('clicked',fn)
    (tools if parent is None else parent).pack_start(b,False,False,0)
    return b
def dialog(text,buttons=Gtk.ButtonsType.OK):
    d=Gtk.MessageDialog(transient_for=win,modal=True,text=text,buttons=buttons)
    result=d.run()
    d.destroy()
    return result
SHEET_STATE={'path':None}
def version_dir(kind,path):
    try:resolved=str(Path(path).resolve())
    except OSError:resolved=str(Path(path).absolute())
    digest=hashlib.sha256(resolved.encode()).hexdigest()[:12]
    return Path.home()/'.config/sadique/office-history'/kind/(Path(path).stem+'-'+digest)
def list_versions(kind,path):
    try:
        folder=version_dir(kind,path)
        return sorted([p for p in folder.iterdir() if p.is_file()],
                      key=lambda p:p.stat().st_mtime,reverse=True)
    except OSError:
        return []
def save_version(kind,path):
    try:
        folder=version_dir(kind,path);folder.mkdir(parents=True,exist_ok=True)
        stamp=datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
        version=folder/f'{stamp}-{Path(path).name}'
        n=1
        while version.exists():
            version=folder/f'{stamp}-{n}-{Path(path).name}';n+=1
        shutil.copy2(path,version)
        for old in list_versions(kind,path)[10:]:
            try:old.unlink()
            except OSError:pass
        return version
    except (OSError,TypeError,ValueError):
        return None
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
    name=None
    try:
        with tempfile.NamedTemporaryFile(dir=Path(path).parent,delete=False) as tmp:
            name=tmp.name
        export(name)
        os.replace(name,path);name=None
        Gtk.RecentManager.get_default().add_item(Path(path).resolve().as_uri())
        dirty=False
        filename.set_text(Path(path).name)
        if sheet:
            SHEET_STATE['path']=path
            save_version('sheets',path)
        status.set_text('Saved   ·   '+path)
    except Exception as exc:dialog(str(exc))
    finally:
        if name:
            try:os.unlink(name)
            except OSError:pass
def load(path):
    global dirty
    if not path:return
    try:
        read(path)
        if sheet:SHEET_STATE['path']=path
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
    text=Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR,left_margin=px(66),right_margin=px(65),top_margin=px(11),bottom_margin=48)
    ruler=Gtk.DrawingArea(name='ruler')
    ruler.set_size_request(-1,ref_px(23))
    ruler.set_margin_top(ref_px(7))
    def draw_ruler(widget,cr):
        width=widget.get_allocated_width();height=widget.get_allocated_height()
        import cairo
        grad=cairo.LinearGradient(0,0,0,height)
        grad.add_color_stop_rgb(0,.07,.14,.32);grad.add_color_stop_rgb(1,.03,.07,.20)
        cr.set_source(grad);cr.rectangle(0,0,width,height);cr.fill()
        cr.set_source_rgba(.35,.55,.85,.8);cr.set_line_width(1);cr.rectangle(.5,.5,width-1,height-1);cr.stroke()
        start=ref_px(46);unit=(width-start)/18
        cr.set_source_rgba(.85,.92,1,.95)
        cr.set_font_size(ref_px(12))
        for i in range(181):
            x=start+unit*i/10
            if x>width-1:break
            tick=ref_px(7) if i%10==0 else ref_px(4) if i%5==0 else ref_px(3)
            cr.rectangle(x,height-tick,1,tick)
            if i%10==0 and i>=20:
                label=str(i//10)
                cr.move_to(min(x,width-ref_px(8))-cr.text_extents(label).width/2,ref_px(13))
                cr.show_text(label)
        cr.fill()
        for x in (start+unit,start+17*unit):
            for y,dy in [(1,ref_px(7)),(height-1,-ref_px(7))]:
                cr.move_to(x-ref_px(5),y);cr.line_to(x+ref_px(5),y);cr.line_to(x,y+dy);cr.close_path();cr.fill()
    ruler.connect('draw',draw_ruler)
    area.add(ruler)
    area.reorder_child(ruler,2)
    # Ruler exactly as wide as the page below it.
    page_margin=max(8,round(bounds.width*.079)+ref_px(10))
    ruler.set_margin_start(page_margin)
    ruler.set_margin_end(page_margin)
    scroll.add(text)
    scroll.set_margin_start(page_margin)
    scroll.set_margin_end(page_margin)
    scroll.set_margin_top(ref_px(20))
    text.set_pixels_below_lines(px(7))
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
            b.set_tooltip_text('Apply format')
            status.set_text('Select the destination text and click Apply format.')
        else:
            for t in choices:buf.remove_tag(t,*sel)
            for t in copied_format:buf.apply_tag(t,*sel)
            copied_format=None
            b.set_tooltip_text('Format Painter')
            changed()
    def glyph_icon(kind,w=24,h=24):
        area=Gtk.DrawingArea();area.set_size_request(ref_px(w),ref_px(h))
        area.set_halign(Gtk.Align.CENTER);area.set_valign(Gtk.Align.CENTER)
        def draw(widget,cr):
            cr.scale(widget.get_allocated_width()/24,widget.get_allocated_height()/24)
            cr.set_source_rgba(1,1,1,.96);cr.set_line_width(1.7)
            cr.set_line_cap(1);cr.set_line_join(1)
            def line(x1,y1,x2,y2):cr.move_to(x1,y1);cr.line_to(x2,y2);cr.stroke()
            def rect(x,y,rw,rh):cr.rectangle(x,y,rw,rh);cr.stroke()
            if kind=='paste':
                rect(6,5,12,16);rect(9.5,2.5,5,4)
            elif kind=='cut':
                for cy in (6.5,17.5):cr.arc(6.5,cy,3,0,6.29);cr.stroke()
                line(8.5,8.5,20,18);line(8.5,15.5,20,6)
            elif kind=='copy':
                rect(8,7,11,14);line(5,17,5,4);line(5,4,16,4);line(16,4,16,7)
            elif kind=='painter':
                line(15,3,8,12);line(8,12,5,19);line(5,19,11,15);line(11,15,18,6);line(15,3,18,6)
            elif kind.startswith('align'):
                mode=int(kind[-1])
                for i,y in enumerate((6,10,14,18)):
                    length=14 if mode==3 or i%2==0 else 9
                    x=5 if mode==0 else 19-length if mode==2 else 12-length/2
                    line(x,y,x+length,y)
            elif kind in ('bullet','numbered'):
                for i,y in enumerate((6,12,18)):
                    if kind=='bullet':
                        cr.arc(4,y,1.4,0,6.29);cr.fill()
                    else:
                        cr.set_font_size(6.5);cr.move_to(1.5,y+2.2);cr.show_text(str(i+1))
                    line(9,y,21,y)
            elif kind.startswith('indent'):
                more=kind.endswith('more')
                for y in (6,11,16,21):line(10 if more else 4,y,21,y)
                line(3,11,8,11) if more else line(8,11,3,11)
                line(6,8,8.5,11) if more else line(5.5,8,3,11)
                line(6,14,8.5,11) if more else line(5.5,14,3,11)
            elif kind=='view-page':
                rect(6,3,12,18);line(9,8,15,8);line(9,12,15,12);line(9,16,13,16)
            elif kind=='view-dual':
                rect(3,5,8,14);rect(13,5,8,14)
            elif kind=='view-book':
                cr.move_to(12,6);cr.curve_to(9,4,5,4,3,5);cr.line_to(3,19);cr.curve_to(6,18,9,18,12,20)
                cr.curve_to(15,18,18,18,21,19);cr.line_to(21,5);cr.curve_to(19,4,15,4,12,6);cr.stroke()
                line(12,6,12,20)
            return False
        area.connect('draw',draw)
        return area
    def swap_icon(btn,kind,w=22,h=22):
        box=btn.get_child()
        if isinstance(box,Gtk.Alignment):box=box.get_child()
        for part in list(box.get_children()):
            if isinstance(part,Gtk.Image):box.remove(part)
        icon=glyph_icon(kind,w,h);box.pack_start(icon,False,False,0);box.reorder_child(icon,0)
        icon.show()
    paste=button('',lambda _:text.emit('paste-clipboard'),home)
    paste.set_size_request(ref_px(58),ref_px(86));paste.set_margin_start(ref_px(2));paste.set_margin_end(ref_px(4))
    paste.remove(paste.get_child())
    paste_box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(2),halign=Gtk.Align.CENTER,valign=Gtk.Align.CENTER)
    paste_icon=glyph_icon('paste',30,32)
    paste_box.add(paste_icon)
    for caption in ('Paste','⌄'):
        part=Gtk.Label(label=caption);part.set_halign(Gtk.Align.CENTER);part.set_xalign(.5)
        paste_box.add(part)
    paste.add(paste_box)
    paste.set_tooltip_text('Paste')
    def pair():
        col=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(6),valign=Gtk.Align.CENTER,halign=Gtk.Align.CENTER)
        home.pack_start(col,False,False,0)
        return col
    clipboard=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(1),valign=Gtk.Align.CENTER,halign=Gtk.Align.START,name='clipboard')
    home.pack_start(clipboard,False,False,0)
    for op,icon,fn in [('Cut','edit-cut',lambda _:text.emit('cut-clipboard')),
                       ('Copy','edit-copy',lambda _:text.emit('copy-clipboard')),
                       ('Format Painter','color-select',paint_format)]:
        row=button(op,fn,clipboard,icon,icon_size=ref_px(19))
        swap_icon(row,{'Cut':'cut','Copy':'copy','Format Painter':'painter'}[op],20,20)
        row.set_size_request(ref_px(128),ref_px(27))
        row.set_halign(Gtk.Align.START)
        box=row.get_child()
        if isinstance(box,Gtk.Alignment):
            box.set(0.0,0.5,0.0,0.0);box=box.get_child()
        box.set_halign(Gtk.Align.START);box.set_spacing(ref_px(7))
        for part in box.get_children():
            part.set_halign(Gtk.Align.START)
            if isinstance(part,Gtk.Label):part.set_xalign(0)
        row.set_tooltip_text(op)
    divider(home)
    fontbox=pair()
    formats=Gtk.Box(name='formats',spacing=ref_px(8),halign=Gtk.Align.START,valign=Gtk.Align.CENTER)
    formats.set_margin_start(ref_px(5))
    fontbox.add(formats)
    emphasis=Gtk.Box(name='emphasis',spacing=ref_px(2),halign=Gtk.Align.START,valign=Gtk.Align.CENTER)
    fontbox.add(emphasis)
    for key,tag in tags.items():
        b=button(key[0].upper(),lambda b,t=tag:style(b,t),emphasis)
        b.set_name(key)
        if key=='underline':b.get_child().set_markup('<u>U</u>')
        b.set_tooltip_text(key.title())
    def clear(_):
        sel=buf.get_selection_bounds()
        if sel:buf.remove_all_tags(*sel);changed()
    for glyph,effect in [('S','strike'),('x₂','subscript'),('x²','superscript'),('A ⌄','ink'),('✎ ⌄','highlight')]:
        b=button(glyph,lambda w,k=effect:apply_effect(w,k),emphasis)
        if effect in ('ink','highlight'):b.set_size_request(ref_px(52),ref_px(40))
        b.set_tooltip_text(effect.title())
        b.set_name(effect)
        if effect=='strike':b.get_child().set_markup('<s>S</s>')
        if effect=='ink':b.get_child().set_markup('<span underline="single" underline_color="#c04dff">A</span> ⌄')
        if effect=='highlight':b.get_child().set_markup('<span underline="single" underline_color="#fbe333">✎</span> ⌄')
    button('Clear formatting',clear,groups['Review'])
    for title,layout in [('English','us'),('Urdu Phonetic','urd-phonetic'),('Urdu','pk')]:
        def keyboard(_,lang=layout):
            import subprocess
            subprocess.Popen(['setxkbmap','-layout','pk' if lang!='us' else 'us','-variant','urd-phonetic' if lang=='urd-phonetic' else '','-option','grp:alt_shift_toggle'])
            text.set_direction(Gtk.TextDirection.RTL if lang!='us' else Gtk.TextDirection.LTR)
            text.grab_focus()
        button(title,keyboard,groups['Review'])
    def zoom(delta):
        global points
        points=max(12,min(40,points+delta))
        css_zoom.load_from_data(f'#suite textview text {{font-size:{round(points*bounds.height/960)}px;}}'.encode())
        zoom_label.set_text(f'{points*5}% ⌄')
        zoom_scale.set_value(points*5)
    css_zoom=Gtk.CssProvider()
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css_zoom,680)
    points=20
    foot.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL),False,False,ref_px(2))
    zoom_minus=button('−',lambda _:zoom(-2),foot);zoom_minus.set_size_request(ref_px(30),ref_px(38))
    zoom_scale=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,20,180,10)
    zoom_scale.set_size_request(ref_px(136),-1)
    zoom_scale.set_valign(Gtk.Align.CENTER)
    zoom_scale.set_value(100)
    zoom_scale.set_draw_value(False)
    zoom_scale.connect('value-changed',lambda w:zoom(round(w.get_value()/5)-points))
    foot.add(zoom_scale)
    zoom_plus=button('+',lambda _:zoom(2),foot);zoom_plus.set_size_request(ref_px(30),ref_px(38))
    foot.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL),False,False,ref_px(2))
    zoom_label=Gtk.Label(label='100% ⌄')
    zoom_button=Gtk.Button()
    zoom_button.add(zoom_label)
    zoom_button.set_size_request(ref_px(48),ref_px(38))
    zoom_button.set_halign(Gtk.Align.CENTER);zoom_button.set_valign(Gtk.Align.CENTER)
    zoom_button.set_tooltip_text('Actual size')
    zoom_button.connect('clicked',lambda _:zoom(20-points))
    foot.add(zoom_button)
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
        'Title':buf.create_tag('Title',weight=Pango.Weight.BOLD,scale=3.38,family='Liberation Serif',pixels_below_lines=0,justification=Gtk.Justification.CENTER),
        'Subtitle':buf.create_tag('Subtitle',style=Pango.Style.ITALIC,family='Liberation Serif',scale=1.24,pixels_below_lines=px(13),justification=Gtk.Justification.CENTER),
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
                    gap=px(13)
                    length=min(px(64),left-view.get_left_margin()-gap,visible.width-right-view.get_right_margin()-gap)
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
    paragraph=pair();paragraph.set_margin_start(ref_px(10))
    alignbar=Gtk.Box(spacing=ref_px(3),halign=Gtk.Align.START,valign=Gtk.Align.CENTER)
    paragraph.add(alignbar)
    listbar=Gtk.Box(spacing=ref_px(10),halign=Gtk.Align.START,valign=Gtk.Align.CENTER)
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
    bullet_btn=button('⌄',lambda _:prefix_lines('• '),listbar,'view-list-bullet',icon_size=ref_px(21));bullet_btn.set_tooltip_text('Bulleted list');swap_icon(bullet_btn,'bullet',24,20)
    numbered_btn=button('⌄',lambda _:prefix_lines(''),listbar,'view-list-ordered',icon_size=ref_px(21));numbered_btn.set_tooltip_text('Numbered list');swap_icon(numbered_btn,'numbered',24,20)
    for tool in listbar.get_children():tool.set_size_request(ref_px(48),ref_px(40))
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
        indent_btn=button('',lambda _,v=delta:change_indent(v),listbar,'format-indent-'+direction,icon_size=ref_px(21))
        indent_btn.set_tooltip_text('Decrease indent' if delta<0 else 'Increase indent');swap_icon(indent_btn,'indent-'+direction,24,20)
        indent_btn.set_size_request(ref_px(48),ref_px(40))
    pilcrow=button('¶',lambda _:text.set_pixels_below_lines(0 if text.get_pixels_below_lines() else px(7)),listbar)
    pilcrow.set_tooltip_text('Toggle paragraph spacing');pilcrow.set_size_request(ref_px(48),ref_px(40))
    divider(home)
    style_buttons={}
    for name in ['Normal','Heading 1','Heading 2','Title']:
        b=button('AaBbCc\n'+name,lambda _,k=name:format_paragraph(k),home)
        b.get_child().set_justify(Gtk.Justification.CENTER)
        b.get_child().set_markup(('<span size="x-large"><b>AaBbCc</b></span>\n'+name) if name=='Title'
                                 else '<span size="large">AaBbCc</span>\n'+name)
        b.set_name('style')
        b.set_size_request(ref_px(94),ref_px(80));b.set_margin_start(ref_px(2))
        b.set_no_show_all(bounds.width<1100)
        b.set_visible(bounds.width>=1100)
        style_buttons[name]=b
    def style_menu(tool):
        menu=Gtk.Menu()
        for name in ['Normal','Heading 1','Heading 2','Title','Subtitle']:
            item=Gtk.MenuItem(label=name)
            item.connect('activate',lambda _,k=name:format_paragraph(k))
            menu.append(item)
        menu.show_all()
        menu.popup_at_widget(tool,Gdk.Gravity.SOUTH_WEST,Gdk.Gravity.NORTH_WEST,None)
    chevron=button('⌄',style_menu,home)
    chevron.set_size_request(ref_px(20),ref_px(80));chevron.set_margin_end(ref_px(6))
    chevron.set_tooltip_text('More styles')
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
    fonts=['Noto Nastaliq Urdu','Segoe UI','Lato','Liberation Serif','Liberation Sans','Liberation Mono','DejaVu Sans']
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
        combo.set_active(initial);combo.set_size_request(ref_px(168 if lookup is family_tags else 64),ref_px(33));combo.set_valign(Gtk.Align.CENTER)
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
        tool.set_size_request(ref_px(42),ref_px(40));tool.set_halign(Gtk.Align.CENTER);tool.set_valign(Gtk.Align.CENTER);tool.add(glyph_icon('align'+str(i),24,22))
        tool.connect('clicked',align,i)
        writer_align.append(tool)
        alignbar.pack_start(tool,False,False,0)
    def rim_glow(widget,cr):
        import cairo,math
        if win.is_maximized() or win.get_window() and win.get_window().get_state() & Gdk.WindowState.FULLSCREEN:return False
        w,h=widget.get_allocated_width(),widget.get_allocated_height()
        for inset,alpha in [(1,.5),(2.5,.26),(4.5,.13),(7,.06)]:
            r=max(4,ref_px(24)-inset);x,y=inset,inset;rw,rh=w-2*inset,h-2*inset
            cr.new_path()
            cr.arc(x+rw-r,y+r,r,-math.pi/2,0);cr.arc(x+rw-r,y+rh-r,r,0,math.pi/2)
            cr.arc(x+r,y+rh-r,r,math.pi/2,math.pi);cr.arc(x+r,y+r,r,math.pi,3*math.pi/2);cr.close_path()
            cr.set_source_rgba(.25,.85,1,alpha);cr.set_line_width(1.6);cr.stroke()
        return False
    win.connect_after('draw',rim_glow)
    count=Gtk.Label(name='tag')
    page_label=Gtk.Label(label='Page 1 of 1')
    lang_label=Gtk.Label(label='English (United States)')
    for index,widget in enumerate([page_label,Gtk.Separator(orientation=Gtk.Orientation.VERTICAL),
                                    count,Gtk.Separator(orientation=Gtk.Orientation.VERTICAL),lang_label]):
        foot.pack_start(widget,False,False,0)
        foot.reorder_child(widget,index)
        if isinstance(widget,Gtk.Label):widget.set_margin_end(ref_px(10))
    view_tools=[]
    def pick_view(index,callback):
        for j,tool in enumerate(view_tools):tool.set_name('selected' if j==index else 'view')
        callback()
    for i,(icon,tip,callback) in enumerate([
            ('view-paged','Page view',lambda:zoom(20-points)),
            ('view-dual','Two pages / ruler',lambda:ruler.set_visible(not ruler.get_visible())),
            ('accessories-dictionary','Reading view',lambda:ui.animate_toggle_maximize(win))]):
        tool=button('',lambda _,j=i,cb=callback:pick_view(j,cb),foot,icon,icon_size=ref_px(21))
        swap_icon(tool,['view-page','view-dual','view-book'][i],22,22)
        tool.set_size_request(ref_px(38),ref_px(38));tool.set_margin_end(ref_px(6))
        tool.set_tooltip_text(tip)
        tool.set_name('selected' if i==0 else 'view')
        view_tools.append(tool)
        foot.reorder_child(tool,6+i)
    stats_pending=False
    def update_stats():
        global stats_pending
        count.set_text(str(len(buf.get_text(*buf.get_bounds(),True).split()))+' words')
        stats_pending=False
        return False
    def text_stats(*_):
        # Word count debounce: har keystroke par poora text split
        # nahi, rukne par aik baar final count.
        ui.debounce('writer-words',400,update_stats)
    buf.connect('changed',text_stats)
    text_stats()
    # ---- Word-like tools: undo, find/replace, insert, print, spellcheck ----
    import datetime
    doc_state={'path':None,'margin':ui.margin_inches(),'landscape':False,'header':'','footer':'','page_number':False,'paper_mm':ui.paper_mm()}
    tables={}
    link_tags={}
    def link_tag(url):
        if url not in link_tags:
            link_tags[url]=buf.create_tag('link-'+str(len(link_tags)),foreground='#0563c1',underline=Pango.Underline.SINGLE)
        return link_tags[url]
    def link_url_at(it):
        for tag in it.get_tags():
            for url,t in link_tags.items():
                if t==tag:return url
        return None
    color_tags={}
    def color_tag(hexcode,background=False):
        key=('bg-' if background else 'fg-')+hexcode
        if key not in color_tags:
            color_tags[key]=buf.create_tag(key,**({'background':hexcode} if background else {'foreground':hexcode}))
        return color_tags[key]
    # Undo/redo: snapshots of text, tag ranges and pictures.
    undo_stack=[];redo_stack=[];restoring=[False];snap_pending=[False]
    def snapshot():
        text_all=buf.get_text(*buf.get_bounds(),True)
        ranges=[]
        table=buf.get_tag_table()
        def collect(tag):
            name=tag.get_property('name')
            if not name:return
            it=buf.get_start_iter()
            while it:
                start=it.copy()
                if not start.forward_to_tag_toggle(tag):break
                if start.starts_tag(tag):
                    end=start.copy()
                    end.forward_to_tag_toggle(tag)
                    ranges.append((name,start.get_offset(),end.get_offset()))
                    it=end
                else:it=start
        table.foreach(collect)
        pics=[]
        it=buf.get_start_iter()
        while not it.is_end():
            if it.get_pixbuf():pics.append((it.get_offset(),it.get_pixbuf()))
            if not it.forward_char():break
        return (text_all,ranges,pics,buf.get_iter_at_mark(buf.get_insert()).get_offset())
    def restore(state):
        restoring[0]=True
        text_all,ranges,pics,cursor=state
        buf.set_text(text_all)
        for offset,pic in reversed(pics):
            a=buf.get_iter_at_offset(offset);b=buf.get_iter_at_offset(offset+1)
            buf.delete(a,b)
            buf.insert_pixbuf(buf.get_iter_at_offset(offset),pic)
        table=buf.get_tag_table()
        for name,start,end in ranges:
            tag=table.lookup(name)
            if tag:buf.apply_tag(tag,buf.get_iter_at_offset(start),buf.get_iter_at_offset(end))
        buf.place_cursor(buf.get_iter_at_offset(min(cursor,buf.get_char_count())))
        restoring[0]=False
        changed()
    def push_snapshot():
        snap_pending[0]=False
        if restoring[0]:return False
        state=snapshot()
        if undo_stack and undo_stack[-1][:3]==state[:3]:return False
        undo_stack.append(state)
        del undo_stack[:-100]
        redo_stack.clear()
        return False
    def queue_snapshot(*_):
        if restoring[0] or snap_pending[0]:return
        snap_pending[0]=True
        GLib.timeout_add(700,push_snapshot)
    buf.connect('changed',queue_snapshot)
    undo_stack.append(snapshot())
    def undo(*_):
        push_snapshot()
        if len(undo_stack)<2:
            status.set_text('Nothing to undo.');return
        redo_stack.append(undo_stack.pop())
        restore(undo_stack[-1])
        status.set_text('Undo')
    def redo(*_):
        if not redo_stack:
            status.set_text('Nothing to redo.');return
        state=redo_stack.pop()
        undo_stack.append(state)
        restore(state)
        status.set_text('Redo')
    # New / Open / Save / Save as with a remembered path.
    def write_doc(path, make_version=True):
        with tempfile.NamedTemporaryFile(dir=Path(path).parent,delete=False) as tmp:name=tmp.name
        try:
            export(name)
            os.replace(name,path);name=None
        finally:
            if name:
                try:os.unlink(name)
                except OSError:pass
        if make_version:save_version('writer',path)
        Gtk.RecentManager.get_default().add_item(Path(path).resolve().as_uri())
    def save_as(*_):
        global dirty
        path=choose(True)
        if not path:return
        if not path.lower().endswith(ext):path+=ext
        if Path(path).exists() and dialog('Replace '+path+'?',Gtk.ButtonsType.YES_NO)!=Gtk.ResponseType.YES:return
        try:
            write_doc(path);doc_state['path']=path;dirty=False
            filename.set_text(Path(path).name);status.set_text('Saved   ·   '+path)
        except Exception as exc:dialog(str(exc))
    def save_doc(*_):
        global dirty
        if not doc_state['path']:
            save_as();return
        try:
            write_doc(doc_state['path']);dirty=False
            status.set_text('Saved   ·   '+doc_state['path'])
        except Exception as exc:dialog(str(exc))
    def reset_history():
        undo_stack.clear();redo_stack.clear();undo_stack.append(snapshot())
    def open_doc(*_):
        global dirty
        if dirty and dialog('Discard changes?',Gtk.ButtonsType.YES_NO)!=Gtk.ResponseType.YES:return
        path=choose(False)
        if not path:return
        try:
            read(path);doc_state['path']=path;dirty=False;reset_history()
            filename.set_text(Path(path).name);status.set_text('Opened   ·   '+path)
        except Exception as exc:dialog(str(exc))
    def new_doc(*_):
        global dirty
        if dirty and dialog('Discard changes?',Gtk.ButtonsType.YES_NO)!=Gtk.ResponseType.YES:return
        buf.set_text('');tables.clear();doc_state.update(path=None,header='',footer='',page_number=False,margin=ui.margin_inches(),landscape=False,paper_mm=ui.paper_mm())
        filename.set_text('Untitled document   ·   DOCX');dirty=False;reset_history()
        status.set_text('New document');text.grab_focus()
    def show_versions(*_):
        path=doc_state.get('path')
        versions=list_versions('writer',path) if path else []
        dlg=Gtk.Dialog(title='Version history',transient_for=win,modal=True)
        dlg.set_default_size(ref_px(620),ref_px(440))
        dlg.add_buttons('Close',0)
        body=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(8),border_width=ref_px(16))
        dlg.get_content_area().add(body)
        if not path:
            body.add(Gtk.Label(label='Save the document once to start version history.',xalign=0))
            dlg.show_all();dlg.run();dlg.destroy();return
        if not versions:
            body.add(Gtk.Label(label='No saved versions yet.',xalign=0))
            dlg.show_all();dlg.run();dlg.destroy();return
        body.add(Gtk.Label(label=Path(path).name+'   ·   '+str(len(versions))+' saved version(s)',xalign=0,name='muted'))
        store=Gtk.ListStore(str,str)
        for version in versions:
            store.append([version.name,time.strftime('%Y-%m-%d %H:%M:%S',time.localtime(version.stat().st_mtime))])
        tree=Gtk.TreeView(model=store)
        tree.append_column(Gtk.TreeViewColumn('Version',Gtk.CellRendererText(),text=0))
        tree.append_column(Gtk.TreeViewColumn('Saved',Gtk.CellRendererText(),text=1))
        sc=Gtk.ScrolledWindow();sc.set_vexpand(True);sc.add(tree);body.add(sc)
        btns=Gtk.Box(spacing=ref_px(8))
        restore_btn=Gtk.Button(label='Restore version');restore_btn.set_sensitive(False)
        def sel_changed(selection):
            model,it=selection.get_selected()
            restore_btn.set_sensitive(it is not None)
        tree.get_selection().connect('changed',sel_changed)
        def restore_selected(*_):
            model,it=tree.get_selection().get_selected()
            if it is None:return
            version=version_dir('writer',path)/model[it][0]
            if not version.is_file():return
            if dialog('Replace the current document with '+model[it][0]+'?',Gtk.ButtonsType.YES_NO)!=Gtk.ResponseType.YES:return
            try:
                # Live document snapshot stays as the previous undo state so
                # Restore version is reversible until another edit is saved.
                before_state=snapshot()
                read(version)
                undo_stack[:]=[before_state,snapshot()]
                redo_stack.clear()
                global dirty
                dirty=True
                filename.set_text(Path(path).name)
                status.set_text('Restored version   ·   '+model[it][0])
                dlg.destroy()
            except Exception as exc:
                dialog(str(exc))
        tree.connect('row-activated',lambda *_:restore_selected())
        restore_btn.connect('clicked',restore_selected)
        btns.pack_end(restore_btn,False,False,0)
        body.add(btns)
        dlg.show_all();dlg.run();dlg.destroy()
    for child in tools.get_children():child.hide()
    button('New',new_doc,tools,'document-new')
    button('Open',open_doc,tools,'document-open')
    button('Save',save_doc,tools,'document-save')
    button('Save as',save_as,tools,'document-save-as')
    button('Version history',show_versions,tools,'document-open-recent')
    divider(tools)
    button('Undo',undo,tools,'edit-undo').set_tooltip_text('Undo (Ctrl+Z)')
    button('Redo',redo,tools,'edit-redo').set_tooltip_text('Redo (Ctrl+Y)')
    # Print and print preview through Gtk.PrintOperation.
    def print_doc(action):
        op=Gtk.PrintOperation()
        op.set_default_page_setup(ui.print_page_setup(doc_state['landscape']))
        op.set_print_settings(ui.print_settings())
        op.set_job_name(filename.get_text())
        layout_holder={}
        def begin(operation,context):
            layout=context.create_pango_layout()
            layout.set_font_description(Pango.FontDescription('Liberation Serif 12'))
            layout.set_width(int(context.get_width()*Pango.SCALE))
            layout.set_wrap(Pango.WrapMode.WORD_CHAR)
            layout.set_text(buf.get_text(*buf.get_bounds(),False),-1)
            layout_holder['layout']=layout
            pages=max(1,math.ceil(layout.get_pixel_size()[1]/context.get_height()))
            operation.set_n_pages(pages)
        def draw(operation,context,page):
            cr=context.get_cairo_context()
            cr.save()
            cr.rectangle(0,0,context.get_width(),context.get_height());cr.clip()
            cr.translate(0,-page*context.get_height())
            cr.set_source_rgb(0,0,0)
            PangoCairo.show_layout(cr,layout_holder['layout'])
            cr.restore()
            cr.set_source_rgb(.35,.35,.35);cr.set_font_size(10)
            if doc_state['header']:cr.move_to(36,24);cr.show_text(doc_state['header'])
            if doc_state['footer']:cr.move_to(36,context.get_height()-22);cr.show_text(doc_state['footer'])
            if doc_state.get('watermark'):
                cr.save();cr.translate(context.get_width()/2,context.get_height()/2);cr.rotate(-0.6)
                cr.set_source_rgba(.75,.75,.75,.45);cr.set_font_size(64)
                ext=cr.text_extents(doc_state['watermark']);cr.move_to(-ext.width/2,0);cr.show_text(doc_state['watermark']);cr.restore()
            if doc_state['page_number']:
                cr.set_font_size(10);cr.set_source_rgb(.3,.3,.3)
                label=str(page+1)
                cr.move_to((context.get_width()-cr.text_extents(label).width)/2,context.get_height()-6)
                cr.show_text(label)
        op.connect('begin-print',begin)
        op.connect('draw-page',draw)
        try:op.run(action,win)
        except GLib.Error as exc:dialog(str(exc))
    button('Print',lambda _:print_doc(Gtk.PrintOperationAction.PRINT_DIALOG),tools,'document-print')
    button('Print preview',lambda _:print_doc(Gtk.PrintOperationAction.PREVIEW),tools,'document-print-preview')
    # Find and replace.
    find_tag=buf.create_tag('find-highlight',background='#ffe45e')
    def find_dialog(replace_mode=False):
        win2=Gtk.Window(title='Find and Replace' if replace_mode else 'Find',transient_for=win)
        win2.set_default_size(px(430),px(210 if replace_mode else 150))
        box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(8),border_width=px(12))
        win2.add(box)
        find_entry=Gtk.Entry(placeholder_text='Find')
        sel=buf.get_selection_bounds()
        if sel:find_entry.set_text(buf.get_text(*sel,True))
        box.add(find_entry)
        repl_entry=Gtk.Entry(placeholder_text='Replace with')
        if replace_mode:box.add(repl_entry)
        case=Gtk.CheckButton(label='Match case');box.add(case)
        row=Gtk.Box(spacing=px(8));box.add(row)
        def matches():
            hay=buf.get_text(*buf.get_bounds(),True)
            needle=find_entry.get_text()
            if not needle:return []
            flags=0 if case.get_active() else re.IGNORECASE
            return [(m.start(),m.end()) for m in re.finditer(re.escape(needle),hay,flags)]
        def highlight():
            buf.remove_tag(find_tag,*buf.get_bounds())
            found=matches()
            for start,end in found:buf.apply_tag(find_tag,buf.get_iter_at_offset(start),buf.get_iter_at_offset(end))
            status.set_text(str(len(found))+' match(es)')
            return found
        def find_next(*_):
            found=highlight()
            if not found:
                status.set_text('Not found: '+find_entry.get_text());return
            cursor=buf.get_iter_at_mark(buf.get_insert()).get_offset()
            start,end=next(((s,e) for s,e in found if s>=cursor),found[0])
            buf.select_range(buf.get_iter_at_offset(start),buf.get_iter_at_offset(end))
            text.scroll_to_iter(buf.get_iter_at_offset(start),0,False,0,0)
        def replace_one(*_):
            sel=buf.get_selection_bounds()
            if sel and buf.get_text(*sel,True).lower()==find_entry.get_text().lower():
                buf.begin_user_action();buf.delete(*sel);buf.insert_at_cursor(repl_entry.get_text());buf.end_user_action()
                changed()
            find_next()
        def replace_all(*_):
            found=matches()
            buf.begin_user_action()
            for start,end in reversed(found):
                buf.delete(buf.get_iter_at_offset(start),buf.get_iter_at_offset(end))
                buf.insert(buf.get_iter_at_offset(start),repl_entry.get_text())
            buf.end_user_action();changed();highlight()
            status.set_text('Replaced '+str(len(found))+' occurrence(s)')
        for label,fn in [('Find next',find_next)]+([('Replace',replace_one),('Replace all',replace_all)] if replace_mode else []):
            b=Gtk.Button(label=label);b.connect('clicked',fn);row.add(b)
        find_entry.connect('activate',find_next)
        find_entry.connect('changed',lambda _:highlight())
        win2.connect('destroy',lambda _:buf.remove_tag(find_tag,*buf.get_bounds()))
        win2.show_all();find_entry.grab_focus()
    button('Find',lambda _:find_dialog(False),groups['Review'],'edit-find')
    button('Replace',lambda _:find_dialog(True),groups['Review'],'edit-find-replace')
    # Insert: table (real DOCX table), link, page break, date/time, line.
    def insert_table_grid(data):
        anchor=buf.create_child_anchor(buf.get_iter_at_mark(buf.get_insert()))
        grid=Gtk.Grid(row_spacing=2,column_spacing=2)
        entries=[]
        for r,row_data in enumerate(data):
            row_entries=[]
            for c,value in enumerate(row_data):
                entry=Gtk.Entry(text=value,width_chars=14)
                entry.connect('changed',changed)
                grid.attach(entry,c,r,1,1);row_entries.append(entry)
            entries.append(row_entries)
        grid.show_all()
        text.add_child_at_anchor(grid,anchor)
        tables[anchor]=entries
        buf.insert_at_cursor('\n')
        changed()
        return anchor
    def table_dialog(*_):
        d=Gtk.Dialog(title='Insert table',transient_for=win,modal=True)
        d.add_buttons('Cancel',0,'Insert',1)
        area2=d.get_content_area()
        spins=[]
        for label in ('Rows','Columns'):
            row=Gtk.Box(spacing=px(8));row.add(Gtk.Label(label=label))
            spin=Gtk.SpinButton.new_with_range(1,20,1);spin.set_value(3)
            row.add(spin);area2.add(row);spins.append(spin)
        area2.show_all()
        if d.run()==1:
            rows,cols=(int(s.get_value()) for s in spins)
            insert_table_grid([['']*cols for _ in range(rows)])
        d.destroy()
    button('Table',table_dialog,groups['Insert'],'insert-table')
    def link_dialog(*_):
        d=Gtk.Dialog(title='Insert link',transient_for=win,modal=True)
        d.add_buttons('Cancel',0,'Insert',1)
        area2=d.get_content_area()
        sel=buf.get_selection_bounds()
        text_entry=Gtk.Entry(placeholder_text='Text to display',text=buf.get_text(*sel,True) if sel else '')
        url_entry=Gtk.Entry(placeholder_text='https://example.com')
        area2.add(text_entry);area2.add(url_entry);area2.show_all()
        if d.run()==1 and url_entry.get_text().strip():
            url=url_entry.get_text().strip()
            label=text_entry.get_text().strip() or url
            if sel:buf.delete(*sel)
            buf.insert_with_tags(buf.get_iter_at_mark(buf.get_insert()),label,link_tag(url))
            changed()
        d.destroy()
    button('Link',link_dialog,groups['Insert'],'insert-link')
    button('Page break',lambda _:(buf.insert_at_cursor('\n— Page Break —\n'),changed()),groups['Insert'])
    button('Date and time',lambda _:(buf.insert_at_cursor(datetime.datetime.now().strftime('%d %B %Y, %I:%M %p')),changed()),groups['Insert'])
    button('Horizontal line',lambda _:(buf.insert_at_cursor('\n'+'─'*60+'\n'),changed()),groups['Insert'])
    # Heading 3, line spacing, margins, orientation, header/footer.
    styles['Heading 3']=buf.create_tag('Heading 3',weight=Pango.Weight.BOLD,scale=1.12)
    button('Heading 3',lambda _:format_paragraph('Heading 3'),groups['Layout'])
    spacing_tags={v:buf.create_tag('linespacing-'+str(v),pixels_below_lines=int(px(5)*v)) for v in (1.0,1.15,1.5,2.0)}
    def line_spacing(value):
        a,b=buf.get_selection_bounds() or (buf.get_iter_at_mark(buf.get_insert()),)*2
        first,last=a.get_line(),b.get_line()
        for line in range(first,last+1):
            start=buf.get_iter_at_line(line);end=start.copy();end.forward_to_line_end()
            for tag in spacing_tags.values():buf.remove_tag(tag,start,end)
            buf.apply_tag(spacing_tags[value],start,end)
        changed()
    for value in spacing_tags:
        button('Line spacing '+str(value),lambda _,v=value:line_spacing(v),groups['Layout'])
    def set_margins(inches):
        doc_state['margin']=inches
        margin=int(px(66)*inches)
        text.set_left_margin(margin);text.set_right_margin(margin)
        ruler.queue_draw();status.set_text('Margins: '+str(inches)+' inch')
    for label,inches in [('Narrow margins',0.5),('Normal margins',1.0),('Wide margins',1.5)]:
        button(label,lambda _,v=inches:set_margins(v),groups['Layout'])
    def toggle_orientation(*_):
        doc_state['landscape']=not doc_state['landscape']
        status.set_text('Orientation: '+('Landscape' if doc_state['landscape'] else 'Portrait'))
    button('Portrait / Landscape',toggle_orientation,groups['Layout'])
    def header_footer_dialog(*_):
        d=Gtk.Dialog(title='Header and footer',transient_for=win,modal=True)
        d.add_buttons('Cancel',0,'Apply',1)
        area2=d.get_content_area()
        header_entry=Gtk.Entry(placeholder_text='Header text',text=doc_state['header'])
        footer_entry=Gtk.Entry(placeholder_text='Footer text',text=doc_state['footer'])
        page_check=Gtk.CheckButton(label='Page number in footer',active=doc_state['page_number'])
        for w in (header_entry,footer_entry,page_check):area2.add(w)
        area2.show_all()
        if d.run()==1:
            doc_state.update(header=header_entry.get_text(),footer=footer_entry.get_text(),page_number=page_check.get_active())
            changed();status.set_text('Header and footer updated')
        d.destroy()
    button('Header and footer',header_footer_dialog,groups['Insert'])
    # Font color and highlight color pickers.
    def apply_color(widget,background):
        sel=buf.get_selection_bounds()
        if not sel:
            status.set_text('Select text first.');return
        hexcode='#%02x%02x%02x'%tuple(int(v*255) for v in (widget.get_rgba().red,widget.get_rgba().green,widget.get_rgba().blue))
        for key,tag in list(color_tags.items()):
            if key.startswith('bg-' if background else 'fg-'):buf.remove_tag(tag,*sel)
        buf.apply_tag(color_tag(hexcode,background),*sel)
        changed()
    for label,background in [('Font color',False),('Highlight color',True)]:
        picker=Gtk.ColorButton(title=label)
        picker.set_tooltip_text(label)
        picker.connect('color-set',apply_color,background)
        picker.set_size_request(px(44),px(30))
        groups['Review'].add(picker)
    # Change case.
    def change_case(mode):
        sel=buf.get_selection_bounds()
        if not sel:
            status.set_text('Select text first.');return
        value=buf.get_text(*sel,True)
        value={'upper':value.upper(),'lower':value.lower(),'title':value.title(),
               'sentence':value[:1].upper()+value[1:].lower()}[mode]
        start=sel[0].get_offset()
        buf.begin_user_action();buf.delete(*sel);buf.insert(buf.get_iter_at_offset(start),value);buf.end_user_action()
        buf.select_range(buf.get_iter_at_offset(start),buf.get_iter_at_offset(start+len(value)))
        changed()
    for label,mode in [('UPPERCASE','upper'),('lowercase','lower'),('Title Case','title'),('Sentence case','sentence')]:
        button(label,lambda _,m=mode:change_case(m),groups['Review'])
    # Spellcheck using a system hunspell/word list when present.
    spell_tag=buf.create_tag('spell-error',underline=Pango.Underline.ERROR)
    session_words=set()
    def load_dictionary():
        for path in ('/usr/share/hunspell/en_US.dic','/usr/share/hunspell/en_GB.dic','/usr/share/dict/words'):
            try:
                words=set()
                for line in Path(path).read_text(errors='ignore').splitlines():
                    word=line.split('/')[0].strip().lower()
                    if word.isalpha():words.add(word)
                if words:return words
            except OSError:pass
        return None
    def spellcheck(*_):
        words=load_dictionary()
        if words is None:
            status.set_text('Spellcheck dictionary not installed (hunspell-en-us needed).')
            dialog('No spellcheck dictionary found.\nInstall hunspell-en-us to enable spellcheck.')
            return
        buf.remove_tag(spell_tag,*buf.get_bounds())
        text_all=buf.get_text(*buf.get_bounds(),True)
        bad=[]
        for m in re.finditer(r"[A-Za-z][A-Za-z']+",text_all):
            word=m.group().lower().strip("'")
            if word not in words and word not in session_words and not word.endswith("'s"):
                bad.append((m.start(),m.end(),m.group()))
                buf.apply_tag(spell_tag,buf.get_iter_at_offset(m.start()),buf.get_iter_at_offset(m.end()))
        status.set_text('Spellcheck: '+str(len(bad))+' possible mistake(s)')
        if not bad:return
        win2=Gtk.Window(title='Spelling',transient_for=win)
        win2.set_default_size(px(380),px(300))
        box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=px(8),border_width=px(12))
        win2.add(box)
        box.add(Gtk.Label(label='Possible mistakes — click to jump, double-click to ignore:',xalign=0))
        store=Gtk.ListStore(str,int,int)
        for start,end,word in bad:store.append([word,start,end])
        view=Gtk.TreeView(model=store,headers_visible=False)
        ui.rounded_tree_selection(view)
        view.append_column(Gtk.TreeViewColumn('Word',Gtk.CellRendererText(),text=0))
        scroll2=Gtk.ScrolledWindow();scroll2.add(view);box.pack_start(scroll2,True,True,0)
        def jump(view2,path,*_):
            row=store[path]
            buf.select_range(buf.get_iter_at_offset(row[1]),buf.get_iter_at_offset(row[2]))
            text.scroll_to_iter(buf.get_iter_at_offset(row[1]),0,False,0,0)
        def ignore(view2,path,*_):
            session_words.add(store[path][0].lower())
            buf.remove_tag(spell_tag,buf.get_iter_at_offset(store[path][1]),buf.get_iter_at_offset(store[path][2]))
            del store[path]
        view.connect('row-activated',ignore)
        view.get_selection().connect('changed',lambda sel:jump(view,sel.get_selected()[1]) if sel.get_selected()[1] else None)
        win2.show_all()
    button('Spelling',spellcheck,groups['Review'],'tools-check-spelling')
    # Footer shows the demo word count; characters stay in its tooltip.
    def rich_stats(*_):
        value=buf.get_text(*buf.get_bounds(),True)
        count.set_text(str(len(value.split()))+' words')
        count.set_tooltip_text(str(len(value))+' characters')
    buf.connect_after('changed',lambda *_:ui.debounce('writer-rich',400,rich_stats))
    rich_stats()
    # Word keyboard shortcuts.
    def writer_keys(_,event):
        key=Gdk.keyval_name(event.keyval).lower()
        if key=='f7':
            spellcheck();return True
        if not event.state & Gdk.ModifierType.CONTROL_MASK:return False
        shift=bool(event.state & Gdk.ModifierType.SHIFT_MASK)
        actions={'s':save_as if shift else save_doc,'o':open_doc,'n':new_doc,'z':redo if shift else undo,
                 'y':redo,'f':lambda:find_dialog(False),'h':lambda:find_dialog(True),'k':link_dialog,
                 'p':lambda:print_doc(Gtk.PrintOperationAction.PRINT_DIALOG)}
        if key in actions:
            actions[key]();return True
        if key in ('b','i','u'):
            style(None,tags[{'b':'bold','i':'italic','u':'underline'}[key]]);return True
        if key in ('e','l','r','j'):
            align(None,{'l':0,'e':1,'r':2,'j':3}[key]);return True
        return False
    text.connect('key-press-event',writer_keys)

    # ---- AbiWord/ONLYOFFICE-inspired: comments, track, TOC, notes, merge ----
    import csv, shutil, subprocess
    doc_state.update(columns=1,watermark='',track=False)
    comments=[];footnotes=[];endnotes=[]
    comment_tag=buf.create_tag('comment',background='#fff3b0',foreground='#7a5b00')
    track_tag=buf.create_tag('track-ins',foreground='#0a7d2c',underline=Pango.Underline.SINGLE)
    note_tag=buf.create_tag('note-ref',rise=6000,scale=.75,foreground='#0563c1')
    def ask_text(title,placeholder):
        d=Gtk.Dialog(title=title,transient_for=win,modal=True);d.add_buttons('Cancel',0,'OK',1)
        e=Gtk.Entry(placeholder_text=placeholder,width_chars=48);d.get_content_area().add(e);d.get_content_area().show_all()
        value=e.get_text() if d.run()==1 else None;d.destroy();return value
    def add_comment(*_):
        value=ask_text('New comment','Comment text')
        if not value:return
        sel=buf.get_selection_bounds()
        if sel:buf.apply_tag(comment_tag,*sel)
        comments.append(value)
        buf.insert_with_tags(buf.get_iter_at_mark(buf.get_insert()),' [Comment: '+value+'] ',comment_tag);changed()
        status.set_text(str(len(comments))+' comment(s)')
    button('Comment',add_comment,groups['Review'],'insert-text')
    def list_comments(*_):
        dialog('\n'.join(str(i+1)+'. '+c for i,c in enumerate(comments)) or 'No comments yet.')
    button('Comments',list_comments,groups['Review'])
    def on_insert(_,location,text_inserted,length):
        if doc_state['track'] and not restoring[0]:
            start=location.copy();start.backward_chars(length)
            GLib.idle_add(lambda:buf.apply_tag(track_tag,start,location.copy()))
    buf.connect_after('insert-text',on_insert)
    def toggle_track(*_):
        doc_state['track']=not doc_state['track']
        status.set_text('Track changes '+('on — new text is green' if doc_state['track'] else 'off'))
    button('Track changes',toggle_track,groups['Review'])
    def tracked_ranges():
        found=[];it=buf.get_start_iter()
        while True:
            start=it.copy()
            if not start.forward_to_tag_toggle(track_tag):break
            if start.starts_tag(track_tag):
                end=start.copy();end.forward_to_tag_toggle(track_tag)
                found.append((start.get_offset(),end.get_offset()));it=end
            else:it=start
        return found
    def accept_changes(*_):
        buf.remove_tag(track_tag,*buf.get_bounds());changed();status.set_text('All changes accepted')
    def reject_changes(*_):
        for start,end in reversed(tracked_ranges()):
            buf.delete(buf.get_iter_at_offset(start),buf.get_iter_at_offset(end))
        changed();status.set_text('Tracked insertions rejected')
    button('Accept changes',accept_changes,groups['Review'])
    button('Reject changes',reject_changes,groups['Review'])
    def insert_toc(*_):
        lines=['Table of Contents']
        for i in range(buf.get_line_count()):
            a=buf.get_iter_at_line(i);b=a.copy();b.forward_to_line_end()
            value=buf.get_text(a,b,True).strip()
            level=next((n for n in (1,2,3) if a.has_tag(styles.get('Heading '+str(n),styles['Title']))),None)
            if value and (level or a.has_tag(styles['Title'])):
                lines.append('  '*((level or 1)-1)+value+' '+'·'*max(3,60-len(value))+' '+str(i//45+1))
        if len(lines)==1:lines.append('(Add Heading 1/2/3 styles first)')
        buf.insert_at_cursor('\n'.join(lines)+'\n');changed();status.set_text('Table of contents inserted')
    button('Table of contents',insert_toc,groups['Insert'])
    def add_note(end=False):
        value=ask_text('Endnote' if end else 'Footnote','Note text')
        if not value:return
        notes=endnotes if end else footnotes;notes.append(value)
        buf.insert_with_tags(buf.get_iter_at_mark(buf.get_insert()),str(len(notes)),note_tag)
        heading='Endnotes' if end else 'Footnotes'
        buf.insert(buf.get_end_iter(),'\n'+heading+'\n'+'\n'.join(str(i+1)+'. '+n for i,n in enumerate(notes))+'\n')
        changed();status.set_text(heading+': '+str(len(notes)))
    button('Footnote',lambda _:add_note(False),groups['Insert'])
    button('Endnote',lambda _:add_note(True),groups['Insert'])
    def mail_merge(*_):
        path=choose(False)
        if not path:return
        try:
            with open(path,newline='',encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
        except Exception as exc:dialog(str(exc));return
        if not rows or not rows[0]:
            dialog('CSV file mein header row aur data chahiye.');return
        template=buf.get_text(*buf.get_bounds(),True)
        merged=[]
        for row in rows:
            value=template
            for key,val in row.items():value=value.replace('{{'+key+'}}',val or '')
            merged.append(value)
        buf.set_text('\n— Page Break —\n'.join(merged));changed()
        status.set_text('Mail merge: '+str(len(rows))+' document(s), fields: '+', '.join(rows[0]))
    button('Mail merge (CSV)',mail_merge,groups['Review'])
    def set_columns(n):
        doc_state['columns']=n;changed();status.set_text('Columns: '+str(n)+' (DOCX/print mein apply)')
    for n in (1,2,3):button(str(n)+' column'+('s' if n>1 else ''),lambda _,v=n:set_columns(v),groups['Layout'])
    def set_watermark(*_):
        value=ask_text('Watermark','e.g. DRAFT')
        if value is None:return
        doc_state['watermark']=value;changed();status.set_text('Watermark: '+(value or 'none'))
    button('Watermark',set_watermark,groups['Layout'])
    def export_pdf(*_):
        tool=next((t for t in ('onlyoffice-desktopeditors','abiword','soffice','libreoffice') if shutil.which(t)),None)
        if not tool:
            dialog('PDF export ke liye AbiWord ya ONLYOFFICE installed nahi hai.\nOS image mein abiword ya onlyoffice-desktopeditors package add karein.')
            status.set_text('PDF engine not installed');return
        path=choose(True)
        if not path:return
        if not path.lower().endswith('.pdf'):path+='.pdf'
        with tempfile.TemporaryDirectory() as tmp:
            src=os.path.join(tmp,'document.docx');export(src)
            cmd=[tool,'--to=pdf','--to-name='+path,src] if tool=='abiword' else [tool,'--headless','--convert-to','pdf','--outdir',tmp,src]
            try:
                result=subprocess.run(cmd,capture_output=True,text=True,timeout=120)
                made=os.path.join(tmp,'document.pdf')
                if tool!='abiword' and os.path.exists(made):shutil.move(made,path)
                if result.returncode or not os.path.exists(path):raise RuntimeError(result.stderr.strip() or 'PDF nahi bana')
                status.set_text('PDF saved   ·   '+path)
            except Exception as exc:dialog('PDF export failed: '+str(exc))
    button('Export PDF',export_pdf,tools,'document-print-preview')
    def export(path):
        from docx.shared import Pt, RGBColor
        from docx.enum.text import WD_BREAK
        from docx.enum.section import WD_ORIENT
        from docx.oxml import OxmlElement
        doc=Document()
        section=doc.sections[0]
        section.top_margin=section.bottom_margin=section.left_margin=section.right_margin=Inches(doc_state['margin'])
        from docx.shared import Mm
        pw,ph=doc_state.get('paper_mm') or ui.paper_mm()
        section.page_width,section.page_height=Mm(pw),Mm(ph)
        if doc_state['landscape']:
            section.orientation=WD_ORIENT.LANDSCAPE
            section.page_width,section.page_height=Mm(ph),Mm(pw)
        if doc_state.get('columns',1)>1:
            cols=OxmlElement('w:cols');cols.set(qn('w:num'),str(doc_state['columns']));cols.set(qn('w:space'),'360')
            section._sectPr.append(cols)
        if doc_state['header']:section.header.paragraphs[0].text=doc_state['header']
        if doc_state.get('watermark'):
            wp=section.header.add_paragraph();wr=wp.add_run(doc_state['watermark'])
            wr.font.size=Pt(48);wr.font.color.rgb=RGBColor.from_string('D9D9D9');wp.alignment=1
        if doc_state['footer']:section.footer.paragraphs[0].text=doc_state['footer']
        if doc_state['page_number']:
            run=section.footer.add_paragraph().add_run()
            fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),' PAGE ')
            run._r.append(fld)
        for i in range(buf.get_line_count()):
            a=buf.get_iter_at_line(i)
            p=doc.add_paragraph()
            for sty,tag in styles.items():
                if a.has_tag(tag):p.style=sty
            for level,tag in indent_tags.items():
                if a.has_tag(tag):p.paragraph_format.first_line_indent=Inches(level*.25)
            for i_align,tag in justification.items():
                if a.has_tag(tag):p.alignment=i_align
            for value,tag in spacing_tags.items():
                if a.has_tag(tag):p.paragraph_format.line_spacing=value
            line_end=a.copy();line_end.forward_to_line_end()
            if buf.get_text(a,line_end,True).strip()=='— Page Break —':
                p.add_run().add_break(WD_BREAK.PAGE)
                continue
            while not a.ends_line() and not a.is_end():
                anchor=a.get_child_anchor()
                if anchor is not None and anchor in tables:
                    entries=tables[anchor]
                    table=doc.add_table(rows=len(entries),cols=len(entries[0]))
                    table.style='Table Grid'
                    for r,row_entries in enumerate(entries):
                        for c,entry in enumerate(row_entries):
                            table.cell(r,c).text=entry.get_text()
                    a.forward_char()
                    continue
                image=a.get_pixbuf()
                if image:
                    p.add_run().add_picture(io.BytesIO(images[image]),width=Inches(6.0))
                    a.forward_char()
                    continue
                b=a.copy()
                while not b.ends_line() and not b.is_end():
                    b.forward_char()
                    if b.toggles_tag(None) or b.get_pixbuf() or b.get_child_anchor():break
                segment=buf.get_text(a,b,True)
                url=link_url_at(a)
                if url:
                    rel=p.part.relate_to(url,'http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink',is_external=True)
                    link_el=OxmlElement('w:hyperlink');link_el.set(qn('r:id'),rel)
                    p._p.append(link_el)
                    run_el=OxmlElement('w:r');link_el.append(run_el)
                    from docx.text.run import Run
                    run=Run(run_el,p);run.text=segment
                    run.font.color.rgb=RGBColor.from_string('0563C1');run.underline=True
                else:
                    run=p.add_run(segment)
                for key,tag in tags.items():setattr(run,key,a.has_tag(tag))
                for name in ('strike','subscript','superscript'):
                    if a.has_tag(extra_tags[name]):setattr(run.font,name,True)
                if a.has_tag(extra_tags['highlight']):
                    from docx.enum.text import WD_COLOR_INDEX
                    run.font.highlight_color=WD_COLOR_INDEX.YELLOW
                if a.has_tag(extra_tags['ink']):
                    run.font.color.rgb=RGBColor.from_string('8B1FEC')
                for key,tag in color_tags.items():
                    if a.has_tag(tag):
                        if key.startswith('fg-'):run.font.color.rgb=RGBColor.from_string(key[4:].upper())
                        else:
                            shd=OxmlElement('w:shd');shd.set(qn('w:fill'),key[4:].upper());shd.set(qn('w:val'),'clear')
                            run._r.get_or_add_rPr().append(shd)
                for font,tag in family_tags.items():
                    if a.has_tag(tag):run.font.name=font
                for pt,tag in size_tags.items():
                    if a.has_tag(tag):run.font.size=Pt(pt)
                a=b
        doc.save(path)
    def read(path):
        doc=Document(path)
        buf.set_text('')
        images.clear();tables.clear()
        if doc.sections:
            section=doc.sections[0]
            if section.left_margin:doc_state['margin']=round(section.left_margin.inches,2)
            doc_state['landscape']=section.page_width>section.page_height
            if section.page_width and section.page_height:
                w,h=section.page_width.mm,section.page_height.mm
                doc_state['paper_mm']=(min(w,h),max(w,h))
            doc_state['header']=section.header.paragraphs[0].text if section.header.paragraphs else ''
            doc_state['footer']=section.footer.paragraphs[0].text if section.footer.paragraphs else ''
            doc_state['page_number']=bool(section.footer._element.xpath('.//w:fldSimple'))
        for i,p in enumerate(doc.paragraphs):
            if i:buf.insert(buf.get_end_iter(),'\n')
            if p._p.xpath('.//w:br[@w:type="page"]'):
                buf.insert(buf.get_end_iter(),'— Page Break —')
                continue
            items=p.iter_inner_content() if hasattr(p,'iter_inner_content') else p.runs
            for item in items:
             link_url=getattr(item,'address',None)
             for r in (item.runs if link_url else [item]):
                flags=[t for k,t in tags.items() if getattr(r,k)]
                flags.extend(extra_tags[k] for k in ('strike','subscript','superscript') if getattr(r.font,k))
                if r.font.highlight_color is not None and int(r.font.highlight_color)==7:flags.append(extra_tags['highlight'])
                if str(r.font.color.rgb)=='8B1FEC':flags.append(extra_tags['ink'])
                elif r.font.color.rgb:flags.append(color_tag('#'+str(r.font.color.rgb).lower()))
                for shd in r._r.xpath('.//w:shd'):
                    fill=shd.get(qn('w:fill'))
                    if fill and fill!='auto':flags.append(color_tag('#'+fill.lower(),True))
                if link_url:flags.append(link_tag(link_url))
                indent=p.paragraph_format.first_line_indent
                if indent and indent.inches>0:flags.append(indent_tags[min(6,max(1,round(indent.inches*4)))])
                if p.style and p.style.name in styles:flags.append(styles[p.style.name])
                if r.font.name in family_tags:flags.append(family_tags[r.font.name])
                if r.font.size and r.font.size.pt in size_tags:flags.append(size_tags[r.font.size.pt])
                if p.alignment is not None and int(p.alignment) in justification:flags.append(justification[int(p.alignment)])
                if p.paragraph_format.line_spacing in spacing_tags:flags.append(spacing_tags[p.paragraph_format.line_spacing])
                buf.insert_with_tags(buf.get_end_iter(),r.text,*flags)
                for node in r._r.xpath('.//a:blip'):
                    rel=node.get(qn('r:embed'))
                    if rel:insert_image(doc.part.related_parts[rel].blob,buf.get_end_iter())
        buf.place_cursor(buf.get_end_iter())
        for table in doc.tables:
            buf.insert(buf.get_end_iter(),'\n');buf.place_cursor(buf.get_end_iter())
            insert_table_grid([[cell.text for cell in row.cells] for row in table.rows])
        buf.place_cursor(buf.get_start_iter())
    buf.connect('changed',changed)
    text.grab_focus()
    status.set_text('')
else:
    from openpyxl import Workbook,load_workbook
    from openpyxl.utils import get_column_letter
    book=Workbook()
    cells=book.active
    def oficio_setup(ws):
        # Nayi sheet: Oficio page, narrow margins. Khuli hui file ki apni
        # setting nahi badalti.
        ws.page_setup.paperSize=14  # Folio/Oficio class
        ws.page_setup.paperWidth='216mm';ws.page_setup.paperHeight='340mm'
        ws.page_setup.orientation='portrait'
        ws.page_margins.left=ws.page_margins.right=0.5
        ws.page_margins.top=ws.page_margins.bottom=0.5
        ws.page_margins.header=ws.page_margins.footer=0.3
    oficio_setup(cells)
    grid=Gtk.TreeView()
    scroll.add(grid)
    grid.set_grid_lines(Gtk.TreeViewGridLines.BOTH)
    model=Gtk.ListStore(*([str]*17))
    grid.set_model(model)
    field=Gtk.Entry(placeholder_text='Enter a value or =SUM(A1:A5)')
    address=Gtk.Entry(text='A1',width_chars=5,max_length=4)
    grid.set_fixed_height_mode(False)
    formula=Gtk.Box(spacing=ref_px(12),name='formula')
    formula.set_margin_start(ref_px(8));formula.set_margin_end(ref_px(8))
    formula.set_size_request(-1,ref_px(42))
    address.set_size_request(ref_px(84),-1)
    cellpill=Gtk.Box(spacing=0,name='cellpill',valign=Gtk.Align.CENTER)
    cellpill.add(address)
    chev=Gtk.Label(label='⌄  ');chev.set_valign(Gtk.Align.CENTER)
    cellpill.add(chev)
    formula.add(cellpill)
    segment=Gtk.Box(spacing=0,name='seg',valign=Gtk.Align.CENTER)
    button('×',lambda _:cursor(grid),segment).set_size_request(ref_px(38),ref_px(40))
    segment.add(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
    button('✓',lambda _:field.emit('activate'),segment).set_size_request(ref_px(38),ref_px(40))
    segment.add(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
    fx=Gtk.Label();fx.set_markup('<i> ƒx </i>');fx.set_size_request(ref_px(40),ref_px(40))
    fx.set_xalign(.5);fx.set_yalign(.5)
    segment.add(fx)
    formula.add(segment)
    field.set_valign(Gtk.Align.CENTER)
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
    button('Paste ⌄',paste_cell,home,'edit-paste',icon_size=ref_px(20)).set_size_request(ref_px(88),ref_px(38))
    for op in ['Cut','Copy']:
        button('',lambda _,k=op:copy_cell(k=='Cut'),home,'edit-'+op.lower(),icon_size=ref_px(20)).set_tooltip_text(op)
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
    for prop,options in [('name',['Lato','Segoe UI','Liberation Sans','Liberation Serif','DejaVu Sans']),('sz',['11','12','14','16','18','20','24'])]:
        combo=Gtk.ComboBoxText()
        for item in options:combo.append_text(item)
        combo.set_active(0);combo.set_size_request(ref_px(118 if prop=='name' else 58),ref_px(36));combo.set_valign(Gtk.Align.CENTER)
        combo.connect('changed',set_font,prop)
        home.pack_start(combo,False,False,0)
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
        tool=Gtk.Button(label=text);tool.set_size_request(ref_px(34),ref_px(38));tool.set_halign(Gtk.Align.CENTER);tool.set_valign(Gtk.Align.CENTER)
        tool.get_child().set_xalign(.5);tool.get_child().set_yalign(.5)
        tool.set_name(attr)
        if attr=='underline':tool.get_child().set_markup('<u>U</u>')
        if attr=='strike':tool.get_child().set_markup('<s>S</s>')
        tool.connect('clicked',change_format,attr)
        formatbar.pack_start(tool,False,False,0)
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
    divider(home)
    for glyph,fill in [('A',False),('▰ ⌄',True)]:
        tool=button(glyph,lambda b,flag=fill:toggle_color(b,flag),home)
        tool.set_name('highlight' if fill else 'ink')
        tool.set_size_request(ref_px(50 if fill else 36),ref_px(38))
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
        alignment_buttons[side]=button('',lambda _,k=side:align_cell(_,k),home,'format-justify-'+side,icon_size=ref_px(20))
        alignment_buttons[side].set_size_request(ref_px(36),ref_px(38))
        alignment_buttons[side].set_tooltip_text(side)
    # Merge and Center: the top-left cell keeps the value (the first value in
    # the range moves there if it is empty), the rest are cleared, and the
    # merged cell is centred both ways. Clicking again on a merged cell, or
    # Unmerge cells in Data, splits it back. sel_range()/push_undo()/refresh()
    # are defined further down; they are resolved when the button is clicked.
    def merged_range(r,c):
        for rng in cells.merged_cells.ranges:
            if rng.min_row<=r<=rng.max_row and rng.min_col<=c<=rng.max_col:
                return (rng.min_row,rng.min_col,rng.max_row,rng.max_col)
        return None
    def merge_center(*_):
        r1,c1,r2,c2=sel_range()
        existing={merged_range(r,c) for r in range(r1,r2+1) for c in range(c1,c2+1)}-{None}
        if existing=={(r1,c1,r2,c2)} or ((r1,c1)==(r2,c2) and existing):
            unmerge_cells();return
        if (r1,c1)==(r2,c2):
            status.set_text('Select two or more cells, then Merge and Center');return
        if existing:
            hit=sorted(existing)[0]
            status.set_text('Selection overlaps merged cell '+range_ref(*hit)+' — unmerge it first');return
        from copy import copy
        filled=[(r,c) for r in range(r1,r2+1) for c in range(c1,c2+1) if cells.cell(r,c).value is not None]
        keep=cells.cell(r1,c1).value
        if keep is None and filled:keep=cells.cell(*filled[0]).value
        push_undo()
        for r,c in filled:cells.cell(r,c).value=None
        cell=cells.cell(r1,c1);cell.value=keep
        cells.merge_cells(start_row=r1,start_column=c1,end_row=r2,end_column=c2)
        a=copy(cell.alignment);a.horizontal='center';a.vertical='center';cell.alignment=a
        refresh();go_to(r1,c1);changed();grid.queue_draw()
        note=' — other values cleared' if len(filled)>1 else ''
        status.set_text('Merged '+range_ref(r1,c1,r2,c2)+note)
    def unmerge_cells(*_):
        rng=merged_range(*selected)
        if rng is None:
            r1,c1,r2,c2=sel_range()
            hits={merged_range(r,c) for r in range(r1,r2+1) for c in range(c1,c2+1)}-{None}
            if len(hits)==1:rng=hits.pop()
        if rng is None:
            status.set_text('Selected cell is not merged');return
        push_undo()
        cells.unmerge_cells(start_row=rng[0],start_column=rng[1],end_row=rng[2],end_column=rng[3])
        refresh();go_to(rng[0],rng[1]);changed();grid.queue_draw()
        status.set_text('Unmerged '+range_ref(*rng))
    divider(home)
    merge_button=button('Merge and Center',merge_center,home)
    merge_button.set_size_request(ref_px(132),ref_px(38))
    merge_button.set_name('merge')
    merge_button.set_tooltip_text('Merge and Center — select a range first; click again on a merged cell to unmerge')
    divider(home)
    def border_cell(_):
        from openpyxl.styles import Side,Border
        cell=cells.cell(*selected)
        line=Side(style='thin',color='FF415785')
        cell.border=Border() if cell.border.left and cell.border.left.style else Border(left=line,right=line,top=line,bottom=line)
        grid.queue_draw()
        changed()
    def valign_cell(_,code):
        from copy import copy
        cell=cells.cell(*selected);a=copy(cell.alignment);a.vertical=code;cell.alignment=a;grid.queue_draw();changed()
    def cycle_valign(_):
        order=['top','center','bottom']
        current=cells.cell(*selected).alignment.vertical
        valign_cell(_,order[(order.index(current)+1)%3] if current in order else 'center')
    button('⌄',cycle_valign,home,'object-flip-vertical',icon_size=ref_px(20)).set_size_request(ref_px(50),ref_px(38))
    home.get_children()[-1].set_tooltip_text('Vertical alignment (Top/Center/Bottom in Data)')
    divider(home)
    button('⌄',border_cell,home,'view-grid',icon_size=ref_px(20)).set_size_request(ref_px(50),ref_px(38))
    home.get_children()[-1].set_tooltip_text('Toggle outside borders')
    def wrap_cell(_):
        from copy import copy
        cell=cells.cell(*selected);a=copy(cell.alignment);a.wrap_text=not a.wrap_text;cell.alignment=a;grid.queue_draw();changed()
    # Wrap and vertical alignment live in Data now, not on the Home ribbon.
    button('Wrap',wrap_cell,groups['Data']).set_tooltip_text('Wrap text')
    unmerge_button=button('Unmerge cells',unmerge_cells,groups['Data'])
    unmerge_button.set_tooltip_text('Split the selected merged cell back into separate cells')
    for code in ['top','center','bottom']:
        vb=button(code.title(),lambda _,k=code:valign_cell(_,k),groups['Data']);vb.set_tooltip_text('Vertical '+code)
    def number(_,style):
        cells.cell(*selected).number_format=style
        refresh()
        changed()
    divider(home)
    for text,style in [('%','0%'),(',','#,##0'),('.00 ⌄','0.00')]:
        tool=Gtk.Button(label=text);tool.set_size_request(ref_px(54 if text.startswith('.') else 36),ref_px(38));tool.set_halign(Gtk.Align.CENTER);tool.set_valign(Gtk.Align.CENTER);tool.get_child().set_xalign(.5);tool.get_child().set_yalign(.5)
        tool.connect('clicked',number,style)
        formatbar.pack_start(tool,False,False,0)
    button('General',lambda b:number(b,'General'),groups['Data'])
    button('Thousands',lambda b:number(b,'#,##0'),groups['Data'])
    button('Percent',lambda b:number(b,'0%'),groups['Data'])
    button('Currency',lambda b:number(b,'"Rs" #,##0'),groups['Data'])
    button('2 decimals',lambda b:number(b,'#,##0.00'),groups['Data'])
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
    split.set_margin_start(ref_px(6));split.set_margin_end(ref_px(6))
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
        context.set_source_rgba(.06,.12,.35,.78)
        context.fill_preserve()
        context.set_source_rgba(.55,.80,1,.55)
        context.set_line_width(1.7)
        context.stroke()
        last,cols=extent()
        if last<2 or cols<2:return
        def caption(x,y,text,size=18,limit=160,bold=False):
            context.save()
            context.select_font_face('Lato',cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
            context.set_source_rgb(.93,.96,1)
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
        try:kind=chart_kind[0]
        except Exception:kind='bar'
        def rgb_of(j):
            c=palette[j%len(palette)];return tuple(int(c[i:i+2],16)/255 for i in (0,2,4))
        if kind=='pie':
            vals=[max(0,row[0]) for row in values];total=sum(vals) or 1;ang=-math.pi/2
            for i,v in enumerate(vals):
                sweep=2*math.pi*v/total
                context.set_source_rgb(*rgb_of(i));context.move_to(300,195)
                context.arc(300,195,128,ang,ang+sweep);context.close_path();context.fill()
                mid=ang+sweep/2
                caption(300+158*math.cos(mid),195+148*math.sin(mid),cells.cell(i+first+1,1).value or i+1,17,120)
                ang+=sweep
            return
        start=104
        bottom=273
        step=(width-start-26)/len(rows)
        def y(v):return bottom-219*(v-low)/span
        ticks=9
        for tick in range(ticks+1):
            value=low+span*tick/ticks
            yy=y(value)
            caption(60,yy+6,f'{value:,.0f}' if span>=9 else f'{value:.2g}',17,86)
            context.set_source_rgba(.75,.85,1,.20)
            context.rectangle(start,yy,width-start-26,1.5)
            context.fill()
        context.set_source_rgba(.75,.85,1,.55)
        context.rectangle(start,54,1.6,219)
        context.rectangle(start,y(0),width-start-26,1.6)
        context.fill()
        def color(j):
            c=palette[j%len(palette)]
            return tuple(int(c[i:i+2],16)/255 for i in (0,2,4))
        if kind=='line':
            for j in range(len(values[0])):
                context.set_source_rgb(*rgb_of(j));context.set_line_width(3)
                for i,row in enumerate(values):
                    x=start+step*(i+.5)
                    context.line_to(x,y(row[j])) if i else context.move_to(x,y(row[j]))
                context.stroke()
                for i,row in enumerate(values):
                    context.arc(start+step*(i+.5),y(row[j]),4.5,0,2*math.pi);context.fill()
            for i in range(len(values)):
                if step>=44 or i%max(1,math.ceil(64/step))==0:
                    caption(start+step*(i+.5),301,cells.cell(i+first+1,1).value or i+1,18,max(40,step-6))
        for i,row in enumerate(values if kind!='line' else []):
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
    chart_kind=['bar']
    def chart(_,kind='bar'):
        chart_kind[0]=kind
        from openpyxl.chart import BarChart, LineChart, PieChart, Reference
        last,cols=extent()
        first=heading_row()
        if last<=first or cols<2:
            dialog('Use column A for labels and row 1 for headings.')
            return
        graph={'bar':BarChart,'line':LineChart,'pie':PieChart}[kind]()
        if kind=='bar':graph.type='col'
        graph.title=cells.title+' by '+str(cells.cell(first,1).value or 'category')
        graph.add_data(Reference(cells,min_col=2,max_col=2 if kind=='pie' else cols,min_row=first,max_row=last),titles_from_data=True)
        graph.width=21
        graph.height=9.4
        graph.legend.position='b'
        graph.gapWidth=80
        for i,series in enumerate(graph.series):
            if kind=='line':
                from openpyxl.chart.marker import DataPoint
                series.graphicalProperties.line.solidFill=palette[i%len(palette)]
                series.graphicalProperties.line.width=28000
                series.smooth=True
            elif kind=='pie':
                from openpyxl.chart.marker import DataPoint
                from openpyxl.drawing.fill import PatternFillProperties, ColorChoice
                pts=[]
                for j in range(max(0,last-first)):
                    pt=DataPoint(idx=j);pt.graphicalProperties.solidFill=palette[j%len(palette)];pts.append(pt)
                series.data_points=pts
            else:
                series.graphicalProperties.solidFill=palette[i%len(palette)]
                series.graphicalProperties.line.noFill=True
        graph.set_categories(Reference(cells,min_col=1,min_row=first+1,max_row=last))
        cells._charts.clear()
        cells.add_chart(graph,get_column_letter(cols+2)+'2')
        changed()
        graph_area.show()
        graph_area.queue_draw()
        status.set_text('Chart added to '+cells.title+'.')
    for _k in ('bar','line','pie'):
        button(_k.title()+' chart',lambda _,k=_k:chart(_,k),groups['Insert'],'view-grid')
    divider(home)
    chart_button=Gtk.Button(tooltip_text='Insert column chart')
    chart_button.get_accessible().set_name('Insert column chart')
    bars=Gtk.DrawingArea()
    bars.set_size_request(ref_px(24),ref_px(24));bars.set_halign(Gtk.Align.CENTER);bars.set_valign(Gtk.Align.CENTER)
    chart_button.set_size_request(ref_px(54),ref_px(38));chart_button.set_halign(Gtk.Align.CENTER);chart_button.set_valign(Gtk.Align.CENTER)
    def chart_symbol(widget,context):
        context.scale(widget.get_allocated_width()/26,widget.get_allocated_height()/22)
        context.set_line_width(1.35)
        context.set_source_rgb(.96,.98,1)
        for i,h in enumerate((12,19,15)):context.rectangle(2+i*7,21-h,6,h)
        context.stroke()
        return False
    bars.connect('draw',chart_symbol)
    chart_box=Gtk.Box(spacing=ref_px(3),halign=Gtk.Align.CENTER,valign=Gtk.Align.CENTER)
    chart_box.add(bars)
    chart_box.add(Gtk.Label(label='⌄'))
    chart_button.add(chart_box)
    chart_button.connect('clicked',chart)
    home.pack_start(chart_button,False,False,0)
    def toggle_plot(_):
        graph_area.set_visible(not graph_area.get_visible())
    button('Show or hide chart',toggle_plot,groups['View'])
    view_tools=[]
    def pick_view(index):
        for j,tool in enumerate(view_tools):tool.set_name('selected' if j==index else 'view')
        if index==0 and not graph_area.get_visible():graph_area.show()
        if index>0 and graph_area.get_visible():graph_area.hide()
    for i,(icon,tip) in enumerate([('view-grid','Grid view'),('view-list','List view'),('view-paged','Page view')]):
        tool=button('',lambda _,j=i:pick_view(j),foot,icon,icon_size=ref_px(24))
        tool.set_tooltip_text(tip)
        tool.set_name('selected' if i==0 else 'view')
        view_tools.append(tool)
    selected=[1,1]
    anchor=[1,1]
    # Range selection state: dragging with the mouse or Shift+click/arrows
    # extends from anchor; a plain click or arrow key starts a new selection.
    dragging=[False]
    extend_selection=[False]
    spark_data={}
    undo_stack=[];redo_stack=[];suppress_undo=[False]
    def snapshot():
        import io
        buf=io.BytesIO();book.save(buf);return buf.getvalue()
    def restore(data):
        global book,cells
        import io
        title=cells.title
        book=load_workbook(io.BytesIO(data))
        cells=book[title] if title in book.sheetnames else book.active
        sync_tabs();refresh();display_cell(*selected);graph_area.queue_draw();changed()
    def push_undo():
        if suppress_undo[0]:return
        undo_stack.append(snapshot());del undo_stack[:-50];redo_stack.clear()
    def undo(*_):
        if not undo_stack:status.set_text('Nothing to undo');return
        redo_stack.append(snapshot());restore(undo_stack.pop());status.set_text('Undo')
    def redo(*_):
        if not redo_stack:status.set_text('Nothing to redo');return
        undo_stack.append(snapshot());restore(redo_stack.pop());status.set_text('Redo')
    button('Undo',undo,tools,'edit-undo').set_tooltip_text('Undo (Ctrl+Z)')
    button('Redo',redo,tools,'edit-redo').set_tooltip_text('Redo (Ctrl+Y)')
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
    tabs.connect('changed',switch)
    sheet_buttons=Gtk.Box(spacing=ref_px(8))
    def sync_tabs():
        for b in sheet_buttons.get_children():b.destroy()
        for name in book.sheetnames:
            b=button(name,lambda _,n=name:tabs.set_active_id(n),sheet_buttons)
            b.set_size_request(ref_px(max(96,30+11*len(name))),ref_px(38))
            b.set_name('selected' if name==cells.title else 'tab');b.set_halign(Gtk.Align.CENTER);b.set_valign(Gtk.Align.CENTER);b.get_child().set_xalign(.5);b.get_child().set_yalign(.5)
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
    new.set_size_request(ref_px(38),ref_px(38));new.set_halign(Gtk.Align.CENTER);new.set_valign(Gtk.Align.CENTER)
    new.get_child().set_xalign(.5);new.get_child().set_yalign(.5)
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
        # Demo back/forward glyphs are large, centred in a square hit area.
        b.set_size_request(ref_px(44),ref_px(42))
        b.get_child().set_markup('<span size="26000" weight="bold">'+('&lt;' if delta<0 else '&gt;')+'</span>')
        b.get_child().set_xalign(.5);b.get_child().set_yalign(.5)
        foot.reorder_child(b,0)
    foot.remove(tabs)
    groups['View'].add(tabs)
    button('New sheet',new_sheet,groups['Insert'])
    sheet_zoom=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,70,160,10)
    sheet_zoom.set_value(100)
    sheet_zoom.set_draw_value(False)
    sheet_zoom.set_size_request(ref_px(126),-1)
    sheet_zoom.set_valign(Gtk.Align.CENTER)
    scale_label=Gtk.Label(label='100% ⌄')
    def rescale(widget):
        scale_label.set_text(str(round(widget.get_value()))+'% ⌄')
        def apply_zoom(value=widget.get_value()):
            # Column widths bhi zoom ke saath scale hon, sirf
            # font nahi: base width * zoom/100, min hadd ke saath.
            for idx,col in enumerate(grid.get_columns()):
                base=34 if idx==0 else 118 if idx==1 else 112 if idx<=4 else 82
                col.set_fixed_width(max(px(32),
                    round(ref_px(base)*value/100)))
                col.queue_resize()
            grid.queue_draw()
        ui.debounce('sheets-zoom',90,apply_zoom)
    sheet_zoom.connect('value-changed',rescale)
    # Demo zoom group is tight and centred: small gaps, no wide right padding.
    foot.set_spacing(ref_px(3))
    foot.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL),False,False,0)
    button('−',lambda _:sheet_zoom.set_value(sheet_zoom.get_value()-10),foot)
    foot.add(sheet_zoom)
    button('+',lambda _:sheet_zoom.set_value(sheet_zoom.get_value()+10),foot)
    foot.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL),False,False,0)
    scale_label.set_xalign(.5);scale_label.set_yalign(.5)
    scale_label.set_halign(Gtk.Align.CENTER);scale_label.set_valign(Gtk.Align.CENTER)
    zoom_button=Gtk.Button();zoom_button.add(scale_label)
    zoom_button.set_size_request(ref_px(66),ref_px(38))
    zoom_button.set_halign(Gtk.Align.CENTER);zoom_button.set_valign(Gtk.Align.CENTER)
    zoom_button.set_tooltip_text('Actual size')
    zoom_button.connect('clicked',lambda _:sheet_zoom.set_value(100))
    foot.add(zoom_button)
    class FormulaError(Exception):pass
    class Table(list):
        def __init__(self,rows):super().__init__([v for row in rows for v in row]);self.rows=rows
    def cell_value(r,c,seen):
        if (r,c) in seen:raise FormulaError('#CIRC!')
        v=cells.cell(r,c).value
        if isinstance(v,str) and v.startswith('='):return evaluate(v[1:],seen|{(r,c)})
        return 0 if v is None else v
    def evaluate(src,seen=frozenset()):
        toks=re.findall(r'\s*(?:(\d+(?:\.\d*)?|\.\d+)|("(?:[^"]|"")*")|(\$?[A-Za-z]{1,2}\$?\d+:\$?[A-Za-z]{1,2}\$?\d+)|(\$?[A-Za-z]{1,2}\$?\d+)|([A-Za-z_][A-Za-z0-9_.]*)|(<=|>=|<>|[-+*/^%(),<>=&]))',src)
        pos=[0]
        def peek():return toks[pos[0]] if pos[0]<len(toks) else ('',)*6
        def take():
            t=peek();pos[0]+=1;return t
        def num(v):
            if isinstance(v,bool):return int(v)
            if isinstance(v,(int,float)):return v
            try:return float(str(v).replace(',','').rstrip('%'))/(100 if str(v).endswith('%') else 1)
            except ValueError:raise FormulaError('#VALUE!')
        def ref_rc(ref):
            m=re.fullmatch(r'\$?([A-Za-z]{1,2})\$?(\d+)',ref)
            col=0
            for ch in m[1].upper():col=col*26+ord(ch)-64
            return int(m[2]),col
        def flat(args):
            out=[]
            for a in args:out.extend(a if isinstance(a,list) else [a])
            return out
        def nums(args):
            out=[]
            for v in flat(args):
                if v in ('',None):continue
                try:out.append(num(v))
                except FormulaError:
                    if isinstance(v,(int,float,bool)):raise
            return out
        def call(name,args):
            n=name.upper()
            if n=='IF':return args[1] if len(args)>1 and num(args[0]) else (args[2] if len(args)>2 else False)
            if n=='IFERROR':return args[0]
            if n in ('SUM','AVERAGE','MIN','MAX','COUNT','COUNTA','PRODUCT'):
                vals=flat(args);ns=nums(args)
                if n=='SUM':return sum(ns)
                if n=='PRODUCT':
                    p=1
                    for v in ns:p*=v
                    return p
                if n=='COUNT':return len(ns)
                if n=='COUNTA':return len([v for v in vals if v not in ('',None)])
                if not ns:raise FormulaError('#DIV/0!' if n=='AVERAGE' else '#VALUE!')
                return {'AVERAGE':statistics.mean,'MIN':min,'MAX':max}[n](ns)
            if n=='ROUND':return round(num(args[0]),int(num(args[1])) if len(args)>1 else 0)
            if n=='ABS':return abs(num(args[0]))
            if n=='SQRT':
                if num(args[0])<0:raise FormulaError('#NUM!')
                return math.sqrt(num(args[0]))
            if n=='POWER':return num(args[0])**num(args[1])
            if n=='MOD':return num(args[0])%num(args[1])
            if n=='INT':return math.floor(num(args[0]))
            if n=='LEN':return len(str(args[0]))
            if n=='UPPER':return str(args[0]).upper()
            if n=='LOWER':return str(args[0]).lower()
            if n=='CONCAT':return ''.join(str(v) for v in flat(args))
            if n=='AND':return all(num(v) for v in flat(args))
            if n=='OR':return any(num(v) for v in flat(args))
            if n=='NOT':return not num(args[0])
            if n=='TODAY':
                import datetime;return datetime.date.today().isoformat()
            if n in ('VLOOKUP','HLOOKUP','INDEX','MATCH'):
                def table(a):
                    if isinstance(a,Table):return a.rows
                    return [[a]]
                def same(a,b):
                    try:return num(a)==num(b)
                    except FormulaError:return str(a).lower()==str(b).lower()
                if n=='MATCH':
                    vals=flat([args[1]]);mode=int(num(args[2])) if len(args)>2 else 1
                    hits=[i+1 for i,v in enumerate(vals) if same(v,args[0])]
                    if hits:return hits[0]
                    if mode==0:raise FormulaError('#N/A')
                    cand=[i+1 for i,v in enumerate(vals) if num(v)<=num(args[0])]
                    if not cand:raise FormulaError('#N/A')
                    return cand[-1] if mode>0 else cand[0]
                rows=table(args[1]) if n!='INDEX' else table(args[0])
                if n=='INDEX':
                    r=int(num(args[1]));c=int(num(args[2])) if len(args)>2 else 1
                    if len(rows)==1 and len(args)>2 and r>1 and c==1:r,c=1,r
                    if not (1<=r<=len(rows) and 1<=c<=len(rows[0])):raise FormulaError('#REF!')
                    return rows[r-1][c-1]
                idx=int(num(args[2]));exact=len(args)>3 and not num(args[3])
                if n=='VLOOKUP':
                    if not 1<=idx<=len(rows[0]):raise FormulaError('#REF!')
                    hit=None
                    for row in rows:
                        if same(row[0],args[0]):hit=row;break
                        if not exact:
                            try:
                                if num(row[0])<=num(args[0]):hit=row
                            except FormulaError:pass
                    if hit is None:raise FormulaError('#N/A')
                    return hit[idx-1]
                if not 1<=idx<=len(rows):raise FormulaError('#REF!')
                hit=None
                for j in range(len(rows[0])):
                    if same(rows[0][j],args[0]):hit=j;break
                    if not exact:
                        try:
                            if num(rows[0][j])<=num(args[0]):hit=j
                        except FormulaError:pass
                if hit is None:raise FormulaError('#N/A')
                return rows[idx-1][hit]
            raise FormulaError('#NAME?')
        def primary():
            t=take()
            if t[0]:return float(t[0])
            if t[1]:return t[1][1:-1].replace('""','"')
            if t[2]:
                a,b=t[2].split(':');r1,c1=ref_rc(a);r2,c2=ref_rc(b)
                return Table([[cell_value(r,c,seen) for c in range(min(c1,c2),max(c1,c2)+1)] for r in range(min(r1,r2),max(r1,r2)+1)])
            if t[3]:
                r,c=ref_rc(t[3]);return cell_value(r,c,seen)
            if t[4]:
                if peek()[5]!='(':
                    if t[4].upper() in ('TRUE','FALSE'):return t[4].upper()=='TRUE'
                    dn=book.defined_names.get(t[4]) if hasattr(book.defined_names,'get') else None
                    if dn is None:raise FormulaError('#NAME?')
                    m=re.search(r'\$?([A-Za-z]{1,2})\$?(\d+)(?::\$?([A-Za-z]{1,2})\$?(\d+))?$',dn.attr_text)
                    if not m:raise FormulaError('#REF!')
                    r1,c1=ref_rc(m[1]+m[2])
                    if not m[3]:return cell_value(r1,c1,seen)
                    r2,c2=ref_rc(m[3]+m[4])
                    return Table([[cell_value(r,c,seen) for c in range(min(c1,c2),max(c1,c2)+1)] for r in range(min(r1,r2),max(r1,r2)+1)])

                take();args=[]
                if peek()[5]!=')':
                    while True:
                        # IF/IFERROR need lazy-ish handling via try for IFERROR
                        try:args.append(expr())
                        except FormulaError as e:
                            if t[4].upper()=='IFERROR' and not args:args.append(e)
                            else:raise
                        if peek()[5]==',':take();continue
                        break
                if take()[5]!=')':raise FormulaError('#VALUE!')
                if t[4].upper()=='IFERROR' and args and isinstance(args[0],FormulaError):
                    return args[1] if len(args)>1 else ''
                return call(t[4],args)
            if t[5]=='(':
                v=expr()
                if take()[5]!=')':raise FormulaError('#VALUE!')
                return v
            if t[5]=='-':return -num(primary())
            if t[5]=='+':return num(primary())
            raise FormulaError('#VALUE!')
        def power():
            v=primary()
            while peek()[5]=='%':take();v=num(v)/100
            if peek()[5]=='^':take();v=num(v)**num(power())
            return v
        def term():
            v=power()
            while peek()[5] in ('*','/'):
                op=take()[5];rhs=num(power())
                if op=='/' and rhs==0:raise FormulaError('#DIV/0!')
                v=num(v)*rhs if op=='*' else num(v)/rhs
            return v
        def arith():
            v=term()
            while peek()[5] in ('+','-','&'):
                op=take()[5];rhs=term()
                v=str(v)+str(rhs) if op=='&' else num(v)+num(rhs) if op=='+' else num(v)-num(rhs)
            return v
        def expr():
            v=arith()
            while peek()[5] in ('<','>','<=','>=','=','<>'):
                op=take()[5];rhs=arith()
                try:a,b=num(v),num(rhs)
                except FormulaError:a,b=str(v),str(rhs)
                v={'<':a<b,'>':a>b,'<=':a<=b,'>=':a>=b,'=':a==b,'<>':a!=b}[op]
            return v
        if not toks:raise FormulaError('#VALUE!')
        result=expr()
        if pos[0]!=len(toks):raise FormulaError('#VALUE!')
        return result
    def display(value):
        if value is None:return ''
        if isinstance(value,bool):return 'TRUE' if value else 'FALSE'
        if isinstance(value,str) and value.startswith('='):
            try:result=evaluate(value[1:])
            except FormulaError as e:return str(e)
            except Exception:return '#VALUE!'
            if isinstance(result,bool):return 'TRUE' if result else 'FALSE'
            if isinstance(result,float) and result==int(result):result=int(result)
            return str(result)
        return str(value)
    formulas=set()
    def formatted(cell):
        text=display(cell.value)
        try:value=float(text)
        except (ValueError,TypeError):return text
        return {'#,##0':f'{value:,.0f}','#,##0.00':f'{value:,.2f}','0.00':f'{value:.2f}','0.0':f'{value:.1f}','0%':f'{value:.0%}','0.00%':f'{value:.2%}','"Rs" #,##0':f'Rs {value:,.0f}'}.get(cell.number_format,text)
    def cond_fill(r,c):
        try:rules=list(cells.conditional_formatting._cf_rules.items())
        except Exception:return None
        try:value=float(display(cells.cell(r,c).value))
        except (ValueError,TypeError):return None
        for sqref,rs in rules:
            inside=False
            for part in str(getattr(sqref,'sqref',sqref)).split():
                m=re.fullmatch(r'\$?([A-Z]+)\$?(\d+)(?::\$?([A-Z]+)\$?(\d+))?',part)
                if not m:continue
                def colof(x):
                    n=0
                    for ch in x:n=n*26+ord(ch)-64
                    return n
                r1,c1=int(m[2]),colof(m[1]);r2,c2=(int(m[4]),colof(m[3])) if m[3] else (r1,c1)
                if min(r1,r2)<=r<=max(r1,r2) and min(c1,c2)<=c<=max(c1,c2):inside=True
            if not inside:continue
            for rule in rs:
                if rule.type!='cellIs' or not rule.formula:continue
                try:
                    a=float(rule.formula[0]);b=float(rule.formula[1]) if len(rule.formula)>1 else None
                except (ValueError,TypeError):continue
                ok={'greaterThan':value>a,'lessThan':value<a,'greaterThanOrEqual':value>=a,'lessThanOrEqual':value<=a,'equal':value==a,'notEqual':value!=a,'between':b is not None and a<=value<=b,'notBetween':b is not None and not a<=value<=b}.get(rule.operator,False)
                if ok and rule.dxf and rule.dxf.fill and rule.dxf.fill.fgColor and rule.dxf.fill.fgColor.rgb:
                    return '#'+str(rule.dxf.fill.fgColor.rgb)[-6:]
        return None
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
        # A lone cursor must never sit on a merged secondary cell (after a
        # load, undo or unmerge); a range selection keeps its endpoints and
        # sel_range() expands it over the whole merged range instead.
        rng=merged_range(*selected)
        if rng and tuple(selected)!=(rng[0],rng[1]) and anchor==selected:
            selected[:]=[rng[0],rng[1]];anchor[:]=list(selected)
        grid.queue_draw()
    def validation_list(r,c):
        for dv in cells.data_validations.dataValidation:
            if dv.type=='list' and dv.formula1:
                coord=cells.cell(r,c).coordinate
                try:
                    if coord in dv.sqref:
                        raw=str(dv.formula1).strip('"')
                        return [x.strip() for x in raw.split(',') if x.strip()]
                except Exception:pass
        return None
    def edit(r,c,v):
        global table_header
        # Editing any part of a merged cell edits its top-left cell.
        rng=merged_range(r,c)
        if rng:r,c=rng[0],rng[1]
        allowed=validation_list(r,c)
        if allowed and str(v).strip() and str(v).strip() not in allowed:
            dialog('Choose one of: '+', '.join(allowed));refresh();return
        push_undo()
        text=str(v).strip()
        try:n=float(text.replace(',','').rstrip('%'))/(100 if text.endswith('%') and not text.startswith('=') else 1)
        except ValueError:n=text or None
        if isinstance(n,float) and n==int(n) and '.' not in text:n=int(n)
        cell=cells.cell(r,c)
        cell.value=n
        if r<=2 and c<=2:table_header=heading_row()
        formulas.discard((r,c))
        if cell.data_type=='f':formulas.add((r,c))
        for row,col in formulas | {(r,c)}:
            model[row-1][col]=formatted(cells.cell(row,col))
        changed()
        grid.queue_draw()
        graph_area.queue_draw()
        if [r,c]==selected:field.set_text(str(v))
    def title_overflow():
        if table_header!=2 or cells['B1'].value is not None or merged_range(1,1):return False
        cell=cells['A1']
        font=cell.font
        return bool(font.bold and not font.italic and not font.underline and not font.strike and
                    not (font.color and font.color.type=='rgb') and cell.alignment.horizontal in (None,'left','general'))
    for c in range(17):
        renderer=Gtk.CellRendererText(editable=bool(c),ypad=px(4),xpad=px(8))
        renderer.connect('edited',lambda _,p,v,j=c:edit(int(p)+1,j,v))
        col=Gtk.TreeViewColumn(get_column_letter(c) if c else '',renderer,text=c)
        col.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        col.set_fixed_width(ref_px(118 if c==1 else 112 if c<=4 else 82) if c else ref_px(34))
        col.set_min_width(px(32))
        col.set_resizable(True)
        col.set_alignment(.5)
        def paint(column,cell,rows,it,idx):
            n=rows.get_path(it).get_indices()[0]
            # Every cell of a merged range takes the top-left cell's style, so
            # the range reads as one cell; mark_selection() draws its text
            # once, centred across the whole range.
            rng=merged_range(n+1,idx) if idx else None
            src_row,src_col=(rng[0],rng[1]) if rng else (n+1,idx)
            src_text=rows[src_row-1][src_col] if idx and src_row<=len(rows) else ''
            header=bool(idx) and src_row==table_header and bool(src_text)
            focus=idx and selected==[n+1,idx]
            banded=idx and src_text and src_row>table_header and (src_row-table_header)%2==0
            # Midnight Indigo glass grid: default cells translucent
            # indigo over the outer glass (safed slab nahi), white
            # text. File ke explicit fill/font rang waisay hi rehte
            # hain; halke fill par bina font rang ke gehra text.
            if header:
                bg=(.14,.13,.48,.78) if focus else (.14,.13,.48,.62)
            elif focus:
                bg=(0,.62,.85,.30)
            elif not idx:
                bg=(0,.62,.85,.38) if n+1==selected[0] else (.08,.16,.40,.42)
            elif banded:
                bg=(.35,.51,.86,.13)
            else:
                bg=(.12,.23,.55,.07)
            cell.set_property('cell-background-rgba',Gdk.RGBA(*bg))
            cell.set_property('foreground-rgba',None)
            cell.set_property('foreground','#ffffff' if header or focus else ui.theme_palette(ui.daylight())['ink'] if idx else '#cfe6ff' if not ui.daylight() else ui.theme_palette(True)['muted'])
            font=cells.cell(src_row,src_col).font if idx else None
            if idx:
                fill=cells.cell(src_row,src_col).fill
                solid=None
                if fill.patternType=='solid' and fill.fgColor.type=='rgb':
                    solid='#'+fill.fgColor.rgb[-6:]
                cf=cond_fill(src_row,src_col)
                if cf and not focus:solid=cf
                if solid:
                    cell.set_property('cell-background-rgba',None)
                    cell.set_property('cell-background',solid)
                    if not (font.color and font.color.type=='rgb'):
                        rgb=[int(solid[i:i+2],16)/255 for i in (1,3,5)]
                        lum=.2126*rgb[0]+.7152*rgb[1]+.0722*rgb[2]
                        cell.set_property('foreground','#172149' if lum>.55 else '#ffffff')
                if font.color and font.color.type=='rgb':
                    hexcol='#'+font.color.rgb[-6:]
                    rgb=[int(hexcol[i:i+2],16)/255 for i in (1,3,5)]
                    lum=.2126*rgb[0]+.7152*rgb[1]+.0722*rgb[2]
                    # Bina fill ke kaala default text glass par parha
                    # nahi jata; asal rang (laal/neela waghera) rehta hai.
                    if solid or lum>=.08:
                        cell.set_property('foreground',hexcol)
            # The first heading may extend across empty cells like a spreadsheet title.
            # Hide the native A1 text after applying its font color; mark_selection()
            # draws the full title once across A1:B1.
            if idx==1 and n==0 and title_overflow():
                cell.set_property('text','' if not cell.get_property('editing') else rows[it][idx])
            if idx==2 and n==0 and title_overflow():
                cell.set_property('cell-background-rgba',Gdk.RGBA(.12,.23,.55,.07))
            if rng:
                editing=cell.get_property('editing') and (n+1,idx)==(rng[0],rng[1])
                cell.set_property('text',rows[it][idx] if editing else '')
            alignment=cells.cell(src_row,src_col).alignment.horizontal if idx else 'center'
            if not alignment:
                if header and idx>1:alignment='center'
                elif idx and cells.cell(src_row,src_col).data_type in ('n','f'):alignment='right'
            hidden='hidden_rows' in globals() and n+1 in hidden_rows
            if hidden:
                cell.set_property('cell-background-rgba',Gdk.RGBA(0,0,0,0))
                cell.set_property('foreground-rgba',Gdk.RGBA(0,0,0,0))
            cell.set_property('ypad',0 if hidden else px(8 if table_header==2 and n==0 else 3 if rows[it][idx] else 1))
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
        # Clip to the cell area (bin window): selection, borders and title
        # must stay inside exact cell bounds, never over the column/row headers.
        bin_win=view.get_bin_window()
        if bin_win is not None:
            bx,by=bin_win.get_position()
            cr.save();cr.rectangle(bx,by,bin_win.get_width(),bin_win.get_height());cr.clip()
        else:
            bx=by=0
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
                    cr.set_source_rgb(*ui.ink_rgb())
                    cr.move_to(x+px(11),y+(area.height-layout.get_pixel_size()[1])/2)
                    PangoCairo.show_layout(cr,layout)
                    cr.restore()
            # Merged ranges: one background over the internal grid lines, the
            # top-left text centred (or aligned) across the whole range, and
            # the top-left border drawn around the outside only.
            for rng in list(cells.merged_cells.ranges):
                if rng.max_row<visible[0].get_indices()[0]+1 or rng.min_row>visible[1].get_indices()[0]+1:continue
                a=view.get_background_area(Gtk.TreePath.new_from_indices([rng.min_row-1]),view.get_columns()[rng.min_col])
                b=view.get_background_area(Gtk.TreePath.new_from_indices([rng.max_row-1]),view.get_columns()[rng.max_col])
                x,y=view.convert_bin_window_to_widget_coords(a.x,a.y)
                x2,y2=view.convert_bin_window_to_widget_coords(b.x+b.width,b.y+b.height)
                cell=cells.cell(rng.min_row,rng.min_col)
                header=rng.min_row==table_header and cell.value is not None
                bg=None
                if cell.fill.patternType=='solid' and cell.fill.fgColor.type=='rgb':bg='#'+cell.fill.fgColor.rgb[-6:]
                cf=cond_fill(rng.min_row,rng.min_col)
                if cf:bg=cf
                if header:bg='#24217b'
                if bg:
                    cr.set_source_rgb(*[int(bg[i:i+2],16)/255 for i in (1,3,5)])
                else:
                    # Default merged cell bhi glass, safed slab nahi.
                    cr.set_source_rgba(.12,.23,.55,.10)
                cr.rectangle(x,y,x2-x,y2-y);cr.fill()
                text=formatted(cell)
                editing=view.get_columns()[rng.min_col].get_cells()[0].get_property('editing') and selected==[rng.min_row,rng.min_col]
                if text and not editing:
                    desc=Pango.FontDescription()
                    desc.set_family(cell.font.name if cell.font.name and cell.font.name!='Calibri' else 'Lato')
                    desc.set_weight(Pango.Weight.BOLD if header or cell.font.bold else Pango.Weight.NORMAL)
                    desc.set_style(Pango.Style.ITALIC if cell.font.italic else Pango.Style.NORMAL)
                    desc.set_absolute_size(float(cell.font.sz or 11)*px(100)/100*sheet_zoom.get_value()/100*Pango.SCALE)
                    layout=view.create_pango_layout(text)
                    layout.set_font_description(desc)
                    max_w=max(1,int(x2-x-px(14)))
                    align=cell.alignment.horizontal or 'center'
                    if cell.alignment.wrap_text:
                        layout.set_width(max_w*Pango.SCALE);layout.set_wrap(Pango.WrapMode.WORD_CHAR)
                        layout.set_alignment({'left':Pango.Alignment.LEFT,'right':Pango.Alignment.RIGHT}.get(align,Pango.Alignment.CENTER))
                        tw,th=layout.get_pixel_size();tx=x+px(7)
                    else:
                        tw,th=layout.get_pixel_size()
                        if tw>max_w:
                            layout.set_width(max_w*Pango.SCALE);layout.set_ellipsize(Pango.EllipsizeMode.END)
                            tw,th=layout.get_pixel_size();tw=min(tw,max_w)
                        tx=x+px(7) if align=='left' else x2-px(7)-tw if align=='right' else x+(x2-x-tw)/2
                    valign=cell.alignment.vertical or 'center'
                    ty=y+px(3) if valign=='top' else y2-px(3)-th if valign=='bottom' else y+(y2-y-th)/2
                    if header:cr.set_source_rgb(1,1,1)
                    elif cell.font.color and cell.font.color.type=='rgb' and bg:
                        cr.set_source_rgb(*[int(cell.font.color.rgb[-6:][i:i+2],16)/255 for i in (0,2,4)])
                    elif bg:
                        rgb=[int(bg[i:i+2],16)/255 for i in (1,3,5)]
                        lum=.2126*rgb[0]+.7152*rgb[1]+.0722*rgb[2]
                        cr.set_source_rgb(.09,.13,.29) if lum>.55 else cr.set_source_rgb(1,1,1)
                    else:cr.set_source_rgb(*ui.ink_rgb())
                    cr.move_to(tx,ty);PangoCairo.show_layout(cr,layout)
                    if cell.font.underline or cell.font.strike:
                        ly=ty+th-1 if cell.font.underline else ty+th/2
                        cr.set_line_width(1);cr.move_to(tx,ly);cr.line_to(tx+tw,ly);cr.stroke()
                border=cell.border
                if any(side and side.style for side in (border.left,border.right,border.top,border.bottom)):
                    cr.set_source_rgba(.55,.80,1,.55);cr.set_line_width(1.5)
                    for side,xa,ya,xb,yb in [(border.left,x,y,x,y2),(border.top,x,y,x2,y),(border.right,x2,y,x2,y2),(border.bottom,x,y2,x2,y2)]:
                        if side and side.style:cr.move_to(xa,ya);cr.line_to(xb,yb)
                    cr.stroke()
            for rid in range(visible[0].get_indices()[0],visible[1].get_indices()[0]+1):
                path=Gtk.TreePath.new_from_indices([rid])
                for j,column in enumerate(view.get_columns()[1:],1):
                    if merged_range(rid+1,j):continue
                    border=cells.cell(rid+1,j).border
                    if not any(side and side.style for side in (border.left,border.right,border.top,border.bottom)):continue
                    box=view.get_background_area(path,column)
                    x,y=view.convert_bin_window_to_widget_coords(box.x,box.y)
                    if y<0:continue
                    cr.set_source_rgba(.55,.80,1,.55)
                    cr.set_line_width(1.5)
                    for side,a,b,c,d in [(border.left,0,0,0,1),(border.top,0,0,1,0),(border.right,1,0,1,1),(border.bottom,0,1,1,1)]:
                        if side and side.style:
                            cr.move_to(x+a*box.width,y+b*box.height)
                            cr.line_to(x+c*box.width,y+d*box.height)
                    cr.stroke()
        if 'sel_range' in globals():
            r1,c1,r2,c2=sel_range()
            if (r1,c1)!=(r2,c2):
                a=view.get_background_area(Gtk.TreePath.new_from_indices([r1-1]),view.get_columns()[c1])
                b=view.get_background_area(Gtk.TreePath.new_from_indices([r2-1]),view.get_columns()[c2])
                x1,y1=view.convert_bin_window_to_widget_coords(a.x,a.y)
                x2,y2=view.convert_bin_window_to_widget_coords(b.x+b.width,b.y+b.height)
                if bin_win is not None:
                    x1=max(x1,bx);y1=max(y1,by)
                    x2=min(x2,bx+bin_win.get_width());y2=min(y2,by+bin_win.get_height())
                cr.set_source_rgba(.0,.76,.91,.10)
                _r=6;cr.new_sub_path();cr.arc(x2-_r,y1+_r,_r,-1.5708,0);cr.arc(x2-_r,y2-_r,_r,0,1.5708);cr.arc(x1+_r,y2-_r,_r,1.5708,3.1416);cr.arc(x1+_r,y1+_r,_r,3.1416,4.7124);cr.close_path();cr.fill_preserve()
                cr.set_source_rgb(.0,.76,.91);cr.set_line_width(2);cr.stroke()
        for (sr,sc),vals in list(spark_data.items()):
            if len(vals)<2:continue
            box=view.get_background_area(Gtk.TreePath.new_from_indices([sr-1]),view.get_columns()[sc])
            sx,sy=view.convert_bin_window_to_widget_coords(box.x,box.y)
            if sy<0:continue
            lo,hi=min(vals),max(vals);span=(hi-lo) or 1
            cr.set_source_rgb(.0,.62,.78);cr.set_line_width(2)
            for i,v in enumerate(vals):
                px_=sx+6+(box.width-12)*i/(len(vals)-1);py_=sy+box.height-6-(box.height-12)*(v-lo)/span
                cr.line_to(px_,py_) if i else cr.move_to(px_,py_)
            cr.stroke()
        row,col=selected
        rect=view.get_background_area(Gtk.TreePath.new_from_indices([row-1]),view.get_columns()[col])
        x,y=view.convert_bin_window_to_widget_coords(rect.x,rect.y)
        width,height=rect.width,rect.height
        rng=merged_range(row,col)
        if rng and (row,col)==(rng[0],rng[1]):
            # The cursor outline covers the whole merged range.
            end=view.get_background_area(Gtk.TreePath.new_from_indices([rng[2]-1]),view.get_columns()[rng[3]])
            ex,ey=view.convert_bin_window_to_widget_coords(end.x+end.width,end.y+end.height)
            width,height=ex-x,ey-y
        if bin_win is not None:x=max(x,bx);y=max(y,by)
        if y<by or rect.width<=0:
            if bin_win is not None:cr.restore()
            return False
        cr.set_source_rgb(.0,.76,.91)
        cr.set_line_width(2.5)
        _r=min(6,height//2)
        cr.new_sub_path()
        cr.arc(x+width-1-_r,y+1+_r,_r,-1.5708,0)
        cr.arc(x+width-1-_r,y+height-1-_r,_r,0,1.5708)
        cr.arc(x+1+_r,y+height-1-_r,_r,1.5708,3.1416)
        cr.arc(x+1+_r,y+1+_r,_r,3.1416,4.7124)
        cr.close_path();cr.stroke()
        cr.arc(x+width-2,y+height-2,4,0,6.2832)
        cr.fill()
        if bin_win is not None:cr.restore()
        return False
    grid.connect_after('draw',mark_selection)
    def display_cell(row,column,keep_anchor=False):
        column=max(1,column)
        rng=merged_range(row,column)
        if rng and not keep_anchor and (row,column)!=(rng[0],rng[1]):
            # A plain click or arrow key into a merged cell lands on its
            # top-left cell; a range selection (keep_anchor) may end inside
            # the range and sel_range() expands over it.
            row,column=rng[0],rng[1]
            path,focus_col=grid.get_cursor()
            if path is None or focus_col is None or path.get_indices()[0]!=row-1 or grid.get_columns().index(focus_col)!=column:
                grid.set_cursor(Gtk.TreePath.new_from_indices([row-1]),grid.get_columns()[column],False)
        selected[:]=[row,column]
        if not keep_anchor:anchor[:]=list(selected)
        extend_selection[0]=keep_anchor
        if column>4 and graph_area.get_visible():graph_area.hide()
        for index,column_widget in enumerate(grid.get_columns()):
            header_button=column_widget.get_button()
            if header_button is not None:
                header_button.set_name('colsel' if index==selected[1] else 'colhead')
        grid.queue_draw()
        cell=cells.cell(rng[0],rng[1]) if rng else cells.cell(*selected)
        indicate_alignment(cell)
        if 'merge_button' in globals():
            merge_button.set_name('aligned' if merged_range(*selected) else 'merge')
        address.set_text(cell.coordinate)
        field.set_text('' if cell.value is None else str(cell.value))
    def cursor(_):
        p,col=grid.get_cursor()
        if p is not None and col is not None:
            # While dragging or Shift-extending, cursor movement grows the
            # range from anchor instead of starting a new selection.
            display_cell(p.get_indices()[0]+1,grid.get_columns().index(col),dragging[0] or extend_selection[0])
    def go_to(row,column,keep_anchor=False):
        grid.set_cursor(Gtk.TreePath.new_from_indices([row-1]),grid.get_columns()[column],False)
        display_cell(row,column,keep_anchor)
    def jump(entry):
        match=re.fullmatch(r'([A-P])([1-9][0-9]?|100)',entry.get_text().strip().upper())
        if not match:
            dn=book.defined_names.get(entry.get_text().strip()) if hasattr(book.defined_names,'get') else None
            if dn is not None:
                m=re.search(r'\$?([A-P])\$?(\d+)',dn.attr_text)
                if m:grid.grab_focus();go_to(int(m[2]),ord(m[1])-64);return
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
    def sel_range():
        r1,c1=min(anchor[0],selected[0]),min(anchor[1],selected[1])
        r2,c2=max(anchor[0],selected[0]),max(anchor[1],selected[1])
        # Touching any part of a merged cell selects the whole merged range.
        grew=True
        while grew:
            grew=False
            for rng in cells.merged_cells.ranges:
                if rng.min_row<=r2 and rng.max_row>=r1 and rng.min_col<=c2 and rng.max_col>=c1:
                    expanded=(min(r1,rng.min_row),min(c1,rng.min_col),max(r2,rng.max_row),max(c2,rng.max_col))
                    if expanded!=(r1,c1,r2,c2):r1,c1,r2,c2=expanded;grew=True
        return (r1,c1,r2,c2)
    def batch(fn):
        push_undo();suppress_undo[0]=True
        try:fn()
        finally:suppress_undo[0]=False
        refresh();changed();graph_area.queue_draw()
    def copy_range(cut=False):
        r1,c1,r2,c2=sel_range()
        lines=['\t'.join('' if cells.cell(r,c).value is None else str(cells.cell(r,c).value) for c in range(c1,c2+1)) for r in range(r1,r2+1)]
        clipboard.set_text('\n'.join(lines),-1)
        if cut:batch(lambda:[edit(r,c,'') for r in range(r1,r2+1) for c in range(c1,c2+1)])
        status.set_text(f'Copied {r2-r1+1}x{c2-c1+1} cells')
    def paste_range(*_):
        def receive(_,value):
            if value is None:return
            rows=[line.split('\t') for line in value.rstrip('\n').split('\n')]
            r0,c0=selected
            batch(lambda:[edit(r0+i,c0+j,v) for i,row in enumerate(rows) for j,v in enumerate(row) if r0+i<=100 and c0+j<=16])
        clipboard.request_text(receive)
    def fill(direction):
        r1,c1,r2,c2=sel_range()
        def work():
            if direction=='down':
                for c in range(c1,c2+1):
                    src=cells.cell(r1,c).value
                    for r in range(r1+1,r2+1):edit(r,c,'' if src is None else str(src))
            else:
                for r in range(r1,r2+1):
                    src=cells.cell(r,c1).value
                    for c in range(c1+1,c2+1):edit(r,c,'' if src is None else str(src))
        batch(work);status.set_text('Filled '+direction)
    def clear_range():
        r1,c1,r2,c2=sel_range()
        batch(lambda:[edit(r,c,'') for r in range(r1,r2+1) for c in range(c1,c2+1)])
    def insert_delete(kind):
        r,c=selected
        def work():
            if kind=='ins_row':cells.insert_rows(r)
            elif kind=='del_row':cells.delete_rows(r)
            elif kind=='ins_col':cells.insert_cols(c)
            elif kind=='del_col':cells.delete_cols(c)
        batch(work);status.set_text(kind.replace('_',' ').title()+' done')
    def sort_column(descending):
        first=heading_row();last,cols=extent();c=selected[1]
        if last<=first:status.set_text('No data rows to sort');return
        def work():
            rows=[[cells.cell(r,j).value for j in range(1,cols+1)] for r in range(first+1,last+1)]
            def key(row):
                v=row[c-1]
                return (v is None, float(v) if isinstance(v,(int,float)) else str(v).lower())
            rows.sort(key=key,reverse=descending)
            for i,row in enumerate(rows):
                for j,v in enumerate(row,1):edit(first+1+i,j,'' if v is None else str(v))
        batch(work);status.set_text('Sorted '+('Z to A' if descending else 'A to Z'))
    hidden_rows=set()
    def filter_column(*_):
        d=Gtk.Dialog(title='Filter',transient_for=win,modal=True)
        d.add_buttons('Clear filter',2,'Cancel',0,'Apply',1)
        entry=Gtk.Entry(placeholder_text='Show rows containing...')
        d.get_content_area().add(entry);d.show_all()
        result=d.run();text=entry.get_text().lower();d.destroy()
        hidden_rows.clear()
        if result==1 and text:
            first=heading_row();last,cols=extent()
            for r in range(first+1,last+1):
                if text not in ' '.join(str(cells.cell(r,j).value or '') for j in range(1,cols+1)).lower():hidden_rows.add(r)
        refresh();grid.queue_draw()
        status.set_text(f'Filter: {len(hidden_rows)} rows hidden' if hidden_rows else 'Filter cleared')
    def freeze(*_):
        cells.freeze_panes=cells.cell(*selected).coordinate if cells.freeze_panes is None else None
        changed();status.set_text('Freeze panes: '+str(cells.freeze_panes or 'off'))
    def rename_sheet(*_):
        d=Gtk.Dialog(title='Rename sheet',transient_for=win,modal=True)
        d.add_buttons('Cancel',0,'Rename',1)
        entry=Gtk.Entry(text=cells.title);d.get_content_area().add(entry);d.show_all()
        if d.run()==1 and entry.get_text().strip() and entry.get_text().strip() not in book.sheetnames:
            push_undo();cells.title=entry.get_text().strip()[:31];sync_tabs();changed()
        d.destroy()
    def delete_sheet(*_):
        global cells
        if len(book.sheetnames)<2:status.set_text('Workbook needs at least one sheet');return
        push_undo();book.remove(cells);cells=book.active;sync_tabs();refresh();changed()
    def export_csv(*_):
        import csv
        path=choose(True)
        if not path:return
        if not path.lower().endswith('.csv'):path+='.csv'
        last,cols=extent()
        with open(path,'w',newline='') as f:
            w=csv.writer(f)
            for r in range(1,last+1):w.writerow([display(cells.cell(r,c).value) for c in range(1,cols+1)])
        status.set_text('Saved CSV   ·   '+path)
    for label,fn,group in [('Copy range',lambda _:copy_range(),groups['Data']),('Paste range',paste_range,groups['Data']),
            ('Fill down',lambda _:fill('down'),groups['Data']),('Fill right',lambda _:fill('right'),groups['Data']),
            ('Insert row',lambda _:insert_delete('ins_row'),groups['Insert']),('Delete row',lambda _:insert_delete('del_row'),groups['Insert']),
            ('Insert column',lambda _:insert_delete('ins_col'),groups['Insert']),('Delete column',lambda _:insert_delete('del_col'),groups['Insert']),
            ('Sort A-Z',lambda _:sort_column(False),groups['Data']),('Sort Z-A',lambda _:sort_column(True),groups['Data']),
            ('Filter',filter_column,groups['Data']),('Freeze panes',freeze,groups['View']),
            ('Rename sheet',rename_sheet,groups['View']),('Delete sheet',delete_sheet,groups['View']),
            ('Export CSV',export_csv,tools)]:
        button(label,fn,group)
    for name in ['IF','ROUND','ABS','SQRT','POWER','MOD','COUNT','COUNTA','PRODUCT','CONCAT','LEN','UPPER','LOWER','AND','OR','NOT','IFERROR','TODAY']:
        btn=Gtk.Button(label=name.title())
        btn.connect('clicked',lambda _,n=name:(field.set_text('='+n+'()'),field.grab_focus(),field.set_position(len(n)+2)))
        groups['Formulas'].add(btn)
    def ask(title,fields):
        d=Gtk.Dialog(title=title,transient_for=win,modal=True)
        d.add_buttons('Cancel',0,'Apply',1)
        entries=[]
        for label,initial in fields:
            row=Gtk.Box(spacing=8);row.add(Gtk.Label(label=label,xalign=0))
            e=Gtk.Entry(text=initial);row.pack_start(e,True,True,0)
            d.get_content_area().add(row);entries.append(e)
        d.show_all()
        ok=d.run()==1;vals=[e.get_text().strip() for e in entries];d.destroy()
        return vals if ok else None
    def range_ref(r1,c1,r2,c2):
        return f'{get_column_letter(c1)}{r1}:{get_column_letter(c2)}{r2}'
    def cond_format(*_):
        vals=ask('Conditional formatting',[('Rule (>, <, >=, <=, =, between)','>'),('Value','0'),('Second value (between)',''),('Color hex','FFC7CE')])
        if not vals:return
        ops={'>':'greaterThan','<':'lessThan','>=':'greaterThanOrEqual','<=':'lessThanOrEqual','=':'equal','between':'between'}
        if vals[0] not in ops:dialog('Use >, <, >=, <=, = or between.');return
        from openpyxl.formatting.rule import CellIsRule
        from openpyxl.styles import PatternFill
        push_undo()
        formula=[vals[1]]+([vals[2]] if vals[0]=='between' and vals[2] else [])
        cells.conditional_formatting.add(range_ref(*sel_range()),
            CellIsRule(operator=ops[vals[0]],formula=formula,fill=PatternFill('solid',fgColor='FF'+vals[3].lstrip('#')[-6:].upper())))
        refresh();grid.queue_draw();changed();status.set_text('Conditional formatting applied to '+range_ref(*sel_range()))
    def data_validation(*_):
        vals=ask('Data validation dropdown',[('Choices (comma separated)','Yes, No')])
        if not vals or not vals[0]:return
        from openpyxl.worksheet.datavalidation import DataValidation
        push_undo()
        dv=DataValidation(type='list',formula1='"'+vals[0].replace('"','')+'"',allow_blank=True,
                          showDropDown=False,showErrorMessage=True,errorTitle='Choose from list',error='Pick a value from the dropdown list.')
        cells.add_data_validation(dv);dv.add(range_ref(*sel_range()))
        changed();status.set_text('Dropdown validation on '+range_ref(*sel_range()))
    def pick_value(*_):
        allowed=validation_list(*selected)
        if not allowed:status.set_text('Selected cell has no dropdown list');return
        d=Gtk.Dialog(title='Choose value',transient_for=win,modal=True)
        d.add_buttons('Cancel',0,'Choose',1)
        combo=Gtk.ComboBoxText()
        for item in allowed:combo.append_text(item)
        combo.set_active(0);d.get_content_area().add(combo);d.show_all()
        if d.run()==1 and combo.get_active_text():edit(*selected,combo.get_active_text())
        d.destroy()
    def pivot_table(*_):
        global cells
        first=heading_row();last,cols=extent()
        if last<=first or cols<2:dialog('Pivot needs headings and data rows.');return
        vals=ask('Pivot summary',[('Group column letter','A'),('Value column letter','B'),('Function (sum/count/average)','sum')])
        if not vals:return
        def colof(x):
            n=0
            for ch in x.upper():
                if ch.isalpha():n=n*26+ord(ch)-64
            return max(1,min(16,n or 1))
        gc,vc=colof(vals[0]),colof(vals[1]);fn=vals[2].lower()
        groups={}
        for r in range(first+1,last+1):
            key=display(cells.cell(r,gc).value)
            try:num=float(display(cells.cell(r,vc).value))
            except (ValueError,TypeError):num=0
            groups.setdefault(key,[]).append(num)
        push_undo()
        title='Pivot'
        n=2
        while title in book.sheetnames:title=f'Pivot {n}';n+=1
        src=cells;cells=book.create_sheet(title)
        cells.cell(1,1).value=str(src.cell(first,gc).value or 'Group')
        cells.cell(1,2).value=f'{fn.title()} of {src.cell(first,vc).value or "value"}'
        for i,(key,nums) in enumerate(sorted(groups.items()),2):
            cells.cell(i,1).value=key
            cells.cell(i,2).value=len(nums) if fn=='count' else (sum(nums)/len(nums) if fn=='average' and nums else sum(nums))
        sync_tabs();refresh();changed();status.set_text('Pivot summary created: '+title)
    def sparkline(*_):
        r1,c1,r2,c2=sel_range()
        vals=[]
        for r in range(r1,r2+1):
            for c in range(c1,c2+1):
                try:vals.append(float(display(cells.cell(r,c).value)))
                except (ValueError,TypeError):pass
        if len(vals)<2:dialog('Select at least two numbers for a sparkline.');return
        target=(r1,c2+1) if c2<16 else (r1,c1)
        spark_data[target]=vals
        grid.queue_draw();changed();status.set_text(f'Sparkline in {get_column_letter(target[1])}{target[0]} ({len(vals)} points)')
    def page_setup(*_):
        current_paper={14:'Oficio',9:'A4',8:'A3',1:'Letter',5:'Legal'}.get(cells.page_setup.paperSize,'Oficio')
        vals=ask('Page setup',[('Orientation (portrait/landscape)',cells.page_setup.orientation or 'portrait'),
                               ('Paper (Oficio/A4/A3/Letter/Legal)',current_paper),
                               ('Margins (Narrow/Normal/Wide)','Narrow' if (cells.page_margins.left or 0.5)<=0.5 else 'Normal'),
                               ('Fit to width (0=off)',str(cells.page_setup.fitToWidth or 0)),
                               ('Print titles row (blank=none)',str(cells.print_title_rows or ''))])
        if not vals:return
        push_undo()
        cells.print_area=range_ref(*sel_range())
        cells.page_setup.orientation='landscape' if vals[0].lower().startswith('land') else 'portrait'
        paper=vals[1].strip().upper()
        cells.page_setup.paperSize={'OFICIO':14,'FOLIO':14,'A4':9,'A3':8,'LETTER':1,'LEGAL':5}.get(paper,14)
        if paper in ('OFICIO','FOLIO'):
            cells.page_setup.paperWidth='216mm';cells.page_setup.paperHeight='340mm'
        else:
            cells.page_setup.paperWidth=None;cells.page_setup.paperHeight=None
        margin={'NARROW':0.5,'NORMAL':0.75,'WIDE':1.0}.get(vals[2].strip().upper(),0.5)
        cells.page_margins.left=cells.page_margins.right=margin
        cells.page_margins.top=cells.page_margins.bottom=margin
        try:fit=int(vals[3])
        except ValueError:fit=0
        cells.page_setup.fitToWidth=fit;cells.sheet_properties.pageSetUpPr.fitToPage=bool(fit)
        cells.print_title_rows=vals[4] or None
        changed();status.set_text('Print area '+cells.print_area+' · '+cells.page_setup.orientation)
    def print_sheet(*_):
        op=Gtk.PrintOperation()
        landscape=(cells.page_setup.orientation=='landscape')
        op.set_default_page_setup(ui.print_page_setup(landscape))
        op.set_print_settings(ui.print_settings())
        op.set_job_name(cells.title)
        rows=[]
        for row in cells.iter_rows(values_only=True):
            vals=['' if v is None else str(v) for v in row]
            if any(vals):rows.append(vals)
        lines=['\t'.join(r).rstrip() for r in rows] or ['']
        per_page=45
        op.set_n_pages(max(1,math.ceil(len(lines)/per_page)))
        def draw(_op,ctx,page_no):
            cr=ctx.get_cairo_context();cr.set_source_rgb(0,0,0);cr.set_font_size(10)
            y=14
            for line in lines[page_no*per_page:(page_no+1)*per_page]:
                cr.move_to(0,y);cr.show_text(line[:160]);y+=14
        op.connect('draw-page',draw)
        try:op.run(Gtk.PrintOperationAction.PRINT_DIALOG,win)
        except GLib.Error as exc:dialog(str(exc))
    def named_range(*_):
        vals=ask('Named range',[('Name','Sales')])
        if not vals or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',vals[0]):dialog('Name must start with a letter or underscore.');return
        from openpyxl.workbook.defined_name import DefinedName
        push_undo()
        ref=f"'{cells.title}'!${get_column_letter(sel_range()[1])}${sel_range()[0]}:${get_column_letter(sel_range()[3])}${sel_range()[2]}"
        book.defined_names[vals[0]]=DefinedName(vals[0],attr_text=ref)
        changed();status.set_text(f'Named range {vals[0]} = {range_ref(*sel_range())}')
    def text_to_columns(*_):
        vals=ask('Text to columns',[('Delimiter (comma, semicolon, tab, space)',',')])
        if not vals:return
        delim={'tab':'\t','space':' '}.get(vals[0].lower(),vals[0][:1] or ',')
        r1,c1,r2,c2=sel_range()
        def work():
            for r in range(r1,r2+1):
                parts=str(cells.cell(r,c1).value or '').split(delim)
                for j,part in enumerate(parts):
                    if c1+j<=16:edit(r,c1+j,part.strip())
        batch(work);status.set_text('Text split into columns')
    def remove_duplicates(*_):
        first=heading_row();last,cols=extent()
        seen=set();keep=[]
        for r in range(first+1,last+1):
            key=tuple(display(cells.cell(r,c).value) for c in range(1,cols+1))
            if key not in seen:seen.add(key);keep.append(key)
        removed=(last-first)-len(keep)
        def work():
            for i,key in enumerate(keep):
                for j,v in enumerate(key,1):edit(first+1+i,j,v)
            for r in range(first+1+len(keep),last+1):
                for c in range(1,cols+1):edit(r,c,'')
        batch(work);status.set_text(f'Removed {removed} duplicate rows')
    for label,fn,group in [('Conditional formatting',cond_format,groups['Data']),
            ('Data validation',data_validation,groups['Data']),('Pick value',pick_value,groups['Data']),
            ('Pivot table',pivot_table,groups['Insert']),('Sparkline',sparkline,groups['Insert']),
            ('Page setup',page_setup,tools),('Print',print_sheet,tools),('Named range',named_range,groups['Formulas']),
            ('Text to columns',text_to_columns,groups['Data']),('Remove duplicates',remove_duplicates,groups['Data'])]:
        button(label,fn,group)
    for name in ['VLOOKUP','HLOOKUP','INDEX','MATCH']:
        btn=Gtk.Button(label=name.title())
        btn.connect('clicked',lambda _,n=name:(field.set_text('='+n+'()'),field.grab_focus(),field.set_position(len(n)+2)))
        groups['Formulas'].add(btn)
    def sheet_keys(_,event):
        key=Gdk.keyval_name(event.keyval) or ''
        ctrl=bool(event.state & Gdk.ModifierType.CONTROL_MASK)
        shift=bool(event.state & Gdk.ModifierType.SHIFT_MASK)
        if ctrl and key.lower()=='z':undo();return True
        if ctrl and key.lower()=='y':redo();return True
        if grid.get_focus_child() is None and not grid.is_focus():return False
        if ctrl and key.lower()=='c':copy_range();return True
        if ctrl and key.lower()=='x':copy_range(True);return True
        if ctrl and key.lower()=='v':paste_range();return True
        if ctrl and key.lower()=='d':fill('down');return True
        if ctrl and key.lower()=='r':fill('right');return True
        if key=='Delete':clear_range();return True
        if shift and key in ('Up','Down','Left','Right'):
            r,c=selected
            r+= {'Up':-1,'Down':1}.get(key,0);c+= {'Left':-1,'Right':1}.get(key,0)
            go_to(max(1,min(100,r)),max(1,min(16,c)),True);grid.queue_draw();return True
        if not shift and key in ('Up','Down','Left','Right','Home','End','Page_Up','Page_Down','Tab','ISO_Left_Tab'):
            extend_selection[0]=False
            if key in ('Up','Down','Left','Right') and grid.get_focus_child() is None:
                # Plain arrows start a fresh selection and step over merged
                # ranges instead of landing on a secondary cell.
                r,c=selected
                r+= {'Up':-1,'Down':1}.get(key,0);c+= {'Left':-1,'Right':1}.get(key,0)
                r,c=max(1,min(100,r)),max(1,min(16,c))
                rng=merged_range(r,c)
                if rng:
                    if merged_range(*selected)==rng:
                        if key=='Right':c=rng[3]+1
                        elif key=='Left':c=rng[1]-1
                        elif key=='Down':r=rng[2]+1
                        else:r=rng[0]-1
                        r,c=max(1,min(100,r)),max(1,min(16,c))
                        rng=merged_range(r,c)
                    if rng:r,c=rng[0],rng[1]
                go_to(r,c);grid.queue_draw();return True
        return False
    win.connect('key-press-event',sheet_keys)
    def grid_press(_,event):
        if event.button!=1:return False
        pos=grid.get_path_at_pos(int(event.x),int(event.y))
        if pos and pos[1]:
            col=grid.get_columns().index(pos[1])
            row=pos[0].get_indices()[0]+1
            if col:
                rng=merged_range(row,col)
                if event.type==Gdk.EventType.DOUBLE_BUTTON_PRESS and rng and (row,col)!=(rng[0],rng[1]):
                    # Double-clicking any part of a merged cell edits its
                    # top-left cell.
                    dragging[0]=False;extend_selection[0]=False
                    grid.grab_focus()
                    grid.set_cursor(Gtk.TreePath.new_from_indices([rng[0]-1]),grid.get_columns()[rng[1]],True)
                    display_cell(rng[0],rng[1])
                    return True
                if event.state & Gdk.ModifierType.SHIFT_MASK:
                    extend_selection[0]=True
                else:
                    anchor[:]=[row,col];extend_selection[0]=False
                dragging[0]=True
        return False
    grid.connect('button-press-event',grid_press)
    def grid_release(_,event):
        if event.button==1:dragging[0]=False
        return False
    def grid_motion(_,event):
        # Dragging grows the selection from anchor to the cell under the
        # pointer; cursor() keeps the anchor while dragging is set.
        if not dragging[0] or not (event.state & Gdk.ModifierType.BUTTON1_MASK):return False
        pos=grid.get_path_at_pos(int(event.x),int(event.y))
        if pos and pos[1]:
            col=grid.get_columns().index(pos[1]);row=pos[0].get_indices()[0]+1
            if col and [row,col]!=selected:
                go_to(row,col,True);grid.queue_draw()
                return True
        return False
    grid.add_events(Gdk.EventMask.BUTTON_RELEASE_MASK|Gdk.EventMask.POINTER_MOTION_MASK)
    grid.connect('button-release-event',grid_release)
    grid.connect('motion-notify-event',grid_motion)
    def export(path):
        book.active=book.sheetnames.index(cells.title)
        book.save(path)
    def read(path):
        global book,cells
        if str(path).lower().endswith('.csv'):
            import csv
            book=Workbook();cells=book.active;oficio_setup(cells)
            with open(path,newline='') as f:
                for r,row in enumerate(csv.reader(f),1):
                    for c,v in enumerate(row,1):
                        try:cells.cell(r,c).value=float(v)
                        except ValueError:cells.cell(r,c).value=v or None
            sync_tabs();refresh();return
        book=load_workbook(path)
        cells=book.active
        sync_tabs()
    def show_sheet_versions(*_):
        path=SHEET_STATE.get('path')
        versions=list_versions('sheets',path) if path else []
        dlg=Gtk.Dialog(title='Version history',transient_for=win,modal=True)
        dlg.set_default_size(ref_px(620),ref_px(440))
        dlg.add_buttons('Close',0)
        body=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=ref_px(8),border_width=ref_px(16))
        dlg.get_content_area().add(body)
        if not path:
            body.add(Gtk.Label(label='Save the workbook once to start version history.',xalign=0))
            dlg.show_all();dlg.run();dlg.destroy();return
        if not versions:
            body.add(Gtk.Label(label='No saved versions yet.',xalign=0))
            dlg.show_all();dlg.run();dlg.destroy();return
        body.add(Gtk.Label(label=Path(path).name+'   ·   '+str(len(versions))+' saved version(s)',xalign=0,name='muted'))
        store=Gtk.ListStore(str,str)
        for version in versions:
            store.append([version.name,time.strftime('%Y-%m-%d %H:%M:%S',time.localtime(version.stat().st_mtime))])
        tree=Gtk.TreeView(model=store)
        tree.append_column(Gtk.TreeViewColumn('Version',Gtk.CellRendererText(),text=0))
        tree.append_column(Gtk.TreeViewColumn('Saved',Gtk.CellRendererText(),text=1))
        sc=Gtk.ScrolledWindow();sc.set_vexpand(True);sc.add(tree);body.add(sc)
        btns=Gtk.Box(spacing=ref_px(8))
        restore_btn=Gtk.Button(label='Restore version');restore_btn.set_sensitive(False)
        def sel_changed(selection):
            model,it=selection.get_selected()
            restore_btn.set_sensitive(it is not None)
        tree.get_selection().connect('changed',sel_changed)
        def restore_selected(*_):
            model,it=tree.get_selection().get_selected()
            if it is None:return
            version=version_dir('sheets',path)/model[it][0]
            if not version.is_file():return
            if dialog('Replace the current workbook with '+model[it][0]+'?',Gtk.ButtonsType.YES_NO)!=Gtk.ResponseType.YES:return
            try:
                push_undo()
                saved_path=SHEET_STATE.get('path')
                read(version)
                SHEET_STATE['path']=saved_path
                sync_tabs();refresh();changed();grid.queue_draw()
                status.set_text('Restored version   ·   '+model[it][0])
                dlg.destroy()
            except Exception as exc:
                dialog(str(exc))
        tree.connect('row-activated',lambda *_:restore_selected())
        restore_btn.connect('clicked',restore_selected)
        btns.pack_end(restore_btn,False,False,0)
        body.add(btns)
        dlg.show_all();dlg.run();dlg.destroy()
    button('Version history',show_sheet_versions,tools,'document-open-recent')
    sync_tabs()
    status.set_text('')
# --- Local AI (offline, halka): summary / suggestions / insights ---
def _ai_text():
    if sheet:
        vals=[]
        for row in cells.iter_rows(min_row=1,max_row=200,max_col=16):
            for cell in row:
                if isinstance(cell.value,(int,float)):vals.append(cell.value)
        return vals
    sel=buf.get_selection_bounds()
    if sel:return buf.get_text(sel[0],sel[1],True)
    return buf.get_text(buf.get_start_iter(),buf.get_end_iter(),True)
def _ai_insert(text):
    if sheet:
        status.set_text('AI result copy ho gaya — cell mein paste kar dein')
        cb=Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD);cb.set_text(text,-1);cb.store()
    else:
        buf.insert_at_cursor('\n'+text+'\n');changed()
def _ai_run(_b=None):
    import localai
    localai.learn('app:'+kind)
    data=_ai_text()
    sections=localai.analyze_numbers(data) if sheet else localai.analyze_text(data)
    localai.show_panel(win,'Sadique Local AI — '+kind,sections,_ai_insert)
def _ai_clean(_b=None):
    import localai
    if sheet:
        _ai_run();return
    if dialog('Clean text formatting hata dega. Undo (Ctrl+Z) se wapas '
              'aa sakta hai. Kar dein?',Gtk.ButtonsType.YES_NO)!=Gtk.ResponseType.YES:
        return
    cleaned=localai.clean_text(buf.get_text(buf.get_start_iter(),buf.get_end_iter(),True))
    buf.begin_user_action()
    buf.delete(buf.get_start_iter(),buf.get_end_iter())
    buf.insert(buf.get_start_iter(),cleaned)
    buf.end_user_action()
    changed();status.set_text('Local AI: text saaf ho gaya (Ctrl+Z undo)')
button('✦ AI Summary',_ai_run,groups['AI'])
button('Clean text' if not sheet else 'AI Numbers',_ai_clean,groups['AI'])
_ai_note=Gtk.Label(label='Offline · On-device · Data bahar nahi jata',valign=Gtk.Align.CENTER)
groups['AI'].pack_start(_ai_note,False,False,ref_px(8))

def office_close(*_):
    if not dirty:return False
    return dialog('Discard unsaved changes?',Gtk.ButtonsType.YES_NO)!=Gtk.ResponseType.YES
win.connect('delete-event',office_close)
win.connect('destroy',Gtk.main_quit)
win.show_all()
activate_tab('Home')
if len(sys.argv)>2:load(sys.argv[2])
Gtk.main()
