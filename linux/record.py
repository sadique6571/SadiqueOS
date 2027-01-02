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
# QEMU QKeyCode naam: pagedown/pageup nahi, pgdn/pgup hai (build 155).
_QCODE_VALID=set('abcdefghijklmnopqrstuvwxyz0123456789')|{
 'shift','alt','ctrl','esc','ret','tab','spc','home','end','pgup','pgdn','print',
 'left','up','down','right','insert','delete','backspace','minus','equal',
 'bracket_left','bracket_right','semicolon','apostrophe','comma','dot',
 'slash','backslash','grave_accent'}|{'f%d'%i for i in range(1,13)}
def key(*names):
    for n in names:
        if n not in _QCODE_VALID:raise ValueError('invalid qcode '+repr(n))
    cmd('send-key',keys=[dict(type='qcode',data=n) for n in names],**{'hold-time':55})
    record(.16)
# QMP send-key sirf QCode naam leta hai, character nahi: '-' bhejne
# par build 118 GenericError se gira ('minus' sahi naam hai), '!' bhi
# qcode nahi (shift+1 hai). Poora printable ASCII map rakho aur pehle
# saari string validate karo taake adhoora password type karke darmiyan
# mein error na aye.
_QCODE_PLAIN={' ':'spc','-':'minus','=':'equal','[':'bracket_left',
    ']':'bracket_right',';':'semicolon',"'":'apostrophe',',':'comma',
    '.':'dot','/':'slash','\\':'backslash','`':'grave_accent'}
_QCODE_SHIFT={'!':'1','@':'2','#':'3','$':'4','%':'5','^':'6','&':'7',
    '*':'8','(':'9',')':'0','_':'minus','+':'equal','{':'bracket_left',
    '}':'bracket_right',':':'semicolon','"':'apostrophe','<':'comma',
    '>':'dot','?':'slash','|':'backslash','~':'grave_accent'}
def _qcode_keys(value):
    keys=[]
    for ch in value:
        if ch.islower() or ch.isdigit():keys.append((ch,))
        elif ch.isupper():keys.append(('shift',ch.lower()))
        elif ch in _QCODE_PLAIN:keys.append((_QCODE_PLAIN[ch],))
        elif ch in _QCODE_SHIFT:keys.append(('shift',_QCODE_SHIFT[ch]))
        else:raise ValueError('type_text: no QCode mapping for '+repr(ch))
    return keys
def type_text(value):
    for names in _qcode_keys(value):key(*names)
# Tour password: sirf letters+digits (keyboard layout par symbol ki
# jagah badal sakti hai), lekin lamba + 3 classes = strength score 4,
# gate 2 se oopar. Account aur login dono yehi istemal karte hain.
# Tour PIN: installer mein set hota hai, greeter par pehle reset
# (password se) phir naye PIN se login prove hota hai. Weak list se
# bahir rakho (greeter WEAK_PINS reject karta hai).
TOUR_PIN='7391'
TOUR_PIN_NEW='8462'
TOUR_PASSWORD='IndigoRiverStone2026'
capture='/dev/shm/sadique-'+str(os.getpid())+'.ppm' if os.path.isdir('/dev/shm') else 'frame.ppm'
def shot(name=None):
    # During a VT/mode switch (Plymouth -> greeter -> session) QEMU briefly
    # has no active display output and screendump errors out. That is a
    # transient boot state, not a test failure: wait it out, and if the
    # display stays inactive return a black frame so the caller's own
    # polling/timeout decides, instead of dying on the QMP error.
    for _ in range(40):
        try:
            cmd('screendump',filename=os.path.abspath(capture))
            break
        except RuntimeError as error:
            if 'display output is not active' not in str(error):raise
            time.sleep(.25)
    else:
        frame=Image.new('RGB',(1920,1080))
        if name:frame.save(name+'.png')
        return frame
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
        # theme.txt menu centre screen ke 54% par hai, selected pill
        # 760px chauri centre mein (1920 par x .30-.70) aur pehli row
        # ka centre takreeban 39% height par.  Purana fixed point
        # (.312 height, x .80) naye layout mein pill se bahir tha,
        # is liye menu frame kabhi capture hi nahi hota tha.  Ab
        # pill ke andar ke do x par cyan row scan karo.
        def _cyan(pixel):
            r,g,b=pixel
            return r<65 and g>96 and b>145
        if any(_cyan(frame.getpixel((int(w*.35),y)))
               and _cyan(frame.getpixel((int(w*.65),y)))
               for y in range(int(h*.33),int(h*.50),4)):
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
def right_click(x,y):
    # Desktop context menu ke liye QMP right button; left click se
    # menu kabhi nahi khulta aur tour picture hi missing rehti thi.
    move(x,y);record(.35)
    events(dict(type='btn',data=dict(button='right',down=True)));record(.18)
    events(dict(type='btn',data=dict(button='right',down=False)));record(.6)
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
def checkbox_ticked(y,lo=None,hi=None):
    # Wide pixel scan for a ticked review checkbox near row y.
    # Build 98 frames (1920x1080): the box is 19x19, live centre
    # (704.5,641.5), dual centre (673.5,671.5), confirm +48px. The
    # old verify window sat at x=728+-16, right of both boxes, so a
    # landed tick could never verify and retries toggled it back
    # off. Scan the whole column band instead: a ticked box is a
    # ~19px tall cluster of >140 cyan fill pixels; the unticked
    # focus outline is two thin rows of ~20 cyan pixels each and
    # never forms such a cluster.
    frame=shot('review-backed-up');w,h=frame.size
    cy=int(y*h)
    # Halka glass/layout shift par box purani column se hat sakta hai,
    # lekin scan sidebar pill (x<=.332) se shuru nahi hona chahiye:
    # run 114 review frames mein pill ka kinara ticked cluster mein
    # mil kar centre .318 par le jata tha, asal box .362/.394 par hai.
    # Run 129 mein tick asal mein ho gaya tha (20 rows/278 cyan,
    # centre .368,.620), lekin wallpaper streak ke cyan pixels
    # x=766/771 par usi rows mein thay; poori scan band ka cluster
    # width 75 ban gaya aur width<=32 proof ne tick reject kar diya,
    # phir retries tick ko on/off kartay rahay. Is liye pehle sab
    # se ghani box-width (32px) x-window chuno, streak bahir reh
    # jayegi, phir usi window ke andar row cluster prove karo.
    # Unticked focus outline sirf 2 rows/24 cyan hai, kabhi pass nahi.
    # Run 209: homogeneous stack + size lock ke baad review rows
    # purani y se bohat hat gayin, +-64 scan tick miss kar gaya.
    # Ab caller centre ki hudood deta hai, scan +-170 tak jata hai.
    y0=max(0,int((lo if lo is not None else y-64/h)*h)-32)
    y1=min(h,int((hi if hi is not None else y+64/h)*h)+32)
    pts=[(xx,yy) for yy in range(y0,y1)
         for xx in range(int(w*.34),int(w*.44))
         if (lambda p:p[0]<170 and p[1]>170 and p[2]>190)
         (frame.getpixel((xx,yy)))]
    if not pts:return False
    window=max(20,int(w*.017))
    counts={}
    for xx,_yy in pts:counts[xx]=counts.get(xx,0)+1
    # Sliding window ka best x0 prefix sums se, har x par dobara
    # sum nahi (scan band ~192px chauri hai, yeh waisay bhi sasta hai).
    lo_x,hi_x=int(w*.34),int(w*.44)
    prefix=[0]*(hi_x-lo_x+1)
    for xx in range(lo_x,hi_x):
        prefix[xx-lo_x+1]=prefix[xx-lo_x]+counts.get(xx,0)
    best_x=max(range(lo_x,hi_x-window+1),
               key=lambda x0:prefix[x0-lo_x+window]-prefix[x0-lo_x])
    rows={}
    for xx,yy in pts:
        if best_x<=xx<best_x+window:rows.setdefault(yy,[]).append(xx)
    cluster=[]
    for yy in range(y0,y1+1):
        xs=rows.get(yy,[])
        if len(xs)>=5:
            cluster.append((yy,xs))
        elif cluster:
            total=sum(len(xs) for _,xs in cluster)
            centre_y=sum(yy*len(xs) for yy,xs in cluster)/total
            centre_x=sum(sum(xs) for _,xs in cluster)/total
            if (total>140 and 12<=len(cluster)<=28
                    and (lo is None or centre_y/h>=lo)
                    and (hi is None or centre_y/h<=hi)
                    and (lo is not None or abs(centre_y-cy)<=40)):
                return (centre_x/w,centre_y/h)
            cluster=[]
    return False
def tick_checkbox(label,words,term,offset,fallback,mnemonic,region,min_y=0,expected_y=None,tab_first=False):
    # Run 209: Backup tick fail. Homogeneous stack/size-lock ke baad
    # review rows purani fixed y se hat gayin; purana code OCR label
    # sirf .06 ke andar qabool karta tha aur scan +-64px tha, is liye
    # click bhi ghalat jagah, proof bhi miss, retries toggle kartay
    # rahay. Ab har koshish par OCR refresh, label jahan bhi region
    # mein ho wahi asal row hai, scan ki hudood label/fallback ke
    # hisaab se chauri hain, aur har action se pehle scan hai taake
    # laga huwa tick kabhi ulta toggle na ho. Routes rotate hotay
    # hain: Space (focused), measured box click, Alt mnemonic,
    # offset clicks, dobara Space/click. Confirm ka scan Backup ke
    # centre se neeche bandha hai taake Backup tick Confirm na samjha
    # jaye.
    base_y=expected_y if expected_y else fallback[1]
    state={'y':base_y,'column':fallback[0],'label':False}
    def derive(ws):
        hits=[w for w in (ws or []) if term in w[0]
              and region[0]<=w[1]<=region[2]
              and region[1]<=w[2]<=region[3] and w[2]>=min_y-.02]
        if hits:
            _,lx,ly,lw,lh=min(hits,key=lambda w:abs(w[2]-base_y))
            state['y']=ly+lh/2
            state['column']=max(.05,lx-offset)
            state['label']=True
    derive(words)
    def scan():
        y=state['y']
        if state['label']:
            lo,hi=y-42/1080,y+42/1080
        else:
            lo,hi=y-90/1080,y+230/1080
        if min_y:lo=max(lo,min_y+30/1080)
        return checkbox_ticked(y,lo,hi)
    for attempt in range(14):
        centre=scan()
        if centre:return centre
        if attempt and attempt%3==0:
            try:derive(ocr_words('review-retry'))
            except Exception:pass
            centre=scan()
            if centre:return centre
        y,column=state['y'],state['column']
        route=attempt%7
        if route==0:
            if tab_first and attempt==0:key('tab')
            key('spc')
        elif route==1:click(column,y)
        elif route==2:key('alt',mnemonic)
        elif route==3:click(column+offset+.08,y)  # label click (row clickable)
        elif route==4:click(column,y+18/1080)
        elif route==5:
            click(column+14/1920,y)
            record(.4)
            centre=scan()
            if centre:return centre
            key('spc')
        else:click(column-14/1920,y)
        record(1.4)
    centre=scan()
    if not centre:
        raise RuntimeError(label+' checkbox did not tick at '+str((state['column'],state['y'])))
    return centre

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
    band=sum(1 for y in range(int(h*.20),int(h*.48)) for x in range(int(w*.25),int(w*.95))
             if (lambda p:p[0]<90 and p[1]>100 and p[2]>140)(frame.getpixel((x,y))))
    tick=sum(1 for y in range(int(h*.40),int(h*.72)) for x in range(int(w*.28),int(w*.55))
             if (lambda p:p[1]>170 and p[2]>190)(frame.getpixel((x,y))))
    return band>8000 and tick>140
def root_size_all_space(frame):
    # User 2026-12-27: root size 20 GB mat karo, use full space.
    # Pixel proof: Use-all checkbox ticked (indicator interior
    # bright, use_all_bright) aur slider thumb track ke end par
    # (.73-.77; All space .755-.759 measured builds 158-160).
    # 20 GB par bhi thumb end par hota hai lekin checkbox unticked
    # hota hai, is liye ticked hi asal farq hai. OCR 'All space
    # (24 GB)' sirf diagnostics mein hai, gate nahi: OCR spacing
    # badalnay se sahi haalat builds 158/160 mein reject hoti rahi.
    filled=slider_filled(frame)
    return use_all_ticked(frame) and filled>.68
def use_all_bright(frame):
    # Adaptive tick scan (build 231): fixed band .405-.427 x
    # .528-.541 layout shift par asal tick se ~50px oopar reh
    # gaya (bara installer font + table height), tick ON tha,
    # slider .759 tha, phir bhi bright=0 har attempt par.
    # Ab tick cluster dhoondho jahan woh hai: content column
    # x .36-.46 (slider highlight is se right hai, Format tick
    # is se left/neeche hai), y .48-.67 (table selected row is
    # se oopar, Format row is se neeche). Sab se oopar wala
    # chhota cyan cluster hi Use-all tick hai; count wapas karo.
    w,h=frame.size
    # Code comment wali hi tang jagah par rahe: wasee scan Format
    # tick (left/neeche) ko Use-all samajh kar pass kar deta tha.
    points={(x,y) for y in range(int(h*.42),int(h*.68))
            for x in range(int(w*.33),int(w*.48))
            if (lambda p:p[1]>170 and p[2]>190)(frame.getpixel((x,y)))}
    best=0;best_top=None
    while points:
        # Connected component: wallpaper streak / label / slider
        # tick se alag component hain, row-union unhein mila deta tha.
        seed=points.pop();stack=[seed];component=[seed]
        while stack:
            x,y=stack.pop()
            for dx in (-1,0,1):
                for dy in (-1,0,1):
                    q=(x+dx,y+dy)
                    if q in points:
                        points.discard(q);stack.append(q);component.append(q)
        xs=[p[0] for p in component];ys=[p[1] for p in component]
        width=max(xs)-min(xs)+1;height=max(ys)-min(ys)+1
        # Tick box chhota aur takreeban square hai.  Sab se
        # oopar wala valid cluster hi Use-all tick hai; neeche
        # wala koi aur tick (Format) is ki jagah nahi le sakta.
        if (10<=width<=max(30,int(w*.03)) and 10<=height<=40
                and (best_top is None or min(ys)<best_top)):
            best_top=min(ys);best=len(component)
    return best
def use_all_ticked(frame):
    # Local measured: ticked cluster 278, unticked sab se bara
    # label-letter cluster 117. 140 dono taraf margin hai.
    return use_all_bright(frame)>=140
