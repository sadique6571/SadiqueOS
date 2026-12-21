from PIL import Image, ImageDraw, ImageFont
import io,math,sys,subprocess,wave,resvg_py,imageio_ffmpeg
import numpy as np
from functools import lru_cache
from pathlib import Path
import os
os.chdir(Path(__file__).parent)
cache=lru_cache(None)
@cache
def font(s,b):
 return ImageFont.truetype('C:/Windows/Fonts/'+('seguisb' if b else 'segoeui')+'.ttf',s)
@cache
def icon(n,w):
 return Image.open(io.BytesIO(resvg_py.svg_to_bytes(svg_string=Path('assets/'+n+'.svg').read_text(),width=w,height=w))).convert('RGBA')
def ic(n,x,y,w):
 a=icon(n,w); im.paste(a,(x,y),a)
def ref(n):return Image.open('references/'+n+'.png').convert('RGB')
wall=Image.open('assets/wall.jpg').convert('RGB').resize((1280,720))
desk=ref('desktop')
desk.paste(wall.crop((630,350,670,400)),(630,350))
aqua='#65edff';mut='#b1c3ea';panel='#111b40';tile='#1c2b56';edge='#354a7b';vio='#633ee0'
def box(x,y,w,h,c=tile,r=12,e=None):d.rounded_rectangle((x,y,x+w,y+h),r,c,e)
def tx(x,y,v,s=17,c='white',b=False,m=False):d.text((x,y),v,c,font(s,b),anchor='mm' if m else 'lm')
def mid(x,y,v,s=17,c='white',b=True):tx(x,y,v,s,c,b,True)
def btn(x,y,w,v,c=tile):
 box(x,y,w,38,c,10,edge);mid(x+w/2,y+18,v,15)
def bar(x,y,w,p):
 box(x,y,w,6,edge,3);box(x,y,int(w*p),6,aqua,3)
def clip(t):return min(1,max(t,0))
def ease(t):
 t=clip(t);return t*t*(3-2*t)
def controls(x,y):
 for i,n in enumerate(['minimize','maximize','close']):ic(n,x+42*i,y,20)
def win(title,n):
 box(115,50,1050,555,'#080f24',22);box(110,44,1050,555,panel,22,edge)
 ic(n,135,63,30);tx(178,77,title,20,'white',1);controls(1020,68)
def typein(v,t,k=23):return v[:int(max(t,0)*k)]
def nav(entries,sel,x,y):
 for j,v in enumerate(entries):
  yy=y+j*49
  if sel==j:box(x,yy,202,40,'#393780');box(x+6,yy+9,3,22,aqua)
  tx(x+22,yy+19,v,16,'white' if j==sel else mut,sel==j)
def settings(t):
 win('Settings','dock_control')
 k=0 if t<44 else 1 if t<49 else 2 if t<54 else 3
 names=['Overview','Mouse & keyboard','Desktop','Local assistant','Network','Sound','Updates']
 box(125,114,232,465,'#0c1533',16);nav(names,k,140,137)
 tx(157,548,'SadiqueOS Desktop',14,mut)
 tx(394,140,names[k],29,'white',1)
 box(394,187,732,151,'#252759',18)
 if k in (0,2):
  box(419,202,201,110,'#080e21',7);im.paste(small,(424,207));box(509,312,21,10,mut,1);box(483,322,73,3,mut)
  tx(654,237,['Sadique’s PC','','Aurora   /   Dark'][k],26,'white',1)
  tx(654,281,'Intel Core i5-4590    ·    8 GB RAM' if not k else 'Purple waves    ·    Centered dock',18,mut)
 elif k==1:
  box(441,208,66,108,'#abbaef',32);box(472,209,3,43,panel);box(468,224,11,22,vio)
  tx(555,225,'Pointer speed',20,'white',1)
  p=.87-.37*ease((t-45.4)/1.2)
  bar(560,266,460,p);box(550+460*p,259,20,20,'white')
  tx(556,301,'Slow',14,mut);tx(995,301,'Fast',14,mut);mid(1061,267,str(round(10*p)),21,aqua)
 else:
  ic('logo',431,219,85);tx(545,239,'Sadique Assist',25,'white',1);tx(546,281,'SmolLM2 360M   /   4-bit   /   Local preview',17,mut)
 rows=[[('System','SadiqueOS   ·   Desktop'),('Graphics','Intel HD 4600'),('Power profile','Balanced')],[('Pointer acceleration','Off'),('Primary button','Left'),('Scroll per notch','3 lines')],[('Window buttons','Minimize     Maximize     Close'),('Animations','Short'),('Show desktop widgets','On' if t<50.7 or t>52.2 else 'Off')],[('Start model','On demand'),('When closed','Release memory'),('Try assistant','Open preview   >')]][k]
 for i,(a,b) in enumerate(rows):
  y=354+i*74;box(394,y,732,62,tile,12);tx(418,y+30,a,17,'white',1);tx(760,y+30,b,17,aqua)
