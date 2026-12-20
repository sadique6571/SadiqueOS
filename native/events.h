static int click(int key){
    int mouse=key==BTN_LEFT;
    int back=mouse?within(430,530,196,52):key==KEY_ESC;
    int go=mouse?within(918,530,196,52):key==KEY_ENTER||key==KEY_KPENTER;
    if(page==WELCOME){
        if(back)return 1;
        if(go)scan();
    }else if(page==DISKS){
        if(back)stage(WELCOME,"");
        else if(go){if(count)inspect();else scan();}
        else if(key==KEY_DOWN&&choice+1<count)choice++;
        else if(key==KEY_UP&&choice>0)choice--;
        else if(mouse)for(int i=0;i<3;i++){
            int n=choice/3*3+i;
            if(n<count&&within(430,271+i*64,684,55)){choice=n;break;}
        }
    }else if(page==REVIEW){
        if(back){release();scan();}
        else if(key==KEY_HOME||key==KEY_END||key==KEY_LEFT||key==KEY_RIGHT||
                (mouse&&within(711,380,403,54))){
            if(key==KEY_HOME||(mouse&&mx<822))extra=0;
            else if(key==KEY_END||(mouse&&mx>=1000))extra=available();
            else if(key==KEY_LEFT||(mouse&&mx<898))extra=extra>1024?extra-1024:0;
            else extra=extra+1024>available()?available():extra+1024;
            consent=0;
        }
        else if((mouse&&within(430,443,684,58))||key==KEY_SPACE)consent=!consent;
        else if(go&&consent)install();
    }else if(page==REFUSED&&(go||back))scan();
    else if((page==DONE||page==FAILED)&&go)return 1;
    return 0;
}
static void init_graphics(int preview){
    if(!preview){
        screen=open("/dev/fb0",O_RDWR);
        struct fb_var_screeninfo v;
        if(screen<0||ioctl(screen,FBIOGET_FSCREENINFO,&fix)||ioctl(screen,FBIOGET_VSCREENINFO,&v)||
           v.bits_per_pixel!=32||v.red.offset!=16||v.green.offset!=8||v.blue.offset!=0||
           v.xoffset||v.yoffset||fix.line_length<v.xres*4||fix.smem_len<(size_t)fix.line_length*v.yres)exit(2);
        sw=v.xres;sh=v.yres;
        fb=mmap(NULL,fix.smem_len,PROT_READ|PROT_WRITE,MAP_SHARED,screen,0);
        if(fb==MAP_FAILED)exit(2);
        int tty=open("/dev/tty1",O_RDWR);
        if(tty>=0)ioctl(tty,KDSETMODE,KD_GRAPHICS);
        serial=open("/dev/ttyS0",O_WRONLY|O_NOCTTY|O_NONBLOCK);
    }
    scale=fmin(sw/1280.,sh/720.);ox=(sw-scale*1280)/2;oy=(sh-scale*720)/2;
    FT_Library lib;
    if(FT_Init_FreeType(&lib))exit(3);
    for(int i=0;i<2;i++){
        FT_Face face;
        if(FT_New_Face(lib,i?"bold.ttf":"regular.ttf",0,&face))exit(4);
        faces[i]=cairo_ft_font_face_create_for_ft_face(face,0);
    }
    logo=cairo_image_surface_create_from_png("brand.png");
    if(cairo_surface_status(logo))exit(5);
    backdrop=cairo_image_surface_create(CAIRO_FORMAT_RGB24,sw,sh);
    c=cairo_create(backdrop);cairo_scale(c,sw/1280.,sh/720.);wallpaper();cairo_destroy(c);
    surface=cairo_image_surface_create(CAIRO_FORMAT_RGB24,sw,sh);c=cairo_create(surface);
}
int main(int argc,char **argv){
    if(argc==2&&!strcmp(argv[1],"--preview")){
        init_graphics(1);
        drives[0]=(Disk){"/dev/sda","Data drive",8589934592ULL,0};
        drives[1]=(Disk){"/dev/nvme0n1","NVMe SSD",68719476736ULL,0};
        count=2;choice=1;consent=1;
        for(int i=0;i<9;i++){
            char path[32];snprintf(path,sizeof path,"preview%d.png",i);
            stage(i,"Checking the selected disk");percent=45;draw();
            cairo_surface_write_to_png(surface,path);
        }
        return 0;
    }
    if(argc!=1||getppid()!=1)return 1;
    if(chdir("/")!=0)return 2;
    init_graphics(0);
    FILE *plan=fopen("/plan","r");
    if(!plan||fscanf(plan,"%llu %llu",&first,&base)!=2||!first||!base||first>=16777216||base>=16777216||first+base>16777183)return 6;
    fclose(plan);
    if(chdir("/media")!=0)return 2;
    stage(WELCOME,"");
    struct pollfd fds[64];int n=0;
    for(int i=0;i<64;i++){
        char path[40];snprintf(path,sizeof path,"/dev/input/event%d",i);
        int fd=open(path,O_RDONLY|O_NONBLOCK);
        if(fd>=0)fds[n++]=(struct pollfd){.fd=fd,.events=POLLIN};
    }
    if(!n)return 3;
    while(poll(fds,n,-1)>0){
        int refresh=0;
        for(int i=0;i<n;i++)if(fds[i].revents&POLLIN){
            struct input_event ev;
            while(read(fds[i].fd,&ev,sizeof ev)==sizeof ev){
                if(ev.type==EV_REL){
                    if(ev.code==REL_X)mx=fmin(1279,fmax(0,mx+ev.value));
                    if(ev.code==REL_Y)my=fmin(719,fmax(0,my+ev.value));
                    if(ev.code==REL_WHEEL)click(ev.value<0?KEY_DOWN:KEY_UP);
                    refresh=1;
                }else if(ev.type==EV_ABS&&(ev.code==ABS_X||ev.code==ABS_Y)){
                    struct input_absinfo range;
                    if(!ioctl(fds[i].fd,EVIOCGABS(ev.code),&range)&&range.maximum>range.minimum){
                        double t=(double)(ev.value-range.minimum)/(range.maximum-range.minimum);
                        if(ev.code==ABS_X)mx=(int)((t*sw-ox)/scale);
                        else my=(int)((t*sh-oy)/scale);
                        refresh=1;
                    }
                }else if(ev.type==EV_KEY&&ev.value==1){
                    if(click(ev.code))return 0;
                    refresh=1;
                }
            }
        }
        if(refresh)draw();
    }
    return 1;
}