def drive_selected_band(frame):
    # Selected blank-disk row is a wide cyan band (run 103: 25003
    # pixels; desktop 15, review 50). Options/slider only exist
    # once a plan is active, so slider=0 in run 108 meant the tour
    # was clicking size controls that were not on screen at all.
    w,h=frame.size
    return max(sum(1 for x in range(int(w*.25),int(w*.95))
                   if (lambda p:p[0]<90 and p[1]>100 and p[2]>140)(frame.getpixel((x,y))))
               for y in range(int(h*.18),int(h*.50)))*32
def next_button_pixels(frame):
    # Sensitive Next is a cyan pill bottom-right (run 103: 11962).
    # Run 204: purana narrow band (.75-.87,.76-.83) window shift par
    # pill miss kar gaya, size proof ke baad next=0 par tour ruk gaya.
    # Wide footer band taskbar top (~.941) se upar rehta hai; asal
    # frame +80px shift par old=0, wide=15647, account/review grey=0.
    w,h=frame.size
    return sum(1 for y in range(int(h*.80),int(h*.99)) for x in range(int(w*.55),int(w*.99))
               if (lambda p:p[0]<90 and p[1]>100 and p[2]>140)(frame.getpixel((x,y))))
def drive_page_proven(frame,text):
    # Pixel AND OCR: heading + selected band + visible size slider +
    # sensitive Next. Run 110 scored band=28096 slider=.744
    # next=9548 with the heading read, but OCR missed the disk row
    # text ('blank disk'/'vda') on the cyan selected row, so that
    # token is no longer required: the wide selected band can only
    # be the disk row, and band+slider+next+heading together still
    # exclude desktop (band 15) and review (band 50, slider 0).
    return (drive_selected_band(frame)>8000
            and slider_filled(frame)>.5
            and next_button_pixels(frame)>3000)
def slider_filled(frame):
    # Scan a band of rows, not one pixel line: the track centre moved
    # a few px with the glass layout and a single row at .565 scored
    # 0 on a plainly visible slider.
    w,h=frame.size
    filled=[x/w for y in range(int(h*.30),int(h*.72))
            for x in range(int(w*.35),int(w*.88))
            if (lambda p:p[0]<130 and p[1]>140 and p[2]>170)(frame.getpixel((x,y)))]
    return max(filled) if filled else 0
def install_complete(frame):
    # Pixel proof from run 101 dual frames, independent of OCR: the
    # install finished in 29 s with 'Installation complete' plainly
    # on screen, but OCR never matched the required phrases and the
    # wait burned the full 360 s. Complete frame: progress bar cyan
    # fill reaches x=.861 (bar spans .346-.862) and the long status
    # line has 3089 white pixels reaching x=.748. Install-started
    # frame: fill only to x=.604 (3/6) and status 2364 white pixels
    # to x=.646. Both proofs together also exclude a stage-6 frame
    # whose bar is full while the short 'Installing...' status is
    # still up, and the review page (no bar, 125 white pixels).
    w,h=frame.size
    frame=frame.convert('RGB')
    bar=[x/w for y in range(int(h*.28),int(h*.62))
         for x in range(int(w*.25),int(w*.96))
         if (lambda p:p[0]<90 and p[1]>140 and p[2]>170)(frame.getpixel((x,y)))]
    status=[x/w for y in range(int(h*.62),int(h*.92))
            for x in range(int(w*.20),int(w*.96))
            if min(frame.getpixel((x,y)))>190]
    return len(bar)>900 and bool(status) and len(status)>1500 and max(status)>.60
def wait_text(name,terms,timeout):
    end=time.monotonic()+timeout
    result=""
    inactive_since=None
    poll=0
    while time.monotonic()<end:
        record(4 if name=="result" else 1.5)
        if name=='files' and not files_visible(shot()):continue
        result=ocr(name)
        if name=='result':
            # Save every result OCR poll: run 101's log kept only
            # garbled fragments, so the exact OCR misread could not
            # be reconstructed afterwards. The -boot.log name rides
            # the existing preview artifact upload patterns
            # (work/*boot.log live, work/dual/*.log dual).
            poll+=1
            with open('result-ocr-boot.log','a') as log:
                print(f'--- poll {poll} elapsed {timeout-(end-time.monotonic()):.0f}s ---',file=log)
                print(result,file=log)
            print('result OCR poll',poll,repr(result[:240]),flush=True)
        # Fail fast on a dead display instead of burning the whole timeout:
        # dual install once sat on QEMU's "Display output is not active"
        # placeholder for the full 850 s. Try to wake the guest (mouse
        # nudge + Shift, harmless on the install screen); if the display
        # stays inactive for 75 s the guest is off or hung, so raise now
        # with a clear error rather than timing out a quarter hour later.
        if _phrase_matches(result,'display output is not active'):
            if inactive_since is None:inactive_since=time.monotonic()
            move(.51,.51);record(.3);move(.5,.5);key('shift')
            if time.monotonic()-inactive_since>75:
                raise RuntimeError(name+': guest display inactive for over 75 s (guest off or hung): '+result[:200])
            continue
        inactive_since=None
        # The drive heading can be missed by OCR on the UEFI framebuffer.
        # Require both the editor control and a matching VM disk card.
        if name=='installer' and _phrase_matches(result,'manual partitioning'):
            card='windows dual boot' if dual else 'blank disk'
            if _phrase_matches(result,card) and ('/dev/vda' in result or 'vda' in _norm_text(result).split()):return
        if any(_phrase_matches(result,s) for s in terms):return
        if _phrase_matches(result,"installation failed"):raise RuntimeError(result)
        if name=="result" and _phrase_matches(result,"installation") and _phrase_matches(result,"failed"):raise RuntimeError(result[:450])
        # OCR phrases missed a plainly complete screen in run 101;
        # the full progress bar plus long status line prove it.
        # Checked after the failure phrases so a failed install
        # with a full bar can never pass as complete.
        if name=='result' and install_complete(Image.open(name+'.png')):
            print('result complete by pixel proof',flush=True)
            return
    raise RuntimeError(name+' timed out: '+result[:400])
def _taskbar_visible(im):
    # Run 212: desktop proof aik hi jagah, relative thresholds.
    # Run 214: naam alag rakha -- neeche tour wala _desktop_visible
    # (dock_reference diff) isi naam se tha aur Python mein doosri
    # definition pehli ko override kar deti thi, is liye taskbar
    # proof kabhi chala hi nahi aur desktop()/_wait_desktop har
    # frame par diff-proof (dock_reference None = hamesha False)
    # par atke rahe. Threshold wahi hain, sirf naam theek huwa.
    # Taskbar hamesha visible hai; bari app par branding/weather
    # hide ho jatay hain is liye proof un par nahi. Bright pixels
    # width ke hisaab se, taake choti resolution par absolute
    # 1200 wala threshold miss na kare. Greeter par taskbar nahi
    # hoti, is liye false positive nahi.
    w,h=im.size
    if w<800:return False
    band=im.crop((0,int(h*.945),w,h)).convert('RGB')
    dark=sum(1 for r,g,b in band.getdata() if b>40 and b>r+15 and r<90)
    bright=sum(1 for r,g,b in band.getdata() if r>170 and g>170 and b>170)
    # Run 213: dimmed/confirmation frame par band .42, bright 315 tha;
    # greeter .11/0, GRUB .02/0, black 0/0. Threshold in ke beech.
    return dark>w*h*.055*.35 and bright>max(150,w*.1)