small=desk.resize((191,100))
@cache
def crop(n,b):return ref(n).crop(b)
def put(n,x,y,w,h):
 a=crop(n,(x,y,x+w,y+h));mask=Image.new('L',a.size);ImageDraw.Draw(mask).rounded_rectangle((0,0,w-1,h-1),22,255);im.paste(a,(x,y),mask)
def writer(t):
 put('Action-New-document',38,36,1204,662)
 box(77,169,800,200,'#f5f7ff')
 box(260,109,184,34,panel)
 v=typein('Okara field notes',t-24,16)
 tx(100,218,v,36,'#122456',1)
 lines=['Photograph the old station at sunrise.','Meet the team at 6 AM and bring a spare battery.','Share the best shots on Monday.']
 for j,l in enumerate(lines):tx(102,304+51*j,typein(l,t-25.1-j*1.18,42),23,'#223455')
 tx(278,126,'Editing' if t<28.8 else 'Saved',15,aqua)
def scene(t):
 global im,d
 im=(wall if t<17 or t>=68 else desk).copy();d=ImageDraw.Draw(im)
 if t<3:
  ic('logo',595,96,90);mid(640,219,'SadiqueOS',48);mid(640,270,'D E S K T O P     /     x64',15,aqua)
  for i,v in enumerate(['Start SadiqueOS Live','Install SadiqueOS','UEFI firmware settings']):
   btn(414,322+62*i,452,v,vio if i==int(t>1.25) else panel)
  mid(640,566,'↑ ↓    Select             Enter    Start',16,mut,False)
 elif t<6:
  ic('logo',570,212,140);mid(640,410,'SadiqueOS',48);bar(522,487,236,clip((t-3)/2.7))
 elif t<12:
  box(108,108,1064,500,'#0a1232',26,edge);ic('logo',144,143,43);tx(200,164,'SadiqueOS',23,'white',1)
  k=sum(t>=q for q in [8,9,10,11.3])
  nav(['Welcome','Choose disk','Review','Install','Finish'],k,141,224)
  tx(417,169,'S A D I Q U E O S     /     S E T U P',14,aqua,1)
  tx(417,222,['Welcome to SadiqueOS','Choose a drive','Review installation','Installing SadiqueOS','Ready to restart'][k],36,'white',1)
  box(416,275,690,204,tile)
  for j,(a,b) in enumerate([('Edition','SadiqueOS Desktop'),('Language','English (US)'),('Time zone','Asia / Karachi'),('Destination','Demo disk   ·   64 GB   ·   Erase disk')]):
   tx(445,306+46*j,a,17,mut);tx(640,306+46*j,b,17,'white',1)
  if k==3:bar(420,538,680,clip((t-10)/1.25))
  else:btn(908,518,190,['Get started','Next','Install now','','Restart'][k],vio)
 elif t<17:
  box(369,111,542,465,'#202050',40,'#586196')
  if t<14:
   mid(640,248,'14:21',139);mid(640,361,'Monday, 21 December',29,mut);ic('logo',598,412,84);mid(640,529,'SadiqueOS',22)
  else:
   ic('logo',580,167,120);mid(640,338,'Sadique',34);box(472,402,336,54,panel,22,edge);tx(503,426,typein('●  '*8,t-14.6,16),16);mid(769,427,'→',25,aqua);mid(640,508,'Sign in',16,mut)
 elif 19<=t<20.5:put('AppsMenu',226,532,828,72)
 elif 20.5<=t<23.5:
  put('Files',52,22,831,583);box(329,189,300,28,tile);tx(351,202,'42 GB free of 64 GB',14,mut)
 elif 23.5<=t<30:writer(t)
 elif 30<=t<36:
  put('Action-New-sheet',38,36,1204,662)
  if t>33:box(109,207,134,36,"#172856",0)
  for i,row in enumerate([['Equipment','Units','Price','Total'],['Battery','2','1200','2400'],['SD card','1','1800','1800'],['Tripod','1','3500','3500'],['Budget','','','7700']]):
   for j,v in enumerate(row):
    if t>30.45+i*.55+j*.09+(1.35 if i==4 and j==3 else 0):
     tx(121+j*136,224+i*38,v,17,'white' if i else aqua,not i)
  if t>33:
   box(121,111,873,34,tile);tx(140,128,typein('=SUM(D2:D4)',t-33,10));box(52,113,56,33,panel);tx(63,129,'D5',17,aqua);box(517,359,133,36,None,2,aqua)
 elif 36<=t<41:
  put('Browser',52,36,1176,648)
  if t>37:
   box(286,386,400,42,'#111735');tx(304,406,typein('Okara sunrise photography',t-37,15)+'|',17)
 elif 41<=t<57:
  if 50.7<=t<52.2:im.paste(wall.crop((900,0,1280,245)),(900,0))
  settings(t)
 elif 57<=t<65:
  writer(29);box(720,99,495,570,panel,21,edge);ic('logo',749,126,42);tx(810,145,'Sadique Assist',22,'white',1);ic('close',1165,136,20)
  tx(750,200,'LOCAL PREVIEW     /     Writer selection',14,aqua,1)
  box(751,243,432,72,'#393780');tx(775,278,typein('Make a checklist from my notes.',t-57.5,19),19)
  for j,l in enumerate(['Meet the team at 6 AM.','Pack a spare battery.','Photograph the station at sunrise.','Share photos on Monday.']):
   if t>59.5+j*.76:
    box(754,360+48*j,17,17,None,4,aqua);tx(788,368+j*48,typein(l,t-59.5-j*.76,45),18)
  btn(754,588,190,'Copy checklist',vio)
 elif 65<=t<68:put('Control',908,273,348,298)
 elif t>=68:
  ic('logo',570,194,140);mid(640,404,'SadiqueOS',58);mid(640,476,'Desktop concept     /     PC edition',21,aqua,False)
 return im
