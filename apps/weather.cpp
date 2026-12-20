// Pre-render transparent icons at build time. No shaders or network image assets on the PC.
static double hash3(int i,int j,int k){
 uint32_t n=uint32_t(i)*374761393u+uint32_t(j)*668265263u+uint32_t(k)*2246822519u;
 n=(n^(n>>13))*1274126177u;
 return (n^(n>>16))/4294967296.0;
}
static double noise3(double x,double y,double z){
 int i=floor(x),j=floor(y),k=floor(z);
 auto smooth=[](double t){return t*t*(3-2*t);};
 x=smooth(x-i);y=smooth(y-j);z=smooth(z-k);
 double sum=0;
 for(int a=0;a<=1;a++)for(int b=0;b<=1;b++)for(int d=0;d<=1;d++)
  sum+=hash3(i+a,j+b,k+d)*(a?x:1-x)*(b?y:1-y)*(d?z:1-z);
 return sum;
}
static double texture(double x,double y,double z){
 double v=0;
 for(double s:{.06,.14,.32,.75,1.62})v+=(noise3(x*s,y*s,z*s)-.5)*.62/s;
 return v;
}
static double density(double x,double y,double z){
 double d=100;
 static const double lobes[][5]={{30,65,0,16,11},{46,60,1,19,17},{70,54,0,22,22},{90,59,0,18,16},
   {111,67,0,14,10},{78,68,-12,23,12},{53,69,-14,18,10},{91,65,-11,12,10},{37,71,-8,14,7}};
 for(auto &l:lobes){
  double dx=x-l[0],dy=(y-l[1])*l[3]/l[4],dz=z-l[2];
  d=min(d,sqrt(dx*dx+dy*dy+dz*dz)-l[3]);
 }
 return d>10?0:clamp((texture(x,y,z)*.75-d)*.34,0.,1.);
}
int main(){
 constexpr int scale=2,W=140*scale,H=102*scale;
 Canvas clouds(W,H);
 auto pixels=(uint32_t*)cairo_image_surface_get_data(clouds.s);
 for(int j=0;j<H;j++)for(int i=0;i<W;i++){
  double x=i/double(scale),y=j/double(scale),a=0,r=0,g=0,b=0;
  for(double z=-38;z<32&&a<.997;z+=1.25){
   double q=density(x,y,z);
   if(q<=0)continue;
   double shadow=0;
   for(double t:{2.,5.,9.,14.,20.})shadow+=density(x-t*.56,y-t,z-t*.25);
   double sun=exp(-shadow*.67),light=clamp((77-y)*.017,0.,.55);
   double w=(1-a)*q*.41;
   r+=w*min(255.,107+light*112+sun*151);
   g+=w*min(255.,125+light*115+sun*125);
   b+=w*min(255.,168+light*110+sun*79);
   a+=w;
  }
  *pixels++=uint32_t(255*a)<<24|uint32_t(r)<<16|uint32_t(g)<<8|uint32_t(b);
 }
 cairo_surface_mark_dirty(clouds.s);
 for(string name:{"clear","moon","partly","night","overcast","rain","snow","storm","mist"}){
  Canvas icon(W,H);
  bool moon=name=="moon"||name=="night",clear=name=="clear"||name=="moon";
  bool sunny=name=="clear"||name=="partly";
  double cx=clear?70:49,cy=clear?50:36,radius=clear?30:23;
  auto data=(uint32_t*)cairo_image_surface_get_data(icon.s);
  for(int j=0;j<H;j++)for(int i=0;i<W;i++){
   double x=i/double(scale)-cx,y=j/double(scale)-cy,d=hypot(x,y),t=atan2(y,x);
   double a=0,r=0,g=0,b=0;
   if(moon||sunny){
    double fade=clamp(1.-d/(cy+.1),0.,1.);
    a=(moon?.6:1.)*bell((d-radius)/14)*min(1.,fade*4);
    r=moon?126:255;g=moon?179:186;b=moon?255:58;
    if(sunny)a*=.65+.35*pow(abs(cos(13*t)),8);
    if(d<=radius){
     if(moon){
      double v=clamp(.88+.014*texture(x*2,y*2,4)-.23*x/radius-.14*y/radius,.42,1.);
      r=239*v;g=250*v;b=min(255.,291*v);a=1;
     }else{
      r=255;g=211-41*y/radius;b=70-49*y/radius;
      if(d>radius-1.6){g=255;b=211;}
      a=1;
     }
    }
   }
   *data++=uint32_t(255*a)<<24|uint32_t(r*a)<<16|uint32_t(g*a)<<8|uint32_t(b*a);
  }
  cairo_surface_mark_dirty(icon.s);
  if(!clear)paste(clouds,0,0);
  cairo_scale(c,scale,scale);
  if(moon)for(int x:{16,88,102}){
   int y=x==88?15:26;
   ink(0xffffff,.94);M(x,y-5);L(x+1,y-1);L(x+4,y);L(x+1,y+1);L(x,y+5);L(x-1,y+1);L(x-4,y);L(x-1,y-1);cairo_fill(c);
  }
  ink(0x95edff);
  if(name=="rain")for(int x=32;x<118;x+=16){M(x,82);L(x-6,96);stroke(3);}
  if(name=="snow")for(int x=32;x<118;x+=18){cairo_arc(c,x,89+4*sin(x),3,0,6.284);cairo_fill(c);}
  if(name=="mist")for(int y:{82,91}){M(28,y);L(111,y);stroke(3);}
  if(name=="storm"){ink(0xffe776);M(71,63);L(56,84);L(68,84);L(63,100);L(86,76);L(74,76);L(83,63);cairo_fill(c);}
  icon.save("wx_"+name+".png");
 }
}
