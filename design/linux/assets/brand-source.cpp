// Reproducible 1280 x 720 boot artwork. Link with libcairo.so.2.
#include <cmath>
#include <algorithm>
#include <cstdio>
#include <cstdint>
#include <string>
using namespace std;
using P=void*;
extern "C" {
P cairo_image_surface_create(int,int,int);
P cairo_create(P); void cairo_destroy(P); void cairo_surface_destroy(P);
unsigned char* cairo_image_surface_get_data(P);
void cairo_surface_mark_dirty(P); void cairo_surface_flush(P);
int cairo_surface_write_to_png(P,const char*);
void cairo_set_source_rgba(P,double,double,double,double);
void cairo_paint(P);void cairo_set_source_surface(P,P,double,double);
void cairo_move_to(P,double,double);void cairo_line_to(P,double,double);
void cairo_curve_to(P,double,double,double,double,double,double);
void cairo_arc(P,double,double,double,double,double);
void cairo_fill(P); void cairo_stroke(P);void cairo_set_line_width(P,double);
void cairo_select_font_face(P,const char*,int,int);
void cairo_set_font_size(P,double);void cairo_text_extents(P,const char*,double*);
void cairo_show_text(P,const char*);void cairo_close_path(P);
P cairo_pattern_create_linear(double,double,double,double);
void cairo_pattern_add_color_stop_rgba(P,double,double,double,double,double);
void cairo_set_source(P,P);void cairo_pattern_destroy(P);
void cairo_save(P);void cairo_restore(P);void cairo_translate(P,double,double);
void cairo_scale(P,double,double);
}
P c;
struct Canvas{
 P s,ctx;
 Canvas(int w=1280,int h=720):s(cairo_image_surface_create(0,w,h)),ctx(cairo_create(s)){use();}
 void use(){c=ctx;}
 void save(string path){if(cairo_surface_write_to_png(s,path.c_str())) throw "PNG write failed";}
 ~Canvas(){cairo_destroy(ctx);cairo_surface_destroy(s);}
};
void ink(int a,double b=1){cairo_set_source_rgba(c,(a>>16)/255.,(a>>8&255)/255.,(a&255)/255.,b);}
void paste(Canvas&v,int x=0,int y=0){cairo_set_source_surface(c,v.s,x,y);cairo_paint(c);}
void grad(double x,double y,double x2,double y2,int a,int b,int d,double alpha=1){
 P p=cairo_pattern_create_linear(x,y,x2,y2);double t=0;
 for(int v:{a,b,d}){cairo_pattern_add_color_stop_rgba(p,t,(v>>16)/255.,(v>>8&255)/255.,(v&255)/255.,alpha);t+=.5;}
 cairo_set_source(c,p);cairo_pattern_destroy(p);
}
void label(string s,double x,double y,double size,int col,bool bold=false,bool center=true){
 cairo_select_font_face(c,"DejaVu Sans",0,bold);cairo_set_font_size(c,size);
 double e[6];cairo_text_extents(c,s.c_str(),e);ink(col);
 cairo_move_to(c,center?x-e[4]/2:x,y);cairo_show_text(c,s.c_str());
}
void M(double x,double y){cairo_move_to(c,x,y);}
void L(double x,double y){cairo_line_to(c,x,y);}
void C(double a,double b,double d,double e,double f,double g){cairo_curve_to(c,a,b,d,e,f,g);}
void stroke(double w){cairo_set_line_width(c,w);cairo_stroke(c);}
void box(double x,double y,double w,double h,double r){
 for(int i=0;i<4;i++)cairo_arc(c,x+((i==0||i==3)?w-r:r),y+(i<2?h-r:r),r,(i-1)*M_PI/2+M_PI/2,(i+1)*M_PI/2);
 cairo_close_path(c);
}
void brand(double x,double y,double k){
 cairo_save(c);cairo_translate(c,x,y);cairo_scale(c,k,k);
 grad(-46,-40,40,25,0x9bffff,0x27dbff,0x414dff);
 M(48,-42);L(8,-42);C(-33,-42,-54,-18,-34,2);L(-18,15);
 C(-25,-8,12,-10,29,-22);C(37,-27,43,-34,48,-42);cairo_fill(c);
 grad(-35,-8,39,22,0x496aff,0xbfa4ff,0x7e36f1);
 M(-48,42);L(-8,42);C(33,42,54,18,34,-2);L(18,-15);
 C(25,8,-12,10,-29,22);C(-37,27,-43,34,-48,42);cairo_fill(c);
 cairo_restore(c);
}
double bell(double v){return exp(-v*v);}
void sky(Canvas &base){
 auto pix=(uint32_t*)cairo_image_surface_get_data(base.s);
 for(int j=0;j<720;j++)for(int i=0;i<1280;i++){
 double x=i/1280.,y=j/720.,r=6,g=9,b=30;
 auto add=[&](double a,double R,double G,double B){r+=R*a;g+=G*a;b+=B*a;};
 add(bell((x-.46)*2)*bell((y-.32)*2),17,13,47);
 add(bell((x-.16)*3)*bell((y-.14)*3),34,9,82);
 add(bell((x-.92)*3)*bell((y-.91)*3),0,44,84);
 for(int side:{0,1}){
 double u=side?1-x:x,v=side?1-y:y;
 double fade=bell(u*2.35);
 for(int n=0;n<4;n++){
 double t=v-(.64-.16*n-1.65*u+.094*sin(u*11+n*.38+1.9)+.079*sin(7*u-1));
 double a=fade*(bell(t/(t<0?.12:.016))*.52+bell(t/.0018)*.43+bell(t/.042)*.19);
 if((n==0&&side)||n==3)add(a,3,168,198);
 else if(n==1)add(a,68,49,210);
 else add(a,118,37,207);
 for(int q=1;q<6;q++)add(fade*bell((t+.005*q*(.8+sin(u*8)*.7))/.0008),10,12,24);
 }}
 double noise=((i*197+j*313+i*j*17)%53)/26.-1;
 auto ch=[&](double t){return clamp(int(t+noise),0,255);};
 *pix++=0xff000000|(ch(r)<<16)|(ch(g)<<8)|ch(b);
 }
 cairo_surface_mark_dirty(base.s);
}
void card(bool active){
 box(1,1,478,62,17);if(active)grad(0,0,480,64,0x144667,0x283b81,0x512782);else ink(0x171b42);cairo_fill(c);
 box(1,1,478,62,17);if(active)grad(0,0,480,0,0x70f9ff,0x729aff,0xde99ff);else ink(0x363960);stroke(active?2:1);
 ink(active?0xd7fbff:0x929fc5);M(443,26);L(449,32);L(443,38);stroke(2);
}
void icon(bool start){
 ink(start?0xa8fcff:0xc5cbfa);
 if(start){M(7,3);L(22,13);L(7,23);cairo_close_path(c);cairo_fill(c);}
 else{box(2,4,22,18,3);stroke(1.7);M(6,9);L(10,13);L(6,17);M(13,17);L(19,17);stroke(1.6);}
}
int main(int argc,char**){
 if(argc==3){Canvas logo(192,192);brand(96,96,1.94);logo.save("brand.png"); Canvas skybg;sky(skybg);brand(640,278,1.4);label("SadiqueOS",640,422,64,0xffffff,true);label("S A D I Q U E O S   L I N U X     /     x 6 4",640,476,17,0x94edff,true);skybg.save("sadique.png");
 Canvas pc;sky(pc);brand(640,144,.88);label("SadiqueOS",640,244,49,0xffffff,true);
 label("S A D I Q U E O S   L I N U X     /     x 6 4",640,281,14,0x98eaff,true);
 label("↑  ↓   Select         Enter   Start",640,619,16,0xb5bee3);
 pc.save("menu.png");
 for(int i=0;i<2;i++){
   Canvas row(480,64);card(!i);row.save(i?"idle_c.png":"active_c.png");
   Canvas ic(52,26);cairo_translate(c,26,0);icon(!i);ic.save(i?"tools.png":"normal.png");
 }
 return 0;}
 Canvas base;sky(base);
 {Canvas desk;paste(base);brand(640,180,1.15);desk.save("desktop.png");}
 Canvas menu;paste(base);brand(640,144,.82);label("SadiqueOS",640,244,49,0xffffff,true);
 label("S A D I Q U E O S   L I N U X    /    L I V E",640,281,13,0xa6baff,true);
 label("↑  ↓   Select         Enter   Start",640,619,16,0xb5bee3);
 {Canvas bg;paste(menu);Canvas idle(480,64);card(false);bg.use();paste(idle,400,316);paste(idle,400,394);paste(idle,400,472);bg.save("menu.png");}
 for(int i=0;i<3;i++){
 Canvas line(480,64);card(!i);line.save(i?"idle.png":"active.png");
 Canvas ic(52,26);cairo_translate(c,26,0);if(i==1){ink(0xb9d9ff);box(4,2,18,22,2);stroke(1.5);for(int y:{8,13,18}){M(8,y);L(18,y);stroke(1.5);}}else icon(!i);ic.save(i==1?"office.png":i?"debug.png":"normal.png");
 menu.use();paste(line,400,316+i*78);paste(ic,400,335+i*78);
 label(i==1?"Office  -  Writer and Calc":i?"Boot with messages":"Start SadiqueOS",470,356+i*78,20,i?0xc1c7e0:0xffffff,false,false);
 }
 menu.use();label("Starting in 5 s",640,577,15,0x95e8fc);menu.save("grub.png");
 Canvas boot;paste(base);brand(640,282,1.18);label("SadiqueOS",640,419,66,0xffffff,true);
 boot.save("splash.png");
 for(int f=0;f<60;f++){
 Canvas wave(440,88);double phase=M_PI*f/30;
 for(int n=0;n<3;n++)for(int w:{16,8,3,1}){
 grad(30,0,410,0,0x4ffaff,0x7393ff,0xe091ff,w==16?.035:w==8?.09:w==3?.25:1);
 P layer=c;cairo_save(c);
 for(int i=0;i<=420;i++){
 double t=i/420.,env=pow(sin(t*M_PI),2);
 double y=44+env*(16*sin(12*t-phase+n*2.094)+6*sin(t*19+phase+n));
 if(i)L(i+10,y);else M(10,y);}
 cairo_set_line_width(c,w);cairo_stroke(c);cairo_restore(layer);
 }
 char name[64];snprintf(name,sizeof(name),"w%02d.png",f);wave.save(name);
 if(argc>1||f==8){
 Canvas frame;paste(boot);paste(wave,420,454);
 if(f==8)frame.save("boot.png");
 if(argc>1){snprintf(name,sizeof(name),"frame%02d.png",f);frame.save(name);}
 }
 }
}