points=[(6,640,360),(8,996,537),(9,996,537),(10,996,537),(11.9,996,537),(13.99,630,470),(16.8,765,428),(17.2,640,370),(19,316,663),(20.5,278,567),(23.5,671,566),(24.4,335,309),(28.8,1040,77),(29.72,1112,78),(30,535,666),(31,421,309),(33,566,375),(35.6,1195,80),(36,750,666),(37,488,410),(39.5,965,409),(40.6,1148,75),(41,894,666),(42,655,350),(44,217,206),(45.4,960,267),(46.6,790,267),(49,202,252),(50.7,771,532),(52.2,771,532),(54,230,304),(57,840,529),(59.3,1120,283),(63.5,827,606),(64.7,1173,144),(65,961,666),(67.8,1220,308)]
def frame(t):
 a=scene(t)
 for z in [3,6,12,14,17,19,20.5,23.5,30,36,41,57,65,68]:
  if z<=t<z+.25:
   p=ease((t-z)*4);prev=scene(z-.01);a=Image.blend(prev,a,p);break
 if 6<=t<67.9:
  q=ImageDraw.Draw(a)
  for (u,x,y),(v,X,Y) in zip(points,points[1:]):
   if t<=v:
    p=ease((t-max(u,v-(1.2 if v==46.6 else .72)))/(v-max(u,v-(1.2 if v==46.6 else .72))))
    x+=int((X-x)*p);y+=int((Y-y)*p)
    if t-u<.24:
     r=int(8+(t-u)*58);q.ellipse((x-r,y-r,x+r,y+r),outline=aqua,width=2)
    q.polygon([(x,y),(x+1,y+22),(x+6,y+17),(x+11,y+26),(x+15,y+24),(x+11,y+15),(x+18,y+15)],'#060921','white',2);break
 return Image.blend(Image.new('RGB',a.size),a,ease(min(t*3,72-t))) if t<.34 or t>71 else a
if 'preview' in sys.argv:
 out=Image.new('RGB',(1280,900))
 for i,t in enumerate([2,4,7,13,18,22,29,35,39,43,47,51,56,63,66,70]):
  out.paste(frame(t).resize((320,180)),(320*(i%4),180*(i//4)))
 out.save('preview.jpg',quality=93);sys.exit()
rate=44100
audio=np.zeros(rate*72)
def note(start,key,length,amp):
 i=int(start*rate);a=audio[i:i+int(length*rate)];s=np.arange(len(a))/rate
 a+=amp*np.sin(2*np.pi*440*2**((key-69)/12)*s)*np.minimum(1,s*32)*np.exp(-4*s/length)*np.minimum(1,(len(a)/rate-s)*12)
for i in range(24):
 chord=[[50,57,61,66,69],[45,52,59,61,64],[47,54,57,62,66],[43,50,57,59,62]][i%4]
 for j,k in enumerate(chord):note(i*3+j*.065,k,4,.055)
 for j,k in enumerate([2,3,4,3] if i%2 else [4,2,3,1]):note(i*3+j*.75,chord[k]+12,1.7,.037)
audio[-rate*2:]*=np.linspace(1,0,rate*2)
with wave.open('score.wav','wb') as w:
 w.setparams((1,2,rate,0,'NONE',''));w.writeframes((audio*32767).astype('<i2').tobytes())
p=subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1280x720','-r','24','-i','-','-i','score.wav','-c:v','libx264','-preset','veryfast','-threads','3','-crf','16','-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart','SadiqueOS-PC.mp4'],stdin=subprocess.PIPE)
for i in range(72*24):p.stdin.write(frame(i/24).tobytes())
p.stdin.close();sys.exit(p.wait())


