"""Capture the guest display from QEMU. No desktop mockups or overlays."""
import json, socket, subprocess, time, os, re, difflib
from PIL import Image, ImageOps, ImageDraw

s=socket.socket(socket.AF_UNIX)
for _ in range(100):
    try:
        s.connect("test.sock")
        break
    except (FileNotFoundError,ConnectionRefusedError):
        time.sleep(.1)
stream=s.makefile('rwb',buffering=0)
assert 'QMP' in json.loads(stream.readline())
def cmd(name, **kwargs):
    stream.write((json.dumps(dict(execute=name,arguments=kwargs))+'\n').encode())
    while True:
        data=json.loads(stream.readline())
        if 'error' in data:
            raise RuntimeError(data)
        if 'return' in data:
            return data['return']
cmd('qmp_capabilities')
def events(*args):
    cmd('input-send-event',events=list(args))
cursor=[.5,.5]
def move(x,y):
    cursor[0],cursor[1]=x,y
    events(*[dict(type='abs',data=dict(axis=k,value=int(32767*v))) for k,v in [('x',x),('y',y)]])
def mouse(down):
    events(dict(type='btn',data=dict(button='left',down=down)))
def close():
    cmd('send-key',keys=[dict(type='qcode',data=k) for k in ['alt','f4']])
import sys, threading
mode=sys.argv[1]
dual=mode=='dual'
started=time.monotonic()
with open('timings.txt','a') as report:
    kvm=cmd('query-kvm')['enabled']
    print(mode,'KVM' if kvm else 'TCG',file=report)
def mark(label,base=None):
    now=time.monotonic()
    line=f'{mode}  {label}  {now-(started if base is None else base):.2f} s'
    with open('timings.txt','a') as f:print(line,file=f)
    print(line,flush=True)

fps=10
encoder=None if dual else subprocess.Popen(['ffmpeg','-loglevel','error','-y','-use_wallclock_as_timestamps','1','-f','rawvideo','-pix_fmt','rgb24','-s','1280x720','-framerate',str(fps),'-i','-','-an','-fps_mode','vfr','-c:v','libx264','-preset','ultrafast','-threads','2','-crf','19','-pix_fmt','yuv420p',mode+'.mp4'],stdin=subprocess.PIPE)
def key(*names):
    cmd('send-key',keys=[dict(type='qcode',data=n) for n in names],**{'hold-time':55})
    record(.16)
def type_text(value):
    for ch in value:
        if ch.isupper():key('shift',ch.lower())
        else:key({' ':'spc','/':'slash'}.get(ch,ch))
capture='/dev/shm/sadique-'+str(os.getpid())+'.ppm' if os.path.isdir('/dev/shm') else 'frame.ppm'
def shot(name=None):
    cmd('screendump',filename=os.path.abspath(capture))
    with Image.open(capture) as raw:
        frame=raw.convert('RGB')
    if name:frame.save(name+'.png')
    return frame
