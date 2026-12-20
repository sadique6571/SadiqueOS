#define WHITE 0xf6f7ff
#define PALE 0xbecbec
#define CYAN 0x68e6ff
static void color(int rgb,double a){
    cairo_set_source_rgba(c,(rgb>>16)/255.,((rgb>>8)&255)/255.,(rgb&255)/255.,a);
}
static void box(double x,double y,double w,double h,double r){
    r=fmin(r,fmin(w,h)/2);
    cairo_new_sub_path(c);cairo_arc(c,x+w-r,y+r,r,-M_PI/2,0);
    cairo_arc(c,x+w-r,y+h-r,r,0,M_PI/2);cairo_arc(c,x+r,y+h-r,r,M_PI/2,M_PI);
    cairo_arc(c,x+r,y+r,r,M_PI,1.5*M_PI);cairo_close_path(c);
}
static void glass(int x,int y,int w,int h,int r,int fill,double a,int rim){
    box(x,y,w,h,r);color(fill,a);cairo_fill_preserve(c);color(rim,.58);
    cairo_set_line_width(c,1);cairo_stroke(c);
}
static void shine(double x,double y,double w,double h,int r){
    if(w<1)return;
    box(x,y,w,h,r);cairo_pattern_t *g=cairo_pattern_create_linear(x,y,x+w,y+h);
    cairo_pattern_add_color_stop_rgb(g,0,.0,.66,.9);
    cairo_pattern_add_color_stop_rgb(g,.55,.24,.3,1);
    cairo_pattern_add_color_stop_rgb(g,1,.56,.13,.93);
    cairo_set_source(c,g);cairo_fill(c);cairo_pattern_destroy(g);
}
static void label(int x,int y,const char *s,int size,int bold,int rgb,int center){
    cairo_set_font_face(c,faces[bold]);cairo_set_font_size(c,size);color(rgb,1);
    cairo_text_extents_t t;cairo_text_extents(c,s,&t);
    cairo_move_to(c,x-(center?t.x_advance/2:0),y);cairo_show_text(c,s);
}
static int within(int x,int y,int w,int h){return mx>=x&&mx<x+w&&my>=y&&my<y+h;}
static void btn(int x,const char *s,int active){
    if(active)shine(x,530,196,52,16);
    else glass(x,530,196,52,16,0x192a5a,.7,0x6780c4);
    if(within(x,530,196,52)){box(x,530,196,52,16);color(WHITE,.13);cairo_fill(c);}
    label(x+98,563,s,16,1,WHITE,1);
}
static void wallpaper(void){
    cairo_pattern_t *g=cairo_pattern_create_linear(0,0,1280,720);
    cairo_pattern_add_color_stop_rgb(g,0,.14,.025,.39);
    cairo_pattern_add_color_stop_rgb(g,.47,.018,.046,.18);
    cairo_pattern_add_color_stop_rgb(g,1,.05,.035,.25);
    cairo_set_source(c,g);cairo_paint(c);cairo_pattern_destroy(g);
    for(int k=0;k<3;k++){
        cairo_save(c);
        if(k==1){cairo_translate(c,1280,0);cairo_scale(c,-1,1);}
        if(k==2){cairo_translate(c,1280,720);cairo_scale(c,-1,-1);}
        for(int i=-130;i<=130;i++){
            double a=exp(-abs(i)*.048);
            cairo_move_to(c,-100,250+i*2+k*76);
            cairo_curve_to(c,360,940+i,720,870-i,1410,62+i*3);
            color(i>0?0x8935ff:0x196afe,.03+.23*a);cairo_set_line_width(c,3);cairo_stroke(c);
        }
        cairo_move_to(c,-100,250+k*76);cairo_curve_to(c,360,940,720,870,1410,62);
        color(CYAN,.85);cairo_set_line_width(c,1.5);cairo_stroke(c);cairo_restore(c);
    }
}
static void symbol(int id,double x,double y,double size,int tint){
    cairo_save(c);cairo_translate(c,x,y);cairo_scale(c,size/24,size/24);
    color(tint,1);cairo_set_line_width(c,1.8);
    cairo_set_line_cap(c,CAIRO_LINE_CAP_ROUND);cairo_set_line_join(c,CAIRO_LINE_JOIN_ROUND);
#define M(x,y) cairo_move_to(c,x,y)
#define L(x,y) cairo_line_to(c,x,y)
    switch(id){
        case 0: box(2,3,20,14,3);M(12,17);L(12,21);M(7,21);L(17,21);M(9,7);L(13,10);L(9,13);break;
        case 1: box(2,13,20,8,3);M(2,16);L(5,5);L(19,5);L(22,16);M(16,17);L(18,17);break;
        case 2: box(4,3,16,18,3);M(8,8);L(16,8);M(8,13);L(11,16);L(16,11);break;
        case 3: M(12,2);L(12,15);M(6,9);L(12,15);L(18,9);M(3,15);L(3,21);L(21,21);L(21,15);break;
        case 4: cairo_new_sub_path(c);cairo_arc(c,12,12,10,0,2*M_PI);M(7,12);L(11,16);L(17,9);break;
        case 5: box(1,6,22,12,2);box(5,9,6,6,1);M(15,10);L(19,10);M(15,14);L(19,14);break;
    }
    cairo_stroke(c);cairo_restore(c);
#undef M
#undef L
}
static void draw(void){
    cairo_save(c);
    cairo_set_source_surface(c,backdrop,0,0);cairo_paint(c);
    cairo_translate(c,ox,oy);cairo_scale(c,scale,scale);
    char line[192];
    int step=page==WELCOME?0:(page==DISKS||page==REFUSED||(page==CHECK&&!consent))?1:page==REVIEW?2:page==DONE?4:3;
    glass(108,88,1064,544,34,0x081336,.94,0x788cff);
    glass(126,106,256,508,24,0x252463,.6,0x5664aa);
    cairo_save(c);cairo_translate(c,151,138);cairo_scale(c,.26,.26);
    cairo_set_source_surface(c,logo,0,0);cairo_paint(c);cairo_restore(c);
    label(217,172,"SadiqueOS",23,1,WHITE,0);
    const char *steps[]={"Welcome","Choose disk","Review","Install","Finish"};
    for(int i=0;i<5;i++){
        int y=246+i*55;
        if(step==i)glass(145,y-28,219,44,14,0x3a4092,.76,0x809aff);
        symbol(i<step?4:i,159,y-18,23,i<=step?CYAN:PALE);
        if(i==step)shine(145,y-17,4,22,2);
        label(199,y,steps[i],16,i==step,i==step?WHITE:PALE,0);
    }
    label(156,562,"OpenHarmony  /  PC",15,1,WHITE,0);
    label(156,586,"x64   •   UEFI",14,0,PALE,0);
    label(430,159,"SADIQUEOS    /    SETUP",14,1,CYAN,0);
    const char *titles[]={"Welcome to SadiqueOS","Choose a drive","Checking your disk","Review installation","Installing SadiqueOS","Verifying installation","Installation complete","Drive not changed","Installation stopped"};
    label(430,216,titles[page],34,1,WHITE,0);
    if(page==WELCOME){
        label(430,266,"Set up your PC with OpenHarmony and the SadiqueOS kernel.",18,0,PALE,0);
        const char *left[]={"Language","Keyboard","Time zone","Install type"};
        const char *right[]={"English (US)","US","Pakistan   /   Asia–Karachi","Clean install   •   SATA or NVMe"};
        glass(430,296,684,199,20,0x243668,.52,0x475d96);
        for(int i=0;i<4;i++){
            label(456,336+43*i,left[i],16,0,PALE,0);
            label(656,336+43*i,right[i],16,1,WHITE,0);
        }
        btn(430,"Power off",0);btn(918,"Get started  →",1);
    }else if(page==DISKS){
        label(430,252,"SATA or NVMe  •  8 GiB minimum  •  512-byte sectors",17,0,PALE,0);
        if(!count)label(430,342,"No eligible drives. Check SATA or NVMe.",19,1,WHITE,0);
        for(int i=choice/3*3;i<count && i<choice/3*3+3;i++){
            int y=271+(i%3)*64;
            glass(430,y,684,55,14,i==choice?0x31448f:0x192952,.84,i==choice?CYAN:0x5b70ae);
            glass(450,y+14,35,26,6,0x226ec4,.58,CYAN);
            symbol(drives[i].path[5]=='n'?5:1,457,y+16,21,CYAN);
            snprintf(line,sizeof line,"%.24s",drives[i].model);
            label(504,y+34,line,16,1,WHITE,0);
            label(803,y+34,drives[i].path,15,0,PALE,0);
            snprintf(line,sizeof line,"%.1f GiB",drives[i].size/1073741824.);
            label(1026,y+34,line,16,1,CYAN,1);
        }
        label(430,481,"USB, read-only and partitioned disks are excluded.",15,0,PALE,0);
        label(430,504,count>3?"Use ↑ / ↓ for more drives. Each disk is checked before use.":"Existing data is protected. Install on a separate empty disk.",15,0,PALE,0);
        btn(430,"Back",0);btn(918,count?"Check drive  →":"Rescan",1);
    }else if(page==REVIEW){
        Disk *d=&drives[choice];
        snprintf(line,sizeof line,"%.22s   •   %s   •   %.1f GiB",d->model,d->path,d->size/1073741824.);
        label(430,258,line,18,1,CYAN,0);
        label(430,297,"The drive is empty. Setup will create five GPT partitions.",17,0,WHITE,0);
        double data=(base/2048+extra)/1024.;
        double freeSpace=(available()-extra)/1024.;
        double total=first/2097152.+data+freeSpace;
        int system= fmax(10,684*(first/2097152.)/total);
        int user=fmin(684-system,fmax(10,684*data/total));
        glass(430,318,684,15,7,0x354575,1,0x475d96);
        shine(430,318,system-2,15,6);
        box(430+system,318,user,15,6);color(CYAN,.92);cairo_fill(c);
        snprintf(line,sizeof line,"System + boot   %.2f GiB       Data   %.2f GiB       Unallocated   %.2f GiB",first/2097152.,data,freeSpace);
        label(430,364,line,15,0,PALE,0);
        label(430,411,"Data partition size",17,1,WHITE,0);
        int edges[]={711,822,898,1000,1114};
        const char *options[]={"Default","− 1","+ 1 GiB","Use all"};
        for(int j=0;j<4;j++){
            int x=edges[j],w=edges[j+1]-x-6;
            int active=(j==0&&!extra)||(j==3&&extra&&extra==available());
            glass(x,383,w,43,12,active?0x374ba0:0x192a56,.95,active?CYAN:0x506097);
            label(x+w/2,410,options[j],15,1,active?WHITE:CYAN,1);
        }
        glass(430,443,684,58,14,0x243668,.6,consent?CYAN:0x667aba);
        glass(449,460,24,24,6,consent?0x0086ad:0x101735,1,CYAN);
        if(consent)label(461,479,"✓",18,1,WHITE,1);
        snprintf(line,sizeof line,"Install on %s and create the partitions shown above.",d->path);
        label(489,478,line,14,1,WHITE,0);
        btn(430,"Back",0);btn(918,"Install now",consent);
    }else if(page==DONE||page==REFUSED||page==FAILED){
        label(430,287,page==DONE?"The disk image and partition table were checked.":caption,17,0,PALE,0);
        if(page==DONE){
            snprintf(line,sizeof line,"SadiqueOS   /   %s",drives[choice].path);
            label(430,347,line,24,1,CYAN,0);
            label(430,408,"Power off, remove the installer and boot the selected disk.",17,0,WHITE,0);
        }
        btn(918,page==REFUSED?"Choose again":"Power off",1);
    }else{
        label(430,278,caption,19,0,WHITE,0);
        snprintf(line,sizeof line,"%s   •   %.32s",drives[choice].path,drives[choice].model);
        label(430,318,line,16,0,PALE,0);
        glass(430,370,684,16,8,0x1f325e,1,0x41598c);
        shine(430,370,6.84*percent,16,8);
        snprintf(line,sizeof line,"%d%%",percent);
        label(430,435,line,26,1,CYAN,0);
        label(430,490,"Keep your PC connected to power during setup.",16,0,PALE,0);
    }
    label(640,680,"English (US)      /      Pakistan      /      SadiqueOS experimental build",14,0,WHITE,1);
    cairo_move_to(c,mx,my);cairo_rel_line_to(c,1,23);cairo_rel_line_to(c,6,-6);cairo_rel_line_to(c,5,9);
    cairo_rel_line_to(c,4,-2);cairo_rel_line_to(c,-5,-9);cairo_rel_line_to(c,9,-1);cairo_close_path(c);
    color(WHITE,1);cairo_fill_preserve(c);color(0,1);cairo_stroke(c);
    cairo_restore(c);cairo_surface_flush(surface);
    if(fb)for(int y=0;y<sh;y++)memcpy(fb+(size_t)y*fix.line_length,cairo_image_surface_get_data(surface)+(size_t)y*sw*4,sw*4);
}