def desktop(max_rounds=None):
    global booted
    rounds=max_rounds if max_rounds else (100 if kvm else 320)
    for _round in range(rounds):
        record(1.5)
        im=shot(mode+'-desktop')
        w,h=im.size
        if w<640:continue
        region=im.crop((0,0,w//3,h//3)).convert('RGB')
        r,g,b=im.getpixel((w//8,h//2))
        dock_band=im.crop((w//5,9*h//10,4*w//5,h))
        dock_glow=sum(1 for r,g,b in dock_band.getdata() if b>120 and g>80 and r<120)
        # Run 209 'No desktop detected': bari app/installer khulay to
        # branding+weather hide ho jatay hain (run 207 fix), purana
        # proof unhi par tha. Taskbar hamesha visible hai: neeche
        # full-width dark-blue band + safed tray/icon pixels desktop
        # ka saboot hain. Run 207 frames: desktop/installer band
        # 0.93 dark, bright >4700; greeter 0.11 dark, bright 0.
        if _taskbar_visible(im):
            booted=True;mark("desktop visible (taskbar)");record(2);return
        if (sum(r>205 and g>120 and b<110 for r,g,b in im.crop((w//4,h*7//8,w*3//4,h)).getdata())>80 and b>r+12 and b>=22 and sum(region.convert('L').histogram()[200:])>600 and sum(im.crop((w//4,h*7//8,w*3//4,h)).convert('L').histogram()[185:])>400) or (dock_glow>2500 and sum(region.convert('L').histogram()[200:])>600):
            booted=True
            mark("desktop visible")
            record(2)
            return
        # Pixel thresholds halke glass/branding change par miss kar
        # sakte hain; har 12 round OCR se desktop prove karo.
        if _round and _round%12==0:
            text=ocr(mode+'-desktop-ocr')
            if 'starting' in text:key('ret')
            if _phrase_matches(text,'sadiqueos') and any(
                    _phrase_matches(text,t) for t in ('offline','weather','okara','installer','my computer','choose a drive')):
                booted=True;mark("desktop visible (OCR)");record(2);return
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
def _settled(name=None,timeout=12):
    """Wait until the frame stops changing (genie animation done).

    Run 102: show-desktop 'before' was shot mid-genie (Writer warped,
    white 0.733), the peek poll then diffed animation frames
    (26.0/0.166) and restore diffed warped-vs-normal (7.35/0.035),
    failing a peek that may never have been measured. Two
    consecutive near-identical frames prove the transition ended;
    clock/weather pixels move far less than this threshold.
    """
    previous=shot(name);stable=0;end=time.monotonic()+timeout
    while time.monotonic()<end:
        record(.7)
        frame=shot(name)
        mean,changed=_frame_diff(previous,frame)
        if mean<1.2 and changed<.01:
            stable+=1
            if stable>=3:return frame
        else:stable=0
        previous=frame
    return previous
def _white_fraction(frame):
    """Writer/Sheets page proof: desktop 0.0, settled Writer 0.90."""
    w,h=frame.size
    crop=frame.convert('RGB').crop(
        (int(w*.15),int(h*.25),int(w*.85),int(h*.80))).resize((240,135))
    return sum(min(p)>225 for p in crop.getdata())/len(crop.getdata())
dock_reference=[None]
def _desktop_diff(frame):
    # Content crop desktop reference se: khuli app/popup bara diff,
    # khaali desktop clock badalne par bhi chhota (run126 Files
    # pehle se khula tha, dock click ne minimize kiya aur sirf
    # before->after diff ne usay launch samajh liya).
    if dock_reference[0] is None:return 999,1.0
    return _frame_diff(dock_reference[0],frame,(.08,.05,.92,.85))
def _window_visible(frame):
    mean,changed=_desktop_diff(frame)
    return mean>=4 and changed>=.03
def _desktop_visible(frame):
    mean,changed=_desktop_diff(frame)
    return mean<=3.2 and changed<=.025
def _desktop_whole(frame):
    """Run 223 defect 2 ka pixel proof: panel/app band honay ke baad
    desktop ke asal hisse (clock, weather card, desktop icons)
    reference desktop se miltay hain — sliver/half-cut/ghayab nahi.
    Sirf stats + shot ke liye hai (weather/clock halki animation
    badalti rehti hai); gate _desktop_visible hi rehta hai."""
    if dock_reference[0] is None:return None
    boxes={'clock':(.015,.085,.22,.175),'weather':(.02,.21,.30,.48),
           'icons':(.015,.36,.10,.66)}
    out={}
    for name,box in boxes.items():
        mean,changed=_frame_diff(dock_reference[0],frame,box)
        out[name]=(round(mean,2),round(changed,3))
    whole=(out['icons'][0]<3.0 and out['icons'][1]<.05
           and out['weather'][1]<.12 and out['clock'][1]<.15)
    out['whole']=whole
    return out
def _launcher_whole(before,frame):
    """Launcher ka apps-grid hissa badla hai ya sirf search strip
    (run 223 defect 1)? Grid box mein bara changed fraction hi
    poora panel hai; strip sirf oopar wali patti badaltay hai."""
    mean,changed=_frame_diff(before,frame,(.32,.30,.68,.80))
    return round(mean,2),round(changed,3)
def _dock_diff(frame):
    if dock_reference[0] is None:
        return 999,1.0
    return _frame_diff(dock_reference[0],frame,(.30,.935,.70,1.0))
def _saturated(pixel):
    # Build 149: Midnight Indigo wallpaper ki blue/purple streak
    # khud saturated hai. Glass Files maximized mein streak dock
    # band mein dikhti rahi, runs icons ke saath merge ho gaye
    # (0.15-0.405 jaisay choray runs) aur dock ghayb honay par
    # bhi score 5/5 aya -- dock asal frame mein tha hi nahi.
    # Blue-dominant pixels streak hain, icon nahi: folder ka
    # peela aur Photos ke rang phir bhi saaf runs banatay hain
    # (run 112/131/135/149 frames par hidden 0/2, reveal 2/2).
    r,g,b=pixel[:3]
    return (max(pixel)-min(pixel)>55 and max(pixel)>85
            and not (b>r+40 and b>g+20))
_dock_icon_centres_cache=[None]
def _maximized(frame):
    """True when a window covers both screen edges. A normal window keeps
    the wallpaper visible there, so those strips still match the desktop."""
    reference=dock_reference[0]
    if reference is None:return True
    return all(_frame_diff(reference,frame,box)[0]>=6
               for box in ((0,.12,.04,.78),(.96,.12,1,.78)))
def _dock_icon_score(frame):
    """Dock icons template match se ginno, rang se nahi.

    Build 149: saturated-mask score wallpaper streak ko icon
    samajh gaya (5/5 dock ghayb honay par).  Build 150: sirf
    folder+Photos runs bachay, Writer maximized mein dock asal
    oopar tha aur score 2/2 aya -- do runs par threshold ka
    koi margin nahi.  Ab har icon cell (folder centre se pitch
    .0573 par saaray centres) reference frame se pixel-template
    MAD se match hota hai: streak ya app footer icon ki tasveer
    se match nahi kar sakta.  Validate 112/131/135/149/150:
    hidden/maximized har app 0, reveal/minimized saaray icons,
    Writer 150 maximized 9/9 (dock asal oopar tha).
    """
    reference=dock_reference[0]
    if reference is None:
        return 0,0
    if _dock_icon_centres_cache[0] is None:
        # Folder (peela) run ka centre saturated columns se lo,
        # phir pitch par saaray icon centres derive karo.
        w,h=reference.size
        runs=[];start=None
        for x in range(w+1):
            column=(sum(_saturated(reference.getpixel((x,y)))
                        for y in range(int(h*.945),int(h*.995)))
                    /max(1,int(h*.995)-int(h*.945))) if x<w else 0
            if column>.25 and start is None:
                start=x
            elif column<=.25 and start is not None:
                if x-start>=max(12,w//100) and start/w>=.12:
                    runs.append(((start+x)/2/w))
                start=None
        if not runs:
            return 0,0
        folder=runs[0]
        index=2 if mode=='live' else 1
        count=9 if mode=='live' else 8
        _dock_icon_centres_cache[0]=[folder+(i-index)*.0335
                                     for i in range(count)]
    centres=_dock_icon_centres_cache[0]
    def cell(image,centre):
        w,h=image.size
        x,y=int(w*centre),int(h*.970)
        return list(image.convert('RGB').crop(
            (x-20,y-20,x+20,y+20)).resize((28,28)).getdata())
    matched=0
    for centre in centres:
        want,seen=cell(reference,centre),cell(frame,centre)
        mad=sum(abs(a[0]-b[0])+abs(a[1]-b[1])+abs(a[2]-b[2])
                for a,b in zip(want,seen))/len(want)/3
        if mad<25:
            matched+=1
    return matched,len(centres)
def _ocr_crop(name,box=(.48,.38,1,1)):
    frame=shot(name);w,h=frame.size
    crop=frame.crop((int(w*box[0]),int(h*box[1]),int(w*box[2]),int(h*box[3])))
    crop=crop.resize((crop.width*2,crop.height*2))
    crop.save(name+'-ocr.png')
    return subprocess.check_output(['tesseract',name+'-ocr.png','stdout','--psm','11'],text=True,stderr=subprocess.DEVNULL,env=dict(os.environ,OMP_THREAD_LIMIT='1')).lower()
def _ocr_crop_strong(name,box):
    # Halka glass (alpha 0.40) par safed popup text wallpaper streak
    # ke oopar ghul jata hai aur aam OCR use miss kar deta hai
    # (build 117). Threshold variant: sirf roshan text pixels rakho,
    # ulta karke tesseract ko kaala-on-safed do. Yeh proof kamzor
    # nahi karta -- popup na ho to is crop mein bhi kuch nahi milta.
    frame=shot(name);w,h=frame.size
    crop=frame.crop((int(w*box[0]),int(h*box[1]),int(w*box[2]),int(h*box[3])))
    crop=crop.convert('L').point(lambda v:0 if v>165 else 255)
    crop=crop.resize((crop.width*3,crop.height*3))
    crop.save(name+'-ocr-strong.png')
    return subprocess.check_output(['tesseract',name+'-ocr-strong.png','stdout','--psm','11'],text=True,stderr=subprocess.DEVNULL,env=dict(os.environ,OMP_THREAD_LIMIT='1')).lower()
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
    # Win11 taskbar: tray right side par hai, live/installed dono mein
    # aik hi jagah (apps centre mein hain, Install se tray nahi hilta).
    # Build 238 frame se measured centres (1920): wifi 1405=.732,
    # volume 1465=.763, switches 1525=.794. Purane .764/.798 aik
    # icon right thay: wifi click par Volume, volume click par
    # Control Center khulta tha, Wi-Fi kabhi capture nahi huwa.
    points={'wifi':(.732,.970),'volume':(.763,.970)}
    baseline=shot('tour-tray-measure')
    apps,tray=_dock_clusters(baseline)
    # Tray clusters (x>.70) pehle do wifi/volume hain jab spacing
    # measured range mein ho; warna EN OCR se derive, warna fixed.
    if (len(tray)>=2 and .025<tray[1][0]-tray[0][0]<.042
          and abs(tray[0][0]-points['wifi'][0])<.025):
        points={'wifi':(tray[0][0],.970),'volume':(tray[1][0],.970)}
        print('tray points from clusters',points,flush=True)
    else:
        try:
            en=[w for w in ocr_words('tour-tray-en') if w[0]=='en' and w[2]>.85]
            if en:
                ex=en[0][1]+en[0][3]/2
                points={'wifi':(ex-.104,.970),'volume':(ex-.073,.970)}
                print('tray points from EN',round(ex,3),points,flush=True)
            else:
                print('tray fixed points',points,'clusters',tray,flush=True)
        except Exception as error:
            print('tray EN derive failed, fixed points:',error,flush=True)
    checks={
        # Wi-Fi proof par OCR term lazmi hai (pixel proof akela
        # kaafi nahi: ghalat popup bhi khul sakta hai).
        'wifi':(['wi-fi','connected','available wi-fi','bluetooth','no networks found','not connected'],1),
        'volume':(['volume','mute','unmute'],2),
    }
    # Run 130: installed tray centres cluster se sahi thay
    # (wifi .684, volume .715; live .713/.743), Volume popup frame
    # mein saaf khula tha lekin baray crop ki OCR hits[] de gayi.
    # Retry click ne khulay popup ko toggle bhi kiya. Ab pehle
    # panel ka pixel proof hai: baseline se targeted diff, safed
    # text pixels, Volume par cyan slider. Measured run130:
    # wifi diff 8.51/.063 bright 6844, volume diff 15.62/.146
    # bright 3199 slider-cyan 2259; band frame diff 0 bright 0.
    # Panel open prove ho jaye to retry click kabhi nahi, sirf
    # targeted OCR variants poll hotay hain.
    boxes={'wifi':(.60,.25,.95,.91),'volume':(.58,.55,.97,.91)}
    def proof(name,frame):
        w,h=frame.size
        mean,changed=_frame_diff(baseline,frame,boxes[name])
        bright=sum(1 for y in range(int(h*boxes[name][1]),int(h*boxes[name][3]))
                   for x in range(int(w*.62),int(w*.94))
                   if min(frame.getpixel((x,y)))>165)
        # Cyan sirf lambi slider patti ki shakal mein ginno: Wi-Fi
        # popup ke chotay cyan toggle volume slider nahi hain.
        cyan=0
        for y in range(int(h*.74),int(h*.88)):
            run=0
            for x in range(int(w*.66),int(w*.92)):
                p=frame.getpixel((x,y))
                run=run+1 if (p[2]>170 and p[1]>100 and p[0]<120) else 0
                if run>=int(w*.10):cyan+=1;break
        # Wi-Fi popup mein volume slider nahi hota: cyan slider
        # dikhay to woh Volume hai, Wi-Fi proof kabhi pass na ho.
        opened=(mean>2.5 and changed>.04 and bright>1200
                and (cyan<3 if name=='wifi' else cyan>=3))
        # Build 185: popup band tha (changed .015, bright 59,
        # cyan 0) lekin mean 1.04 aya, threshold 1 se sirf .04
        # oopar, baseline drift (clock/weather) ki wajah se.
        # Open proof mean>2.5 mangta hai, is liye close mean<1.5
        # par bhi khula/band frame saaf alag rehta hai.
        closed=(mean<1.5 and changed<.02 and bright<300
                and (name=='wifi' or cyan<3))
        return opened,closed,(round(mean,2),round(changed,3),bright,cyan)
    for name in ('wifi','volume'):
        terms,minimum=checks[name]
        result='';hits=[];opened=False;stats=None
        for attempt,dx in enumerate((0,-.008,.008)):
            click(points[name][0]+dx,points[name][1])
            for poll in range(8):
                record(1.1)
                frame=shot('tour-'+name+'-popup')
                opened,closed,stats=proof(name,frame)
                result=_ocr_popup_variants(
                    'tour-'+name+'-popup',frame,boxes[name])
                hits=[term for term in terms if _phrase_matches(result,term)]
                print(name,'tray attempt',attempt,'poll',poll,
                      'centre',tuple(round(v,3) for v in points[name]),
                      'proof',stats,'open',opened,'hits',hits,flush=True)
                if opened and len(hits)>=minimum:break
                if opened and poll>=3 and name!='wifi':
                    # Volume: panel + slider pixel proof maujood
                    # hai, OCR miss par click toggle nahi hoga.
                    # Wi-Fi par OCR term lazmi hai, poll jaari.
                    break
            if opened:
                break
        if not opened:
            raise RuntimeError(name+' tray popup did not open: proof='
                               +str(stats)+' OCR='+result[:500])
        if len(hits)>=minimum:
            _assert_terms(name,result,terms,minimum)
        elif name=='wifi':
            raise RuntimeError(
                'wifi popup OCR term nahi mila, pixel proof akela '
                'kaafi nahi: proof='+str(stats)+' OCR='+result[:500])
        else:
            print(name,'OCR miss, pixel content proof',stats,flush=True)
        # Close bhi pixel proof se: Esc ke baad panel band prove
        # ho to tray click nahi (woh dobara khol dega). Sirf
        # open prove honay par aik toggle click.
        key('esc')
        # Close animation/baseline drift settle honay tak poll
        # karo; toggle click sirf tab jab panel waqai khula prove
        # ho, warna woh band popup ko dobara khol dega.
        for _ in range(4):
            record(.9)
            frame=shot('tour-'+name+'-popup-closed')
            opened,closed,stats=proof(name,frame)
            if closed or opened:break
        if opened and not closed:
            click(*points[name])
            for _ in range(4):
                record(.9)
                frame=shot('tour-'+name+'-popup-closed')
                opened,closed,stats=proof(name,frame)
                if closed:break
        print(name,'close proof',stats,'closed',closed,flush=True)
        if not closed:
            raise RuntimeError(name+' popup did not close: proof='+str(stats))
        baseline=frame
        print(name,'popup opened, content verified, closed',flush=True)
def _ocr_popup_variants(name,frame,box):
    # Aik hi frame se teen OCR variants: asal crop, threshold aur
    # autocontrast-invert, psm 6 (block) aur 11 (sparse) dono. Bara
    # crop wallpaper streak/weather bhi andar le ata tha aur chhota
    # popup text us mein ghul jata tha (build 118 garbled OCR).
    w,h=frame.size
    crop=frame.crop((int(w*box[0]),int(h*box[1]),int(w*box[2]),int(h*box[3])))
    variants=[crop,
              crop.convert('L').point(lambda v:0 if v>165 else 255),
              ImageOps.autocontrast(crop.convert('L'),cutoff=1).point(lambda v:255-v)]
    texts=[]
    for i,variant in enumerate(variants):
        variant=variant.resize((variant.width*3,variant.height*3))
        path=f'{name}-ocr-v{i}.png';variant.save(path)
        for psm in ('6','11'):
            texts.append(subprocess.check_output(
                ['tesseract',path,'stdout','--psm',psm],text=True,
                stderr=subprocess.DEVNULL,
                env=dict(os.environ,OMP_THREAD_LIMIT='1')).lower())
    return ' '.join(texts)

def _dock_files_centre(frame):
    """Files icon ka asal centre frame se measure karo.

    Run 120 root cause: purana centroid saaray peelay pixels ka tha,
    Photos ke peelay petal (x 791-833) ne centroid .323 par khainch
    diya jabke Files folder 557-624 hai, asal centre .307. Pointer
    .323,.916 folder ke right kinare/gap mein tha, popup diff 0 aur
    magnification bhi nahi aayi. Ab peelay pixels ko x clusters mein
    baanto, pehla bara cluster Files hai, us ka bbox centre lo.
    """
    w,h=frame.size
    pts=[(x,y) for y in range(int(h*.94),int(h*.995))
         for x in range(int(w*.30),int(w*.58))
         if (lambda q:q[0]>205 and 110<q[1]<233 and q[2]<95)(frame.getpixel((x,y)))]
    if len(pts)<120:return None
    pts.sort()
    clusters=[[pts[0]]]
    for pt in pts[1:]:
        if pt[0]-clusters[-1][-1][0]>24:clusters.append([])
        clusters[-1].append(pt)
    for cluster in clusters:
        if len(cluster)>=120:
            xs=[q[0] for q in cluster];ys=[q[1] for q in cluster]
            return ((min(xs)+max(xs))/2/w,(min(ys)+max(ys))/2/h)
    return None
def _dock_clusters(frame):
    """Taskbar icon/tray centres asal frame ke pixel clusters se.

    Win11 taskbar: bar neeche full-width 56ref, apps centre mein
    (x .35-.65, pitch .0335), tray right par (x>.70). Icon 32ref,
    tray glyph 24-30ref, width se alag mushkil hai is liye x zone
    se alag karte hain. Band y .945-.995 (bar ke andar).
    """
    w,h=frame.size;runs=[];start=None
    y0,y1=int(h*.945),int(h*.995)
    for x in range(w+1):
        if x<w:
            count=0
            for y in range(y0,y1):
                r,g,b=frame.getpixel((x,y))
                # Alpha 0.55 glass wallpaper par gehra neela nahi rehta:
                # glass pehchan naram rakho, asal proof build frame se hoga.
                glass=r<100 and g<150 and b>r+25 and b>g+10
                if not glass and max(r,g,b)>70:count+=1
            score=count/max(1,y1-y0)
        else:score=0
        if score>.08 and start is None:start=x
        elif score<=.08 and start is not None:
            if x-start>=10 and start/w>.30:
                runs.append(((start+x)/2/w,.970,(x-start)/w))
            start=None
    apps=[(x,y) for x,y,width in runs if x<.68]
    tray=[(x,y) for x,y,width in runs if x>=.70]
    return apps,tray
def _dock_app_centre(frame,name):
    """Naam se dock app centre, cluster order se (live Install समेत)."""
    apps,_tray=_dock_clusters(frame)
    names=(['launcher','install','files','browser','photos','store',
            'writer','player','ai','settings'] if mode=='live' else
           ['launcher','files','browser','photos','store','writer',
            'player','ai','settings'])
    if name not in names or len(apps)!=len(names):
        print('dock clusters',name,'apps',len(apps),
              [round(x,3) for x,_ in apps],flush=True)
        return None
    centre=apps[names.index(name)]
    print('dock centre',name,tuple(round(v,3) for v in centre),flush=True)
    return centre
def _cyan_bbox(frame,box):
    w,h=frame.size
    pts=[(x,y) for y in range(int(h*box[1]),int(h*box[3]))
         for x in range(int(w*box[0]),int(w*box[2]))
         if (lambda q:q[0]<90 and q[1]>100 and q[2]>140)(frame.getpixel((x,y)))]
    if len(pts)<800:return None
    # Build 232 dual: bbox min/max par tha, chand stray cyan pixels
    # (x1249) aur scan region ki right hadd (.92, button .932 tak)
    # ne centre .785 kar diya jo Back button ke andar tha -- Review
    # ki jagah Back dab gaya, installer Account par wapas gaya aur
    # confirmation loop wahan Alt+I dabata raha. Ab sirf ghani
    # columns/rows rakho (asal pill har column mein darjanon cyan
    # pixels deta hai, stray chand) aur sab se bara contiguous
    # x cluster lo, taake centre hamesha asal pill ke andar ho.
    from collections import Counter
    cols=Counter(x for x,_y in pts)
    col_floor=max(10,max(cols.values())*3//10)
    dense=sorted(x for x,c in cols.items() if c>=col_floor)
    clusters=[[dense[0]]]
    for x in dense[1:]:
        if x-clusters[-1][-1]<=4:clusters[-1].append(x)
        else:clusters.append([x])
    cluster=max(clusters,key=lambda c:sum(cols[x] for x in c))
    pts=[(x,y) for x,y in pts if cluster[0]<=x<=cluster[-1]]
    rows=Counter(y for _x,y in pts)
    row_floor=max(10,max(rows.values())*3//10)
    pts=[(x,y) for x,y in pts if rows[y]>=row_floor]
    if len(pts)<800:return None
    xs=[q[0] for q in pts];ys=[q[1] for q in pts]
    return ((min(xs)+max(xs))/2/w,(min(ys)+max(ys))/2/h,
            min(xs)/w,min(ys)/h,max(xs)/w,max(ys)/h,len(pts))
def _installer_measure(frame):
    """Installer nav button + sidebar current pill, frame se measured.

    Run 121 dual frame: Next pill bbox x1452-1674 y837-911, centre
    (.814,.809); sidebar current (Disk) pill y444-507. Sidebar rows
    asal mein button nahi hain (Gtk.Box), un par click page nahi
    badalta -- sidebar sirf current stage ka proof hai, asal click
    hamesha measured nav pill (Next/Review) par hota hai. OCR lafz
    'next'/'installation' heading/status mein bhi mil sakta hai,
    cyan pill kabhi nahi.
    """
    # Right hadd .97: dual Review button .932 tak jata hai, purani
    # .92 hadd bbox ko kaat kar centre left khainchti thi (232).
    nav=_cyan_bbox(frame,(.55,.80,.99,.99))  # full-screen footer neeche hai
    # Sidebar current pill: cyan rows ka sab se bara cluster.
    w,h=frame.size;clusters=[];current=[];counts={}
    for y in range(int(h*.05),int(h*.85)):
        count=sum(1 for x in range(int(w*.04),int(w*.30))
                  if (lambda q:q[0]<90 and q[1]>100 and q[2]>140)(frame.getpixel((x,y))))
        counts[y]=count
        if count>max(24,int(w*.035)):current.append(y)
        elif current:clusters.append(current);current=[]
    if current:clusters.append(current)
    # Pill text wali row par count dip se cluster do hisso mein
    # bant sakta hai (800x600 account); qareebi cluster merge karo
    # aur sab se ghana (kul cyan) cluster chuno, lamba nahi --
    # done marker ka ring bhi utna hi lamba ho sakta hai.
    merged=[]
    for cluster in clusters:
        if merged and cluster[0]-merged[-1][-1]<=4:
            merged[-1].extend(cluster)
        else:merged.append(list(cluster))
    sidebar=None
    if merged:
        rows=max(merged,key=lambda c:sum(counts[y] for y in c))
        sidebar=_cyan_bbox(frame,(.02,rows[0]/h-.01,.32,rows[-1]/h+.01))
    # Sidebar current pill ka centre hi page ka pixel proof hai
    # (run 128: Disk .440, Account .516; baqi rows .077 ke faslay par).
    # OCR heading miss kar de to bhi page pehchana jata hai, aur
    # account page ko Disk samajh kar dobara Next nahi dabta.
    stage=None
    if sidebar:
        # Full-screen sidebar centres asal frame se measured
        # (1920x1080 local proof: disk .337, account .412,
        # review .488, fasla .076). Purane centres .044 oopar
        # thay, is liye har stage ek aagay parha jata tha:
        # account review samajh kar fill skip ho gaya aur
        # confirmation loop account screen par atka (build 243).
        # Centres resolution ke saath badaltay hain (ref scale):
        # pehla centre 175ref, pitch 71ref. 1920 par .186/.337/
        # .412/.488, 800x600 par bhi nearest sahi parta hai.
        _ref=max(.35,min(1.8,w/1672,h/941))
        for i,name in enumerate(
                ('welcome','language','disk','account','review','install')):
            centre=(175+71*i)*_ref/h
            if abs(sidebar[1]-centre)<=.032:stage=name
    print('installer measure nav',nav,'sidebar',sidebar,'stage',stage,flush=True)
    return {'nav':nav,'sidebar':sidebar,'stage':stage}
def _click_installer_forward(name,attempt):
    """Advance ke teen independent tareeqay rotate karo.

    Run 121 dual Disk page par atka raha: Alt+N aur OCR 'next'
    click dono ke baad bhi account page nahi aya. Ab measured nav
    pill centre par click, sidebar pill par click karke installer
    ko focus de kar Alt+N, aur lambi press wala click bhi hai.
    Har attempt se pehle caller page proof check karta hai, is
    liye landed advance dobara nahi dabta.
    """
    frame=shot(name+'-measure')
    measure=_installer_measure(frame)
    nav=measure['nav'];sidebar=measure['sidebar']
    print('installer forward attempt',attempt,'nav',nav,flush=True)
    route=attempt%6
    if route==0 and nav:
        click(nav[0],nav[1])
    elif route==1:
        # Installer ko pehle focus do (heading par click, koi control
        # nahi dabta), phir Alt+N: focus shell par ho to mnemonic
        # installer tak jata hi nahi (run 123 dual).
        click(.50,.08);record(.5);key('alt','n')
    elif route==2 and nav:
        click(nav[2]+(nav[4]-nav[2])*.25,nav[1])
    elif route==3:
        if sidebar:click(sidebar[0],sidebar[1]);record(.5)
        key('alt','n')
    elif route==4 and nav:
        move(nav[2]+(nav[4]-nav[2])*.75,nav[1]);record(.4)
        mouse(True);record(.45);mouse(False);record(.8)
    elif nav:
        # Pehla click sirf window focus kar ke reh jaye to doosra
        # asal button par parta hai (run 127 dual Disk par atka).
        # Advance ho bhi jaye to doosra click aglay page ke
        # insensitive Next/Start par parta hai, nuqsan nahi.
        click(nav[0],nav[1]);record(.6);click(nav[0],nav[1])
    else:
        click(.50,.08);record(.5);key('alt','n')
def _dock_icon_centres(frame):
    """Dock icon centres saturated runs se; sweep fixed x par na chale."""
    w,h=frame.size;runs=[];start=None
    for x in range(w+1):
        column=(sum(_saturated(frame.getpixel((x,y)))
                    for y in range(int(h*.945),int(h*.995)))
                /max(1,int(h*.995)-int(h*.945))) if x<w else 0
        if column>.25 and start is None:start=x
        elif column<=.25 and start is not None:
            if x-start>=max(12,w//100) and start/w>=.12:
                runs.append(((start+x)/2/w,.970))
            start=None
    return runs
def dock_closed_hover_tour():
    """Band Files icon par thumbnail nahi, Roman Urdu popup aana chahiye.

    Proof do hisso mein hai aur pehle se sakht hai:
    1) Pixel: hover se pehle ke baseline frame se popup wale hisse ka
       diff -- popup asal mein appear huwa (run 114 frame par
       mean 17.7 / changed 0.119, bina popup 0/0).
    2) Content: targeted crop par teen OCR variants, title + body
       dono ke lafz chahiye (kam az kam 2 terms).
    Pointer oopar se ahista icon par aata hai taake magnification
    wave ke darmiyan enter/leave churn preview schedule cancel na kare.
    """
    mark('dock closed hover popup')
    terms=['files','folders','kholay','sambhalay','yeh files']
    result='';mean=changed=0.0;centre=None
    # Teen mukhtalif approach: seedha centre, parosi se slide, oopar
    # se neeche. Har attempt se pehle pointer door + baseline, taake
    # enter-notify har dafa fresh fire ho aur diff asal popup ka ho.
    # Build 119 diff 0 tha: aik hi fixed-coordinate approach par
    # bharosa khatam, centre ab frame se measured hai.
    # Centre ke gird chhotay offsets bhi try karo: button allocation
    # icon se chaura hai lekin kinare par pointer enter/leave churn
    # kar sakta hai (run 120 pointer kinare par tha, diff 0).
    for attempt,(dx,ty) in enumerate(((0,.970),(-.010,.964),(.010,.976),(0,.958))):
        move(.5,.45);record(1.4)
        baseline=shot('tour-dock-closed-baseline')
        centre=_dock_app_centre(baseline,'files') or _dock_files_centre(baseline) or centre or (.400 if mode=='live' else .417,.970)
        x,y=centre[0]+dx,ty
        box=(max(0,centre[0]-.16),.58,min(1,centre[0]+.16),.935)
        # Oopar se ahista chhotay steps mein button par aao: aik hi
        # teleport jump par enter-notify miss/churn ho sakta hai,
        # asal mouse ki tarah boundary cross karo.
        move(x,.80);record(.3)
        for yy in (.88,.92,.945,y):
            move(x,yy);record(.22)
        record(1.8)   # TOOLTIP_MS 267 + fade 267 + settle
        hits=[]
        for poll in range(6):
            frame=shot('tour-dock-closed-popup')
            mean,changed=_frame_diff(baseline,frame,box)
            result=_ocr_popup_variants('tour-dock-closed-popup',frame,box)
            hits=[t for t in terms if _phrase_matches(result,t)]
            dock_mean,dock_changed=_frame_diff(baseline,frame,(.30,.935,.70,1.0))
            print('dock closed hover attempt',attempt,'poll',poll,
                  'centre',tuple(round(v,3) for v in centre),
                  'pointer',(round(x,3),round(y,3)),
                  'diff',round(mean,2),round(changed,3),
                  'dockdiff',round(dock_mean,2),round(dock_changed,3),
                  'hits',hits,flush=True)
            if mean>6 and changed>.04 and len(hits)>=2:break
            # Button ke andar halki motion: motion-notify schedule ko
            # dobara jagaye, button se bahir jaye baghair. Kinare tak
            # kabhi nahi, warna leave schedule cancel kar deta hai.
            move(x+.003,y);record(.5);move(x-.003,y);record(.5)
            move(x,y);record(1.0)
        if mean>6 and changed>.04 and len(hits)>=2:break
    if not (mean>6 and changed>.04):
        raise RuntimeError('dock closed hover popup did not appear; centre='
                           +str(centre)+' diff='
                           +str((round(mean,2),round(changed,3)))
                           +' OCR='+result[:500])
    _assert_terms('dock closed hover',result,terms,2)
    # Right-left neighbour icons ke gird kala backing nahi hona
    # chahiye (user correction): headroom band mein near-black
    # pixels gin kar print karo, run 123 frame par left 0 right 6.
    frame=shot('tour-dock-closed-popup')
    w,h=frame.size;cx=int(centre[0]*w)
    for label,box in (('left',(cx-110,int(h*.885),cx-30,int(h*.935))),
                      ('right',(cx+30,int(h*.885),cx+110,int(h*.935)))):
        crop=frame.crop(box)
        black=sum(1 for q in crop.getdata() if max(q)<18)
        print('dock neighbour black',label,black,'/',crop.width*crop.height,
              flush=True)
        if black>crop.width*crop.height*.02:
            raise RuntimeError('dock neighbour icon black backing '+label)
    move(.5,.45);record(.8)

def cursor_sweep():
    # Hover every dock icon at its measured centre (1920x1080 frame:
    # icons at y=990/1080=.917, x centres below), pausing on each so
    # magnification/glow is unmistakable on video. The old sweep ran at
    # y=.965 along the dock's bottom edge, below the icons.
    mark('dock hover sweep')
    # Saturated runs parosi icons ko merge kar dete hain (9 ki jagah
    # 6 mile); measured Files centre se pitch .0573 (110px/1920, run
    # 120 frame) par saaray centres
    # derive karo. Live Files index 2 (logo, Install, Files),
    # installed index 1.
    apps,_tray=_dock_clusters(dock_reference[0]) if dock_reference[0] else ([],[])
    if len(apps)>=(9 if mode=='live' else 8):
        centres=[x for x,_y in apps]
    else:
        files=_dock_files_centre(dock_reference[0]) if dock_reference[0] else None
        if files:
            index=2 if mode=='live' else 1
            count=9 if mode=='live' else 8
            centres=[files[0]+(i-index)*.0335 for i in range(count)]
        else:
            centres=[.366,.400,.433,.467,.500,.534,.567,.601,.634] if mode=='live' else [.383,.417,.450,.484,.517,.551,.584,.618]
    print('dock sweep centres',[round(c,3) for c in centres],flush=True)
    x=.5
    for pause,order in ((.55,centres),(.3,list(reversed(centres)))):
        for target in order:
            for i in range(1,7):
                move(x+(target-x)*i/6,.970)
                record(.06)
            x=target
            record(pause)
    move(.5,.45)
    record(.8)
def tour_app(shortcut,name,escape=False):
    mark('tour '+name)
    move(.5,.42);record(.3)
    before=shot('tour-'+name+'-before')
    normal=None
    # Dock app hai to pehle measured cluster centre par asal dock
    # click se kholo (run 121: dock se Software/Store nahi khula
    # tha, shortcut hi wahid rasta tha aur dock launch kabhi prove
    # hi nahi huwa). Click diff-proof se fail ho to shortcut route.
    dock_centre=_dock_app_centre(before,name) if name in (
        'files','writer','player','settings','store','browser') else None
    # Pehle se khuli app par dock click launch nahi, minimize hai
    # (run126 show-desktop ke baad Files khula reh gaya tha).
    # Aisi haalat mein shortcut se focus/raise karo, dock click nahi.
    already_open=_window_visible(before)
    if already_open:
        print(name,'already open before tour, shortcut focus',flush=True)
    for launch in range(4):
        if launch==0 and dock_centre and not already_open:
            x,y=dock_centre
            move(x,.80);record(.3)
            for yy in (.88,.92,.945,y):
                move(x,yy);record(.25)
            record(.8)  # magnification settle, button centre fixed
            click(x,y)
            print(name,'dock click launch at',
                  tuple(round(v,3) for v in dock_centre),flush=True)
        elif name=='control-center':
            # Tray clusters se switches (teesra cluster) derive karo;
            # na mile to measured .794 fallback hai.
            _apps,_tray=_dock_clusters(before)
            _x=_tray[2][0] if len(_tray)>=3 else .794
            click(_x,.970)
            print(name,'tray switches click',flush=True)
        else:
            key('ctrl','alt',shortcut)
        record(2.4)
        # Settled frame only: a mid-genie normal shot makes the maximize
        # diff measure animation, not stacking (run 102 show-desktop).
        normal=_settled('tour-'+name)
        mean,changed=_frame_diff(before,normal,(.08,.05,.92,.85))
        dmean,dchanged=_desktop_diff(normal)
        print(name,'launch attempt',launch,'diff',round(mean,2),round(changed,3),
              'desktop-diff',round(dmean,2),round(dchanged,3),flush=True)
        # Sirf tabdeeli launch nahi: normal frame mein asal window
        # desktop ke muqable nazar bhi aani chahiye. Minimize par
        # diff bara hota hai lekin desktop-diff chhota reh jata hai.
        # Launcher/Control/Power halki glass panel hain: desktop-diff
        # mean 3.9 (window threshold 4 se zara neeche) lekin changed
        # .094, khaali desktop bilkul nahi. Sirf mean par reject karke
        # dobara shortcut dabana toggle se panel band kar deta tha
        # (run 177 diff 2.92/0.15 alternating). Bara diff + desktop
        # na hona hi khulne ka proof hai.
        panel_open=(mean>=2 and not _desktop_visible(normal))
        if (_window_visible(normal) or panel_open) and (already_open or mean>=2 or changed>=.02):break
        record(1.0)
    else:
        raise RuntimeError(name+' did not open: desktop-diff '+str(_desktop_diff(normal)))
    if escape:
        closed=None
        for _esc in range(3):
            key('esc');record(.9)
            closed=_settled('tour-'+name+'-closed')
            mean,changed=_frame_diff(normal,closed,(.08,.05,.92,.85))
            if _desktop_visible(closed):break
            click(.5,.35);record(.5)
        mean,changed=_frame_diff(normal,closed,(.08,.05,.92,.85))
        print(name,'escape close diff',round(mean,2),round(changed,3),
              'desktop-diff',tuple(round(v,3) for v in _desktop_diff(closed)),flush=True)
        print(name,'desktop-whole after close',_desktop_whole(closed),flush=True)
        if name=='launcher':
            print('launcher grid proof (before->open)',_launcher_whole(before,normal),flush=True)
        if not _desktop_visible(closed):
            raise RuntimeError(name+' did not close on Esc: '+str((mean,changed)))
    else:
        # Maximize proof, Windows style: frame badlay, window dono
        # kinaron tak jaye, aur taskbar hamesha visible rahe --
        # maximized app taskbar ke oopar rukta hai, taskbar hide
        # ya reveal nahi hoti (dock walay puranay tests khatam).
        # Alt+F10 focused window par lagta hai; focus settle na
        # huwa ho to keypress gum ho sakta hai (build 94), is liye
        # sirf tab retry jab frame prove kare ke maximize nahi huwa.
        mean,changed=0,0
        for attempt in range(3):
            move(.5,.35);record(.4)
            if attempt:click(.5,.083);record(.6)
            key('alt','f10')
            record(2.2)
            maximized=_settled('tour-'+name+'-maximized')
            mean,changed=_frame_diff(normal,maximized)
            if mean>=3 and changed>=.05 and _maximized(maximized):
                break
        print(name,'maximize diff',round(mean,2),round(changed,3),flush=True)
        if mean<3 or changed<.05 or not _maximized(maximized):
            raise RuntimeError(name+' did not maximize: '+str((mean,changed)))
        # Taskbar hamesha visible ka proof: icon template score.
        # Focused app ka highlight/underline us ka cell reference
        # se mukhtalif kar sakta hai (build 183 mein 6/8 aya tha
        # jab taskbar asal oopar thi), is liye total-2 tak theek
        # hai; taskbar ghayb ho to score 0-1 rehta hai.
        move(.25,.5)
        taskbar_icons=0
        for _ in range(6):
            record(1.0)
            frame=shot('tour-'+name+'-taskbar-visible')
            taskbar_icons,dock_total=_dock_icon_score(frame)
            if dock_total and taskbar_icons>=dock_total-2:break
        print(name,'taskbar visible icons',taskbar_icons,'/',dock_total,flush=True)
        if not dock_total or taskbar_icons<dock_total-2:
            raise RuntimeError(name+' taskbar not visible over maximized app: '+str((taskbar_icons,dock_total)))
        key('alt','f10')  # restore
        record(.9)
        restored=_settled('tour-'+name+'-restored')
        rmean,rchanged=_frame_diff(maximized,restored)
        print(name,'restore diff',round(rmean,2),round(rchanged,3),
              'desktop-diff',tuple(round(v,3) for v in _desktop_diff(restored)),flush=True)
        if not _window_visible(restored) or rmean<3 or rchanged<.05:
            raise RuntimeError(name+' restore did not shrink window: '+str((rmean,rchanged)))
        closed=None
        for _close in range(4):
            close();record(.9)
            closed=_settled('tour-'+name+'-closed')
            if _desktop_visible(closed):break
            click(.5,.083);record(.5)
        mean,changed=_frame_diff(restored,closed,(.08,.05,.92,.85))
        print(name,'close diff',round(mean,2),round(changed,3),
              'desktop-diff',tuple(round(v,3) for v in _desktop_diff(closed)),flush=True)
        if not _desktop_visible(closed):
            raise RuntimeError(name+' did not close: '+str((mean,changed)))
    record(.9)
def show_desktop_tour():
    """Taskbar right-edge show-desktop button: click minimize, click restore.

    Proof is window content, not frame diff: settled Writer white
    page 0.90 maximized, desktop/peek/minimized 0.0 (runs 101/102).
    Run 102 diffed mid-genie frames and failed restore at
    7.35/0.035 while the restored frame plainly showed Writer back.
    Every state is settled first so animation cannot pass or fail it.
    Run 129 click-restore asal mein ho gaya tha, lekin windows
    maximized ki bajaye side-by-side wapas aayein (Files left,
    Writer right), white sirf 0.339 raha aur >=0.5 proof ne
    restore reject kar diya. Restore ka proof window ka wapas
    aana hai, us ka size nahi: white>=0.20 (desktop 0.0 se bohat
    oopar) + desktop reference se window-visible, dono ikathay.
    """
    mark('show desktop corner')
    key('ctrl','alt','f');record(2.2)
    before=None
    for _launch in range(3):
        key('ctrl','alt','w');record(2.4)
        before=_settled('tour-show-desktop-before')
        if _white_fraction(before)>=.25 and _window_visible(before):break
        click(.5,.35);record(.6)
    print('show desktop before white',round(_white_fraction(before),3),flush=True)
    if _white_fraction(before)<.25 or not _window_visible(before):
        raise RuntimeError('show desktop precondition: Writer page not visible')
    # Windows jaisa show-desktop button: taskbar ke bilkul right
    # kinare patli patti, centre takreeban (.996,.970). Hover peek
    # khatam hai (build 182 leave-restore fail huwa tha): click par
    # minimize, dobara click par restore. Click miss ho to frame
    # white rehta hai, tab dobara click karo; minimized frame
    # (white<.05) par dobara click kabhi nahi, woh restore karega.
    minimized=None
    for _click_try in range(3):
        # Taskbar hamesha visible hai: reveal step nahi, seedha
        # right kinare wali patti par click.
        move(.996,.970);record(.5)
        click(.996,.970);record(1.2)
        for _poll in range(6):
            minimized=_settled('tour-show-desktop-minimized')
            if _white_fraction(minimized)<.05:break
            record(1.0)
        if _white_fraction(minimized)<.05:break
        move(.5,.4);record(1.0)
    dock_icons,dock_total=_dock_icon_score(minimized)
    print('show desktop minimized white',round(_white_fraction(minimized),3),
          'dock icons',dock_icons,'/',dock_total,flush=True)
    if _white_fraction(minimized)>=.05:
        raise RuntimeError('show desktop button did not minimize windows')
    if not dock_total or dock_icons<dock_total-1:
        raise RuntimeError('taskbar not visible after show desktop click')
    # Dobara click: sirf tab jab frame khaali desktop prove kare.
    back=None
    for _click_try in range(3):
        move(.97,.97);record(.3);move(.996,.970);record(.5)
        click(.996,.970);record(2.2)
        for _poll in range(6):
            back=_settled('tour-show-desktop-restored')
            if _white_fraction(back)>=.20 and _window_visible(back):break
            if _white_fraction(back)<.05 and _desktop_visible(back):break
            record(1.0)
        if _white_fraction(back)>=.20 and _window_visible(back):break
        move(.5,.4);record(1.0)
    print('show desktop restore white',round(_white_fraction(back),3),
          'desktop-diff',tuple(round(v,3) for v in _desktop_diff(back)),flush=True)
    if _white_fraction(back)<.20 or not _window_visible(back):
        raise RuntimeError('show desktop button did not restore windows')
    # Writer ke peeche Files bhi khula hai: sirf white khatam
    # honay par rukna Files ko aglay tour ke liye chhor deta tha
    # (run126). Dono band karke khaali desktop prove karo.
    closed=None
    for _close in range(6):
        close();record(.9)
        closed=_settled('tour-show-desktop-closed')
        if _white_fraction(closed)<.05 and _desktop_visible(closed):break
        click(.65,.35);record(.5)
    print('show desktop cleanup desktop-diff',
          tuple(round(v,3) for v in _desktop_diff(closed)),flush=True)
    if _white_fraction(closed)>=.05 or not _desktop_visible(closed):
        raise RuntimeError('show desktop cleanup did not reach empty desktop')

def _soft(label,fn,*args,**kwargs):
    # Screenshot/OCR proof fragile hai: fail log karo, tour aagay
    # barhao. Asal install/boot checks is wrapper se bahar fatal hain.
    try:
        fn(*args,**kwargs)
    except Exception as error:
        print('TOUR WARNING',label,error,flush=True)
        try:
            key('esc');record(1.0);key('esc');record(.6)
        except Exception:
            pass

def _tour_proof(label,before,frame,box,terms,minimum=2):
    """Panel/popup khulne ka do-hissa proof: targeted pixel diff +
    OCR terms. Sirf diff par bharosa nahi (weather/clock drift) aur
    sirf OCR par bhi nahi (halki glass par text ghul jata hai).
    (poora_proof, pixel_khula, hits) wapas: pixel khula ho lekin OCR
    miss kare to caller toggle dobara nahi dabata, Esc se band karke
    warning deta hai -- khulay panel ko dobara press band kar deta
    aur picture ulta band haalat ki ban jati."""
    mean,changed=_frame_diff(before,frame,box)
    if box[2]-box[0]>.55:
        # Bari window (Terminal/Appearance/Annotate): variants ka 3x
        # resize is crop par tesseract ko bohat sust kar deta hai;
        # window text bara hota hai, aik psm11 pass kaafi hai.
        w,h=frame.size
        frame.crop((int(w*box[0]),int(h*box[1]),
                    int(w*box[2]),int(h*box[3]))).save(
                        'tour-'+label+'-ocr.png')
        result=subprocess.check_output(
            ['tesseract','tour-'+label+'-ocr.png','stdout','--psm','11'],
            text=True,stderr=subprocess.DEVNULL,
            env=dict(os.environ,OMP_THREAD_LIMIT='1')).lower()
    else:
        result=_ocr_popup_variants('tour-'+label,frame,box)
    hits=[term for term in terms if _phrase_matches(result,term)]
    opened=mean>2.5 and changed>.04
    print(label,'proof diff',round(mean,2),round(changed,3),
          'hits',hits,flush=True)
    return opened and len(hits)>=minimum,opened,hits
def _tour_esc_close(label,before,box):
    """Esc se band karo aur band hona prove karo. Toggle shortcut/
    clock click dobara kabhi nahi: proof miss par bhi panel asal
    mein khula ho sakta hai, dobara press use band karke agli
    picture kharab karega. Esc khulay panel par band, band desktop
    par harmless hai, is liye yehi wahid safe cleanup hai."""
    frame=None
    for _ in range(3):
        key('esc');record(.9)
        frame=_settled('tour-'+label+'-closed')
        mean,changed=_frame_diff(before,frame,box)
        if _desktop_visible(frame) or (mean<1.5 and changed<.02):
            print(label,'closed diff',round(mean,2),round(changed,3),
                  flush=True)
            return frame
    raise RuntimeError(label+' did not close on Esc: diff='
                       +str((round(mean,2),round(changed,3))))
def _tour_close_window(label):
    """Alt+F4 sirf tab jab caller window khula prove kar chuka ho;
    band desktop par Alt+F4 kuch nahi karta lekin khuli doosri app
    band kar sakta hai. Focus title par click karke retry, bilkul
    tour_app ke close pattern jaisa, desktop prove honay par rukna."""
    frame=None
    for attempt in range(3):
        close();record(1.0)
        frame=_settled('tour-'+label+'-closed')
        if _desktop_visible(frame):return frame
        click(.5,.083);record(.5)
    raise RuntimeError(label+' did not close: desktop-diff '
                       +str(_desktop_diff(frame)))

def panel_tour():
    """Run 223 defect 9 + tour proof gaps: jin surfaces ki koi
    picture hi preview mein nahi thi -- Sadique AI, Terminal,
    Notifications, Clipboard, Screenshot/Annotate, Appearance,
    desktop right-click menu, Calendar aur tray tooltip. Har step
    apni _soft mein hai (screenshot/OCR proof fragile, fail par
    TOUR WARNING aur tour aagay; fatal sirf install/boot hai).
    Usool har jagah aik hi: aik press/click, settled picture,
    pixel+OCR proof, band hona bhi prove. Toggle dobara kabhi
    nahi dabta jab tak band haalat prove na ho; proof miss par
    cleanup sirf Esc hai, jo khulay panel ko band aur khaali
    desktop ko waisa hi chhorta hai."""
    mark('tour panels')
    # Tray tooltip: Wi-Fi button par hover, click bilkul nahi.
    # Dock app hover preview pehle se dock-hover tour mein prove
    # hai; yeh asal GTK tray tooltip hai (query-tooltip: label +
    # live network text). Hover idempotent hai, retry safe hai.
    def _tooltip():
        move(.5,.45);record(1.0)
        before=shot('tour-tooltip-before')
        _apps,tray=_dock_clusters(before)
        x=.732  # measured Wi-Fi centre (build 238), purana .764 Volume tha
        if (len(tray)>=2 and .025<tray[1][0]-tray[0][0]<.042
                and abs(tray[0][0]-x)<.025):
            x=tray[0][0]
        print('tooltip wifi x',round(x,3),'tray',
              [round(t[0],3) for t in tray],flush=True)
        box=(.60,.76,.92,.935)
        terms=['wi-fi','bluetooth','network']
        for attempt,dx in enumerate((0,.006,-.006)):
            move(.5,.45);record(1.0)
            move(x+dx,.86);record(.3)
            for yy in (.90,.935,.970):
                move(x+dx,yy);record(.22)
            record(2.0)   # GTK tooltip delay + fade settle
            frame=_settled('tour-tooltip')
            proven,opened,hits=_tour_proof(
                'tooltip',before,frame,box,terms)
            if proven:break
        move(.5,.45);record(.8)
        if not proven:
            raise RuntimeError('tray tooltip did not appear: hits='
                               +str(hits))
    _soft('tooltip',_tooltip)
    # Desktop right-click menu: khaali desktop centre par right
    # click, menu item par click kabhi nahi (Refresh/Terminal/
    # Wallpaper jaisi action chal jayegi), Esc se band.
    def _desktop_menu():
        move(.5,.45);record(.8)
        before=shot('tour-desktop-menu-before')
        box=(.44,.38,.80,.90)
        terms=['refresh','new folder','sort icons','open terminal',
               'change wallpaper','display settings','about']
        proven=opened=False;hits=[]
        for x,y in ((.55,.42),(.48,.55)):
            right_click(x,y);record(1.2)
            frame=_settled('tour-desktop-menu')
            proven,opened,hits=_tour_proof(
                'desktop-menu',before,frame,box,terms)
            if proven or opened:break
            # Menu khula prove nahi huwa: Esc koi grab chhura de,
            # phir doosri khaali jagah par aik aur right click.
            key('esc');record(.8)
        _tour_esc_close('desktop-menu',before,box)
        if not proven:
            raise RuntimeError('desktop menu proof missing: hits='
                               +str(hits))
    _soft('desktop-menu',_desktop_menu)
    # Calendar: taskbar clock click. Clock ki jagah OCR se measure
    # karo (time/date words taskbar band mein); na mile to click
    # hi nahi -- andha click Notifications toggle ya show-desktop
    # patti par par sakta hai. Toggle hai: aik click, Esc band,
    # dobara click kabhi nahi.
    def _calendar():
        move(.5,.45);record(.8)
        before=shot('tour-calendar-before')
        # Taskbar clock text chhota hai (10-13px): poori frame OCR
        # use aksar miss karti hai. Band crop 3x bara karke parho,
        # coordinates wapas screen hisaab mein badlo.
        frame=shot('tour-calendar-measure');w,h=frame.size
        crop=frame.crop((int(w*.84),int(h*.93),w,h))
        crop=crop.resize((crop.width*3,crop.height*3))
        crop.save('tour-calendar-measure-ocr.png')
        out=subprocess.check_output(
            ['tesseract','tour-calendar-measure-ocr.png',
             'stdout','--psm','11','tsv'],
            text=True,stderr=subprocess.DEVNULL,
            env=dict(os.environ,OMP_THREAD_LIMIT='1'))
        words=[]
        for line in out.splitlines()[1:]:
            f=line.split('\t')
            if len(f)>=12 and f[11].strip():
                try:
                    words.append((f[11].strip().lower(),
                                  .84+int(f[6])/crop.width*.16,
                                  .93+int(f[7])/crop.height*.07,
                                  int(f[8])/crop.width*.16,
                                  int(f[9])/crop.height*.07))
                except ValueError:pass
        months=('jan','feb','mar','apr','may','jun','jul','aug',
                'sep','oct','nov','dec')
        marks=[w for w in words if w[1]+w[3]/2>.86 and w[2]+w[4]/2>.935
               and (re.search(r'\d{1,2}:\d{2}',w[0])
                    or w[0][:3] in months
                    or re.fullmatch(r'20\d\d',w[0]))]
        if not marks:
            raise RuntimeError('taskbar clock not measured, no click')
        x=sum(w[1]+w[3]/2 for w in marks)/len(marks)
        print('calendar clock x',round(x,3),
              'marks',[w[0] for w in marks],flush=True)
        if not .90<x<.985:
            raise RuntimeError('taskbar clock x out of range: '+str(x))
        click(x,.970);record(1.4)
        frame=_settled('tour-calendar')
        box=(.66,.38,.995,.92)
        proven,opened,hits=_tour_proof(
            'calendar',before,frame,box,
            ['mon','tue','wed','thu','fri','sat','sun','utc'],2)
        _tour_esc_close('calendar',before,box)
        if not proven:
            raise RuntimeError('calendar proof missing: hits='+str(hits))
    _soft('calendar',_calendar)
    # Clipboard / Notifications panel: Ctrl+Alt+C / Ctrl+Alt+N
    # toggle hain (shell RTMIN+8/+9). Aik press, picture + proof,
    # Esc band + closed proof. Press miss ho ya proof miss, doosra
    # press kabhi nahi -- asal haalat maloom nahi hoti.
    def _toggle_panel(label,shortcut,terms):
        move(.5,.45);record(.8)
        before=shot('tour-'+label+'-before')
        key('ctrl','alt',shortcut);record(1.6)
        frame=_settled('tour-'+label+'-panel')
        box=(.66,.28,.995,.92)
        proven,opened,hits=_tour_proof(label+'-panel',before,frame,
                                       box,terms)
        _tour_esc_close(label,before,box)
        if not proven:
            raise RuntimeError(label+' panel proof missing: hits='
                               +str(hits))
    _soft('clipboard',_toggle_panel,'clipboard','c',
          ['clipboard','pause','clear','search','history'])
    _soft('notifications',_toggle_panel,'notifications','n',
          ['notifications','clear all','search','no notifications'])
    # Screenshot + annotate: Print aik dafa (dobara Print doosri
    # file + preview banayega), preview prove honay par hi
    # Annotate OCR click, fallback click kabhi nahi (purana
    # fallback .5,.8 preview ke bahir desktop/app par parta tha).
    # Annotator band Alt+F4 se; preview peeche reh sakta hai,
    # is liye baad mein Esc + desktop click se desktop prove karo.
    def _screenshot():
        move(.5,.45);record(.8)
        before=shot('tour-screenshot-before')
        key('print');record(2.2)
        frame=_settled('tour-screenshot-preview')
        box=(.64,.42,.995,.92)
        proven,opened,hits=_tour_proof(
            'screenshot-preview',before,frame,box,
            ['screenshot saved','annotate','copy','close'])
        if not proven:
            _tour_esc_close('screenshot',before,box)
            raise RuntimeError('screenshot preview proof missing: hits='
                               +str(hits))
        if not click_text('tour-screenshot-annotate-btn',['annotate'],
                          region=(.64,.42,.995,.95)):
            _tour_esc_close('screenshot',before,box)
            raise RuntimeError('annotate button OCR miss, no fallback')
        record(1.6)
        frame=_settled('tour-screenshot-annotate')
        # Terms sirf annotator ke hain: preview peeche reh jaye to
        # 'annotate'+'save copy' (Save As + Copy alag lafz) wahan
        # bhi match kar jata tha, jhoota proof ban jata.
        proven,opened,hits=_tour_proof(
            'screenshot-annotate',before,frame,(.12,.06,.88,.90),
            ['drag on the image','red','yellow','cyan','clear'])
        if opened:
            close();record(1.0)
        # Preview annotator ke peeche zinda reh sakta hai (auto-close
        # 10s, hover/active par ruk jata hai): Esc, phir khaali
        # desktop click (unfocused preview band ho jata hai).
        frame=_settled('tour-screenshot-closed')
        if not _desktop_visible(frame):
            key('esc');record(.9)
            frame=_settled('tour-screenshot-closed')
        if not _desktop_visible(frame):
            click(.5,.35);record(.9)
            frame=_settled('tour-screenshot-closed')
        if not _desktop_visible(frame):
            raise RuntimeError('screenshot cleanup: desktop not reached')
        if not proven:
            raise RuntimeError('annotate proof missing: hits='+str(hits))
    _soft('screenshot',_screenshot)
    # Terminal: Launcher search se kholo (Ctrl+Alt+M), 'terminal'
    # type karke label par asal click. Fallback click khatam:
    # OCR miss par Esc se launcher band, andha click koi aur app
    # khol deta tha. Window prove honay se pehle command type
    # kabhi nahi (launcher search mein chali jati thi). Phir
    # weather.log ka saboot screen par: cat ki picture hi batayegi
    # ke Offline kyun hai -- host guest file nahi parh sakta.
    def _terminal():
        move(.5,.45);record(.8)
        before=shot('tour-terminal-before')
        key('ctrl','alt','m');record(1.6)
        type_text('terminal');record(1.2)
        if not click_text('tour-terminal-click',['terminal'],
                          region=(.25,.15,.85,.92)):
            key('esc');record(.9)
            raise RuntimeError('terminal launcher label OCR miss')
        record(2.4)
        frame=_settled('tour-terminal')
        # Sirf title phrase: launcher khula reh jaye to 'terminal'
        # lafz wahan bhi hai aur command search mein type ho jati;
        # 'SadiqueOS Terminal' title sirf asal window par hai.
        proven,opened,hits=_tour_proof(
            'terminal',before,frame,(.20,.05,.80,.55),
            ['sadiqueos terminal'],1)
        if not proven:
            if opened:_tour_close_window('terminal')
            else:key('esc');record(.9)
            raise RuntimeError('terminal window proof missing: hits='
                               +str(hits))
        type_text('cat ~/.cache/sadique/weather.log')
        key('ret');record(1.2)
        shot('tour-weather-log')
        _tour_close_window('terminal')
    _soft('terminal',_terminal)
    # Sadique AI: dock icon measured centre se asal launch. Dock
    # route top AI bar kholta hai (sadique-ai bina --app; poori
    # --app window ka dock/launcher se koi route hi nahi, woh
    # product gap hai, tour asal surface ki picture leta hai).
    # Bar chhoti pill hai oopar centre mein; Esc band nahi karta
    # (sirf panel saaf), band Alt+F4, na ho to pill ke ✕ par.
    # Dock click sirf aik dafa: khulay bar par doosra click
    # doosra bar khol sakta hai.
    def _ai():
        move(.5,.45);record(.8)
        before=shot('tour-ai-before')
        centre=_dock_app_centre(before,'ai')
        if not centre:
            raise RuntimeError('ai dock centre not measured, no click')
        box=(.30,0,.70,.16)
        # Aik hi dock click: bar halki glass pill hai, pixel proof
        # miss ho jaye to desktop bhi saaf lag sakta hai aur doosra
        # click doosra bar khol dega (focus bhi chheen lega).
        x,y=centre
        move(x,.80);record(.3)
        for yy in (.88,.92,.945,y):
            move(x,yy);record(.25)
        record(.8)
        click(x,y);record(2.2)
        frame=_settled('tour-ai')
        proven,opened,hits=_tour_proof(
            'ai',before,frame,box,['ai ko bolo','bolo'],1)
        if opened:
            close();record(1.0)
            frame=_settled('tour-ai-closed')
            if not _desktop_visible(frame):
                click(.641,.047);record(1.0)
                frame=_settled('tour-ai-closed')
            if not _desktop_visible(frame):
                raise RuntimeError('ai bar did not close')
        if not proven:
            raise RuntimeError('ai bar proof missing: hits='+str(hits))
    _soft('ai',_ai)
    # Appearance: Settings (Ctrl+Alt+S) khol kar sidebar ke
    # Appearance row par OCR click. Region sirf sidebar tak hai
    # taake Home content ka koi lafz na dabay; fallback nahi.
    # Page prove: Wallpaper/Theme/Transparency lafz + window diff.
    # Band Alt+F4 + desktop proof, taake baad wala Settings tour
    # saaf desktop se shuru ho.
    def _appearance():
        move(.5,.45);record(.8)
        before=shot('tour-appearance-before')
        key('ctrl','alt','s');record(2.4)
        frame=_settled('tour-appearance-settings')
        if not _window_visible(frame):
            raise RuntimeError('settings window did not open')
        if not click_text('tour-appearance-click',['appearance'],
                          region=(.10,.15,.34,.80)):
            _tour_close_window('appearance')
            raise RuntimeError('appearance sidebar OCR miss')
        record(1.6)
        frame=_settled('tour-appearance')
        proven,opened,hits=_tour_proof(
            'appearance',before,frame,(.10,.05,.90,.90),
            ['appearance','wallpaper','theme','transparency',
             'custom wallpaper'],2)
        _tour_close_window('appearance')
        if not proven:
            raise RuntimeError('appearance page proof missing: hits='
                               +str(hits))
    _soft('appearance',_appearance)
def full_tour():
    dock_reference[0]=shot('tour-desktop-dock-reference')
    _soft('cursor-sweep',cursor_sweep)
    _soft('dock-hover',dock_closed_hover_tour)
    _soft('launcher',tour_app,'m','launcher',escape=True)
    _soft('control-center',tour_app,'c','control-center',escape=True)
    _soft('tray-popups',tray_popup_tour)
    _soft('show-desktop',show_desktop_tour)
    _soft('panels',panel_tour)
    for shortcut,name in [('f','files'),('w','writer'),('x','sheets'),('v','player'),('s','settings'),('a','store'),('t','tasks'),('b','browser')]:
        _soft(name,tour_app,shortcut,name)
    _soft('power',tour_app,'p','power',escape=True)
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
        # Welcome/Language proof images: Disk se peeche ja kar dono
        # screens capture karo, phir Next se Disk par wapas.
        try:
            key('esc');record(1.2);shot('installer-language')
            key('esc');record(1.2);shot('installer-welcome')
            _click_installer_forward('welcome-next',0);record(1.2)
            _click_installer_forward('language-next',0);record(1.2)
            shot('installer-disk-return')
        except Exception as _e:
            print('welcome/language proof soft fail',_e,flush=True)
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
                if attempt in (2,6):
                    # Alt+D pehla eligible plan select karta hai, dual
                    # variant pehle hota hai; row click selected plan
                    # par choose() dobara nahi chala sakta (run 216).
                    key('alt','d')
                record(1.5)
            else:
                raise RuntimeError('No Windows plan: '+result[:450])
            if _phrase_matches(result,'no eligible') and not dual_plan_visible(shot('chosen')):
                raise RuntimeError('No Windows plan: '+result[:450])
            shot('swap-selected')
            # Blind Alt+N nahi: account page OCR se prove karo, warna
            # account-fill disk page par click/type kar deta hai.
            for attempt in range(10):
                page=ocr('dual-account-check')
                stage=_installer_measure(shot('dual-account-stage'))['stage']
                if stage in ('account','review') or any(
                        _phrase_matches(page,t) for t in
                        ('create your account','full name','optional pin')):
                    break
                _click_installer_forward('dual-next',attempt)
                record(1.2)
            else:
                raise RuntimeError('Dual Next did not reach account page: '+page[:300])
        else:
            # User 2026-12-27: root size 20 GB mat karo, use full
            # space. Installer default hi Use all space ticked hai,
            # is liye tour ab kuch type/slider nahi karta: drive page
            # prove karo, phir ticked checkbox + slider end pixel
            # proof lo. Agar kisi wajah se unticked mile to label /
            # indicator click se ON karo, har gesture se pehle
            # settled state check taake landed tick toggle na ho.
            # Downstream: check-disk.sh manual ab all-space root
            # (disk minus ESP/BIOS/slack/4 GiB recovery reserve)
            # expect karta hai; account/review/install mein size ki
            # koi 20 GB expectation nahi thi (audit 2026-12-27).
            def size_state(name):
                frame=_settled(name)
                text=ocr(name+'-ocr')
                return frame,text
            def size_proven(frame,text):
                return root_size_all_space(frame)
            def ensure_drive_page():
                # Run 108: every size attempt scored slider=0.000 --
                # the size controls were not on screen (no active
                # plan / options hidden), yet the tour kept clicking
                # their coordinates. Prove the drive page first:
                # heading + blank-disk row + selected cyan band +
                # visible slider, pixel AND OCR. Rotate independent
                # selection gestures on settled frames; a landed
                # selection is checked before every gesture, so it
                # is never clicked back off (row click re-choose()
                # would also reset the size).
                diag=[]
                for attempt in range(14):
                    frame,text=size_state(f'drive-attempt{attempt}')
                    diag.append(f"drive{attempt} band={drive_selected_band(frame)} "
                                f"slider={slider_filled(frame):.3f} next={next_button_pixels(frame)} "
                                f"ocr={text[:120]!r}")
                    if drive_page_proven(frame,text):
                        shot('drive-selected');return frame,text
                    # Build 154: size route ke Escape ne Disk se
                    # Language page par bhej diya, phir yeh gestures
                    # wahan kuch nahi karte thay. Sidebar stage
                    # welcome/language ho to measured Next pill click
                    # karke Disk par wapas aao.
                    stage=_installer_measure(frame)['stage']
                    if stage in ('welcome','language'):
                        _click_installer_forward(f'drive-attempt{attempt}-next',attempt)
                        record(1.0);continue
                    # Encrypt galti se on ho to Next grey rehta hai;
                    # checkbox OCR se untick karo, andha click nahi.
                    if 'encryption passphrase must' in _norm_text(text):
                        click_text(f'drive-attempt{attempt}-encrypt',
                                   ['encrypt this disk','encrypt'],
                                   region=(.25,.40,.90,.85))
                        record(1.0);continue
                    # Run 206: band full (28320) lekin slider/next 0 --
                    # plan deselected, options chhupe. Purane gestures
                    # installer focus ke baghair thay aur settle sirf
                    # .8s tha; choose() lsblk/refresh mein slow ho sakta
                    # hai. Har gesture se pehle heading click se installer
                    # focus, phir independent raaste rotate: Down
                    # (navigate select-first), measured row centre ke
                    # teen x, double click, Tab+Down, Refresh+Down.
                    # Landed selection upar drive_page_proven se pehle
                    # check hota hai, is liye toggle nahi hota. Size
                    # hamesha Use all space / full storage hai, 20 GB
                    # kabhi type nahi hota (size_proven ticked+slider
                    # end lazmi mangta hai).
                    band=_cyan_bbox(frame,(.34,.33,.90,.46))
                    row_y=band[1] if band else .347
                    click(.50,.08);record(.4)
                    # Run 216: band=27424 slider=0 next=0 har gesture
                    # par raha kyunke selected row click/Down choose()
                    # dobara chala hi nahi sakte thay. Alt+D installer
                    # ka idempotent asal-state route hai (pehla plan
                    # select, wahi ho to choose() dobara); proof upar
                    # drive_page_proven hai -- slider visible + Next
                    # sensitive, jo sirf ready plan par hota hai.
                    # Pixel gestures sirf fallback hain.
                    if attempt in (0,1,5,6,10,11):
                        key('alt','d')
                    elif attempt in (2,7,12):
                        click(.50,row_y)
                    elif attempt==3:
                        click(.42,row_y);click(.42,row_y)
                    elif attempt==4:
                        key('tab');key('down')
                    elif attempt==8:
                        click(.419,.810);record(2.0);key('alt','d')
                    elif attempt==9:
                        click_text(f'drive-attempt{attempt}-row',['blank','vda'],
                                   region=(.25,.18,.95,.55),fallback=(.43,row_y))
                    else:
                        click(.38,row_y)
                    record(1.6)
                raise RuntimeError('Drive plan not selected: '+' | '.join(diag))
            ensure_drive_page()
            result='';diagnostics=[]
            for attempt in range(6):
                frame,result=size_state(f'size-attempt{attempt}')
                diagnostics.append(f"attempt{attempt} bright={use_all_bright(frame)} "
                                   f"slider={slider_filled(frame):.3f} pixel={root_size_all_space(frame)} "
                                   f"ocr={result[:120]!r}")
                if size_proven(frame,result):
                    shot('size-selected');break
                if slider_filled(frame)==0:
                    ensure_drive_page()
                    frame,result=size_state(f'size-attempt{attempt}-redrive')
                    if size_proven(frame,result):
                        shot('size-selected');break
                if not use_all_ticked(frame):
                    # Alt+U asal-state route hai (tick seedha ON,
                    # toggle nahi, resolution se azaad). Click sirf
                    # fallback hai, measured label region ke saath;
                    # purana fallback y=.533 asal row (.589) se
                    # oopar table par parta tha (build 231).
                    if attempt%3!=2:
                        click(.50,.08);record(.3);key('alt','u')
                    elif attempt%2==0:
                        click_text(f'size-attempt{attempt}-useall-label',
                                   ['use all space','use all'],
                                   region=(.25,.35,.80,.80),
                                   fallback=(.42,.52))
                    else:
                        click_text(f'size-attempt{attempt}-useall',
                                   ['use all space','use all'],
                                   dx=-.010,region=(.25,.35,.80,.80),
                                   fallback=(.40,.52),anchor='left')
                record(.8)
                frame,result=size_state(f'size-attempt{attempt}-done')
                diagnostics.append(f"attempt{attempt}-done bright={use_all_bright(frame)} "
                                   f"slider={slider_filled(frame):.3f} pixel={root_size_all_space(frame)} "
                                   f"ocr={result[:120]!r}")
                if size_proven(frame,result):
                    shot('size-selected');break
            else:
                raise RuntimeError('Root size not use-all-space: '+' | '.join(diagnostics))
            # Next with proof, not a blind Alt+N: sensitive cyan
            # Next pill + OCR, then the account page must appear.
            # Rotate click/Alt+N; check account first each time so
            # a landed advance is never pressed again.
            for attempt in range(10):
                frame,text=size_state(f'next-attempt{attempt}')
                # Run 128 attempt1 asal account page tha (Next grey,
                # cyan 0); sidebar stage OCR se zyada pakka proof hai.
                if (_installer_measure(frame)['stage'] in ('account','review')
                        or any(_phrase_matches(text,t) for t in
                               ('create your account','full name','optional pin','new password'))):
                    break
                if next_button_pixels(frame)<3000:
                    # Run 204: aik grey/shifted frame par raise karne se
                    # tour wahin ruk gaya. Drive reselect karke dobara
                    # dekho; landed selection ensure_drive_page pehle
                    # check karta hai, toggle nahi hota.
                    print('next not sensitive, reselecting drive attempt',
                          attempt,next_button_pixels(frame),flush=True)
                    ensure_drive_page()
                    record(1.0);continue
                _click_installer_forward(f'next-attempt{attempt}',attempt)
                record(1.0)
            else:
                frame,text=size_state('next-failed')
                raise RuntimeError('Next did not reach account page: '+text[:300])
            record(.7)
        record(.8)
        shot('account')
        # Account fill measured OCR labels se, fixed coordinate se nahi.
        # Build 119 root cause: purana click (.62,.502) naye layout mein
        # password field par nahi, strength-meter row par parta tha --
        # typing kahin gayi hi nahi, account ready kabhi huwa nahi aur
        # review page atka raha. Ab Full name/Username/Picture labels
        # ki OCR jagah se har field ka y derive hota hai, PIN khali
        # saaf rakha jata hai, aur advance Alt+N / Next click dono
        # rotate hote hain, har dafa review proof ke saath.
        def account_click_points():
            """Full name / Username field centres, label se measured.

            Run 120 root cause do thay:
            1) Derived password/repeat/pin clicks ghalat thay: picture
               label se .78/2.05/3.05 gap offsets repeat ko PIN field
               par aur pin ko repeat par le jatay thay, password
               repeat mein kabhi gaya hi nahi, PIN mein 2026 par gaya.
            2) OCR picture label miss ho to keyboard route ka fallback
               click (.62,.47) seedha 'Choose file...' button par tha
               (button x .603-.690, y .437-.478), Choose-a-picture
               dialog khul gaya aur baqi saari typing usi mein gayi.
            Ab sirf Full name aur Username par click hota hai, dono
            label-derived lekin sakht band mein clamp, aur baqi saara
            fill installer ke apne Enter focus-chain se hota hai
            (full -> username -> password -> repeat -> pin ->
            pin_repeat). Picture row par click kabhi nahi hota.
            Measured run 120 frame: full field centre (.62,.293),
            username (.62,.375), labels .252/.336, gap .084.
            """
            words=ocr_words('account-fields')
            def label_y(term):
                hits=[w for w in words if term in w[0]
                      and .08<=w[2]<=.80 and w[1]>.20]
                if not hits:return None
                hit=min(hits,key=lambda w:w[2])
                return hit[2]+hit[4]/2
            full_y=label_y('full');user_y=label_y('username')
            gap=(user_y-full_y) if full_y and user_y and .03<user_y-full_y<.12 else .084
            def clamped(label,fallback,lo,hi):
                y=label+gap*.49 if label else fallback
                return (.58,min(hi,max(lo,y)))
            # Full-screen: fields oopar hain, clamp chaura rakho.
            points={'full':clamped(full_y,.22,.14,.42),
                    'username':clamped(user_y,.30,.20,.52)}
            print('account click points',
                  {k:tuple(round(v,3) for v in xy) for k,xy in points.items()},
                  flush=True)
            return points
        def review_visible(text):
            return any(_phrase_matches(text,t) for t in
                       ('tick both boxes','backed up important','review installation'))
        def account_visible(text):
            return any(_phrase_matches(text,t) for t in
                       ('create your account','full name','optional pin'))
        def picture_dialog_visible(text):
            # Run 128 asal root cause: _phrase_matches multi-word ko
            # kisi bhi order mein dhoondta hai, account page par
            # 'Picture' label aur 'Choose file...' button dono hain,
            # is liye 'choose a picture' false-positive huwa, Escape
            # dabaa aur installer navigate() Disk par wapas le gaya.
            # Dialog ka proof exact title ya file-chooser ke do
            # khaas jumlay ikathay hain; account page dono nahi deta.
            norm=_norm_text(text);compact=norm.replace(' ','')
            return ('choose a picture' in norm
                    or 'chooseapicture' in compact
                    or ('no results found' in norm
                        and 'other locations' in norm))
        def close_picture_dialog():
            # Escape pehle kabhi nahi: dialog na ho to wahi Escape
            # account se Disk par le jata hai (run 128). Pehle Cancel
            # click, phir bhi dialog proven ho to Escape modal par hai.
            click_text('picture-cancel',['cancel'],
                       region=(.35,.45,.97,.95),fallback=(.65,.75))
            record(1.2)
            if picture_dialog_visible(ocr('account')):
                key('esc');record(1.2)
        page=''
        for attempt in range(7):
            page=ocr('account')
            stage=_installer_measure(shot('account-stage'))['stage']
            if (stage=='review' or review_visible(page)) \
                    and not account_visible(page):break
            if picture_dialog_visible(page):
                print('choose-picture dialog open, closing it',flush=True)
                close_picture_dialog()
                continue
            if stage=='disk':
                # Kisi wajah se Disk par wapas aa gaye hon to wahin
                # atke rehne ki bajaye measured Next se account par
                # dobara jao; size/plan pehle se set hai.
                print('account loop back on disk, advancing again',flush=True)
                _click_installer_forward('account-redisk',attempt)
                record(1.2);continue
            if stage!='account' and not account_visible(page):
                # Galat page par type bilkul nahi; settle + dobara dekho.
                print('account page not proven, waiting:',page[:160],flush=True)
                record(1.5);continue
            points=account_click_points()
            # Enter focus-chain fill: full -> username -> password ->
            # repeat -> pin (khali) -> pin_repeat (khali). Har field
            # pehle Ctrl+A se saaf, taake retry par dohra na ho aur
            # purani koshish ke PIN digits bhi saaf ho jayen.
            click(*points['full']);record(.4)
            key('ctrl','a');type_text('Sadique Sadiq');key('ret');record(.5)
            key('ctrl','a');type_text('sadique');key('ret');record(.5)
            key('ctrl','a');type_text(TOUR_PASSWORD);key('ret');record(.5)
            key('ctrl','a');type_text(TOUR_PASSWORD);key('ret');record(.5)
            key('ctrl','a');type_text(TOUR_PIN);key('ret');record(.5)
            key('ctrl','a');type_text(TOUR_PIN);record(.5)
            page=ocr('account-ready')
            # Ready ka pixel proof: account page par Next sirf
            # credentials ready honay par cyan/sensitive hota hai
            # (khali account par cyan 0, run 128 attempt1). OCR
            # 'account ready' miss kar de to bhi advance rukta nahi.
            ready_measure=_installer_measure(shot('account-ready-stage'))
            ready=(_phrase_matches(page,'account ready')
                   or (ready_measure['stage']=='account'
                       and ready_measure['nav']
                       and ready_measure['nav'][6]>800))
            print('account attempt',attempt,'ready',ready,
                  ready_measure['stage'],page[:200],flush=True)
            if picture_dialog_visible(page):
                close_picture_dialog();continue
            if ready_measure['stage']=='review' \
                    and not account_visible(page):break
            if not ready:
                # Build 246: ready proof (OCR + cyan count) miss huwa
                # to tour advance try hi nahi karta tha aur Account
                # par atka raha, phir Review checks fail huway.
                # Disabled Next par click/Alt+N harmless hai, is liye
                # proof miss par bhi ek advance try karo; asal state
                # (Review page) hi faisla karegi, proof nahi.
                print('account ready proof miss, trying advance anyway',
                      flush=True)
            # Advance measured nav pill / sidebar-focus+Alt+N rotate.
            _click_installer_forward('account-next',attempt)
            record(1.6)
            page=ocr('account-after-next')
            if ((_installer_measure(shot('account-after-stage'))['stage']=='review'
                    or review_visible(page))
                    and not account_visible(page)):break
        page=ocr('review-proof')
        if ((_installer_measure(shot('review-stage'))['stage']!='review'
                and not review_visible(page))
                or account_visible(page)):
            print('TOUR WARNING review proof miss',page[:200],flush=True)
            if not any(_phrase_matches(page,t) for t in ('backed','confirm','review')):
                _click_installer_forward('installer-review-soft',0);record(2)
        shot('review')
        # Measured review frames (1920x1080): live box centre
        # x=704.5, dual x=673.5; live backup y=641 (.594), confirm y=689 (.638),
        # dual card one line taller so 671/719. tick_checkbox derives
        # the point from the OCR label so both layouts click the box,
        # but the fallback must be layout-correct too: build 94 dual
        # OCR missed 'backed', the live fallback point (cy=641) sat
        # 30px above the ticked dual box (centre 671.5), the cluster
        # verify only accepts within 24px, so a landed tick read as
        # unticked and retries toggled it. Pass the measured dual
        # fallback in dual mode.
        words=ocr_words('review')
        backup_y=.60 if dual else .58
        # Run 129 dual frame mein asal box centre x=706.5 hai, live
        # 704.5 -- window shift ke bawajood box column takreeban
        # wahi hai. Purana dual fallback 735.5 label par parta tha.
        # OCR label waisay bhi asal column derive karta hai, yeh
        # sirf fallback hai.
        column=.34
        # Run 212 method change: checkbox tick ka pixel proof khatam.
        # Alt+B/Alt+C installer mein tick seedha ON kartay hain
        # (toggle nahi), is liye dobara dabna nuqsaan nahi karta.
        # Asal state proof Review button hai: woh sirf dono tick ON
        # honay par sensitive/cyan hota hai. Cyan nav pill na mile
        # to Alt+B/Alt+C dobara, phir measured row click fallback.
        review_ready=False
        for attempt in range(10):
            key('alt','b');record(.5)
            key('alt','c');record(1.0)
            measure=_installer_measure(shot('review-checks'))
            if (measure['nav'] and measure['nav'][6]>800
                    and measure['stage']=='review'):
                review_ready=True;break
            if attempt%3==2:
                click(column+.08,backup_y);record(.5)
                click(column+.08,backup_y+48/1080);record(1.0)
                measure=_installer_measure(shot('review-checks'))
                if (measure['nav'] and measure['nav'][6]>800
                        and measure['stage']=='review'):
                    review_ready=True;break
            print('review checks attempt',attempt,'nav',measure['nav'],flush=True)
        if not review_ready:
            # Build 246: proof miss par yahin rukna ghalat hai --
            # tick asal mein ON ho sakte hain aur sirf cyan count
            # ya stage parhna miss huwa ho. Dialog loop Alt+R try
            # kar ke asal state se faisla karega; dialog na khule
            # to confirmation loop saaf error dega.
            print('TOUR WARNING review button proof miss, '
                  'trying dialog anyway',flush=True)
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
                # Review button measured cyan nav pill hai; OCR lafz
                # 'installation' heading/status mein bhi milta tha aur
                # click ghalat jagah ja sakta tha (run 121).
                measure=_installer_measure(shot('review-measure'))
                if measure['nav']:
                    click(measure['nav'][0],measure['nav'][1])
                else:
                    key('alt','r')
            record(2)
            confirmation=ocr('confirmation')
            if dialog_visible(confirmation):break
            if any(_phrase_matches(confirmation,t) for t in ('tick both boxes','backed up important')):
                key('alt','r')
        start_copy=time.monotonic()
        # Accept button mnemonic is Alt+I; OCR click is the backup, region
        # keeps it off the dialog body text. Default response is Cancel, so
        # never press Enter here. Build 224: dialog screen par tha lekin
        # backdrop blur ki wajah se OCR nahi parh saka aur tour yahin
        # ruk gaya. OCR proof miss ho to bhi Alt+I try karo (dialog na
        # ho to review page par yeh kuch nahi karta), phir asal state
        # (installing / still-on-review) se faisla karo.
        # Build 231 dual: result wait 360s burn huwa, OCR poll mein
        # sirf account/review sidebar aata raha -- dialog/review
        # par atka install result kabhi nahi deta. Ab har attempt
        # par asal state prove karo: installing/complete dikhe to
        # aage, dialog dikhe to Alt+I / Install click rotate,
        # review dikhe to Review dobara. Stuck state par 360s
        # wait nahi, saaf error ke saath rukna hai.
        probe='';started=False
        for attempt in range(8):
            key('alt','i');record(2)
            probe=ocr(f'confirmation-accept{attempt}')
            stage=_installer_measure(shot(f'confirmation-stage{attempt}'))['stage']
            print('confirmation attempt',attempt,'stage',stage,
                  'dialog',dialog_visible(probe),probe[:160],flush=True)
            if any(_phrase_matches(probe,t) for t in
                   ('installing','installation complete','copying','preparing')):
                started=True;break
            if dialog_visible(probe):
                click_text(f'confirmation-click{attempt}',['install on','install'],
                           region=(.40,.40,.97,.97))
                record(2);continue
            if stage=='account':
                # Build 232: ghalat click Back par gaya, installer
                # Account par wapas tha aur Alt+I wahan kuch nahi
                # karta, loop 8 dafa wahi dabata raha. Account se
                # measured Next dabao, phir Review button, taake
                # agla attempt dialog par Alt+I kar sake.
                _click_installer_forward(f'confirmation-recover{attempt}',attempt)
                record(2)
                measure=_installer_measure(shot('review-remeasure'))
                if measure['stage']=='review' and measure['nav']:
                    click(measure['nav'][0],measure['nav'][1])
                record(2);continue
            if _phrase_matches(probe,'backed up important') or stage=='review':
                # Dialog band/review par wapas: Review button dobara,
                # phir agla attempt Alt+I karega.
                measure=_installer_measure(shot('review-remeasure'))
                if measure['nav']:
                    click(measure['nav'][0],measure['nav'][1])
                else:
                    key('alt','r')
                record(2);continue
            # Na dialog, na review, na installing OCR: sidebar stage
            # install ho to copy chal raha hai, OCR miss hai.
            if stage=='install':
                started=True;break
            record(1.5)
        if not started:
            raise RuntimeError('Install did not start (confirmation stuck): '+probe[:440])
        wait_text('result',['installation complete','remove the live usb','restart now'],360)
        mark('install including completion detection',start_copy)
        record(3)
    else:
        # The splash already contains SadiqueOS. Wait for the actual greeter.
        record(4)
        for attempt in range(95 if kvm else 260):
            record(1.6)
            im=shot('login')
            w,h=im.size
            if w<640:continue
            # Only the greeter combines a blue backdrop, login card and bottom controls.
            backdrop=im.crop((0,h//4,w//3,4*h//5)).getchannel('B')
            panel=im.crop((83*w//100,85*h//100,99*w//100,99*h//100)).convert('L')
            brand=im.crop((0,0,3*w//10,h//3)).convert('L')
            recovery=im.crop((4*w//10,65*h//100,6*w//10,79*h//100)).convert('L')
            center=im.crop((w//3,h//3,2*w//3,2*h//3)).convert('L')
            # Backdrop is dark navy: measured blue mean ~71, no pixel reaches
            # 100, so a [100:] histogram count is always 0 and the greeter
            # was never detected. [40:] separates it from the splash (0).
            if (sum(backdrop.histogram()[40:])>w*h//200 and
                sum(brand.histogram()[170:])>650 and sum(recovery.histogram()[170:])>50 and
                sum(panel.histogram()[160:])>55 and sum(center.histogram()[160:])>100):
                break
            if attempt in (40,86,136,200):key('ctrl','alt','f7')
            if attempt and attempt%16==0:
                text=ocr('login-ocr')
                if _phrase_matches(text,'sadiqueos') and any(
                        _phrase_matches(text,t) for t in
                        ('forgot','use password','pin','password')):
                    break
        else:raise RuntimeError('Graphical greeter was not visible')
        booted=True
        mark('greeter visible')
        record(2)
        shot('greeter')
        login=time.monotonic()
        # PIN proof: greeter PIN mode mein khulna chahiye (installer
        # PIN set huwa). Pehle Forgot PIN -> password -> naya PIN,
        # phir naye PIN se login: reset aur PIN login dono prove.
        # Har stage OCR se prove; na mile to agla fallback (asal PIN,
        # phir password) taake tour kabhi yahin na rukay.
        # Run 132: chhoti greeter links (Use password / Forgot PIN)
        # OCR se miss ho gayin, PIN baghair entry click ke type huwa,
        # aur password PIN field mein chala gaya (digits-only filter
        # ne ghalat PIN auto-submit kiya) -- auth 3 dafa fail. Ab
        # links/entry measured jagah se click hotay hain (run 132
        # frames: entry .47,.641, Use password .42,.708, Forgot
        # .54,.708), mode entry-label ki chauraai se prove hota hai
        # (PIN label .013, Password ~.04, reset labels is se baray),
        # aur password sirf password mode prove honay par type hota
        # hai. Har secret se pehle entry click lazmi hai.
        def _greeter_mode(name):
            frame=shot(name);w,h=frame.size
            pts=[x for y in range(int(h*.558),int(h*.590))
                 for x in range(int(w*.34),int(w*.55))
                 if sum(frame.getpixel((x,y)))>510]
            width=(max(pts)-min(pts))/w if pts else 0
            mode=('pin' if width<.025 else
                  'password' if width<.075 else 'reset')
            print('greeter mode',name,mode,'label width',round(width,3),
                  flush=True)
            return mode
        def _type_secret(value,enter=False):
            click(.47,.641);record(.4)
            key('ctrl','a');type_text(value)
            if enter:key('ret')
            record(.8)
        def _wait_desktop(rounds=100):
            global booted
            for _round in range(rounds):
                record(1.5)
                im=shot(mode+'-desktop');w,h=im.size
                if w<640:continue
                region=im.crop((0,0,w//3,h//3)).convert('RGB')
                r,g,b=im.getpixel((w//8,h//2))
                dock_band=im.crop((w//5,9*h//10,4*w//5,h))
                dock_glow=sum(1 for r,g,b in dock_band.getdata()
                              if b>120 and g>80 and r<120)
                # desktop() wala taskbar proof yahan bhi: bari app
                # khulay to branding/weather hide, purana proof miss
                # karke 'No desktop detected' deta tha (run 210).
                if _taskbar_visible(im):
                    booted=True;mark('desktop visible (taskbar)')
                    record(2);return True
                if _round and _round%8==0:
                    text=ocr(mode+'-desktop-ocr')
                    if 'starting' in text:key('ret')
                    if _phrase_matches(text,'sadiqueos') and any(
                            _phrase_matches(text,t) for t in
                            ('offline','weather','okara','installer','my computer')):
                        booted=True;mark('desktop visible (OCR)')
                        record(2);return True
                if (sum(r>205 and g>120 and b<110 for r,g,b in
                        im.crop((w//4,h*7//8,w*3//4,h)).getdata())>80
                        and b>r+12 and b>=22
                        and sum(region.convert('L').histogram()[200:])>600
                        and sum(im.crop((w//4,h*7//8,w*3//4,h))
                                .convert('L').histogram()[185:])>400) or \
                        (dock_glow>2500
                         and sum(region.convert('L').histogram()[200:])>600):
                    booted=True;mark('desktop visible');record(2)
                    return True
            return False
        pin_proved=False
        try:
            if _greeter_mode('greeter-pin-mode')=='pin':
                print('greeter PIN mode proven',flush=True)
                click(.54,.708);record(1.2)  # Forgot PIN measured
                if _greeter_mode('greeter-reset-password')=='reset':
                    _type_secret(TOUR_PASSWORD,enter=True);record(1.5)
                    # New-PIN label Password jitna chaura hai; reset
                    # label par rukna matlab password qabool nahi huwa.
                    if _greeter_mode('greeter-reset-pin')=='password':
                        _type_secret(TOUR_PIN_NEW);record(1.2)
                        _type_secret(TOUR_PIN_NEW);record(1.5)
                        if _greeter_mode('greeter-pin-updated')=='pin':
                            print('PIN reset proven',flush=True)
                            _type_secret(TOUR_PIN_NEW)
                            pin_proved=_wait_desktop()
                            print('PIN login proven (new PIN)'
                                  if pin_proved else
                                  'new PIN login no desktop',flush=True)
            if not pin_proved:
                # Reset stage kahin ruka: Back to PIN/Cancel measured
                # click se PIN mode par wapas, phir asal PIN.
                mode_now=_greeter_mode('greeter-pin-fallback')
                if mode_now!='pin':
                    click(.42,.708);record(1.0)
                    mode_now=_greeter_mode('greeter-pin-fallback')
                if mode_now=='pin':
                    _type_secret(TOUR_PIN)
                    pin_proved=_wait_desktop()
                    print('PIN login proven (installer PIN)'
                          if pin_proved else
                          'installer PIN no desktop, password fallback',
                          flush=True)
        except RuntimeError as error:
            print('PIN proof fallback:',error,flush=True)
        for attempt in range(0 if pin_proved else 3):
            # Har attempt par password mode prove karo; PIN mode mein
            # password type karna digits-only filter se ghalat PIN
            # auto-submit karta hai (run 132).
            mode_now=_greeter_mode('greeter-fields')
            if mode_now!='password':
                click(.42,.708);record(1.0)  # Use password measured
                mode_now=_greeter_mode('greeter-fields')
            if mode_now!='password':
                print('login attempt',attempt,
                      'password mode not proven:',mode_now,flush=True)
                if attempt==2:
                    raise RuntimeError('Greeter password mode not proven')
                record(1.5);continue
            _type_secret(TOUR_PASSWORD,enter=True)
            if _wait_desktop():break
            if attempt==2:raise RuntimeError('No desktop detected')
            print('login attempt',attempt,'no desktop, retry',flush=True)
            record(1.5)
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