splash_frame=None
booted=False
boot_frames=set()
def capture_boot(frame):
    global splash_frame
    if mode=='dual':return
    w,h=frame.size
    if w<1024 or h<720:return
    # Detect the native GRUB selection band or the Plymouth wordmark.
    if 'menu' not in boot_frames:
        r,g,b=frame.getpixel((int(w*.58),int(h*.46)))
        if r<65 and g>96 and b>145:
            frame.save(mode+'-menu.png')
            boot_frames.add('menu')
    if frame.getpixel((w//5,h//2))[2]<43:
        brand=frame.crop((w*3//8,round(.59*h),w*5//8,round(.70*h))).convert('L')
        if sum(brand.histogram()[180:])>300:
            if 'splash' not in boot_frames:
                frame.save(mode+'-initial-splash.png')
                boot_frames.add('splash')
            # Keep the last real splash before the greeter or desktop takes over.
            splash_frame=frame
def record(seconds):
    if dual:time.sleep(seconds);return
    stop=time.monotonic()+seconds
    while time.monotonic()<stop:
        before=time.monotonic()
        original=shot()
        if not booted:capture_boot(original)
        frame=ImageOps.pad(original,(1280,720),method=Image.Resampling.BILINEAR)
        # QEMU screendump has no hardware cursor; draw it so hover is reviewable.
        cx,cy=int(cursor[0]*1280),int(cursor[1]*720)
        ImageDraw.Draw(frame).polygon([(cx,cy),(cx,cy+22),(cx+6,cy+16),(cx+10,cy+26),(cx+14,cy+24),(cx+10,cy+14),(cx+18,cy+14)],fill='white',outline='black')
        encoder.stdin.write(frame.tobytes())
        time.sleep(max(0,1/fps-(time.monotonic()-before)))
def ocr(name):
    shot(name)
    return subprocess.check_output(['tesseract',name+'.png','stdout','--psm','11'],text=True,stderr=subprocess.DEVNULL,env=dict(os.environ,OMP_THREAD_LIMIT='1')).lower()
def files_visible(im):
    # Six different folder tiles plus their labels provide a more specific
    # precondition for the independent title and label OCR check.
    w,h=im.size
    region=im.crop((w//4,h//5,9*w//10,9*h//20)).resize((300,74))
    kinds=set()
    for r,g,b in region.getdata():
        if r>205 and 110<g<233 and b<95:kinds.add('documents')
        if r<60 and g>120 and b>215:kinds.add('downloads')
        if r>160 and g<140 and b>200:kinds.add('pictures')
        if r<85 and g>155 and b>145 and b<g+18:kinds.add('music')
        if 110<r<185 and g<90 and b>208:kinds.add('video')
        if r<72 and g>160 and b<g-23:kinds.add('projects')
    return len(kinds)==6 and sum(region.convert('L').histogram()[170:])>420


def click(x,y):
    move(x,y);record(.35);mouse(True);record(.18);mouse(False);record(.6)
def ocr_words(name):
    frame=shot(name);w,h=frame.size
    out=subprocess.check_output(['tesseract',name+'.png','stdout','--psm','11','tsv'],text=True,stderr=subprocess.DEVNULL,env=dict(os.environ,OMP_THREAD_LIMIT='1'))
    words=[]
    for line in out.splitlines()[1:]:
        f=line.split('\t')
        if len(f)>=12 and f[11].strip():
            try:words.append((f[11].strip().lower(),int(f[6])/w,int(f[7])/h,int(f[8])/w,int(f[9])/h))
            except ValueError:pass
    return words
def click_text(name,terms,dx=0,dy=0,fallback=None,region=None,anchor='center'):
    # OCR block order is not screen order: 'installation' also appears in the
    # heading, the typed INSTALL text and the status line, so hits[-1] can
    # click the entry instead of the button. Filter by region and take the
    # lowest hit, which is the button in the bottom nav row.
    for _attempt in range(2):
        words=ocr_words(name)
        for term in terms:
            hits=[w for w in words if term in w[0]]
            if region:
                hits=[w for w in hits if region[0]<=w[1]+w[3]/2<=region[2] and region[1]<=w[2]+w[4]/2<=region[3]]
            if hits:
                _,x,y,ww,hh=max(hits,key=lambda w:w[2])
                px=x+dx if anchor=='left' else x+ww/2+dx
                click(min(.99,max(.01,px)),min(.99,max(.01,y+hh/2+dy)))
                return True
        record(.8)
    if fallback:click(*fallback)
    return False
def checkbox_ticked(point):
    # The unchecked box is dark navy; a ticked Gtk check fills cyan with a
    # white tick, so bright pixels inside the box prove the state. This
    # stops blind retries from toggling a ticked box back off. Count
    # cyan only (r<170): white label text also passes a plain bright
    # test, and at the old x=.379 point the wide window caught the
    # 'Confirm:' text, faking a tick (196 bright) so Confirm was
    # never clicked. Measured on the dual frames at the real box
    # centre x=728/1920=.379: ticked 278 cyan, unticked/focus 56/0.
    # Build 96: the column had drifted to x=672 (.35), 56px left
    # of the real box (720-739) in BOTH layouts, so every click
    # landed on empty card and the verify window never saw the box.
    frame=shot('review-backed-up');w,h=frame.size
    cx,cy=int(point[0]*w),int(point[1]*h)
    # Build 92 dual: Backup ticked, Confirm unticked in the final
    # frame. The OCR label centre can sit ~20px off the box centre,
    # so the old +-12px window missed a real tick and the next retry
    # toggled it back off. Scan a taller strip and group cyan rows
    # into clusters: a ticked box is one ~20px cluster of >140 cyan
    # pixels. Accept only a cluster centred within 24px of the
    # derived point, so the neighbouring box 48px away (Backup above
    # Confirm) can never fake this box's tick.
    rows=[]
    for yy in range(max(0,cy-55),min(h,cy+55)):
        rows.append((yy,sum(1 for xx in range(max(0,cx-16),min(w,cx+16))
                            if (lambda p:p[0]<170 and p[1]>170 and p[2]>190)(frame.getpixel((xx,yy))))))
    cluster=[]
    for yy,count in rows+[(None,0)]:
        if count>=3:
            cluster.append((yy,count))
        elif cluster:
            total=sum(c for _,c in cluster)
            centre=sum(y*c for y,c in cluster)/total
            if total>140 and abs(centre-cy)<=24:return centre/h
            cluster=[]
    return False
def tick_checkbox(label,words,term,offset,fallback,mnemonic,region,min_y=0,expected_y=None):
    # State machine, not a single OCR coordinate. Build 95 dual:
    # OCR found 'backed' with label centre y=.594, inside the old
    # .06 tolerance of the dual fallback .621, so the derived point
    # overrode the measured fallback and every click/verify sat
    # 30px above the real box; the tick never verified. The review
    # card has exactly two known layouts (backup 641 live / 671
    # dual, confirm +48), so enumerate BOTH candidate rows plus the
    # OCR-derived point, and before every toggle action check every
    # candidate for an existing tick. A landed tick is therefore
    # detected wherever it is and can never be toggled back off,
    # and a click is only ever sent to a row proven unticked.
    hits=sorted((w for w in words if term in w[0] and region[0]<w[1]<region[2] and region[1]<w[2]<region[3] and w[2]>min_y),key=lambda w:(w[2],w[1]))
    column=fallback[0]
    rows=[fallback[1]]
    # The other layout's row: live and dual differ by exactly 30px.
    rows.append(fallback[1]+(30/1080 if fallback[1]<.61 else -30/1080))
    if expected_y:rows.insert(0,expected_y)
    label_point=None
    if hits:
        # Never derive the column from OCR: 'backed' sits mid-label,
        # so hits[0][1]-offset lands ~56px left of the real box
        # centre x=728/1920=.379 (measured live and dual frames).
        # The measured fallback column is authoritative; OCR only
        # contributes a candidate row and the label click point.
        y=hits[0][2]+hits[0][4]/2
        rows.append(y)
        label_point=(hits[0][1]+hits[0][3]/2,y)
    # De-duplicate rows closer than 12px, keep order.
    uniq=[]
    for y in rows:
        if all(abs(y-u)>12/1080 for u in uniq):uniq.append(y)
    def ticked_centre():
        for y in uniq:
            centre=checkbox_ticked((column,y))
            if centre:return centre
        return False
    # Mnemonic first: Alt+B / Alt+C are layout-independent. Then
    # click each candidate row in turn, then the label text (a Gtk
    # check toggles from its label too), then mnemonic again.
    # Every action is preceded by a full candidate scan.
    # Confirm (expected_y set) must never click the other-layout
    # row: at 689 in the dual layout that point sits on the Backup
    # widget's lower edge and could toggle Backup back off. It
    # still scans both rows for an existing tick.
    click_rows=[expected_y] if expected_y else uniq
    actions=[('mnemonic',None)]
    actions+=[('click',(column,y)) for y in click_rows]
    if label_point:actions.append(('click',label_point))
    actions+=[('mnemonic',None)]
    actions+=[('click',(column,y)) for y in click_rows]
    if label_point:actions.append(('click',label_point))
    for action,target in actions:
        centre=ticked_centre()
        if centre:return (column,centre)
        if action=='mnemonic':key('alt',mnemonic)
        else:click(*target)
        record(1.2)
    centre=ticked_centre()
    if not centre:
        raise RuntimeError(label+' checkbox did not tick at '+str((column,uniq))+' words='+str(words)[:440])
    return (column,centre)

def _norm_text(value):
    # OCR on the QEMU framebuffer mangles punctuation and a few glyphs
    # (0/O, 1/l, 5/S). Normalize both sides the same way before matching
    # so a visible installer screen is not missed on an exact phrase.
    value=value.lower().translate(str.maketrans({'0':'o','1':'l','5':'s','|':'l'}))
    return re.sub(r'[^a-z0-9/]+',' ',value).strip()
def _phrase_matches(result,term):
    text,phrase=_norm_text(result),_norm_text(term)
    if not phrase:return False
    if phrase in text:return True
    # OCR often joins or splits words ('back up' -> 'backup').
    if phrase.replace(' ','') in text.replace(' ',''):return True
    wanted,seen=phrase.split(),text.split()
    if len(wanted)==1:return wanted[0] in seen
    # Multi-word phrases: every significant word must have an exact or
    # near OCR token somewhere on screen, in any order. This tolerates
    # line breaks and one misread letter per word without matching a
    # lone generic word such as 'next' against 'text'.
    return all(any(word==token or difflib.SequenceMatcher(None,word,token).ratio()>=0.82 for token in seen) for word in wanted if len(word)>2)
def dual_plan_visible(frame):
    # Pixel proof from the build 84 dual frame, independent of OCR:
    # the preselected Linux row is a wide cyan band and the 'Add Windows
    # Boot Manager' box is ticked cyan. OCR alone failed that build
    # with both plainly on screen. Blank-disk/review frames score ~0.
    w,h=frame.size
    band=sum(1 for y in range(int(h*.405),int(h*.44)) for x in range(int(w*.39),int(w*.88))
             if (lambda p:p[0]<90 and p[1]>100 and p[2]>140)(frame.getpixel((x,y))))
    tick=sum(1 for y in range(int(h*.577),int(h*.599)) for x in range(int(w*.463),int(w*.487))
             if (lambda p:p[1]>170 and p[2]>190)(frame.getpixel((x,y))))
    return band>8000 and tick>140
def root_size_20gb(frame):
    # Pixel proof from the build 86 size-selected frame, independent of
    # OCR: _norm_text turns '0' into 'o', so the old literal '20 gb'
    # check could never match the normalized text and failed with
    # 20 GB plainly on screen. Unticked Use-all box is dark (0 bright
    # pixels, ticked 278) and the filled slider track ends at
    # x=1272/1920=.663 for 20 GB against .757 for All space.
    return not use_all_ticked(frame) and .64<slider_filled(frame)<.685
def use_all_ticked(frame):
    w,h=frame.size
    bright=sum(1 for y in range(int(h*.554),int(h*.577)) for x in range(int(w*.435),int(w*.448))
               if (lambda p:p[1]>170 and p[2]>190)(frame.getpixel((x,y))))
    return bright>=40
def slider_filled(frame):
    w,h=frame.size
    y=int(h*.565)
    filled=[x/w for x in range(int(w*.53),int(w*.82))
            if (lambda p:p[0]<130 and p[1]>140 and p[2]>170)(frame.getpixel((x,y)))]
    return max(filled) if filled else 0
def wait_text(name,terms,timeout):
    end=time.monotonic()+timeout
    result=""
    while time.monotonic()<end:
        record(4 if name=="result" else 1.5)
        if name=='files' and not files_visible(shot()):continue
        result=ocr(name)
        # The drive heading can be missed by OCR on the UEFI framebuffer.
        # Require both the editor control and a matching VM disk card.
        if name=='installer' and _phrase_matches(result,'manual partitioning'):
            card='windows dual boot' if dual else 'blank disk'
            if _phrase_matches(result,card) and ('/dev/vda' in result or 'vda' in _norm_text(result).split()):return
        if any(_phrase_matches(result,s) for s in terms):return
        if _phrase_matches(result,"installation failed"):raise RuntimeError(result)
        if name=="result" and _phrase_matches(result,"installation") and _phrase_matches(result,"failed"):raise RuntimeError(result[:450])
    raise RuntimeError(name+' timed out: '+result[:400])
def desktop():
    global booted
    for _ in range(100 if kvm else 320):
        record(1.5)
        im=shot(mode+'-desktop')
        w,h=im.size
        if w<1024:continue
        region=im.crop((0,0,w//3,h//3)).convert('RGB')
        r,g,b=im.getpixel((w//8,h//2))
        dock_band=im.crop((w//5,9*h//10,4*w//5,h))
        dock_glow=sum(1 for r,g,b in dock_band.getdata() if b>120 and g>80 and r<120)
        if (sum(r>205 and g>120 and b<110 for r,g,b in im.crop((w//4,h*7//8,w*3//4,h)).getdata())>80 and b>r+12 and b>=22 and sum(region.convert('L').histogram()[200:])>600 and sum(im.crop((w//4,h*7//8,w*3//4,h)).convert('L').histogram()[185:])>400) or (dock_glow>2500 and sum(region.convert('L').histogram()[200:])>600):
            booted=True
            mark("desktop visible")
            record(2)
            return
    raise RuntimeError('No desktop detected')
def _frame_diff(a,b,box=None):
    """Mean absolute difference and changed-pixel fraction (0..255)."""
    if box:
        w,h=a.size
        crop=(int(w*box[0]),int(h*box[1]),int(w*box[2]),int(h*box[3]))
        a,b=a.crop(crop),b.crop(crop)
    a=a.convert('L').resize((240,135))
    b=b.convert('L').resize((240,135))
    values=[abs(x-y) for x,y in zip(a.getdata(),b.getdata())]
    return sum(values)/len(values),sum(v>28 for v in values)/len(values)
dock_reference=[None]
def _dock_diff(frame):
    if dock_reference[0] is None:
        return 999,1.0
    return _frame_diff(dock_reference[0],frame,(.32,.865,.68,.99))
def _ocr_crop(name,box=(.48,.38,1,1)):
    frame=shot(name);w,h=frame.size
    crop=frame.crop((int(w*box[0]),int(h*box[1]),int(w*box[2]),int(h*box[3])))
    crop=crop.resize((crop.width*2,crop.height*2))
    crop.save(name+'-ocr.png')
    return subprocess.check_output(['tesseract',name+'-ocr.png','stdout','--psm','11'],text=True,stderr=subprocess.DEVNULL,env=dict(os.environ,OMP_THREAD_LIMIT='1')).lower()
def _assert_terms(label,result,terms,minimum=2):
    hits=[term for term in terms if _phrase_matches(result,term)]
    print(label,'OCR hits',hits,flush=True)
    if len(hits)<minimum:
        raise RuntimeError(label+' popup content missing; hits='+str(hits)+' OCR='+result[:500])
    return hits
def tray_popup_tour():
    """Click the real dock Wi-Fi and Volume buttons and prove popup content."""
    mark('dock tray popups')
    live=mode=='live'
    # Measured live frame: the EN indicator widened the dock, tray
    # centres are wifi x=1365/1920=.711, volume 1433=.746. The old
    # .687 point sat on the divider and the -.018 retry clicked the
    # Settings gear, opening Settings over the popup. Installed has
    # no Install icon, so the tray sits ~.023 left of live.
    points={'wifi':(.711,.917) if live else (.688,.917),
            'volume':(.746,.917) if live else (.720,.917)}
    checks={
        'wifi':(['wi-fi','connected','available wi-fi','bluetooth','no networks found','not connected'],2),
        'volume':(['volume','mute','unmute'],2),
    }
    for name in ('wifi','volume'):
        terms,minimum=checks[name]
        result=''
        # Retry offsets stay inside the tray button (~64px wide);
        # a wider step reaches the neighbouring app icon.
        # Build 93 frame: Wi-Fi button ringed but popup closed. Esc
        # does not close this popup, so Esc+retry click toggled an
        # open popup shut. Poll OCR after one click; only click an
        # offset after polling proves nothing opened.
        for attempt,dx in enumerate((0,-.008,.008)):
            click(points[name][0]+dx,points[name][1])
            hits=[]
            for _ in range(8):
                record(1.1)
                result=_ocr_crop('tour-'+name+'-popup')
                hits=[term for term in terms if _phrase_matches(result,term)]
                if len(hits)>=minimum:break
            if len(hits)>=minimum:
                break
        else:
            raise RuntimeError(name+' tray popup did not open with expected content: '+result[:500])
        _assert_terms(name,result,terms,minimum)
        key('esc');record(.9)
        closed=_ocr_crop('tour-'+name+'-popup-closed')
        if any(term in closed for term in ('available wi-fi','no networks found','mute')):
            click(*points[name]);record(.9)
            closed=_ocr_crop('tour-'+name+'-popup-closed')
        remaining=[term for term in terms if _phrase_matches(closed,term)]
        # The desktop clock/dock cannot contain these popup-only phrases.
        if name=='wifi' and any(term in remaining for term in ('available wi-fi','no networks found')):
            raise RuntimeError('Wi-Fi popup did not close: '+closed[:400])
        if name=='volume' and 'mute' in remaining:
            raise RuntimeError('Volume popup did not close: '+closed[:400])
        print(name,'popup opened, content verified, closed',flush=True)
def dock_closed_hover_tour():
    """Band Files icon par thumbnail nahi, Roman Urdu popup aana chahiye."""
    mark('dock closed hover popup')
    x=.323 if mode=='live' else .294
    result=''
    for dx in (0,-.01,.01):
        move(x+dx,.917);record(1.2)
        result=_ocr_crop('tour-dock-closed-popup',(.05,.55,.62,.94))
        if any(_phrase_matches(result,t) for t in ('files','folders','files aur folders')):break
    _assert_terms('dock closed hover',result,['files','folders','files aur folders'],1)
    move(.5,.45);record(.8)

def cursor_sweep():
    # Hover every dock icon at its measured centre (1920x1080 frame:
    # icons at y=990/1080=.917, x centres below), pausing on each so
    # magnification/glow is unmistakable on video. The old sweep ran at
    # y=.965 along the dock's bottom edge, below the icons.
    mark('dock hover sweep')
    centres=[.219,.271,.323,.375,.427,.479,.531,.583,.635]
    x=.5
    for pause,order in ((.55,centres),(.3,list(reversed(centres)))):
        for target in order:
            for i in range(1,7):
                move(x+(target-x)*i/6,.917)
                record(.06)
            x=target
            record(pause)
    move(.5,.45)
    record(.8)
def tour_app(shortcut,name,escape=False):
    mark('tour '+name)
    move(.5,.42);record(.3)
    key('ctrl','alt',shortcut)
    record(2.4)
    normal=shot('tour-'+name)
    if escape:
        key('esc')
    else:
        # Maximize stacking proof, not just a bigger window:
        # 1) frame must really change, 2) bottom dock crop must stop
        # matching the desktop dock reference (dock below/hidden),
        # 3) bottom-edge hover must reveal it, 4) moving away hides it.
        # Alt+F10 acts on the focused window; if focus was still
        # settling after launch the keypress is lost (build 94
        # Files maximized frame duplicated normal, diff 0.05/0).
        # Retry focus+Alt+F10 up to 3 times, but only while the
        # frame proves nothing maximized yet, so a retry can never
        # toggle a maximized window back down.
        mean,changed=0,0
        for attempt in range(3):
            move(.5,.35);record(.4)
            if attempt:click(.5,.083);record(.6)
            key('alt','f10')
            record(2.2)
            maximized=shot('tour-'+name+'-maximized')
            mean,changed=_frame_diff(normal,maximized)
            if mean>=3 and changed>=.05:break
        dock_mean,dock_changed=_dock_diff(maximized)
        print(name,'maximize diff',round(mean,2),round(changed,3),
              'dock diff',round(dock_mean,2),round(dock_changed,3),flush=True)
        if mean<3 or changed<.05:
            raise RuntimeError(name+' maximized frame did not change: '+str((mean,changed)))
        if dock_mean<16 or dock_changed<.14:
            raise RuntimeError(name+' dock still on top of maximized app: '+str((dock_mean,dock_changed)))
        move(.5,.995)
        for _ in range(4):
            record(1.0)
            revealed=shot('tour-'+name+'-dock-reveal')
            reveal_mean,reveal_changed=_dock_diff(revealed)
            if reveal_mean<=22 and reveal_changed<=.42:break
        print(name,'dock reveal diff',round(reveal_mean,2),round(reveal_changed,3),flush=True)
        if reveal_mean>22 or reveal_changed>.42:
            raise RuntimeError(name+' dock did not reveal over maximized app: '+str((reveal_mean,reveal_changed)))
        move(.5,.35)
        for _ in range(4):
            record(1.0)
            hidden=shot('tour-'+name+'-dock-hidden-again')
            hidden_mean,hidden_changed=_dock_diff(hidden)
            if hidden_mean>=16 and hidden_changed>=.14:break
        if hidden_mean<16 or hidden_changed<.14:
            raise RuntimeError(name+' dock did not hide again: '+str((hidden_mean,hidden_changed)))
        key('alt','f10')  # restore
        record(.9)
        close()
    record(.9)
def show_desktop_tour():
    """Bottom-right corner: hover peek, leave restore, click minimize/restore."""
    mark('show desktop corner')
    key('ctrl','alt','f');record(2.2)
    key('ctrl','alt','w');record(2.4)
    before=shot('tour-show-desktop-before')
    move(.998,.998)
    for _ in range(4):
        record(1.0)
        peek=shot('tour-show-desktop-peek')
        mean,changed=_frame_diff(before,peek,(.08,.08,.92,.82))
        if mean>=8 and changed>=.08:break
    print('show desktop peek diff',round(mean,2),round(changed,3),flush=True)
    if mean<8 or changed<.08:
        raise RuntimeError('show desktop peek did not reveal desktop')
    move(.5,.4)
    for _ in range(4):
        record(1.0)
        restored=shot('tour-show-desktop-peek-restored')
        _m,_c=_frame_diff(peek,restored,(.08,.08,.92,.82))
        if _m>=8 and _c>=.08:break
    # Build 92 frames: peek revealed the desktop and leaving the
    # corner restored the windows, but Writer came back on top of
    # Files, so restored-vs-before diff was huge (127/0.70) and the
    # old exact-match check failed a working peek. Restacking is
    # not a failure: prove the windows are back by restored-vs-peek
    # changing as much as before-vs-peek did.
    mean,changed=_frame_diff(peek,restored,(.08,.08,.92,.82))
    print('show desktop peek restore diff',round(mean,2),round(changed,3),flush=True)
    if mean<8 or changed<.08:
        raise RuntimeError('show desktop peek did not restore windows')
    click(.998,.998);record(1.2)
    minimized=shot('tour-show-desktop-minimized')
    dock_mean,dock_changed=_dock_diff(minimized)
    print('show desktop minimized dock diff',round(dock_mean,2),round(dock_changed,3),flush=True)
    if dock_mean>24 or dock_changed>.45:
        raise RuntimeError('dock not visible after show desktop click')
    click(.998,.998);record(1.4)
    shot('tour-show-desktop-restored')
    close();record(.9);close();record(.9)

def full_tour():
    dock_reference[0]=shot('tour-desktop-dock-reference')
    cursor_sweep()
    dock_closed_hover_tour()
    tour_app('m','launcher',escape=True)
    tour_app('c','control-center',escape=True)
    tray_popup_tour()
    show_desktop_tour()
    for shortcut,name in [('f','files'),('w','writer'),('x','sheets'),('v','player'),('s','settings'),('a','store'),('t','tasks')]:
        tour_app(shortcut,name)
    tour_app('p','power',escape=True)
cmd('cont')
try:
    if mode in ('live','dual'):
        desktop()
        if not dual:
            full_tour()
        # Ctrl+Alt+I can be swallowed while the shell is still settling
        # (build 82 dual: desktop OCR only, installer never opened).
        # Retry the shortcut until the actual disk page is on screen;
        # generic words like 'next'/'review' also match the desktop.
        for attempt in range(3):
            key('ctrl','alt','i')
            try:
                wait_text('installer',['choose a drive','mount point','filesystem','click a partition'],35)
                break
            except RuntimeError:
                if attempt==2:raise
                record(2)
        mark('installer ready')
        record(2)
        if dual:
            # The dual plan is proven by any of these on screen, matched
            # fuzzily: raw substrings missed OCR misreads of the table
            # ('dua1 boot', 'vda3' split, 'linux partitlon') and failed
            # build 80 with the plan visibly selected. 'Add Windows Boot
            # Manager' only appears when a dual variant exists, so it is
            # as strong as the old card text. Retry a few frames in case
            # the table is still painting; never press Down again here,
            # that would move the table selection off the Linux row.
            result=''
            for attempt in range(12):
                if dual_plan_visible(shot('chosen')):break
                result=ocr('chosen')
                if _phrase_matches(result,'no eligible'):break
                if any(_phrase_matches(result,s) for s in ('dual boot','linux partition','add windows boot manager','windows boot manager','linux root')):break
                if 'vda3' in _norm_text(result).replace(' ',''):break
                # Installer preselects the dual plan; if selection drifted,
                # click the Linux row at its measured centre. Never Down:
                # that can move selection onto the swap/free rows.
                if attempt in (2,6):click(.46,.421)
                record(1.5)
            else:
                raise RuntimeError('No Windows plan: '+result[:450])
            if _phrase_matches(result,'no eligible') and not dual_plan_visible(shot('chosen')):
                raise RuntimeError('No Windows plan: '+result[:450])
            shot('swap-selected')
            key('alt','n')
        else:
            # Manual check expects a 20000 MB root with free space left
            # (check-disk.sh); the slider defaults to Use all space,
            # which made a 49276895-sector root and failed that assert.
            # Untick Use all space (measured box centre .441,.565),
            # focus the slider thumb, then Home+Right x4 sets exactly
            # 20 GB (range starts at 16, installer writes gb*1000 MB,
            # the 20000 MB check-disk.sh expects) without typing.
            # Build 86 frame showed Use-all unticked and 20 GB set, yet
            # the old literal OCR check failed: _norm_text maps 0->o.
            # Prove it by pixels, retrying the whole gesture; only
            # re-click Use-all while it is still ticked so a retry can
            # never toggle it back on.
            result=''
            for attempt in range(5):
                if use_all_ticked(shot()):
                    click(.441,.565)
                click(max(.56,min(.80,slider_filled(shot()) or .754)),.565)
                key('home')
                for _ in range(4):key('right')
                record(.8)
                if root_size_20gb(shot('size-selected')):break
                result=ocr('size-selected')
                if _phrase_matches(result,'20 gb'):break
            else:
                raise RuntimeError('Root size not 20 GB: '+result[:300])
            key('alt','n')
            record(.7)
        record(.8)
        shot('account')
        # Type the password only while the account page is proven on
        # screen, and prove the review page afterwards. Blind typing
        # into a page that had not focused yet used to surface far
        # downstream as a checkbox failure on the wrong screen.
        for attempt in range(3):
            page=ocr('account')
            if any(_phrase_matches(page,t) for t in ('tick both boxes','backed up important','review installation')):
                break
            click(.5,.5);record(.5)
            for _ in range(2):
                type_text('indigovm2026')
                key('ret');record(1.0)
            record(1.5)
        shot('review')
        # Measured review frames (1920x1080): both boxes centre
        # x=728 (.379); live backup y=641 (.594), confirm y=689 (.638),
        # dual card one line taller so 671/719. tick_checkbox derives
        # the point from the OCR label so both layouts click the box,
        # but the fallback must be layout-correct too: build 94 dual
        # OCR missed 'backed', the live fallback point (cy=641) sat
        # 30px above the ticked dual box (centre 671.5), the cluster
        # verify only accepts within 24px, so a landed tick read as
        # unticked and retries toggled it. Pass the measured dual
        # fallback in dual mode.
        words=ocr_words('review')
        backup_y=671/1080 if dual else .594
        backup_point=tick_checkbox('Backup',words,'backed',.050,(728/1920,backup_y),'b',(.2,.5,.7,.75))
        tick_checkbox('Confirm',words,'confirm',.012,(728/1920,backup_y+48/1080),'c',(.2,.5,.7,.85),min_y=backup_point[1],expected_y=backup_point[1]+48/1080)
        # Review button is bottom-right; region excludes heading/entry/status.
        # Poll for the dialog with fuzzy matching: exact substrings
        # ('wrong-drive', 'install on') missed OCR misreads of a
        # dialog plainly on screen. Only re-press Alt+R while the
        # review page itself is proven visible, so a retry can never
        # dismiss a dialog that already opened.
        def dialog_visible(text):
            return _phrase_matches(text,'wrong drive') or (_phrase_matches(text,'cancel') and _phrase_matches(text,'install on'))
        confirmation=''
        for attempt in range(4):
            if attempt==0:
                if not click_text('review-ready',['installation'],region=(.6,.72,.9,.86)):
                    key('alt','r')
            record(2)
            confirmation=ocr('confirmation')
            if dialog_visible(confirmation):break
            if any(_phrase_matches(confirmation,t) for t in ('tick both boxes','backed up important')):
                key('alt','r')
        if not dialog_visible(confirmation):
            raise RuntimeError('Installer confirmation dialog missing: '+confirmation[:440])
        start_copy=time.monotonic()
        # Accept button mnemonic is Alt+I; OCR click is the backup, region
        # keeps it off the dialog body text. Default response is Cancel, so
        # never press Enter here.
        key('alt','i');record(2)
        probe=ocr('confirmation-after-alt-i')
        if dialog_visible(probe):
            click_text('confirmation-click',['install'],region=(.45,.45,.95,.95))
            record(2)
        # Prove we left the review page; fuzzy, polled, so one OCR
        # misread of 'installing' cannot fail a started install.
        probe=''
        for _ in range(6):
            probe=ocr('install-started')
            if any(_phrase_matches(probe,t) for t in ('installing','installation complete','copying','preparing')):break
            if not _phrase_matches(probe,'backed up important'):break
            record(2)
        if _phrase_matches(probe,'backed up important') and not _phrase_matches(probe,'installing'):
            raise RuntimeError('Install did not start (still on review): '+probe[:440])
        wait_text('result',['installation complete','remove the live usb','restart now'],850)
        mark('install including completion detection',start_copy)
        record(3)
    else:
        # The splash already contains SadiqueOS. Wait for the actual greeter.
        record(4)
        for attempt in range(95 if kvm else 260):
            record(1.6)
            im=shot('login')
            w,h=im.size
            if w<1024:continue
            # Only the greeter combines a blue backdrop, login card and bottom controls.
            backdrop=im.crop((0,h//4,w//3,4*h//5)).getchannel('B')
            panel=im.crop((83*w//100,85*h//100,99*w//100,99*h//100)).convert('L')
            brand=im.crop((0,0,3*w//10,h//3)).convert('L')
            recovery=im.crop((4*w//10,65*h//100,6*w//10,79*h//100)).convert('L')
            center=im.crop((w//3,h//3,2*w//3,2*h//3)).convert('L')
            if (sum(backdrop.histogram()[100:])>w*h//200 and
                sum(brand.histogram()[170:])>650 and sum(recovery.histogram()[170:])>50 and
                sum(panel.histogram()[160:])>55 and sum(center.histogram()[160:])>100):
                break
            if attempt in (40,86,136,200):key('ctrl','alt','f7')
        else:raise RuntimeError('Graphical greeter was not visible')
        booted=True
        mark('greeter visible')
        record(2)
        shot('greeter')
        type_text('indigovm2026')
        login=time.monotonic()
        key('ret')
        desktop()
        mark('login to desktop including 2s settle',login)
        full_tour()
        print('Disk-only boot and graphical login passed')
        # Complete the guest's shutdown before reading its ext4 metadata.
        # -no-shutdown leaves QMP alive to confirm a guest-initiated shutdown.
        cmd('system_powerdown')
        deadline=time.monotonic()+(100 if kvm else 300)
        while cmd('query-status')['status']!='shutdown':
            if time.monotonic()>deadline:
                shot('poweroff-timeout')
                raise RuntimeError('Guest did not finish ACPI shutdown')
            time.sleep(.4)
        mark('clean guest shutdown confirmed')
finally:
    if splash_frame is not None:splash_frame.save(mode+'-splash.png')
    if encoder:
        encoder.stdin.close()
        assert encoder.wait()==0
    cmd('quit')
    if os.path.exists(capture):os.remove(capture)
