import numpy as np
from PIL import Image
from pathlib import Path
import resvg_py
def wall(w,h):
 y,x=np.ogrid[0:h,0:w]; y=y.astype('float32')/h; x=x.astype('float32')/w
 a=np.zeros((h,w,3),'float32'); a[:]=(6,9,30)
 def add(f,color):
  for k in range(3):a[:,:,k]+=color[k]*f
 def bell(t):return np.exp(-t*t)
 add(bell((x-.46)*2)*bell((y-.32)*2),(17,13,47))
 add(bell((x-.16)*3)*bell((y-.14)*3),(34,9,82))
 add(bell((x-.92)*3)*bell((y-.91)*3),(0,44,84))
 for side in [0,1]:
  u,v=(1-x,1-y) if side else (x,y)
  fade=bell(u*2.35)
  for n in range(4):
   t=v-(.64-.16*n-1.65*u+.094*np.sin(u*11+n*.38+1.9)+.079*np.sin(7*u-1))
   val=fade*(bell(t/np.where(t<0,.12,.016))*.52+bell(t/.0018)*.43+bell(t/.042)*.19)
   add(val,(3,168,198) if (n==0 and side) or n==3 else (68,49,210) if n==1 else (118,37,207))
   for q in range(1,6):add(fade*bell((t+.005*q*(.8+np.sin(u*8)*.7))/.0008),(10,12,24))
 a+=np.random.default_rng(43).uniform(-1,1,(h,w,1)).astype('float32')
 Image.fromarray(a.clip(0,255).astype('uint8')).save('assets/wall.jpg',quality=97,subsampling=0)
wall(2560,1440)
s="""<svg xmlns="http://www.w3.org/2000/svg" width="108" height="108" viewBox="-54 -54 108 108"><defs><linearGradient id="a" gradientUnits="userSpaceOnUse" x1="-46" y1="-40" x2="40" y2="25"><stop stop-color="#9bffff"/><stop offset=".5" stop-color="#27dbff"/><stop offset="1" stop-color="#414dff"/></linearGradient><linearGradient id="b" gradientUnits="userSpaceOnUse" x1="-35" y1="-8" x2="39" y2="22"><stop stop-color="#496aff"/><stop offset=".5" stop-color="#bfa4ff"/><stop offset="1" stop-color="#7e36f1"/></linearGradient></defs><path fill="url(#a)" d="M48 -42H8C-33 -42 -54 -18 -34 2L-18 15C-25 -8 12 -10 29 -22C37 -27 43 -34 48 -42Z"/><path fill="url(#b)" d="M-48 42H-8C33 42 54 18 34 -2L18 -15C25 8 -12 10 -29 22C-37 27 -43 34 -48 42Z"/></svg>"""
Path('assets/logo.svg').write_text(s)
