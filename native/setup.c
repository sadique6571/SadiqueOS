#define _GNU_SOURCE
#include <cairo.h>
#include <ft2build.h>
#include FT_FREETYPE_H
extern cairo_font_face_t *cairo_ft_font_face_create_for_ft_face(FT_Face,int);
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <linux/fs.h>
#include <linux/fb.h>
#include <linux/input.h>
#include <linux/kd.h>
#include <dirent.h>
#include <poll.h>
#include <math.h>
#include <zlib.h>
#include <errno.h>

enum {WELCOME, DISKS, CHECK, REVIEW, WRITE, VERIFY, DONE, REFUSED, FAILED};
static int page=0,percent=0,choice=0,count=0,consent=0,serial=-1;
static int mx=1016,my=555,screen,sw=1280,sh=720;
static double scale=1,ox,oy;
typedef struct { char path[32],model[60]; unsigned long long size; dev_t id; } Disk;
static Disk drives[64];
static unsigned long long first=4866048,base=11796480,extra=0;
static unsigned long long available(void){
    unsigned long long sectors=drives[choice].size/512;
    return sectors>first+base+33?(sectors-first-base-33)/2048:0;
}
static cairo_surface_t *logo;
static char caption[160];
static cairo_surface_t *surface,*backdrop;
static cairo_t *c;
static cairo_font_face_t *faces[2];
static unsigned char *fb;
static struct fb_fix_screeninfo fix;
#include "paint.h"

static void stage(int n,const char *s){
    page=n;percent=0;
    snprintf(caption,sizeof caption,"%s",s);
    draw();
    if(serial>=0)dprintf(serial,"SDQ_PAGE %d %d\n",page,choice);
}
static void progress(unsigned long long at,unsigned long long bytes){
    int v=at*100/bytes;
    if(v!=percent){percent=v;draw();}
}
static int emptydir(const char *p){
    DIR *d=opendir(p); if(!d)return 0;
    struct dirent *e;int ok=1;
    while((e=readdir(d)))if(e->d_name[0]!='.'){ok=0;break;}
    closedir(d);return ok;
}
static int eligible(const char *name,Disk *d){
    unsigned ctrl,ns;int len=0;
    int nv=sscanf(name,"nvme%un%u%n",&ctrl,&ns,&len)==2 && len>0 && !name[len];
    if(strlen(name)>18||(!nv && (strlen(name)!=3||strncmp(name,"sd",2)||name[2]<'a'||name[2]>'z')))return 0;
    char path[96],s[256];
    snprintf(path,sizeof path,"/sys/block/%s/device",name);
    char *real=realpath(path,NULL);
    int ata=real && !strstr(real,"/usb") && (nv?(strstr(real,"/pci") && strstr(real,"/nvme/")):strstr(real,"/ata")!=NULL);
    free(real);if(!ata)return 0;
    snprintf(path,sizeof path,"/sys/block/%s/removable",name);
    FILE *f=fopen(path,"r");if(!f)return 0;
    int fixed=fgetc(f)=='0';fclose(f);if(!fixed)return 0;
    snprintf(path,sizeof path,"/sys/block/%s/holders",name);
    if(!emptydir(path))return 0;
    snprintf(path,sizeof path,"/sys/block/%s",name);
    DIR *dir=opendir(path);if(!dir)return 0;
    struct dirent *e;int parts=0;
    while((e=readdir(dir)))if(!strncmp(e->d_name,name,strlen(name)))parts++;
    closedir(dir);if(parts)return 0;
    snprintf(path,sizeof path,"/sys/block/%s/device/model",name);
    f=fopen(path,"r");if(!f)return 0;
    if(!fgets(s,sizeof s,f))s[0]=0;
    fclose(f);s[strcspn(s,"\r\n")]=0;
    for(char *a=s;*a;a++)if(*a<32 || *a>126)*a='?';
    snprintf(d->model,sizeof d->model,"%.45s",s);
    snprintf(d->path,sizeof d->path,"/dev/%s",name);
    int fd=open(d->path,O_RDONLY|O_NOFOLLOW);
    if(fd<0)return 0;
    int ro=1,sector=0;struct stat st;
    int ok=!fstat(fd,&st)&&S_ISBLK(st.st_mode)&&!ioctl(fd,BLKGETSIZE64,&d->size)&&
        d->size>=8589934592ULL&&!ioctl(fd,BLKROGET,&ro)&&!ro&&!ioctl(fd,BLKSSZGET,&sector)&&sector==512;
    if(ok)d->id=st.st_rdev;
    close(fd);return ok;
}
static void scan(void){
    choice=count=consent=0;
    DIR *dir=opendir("/sys/block");
    struct dirent *e;
    if(dir){
        for(int nv=0;nv<=1;nv++){
            rewinddir(dir);
            while(count<64&&(e=readdir(dir))){
                if((e->d_name[0]=='n')==nv && eligible(e->d_name,&drives[count]))count++;
            }
        }
        closedir(dir);
    }
    for(int i=0;i<count;i++)for(int j=i+1;j<count;j++){
        if(drives[i].path[5]==drives[j].path[5]&&strcmp(drives[i].path,drives[j].path)>0){
            Disk temp=drives[i];drives[i]=drives[j];drives[j]=temp;
        }
    }
    stage(DISKS,"");
}
#define CHUNK 1048576
static unsigned char block[CHUNK],other[CHUNK];
static int diskfd=-1;
static void release(void){
    if(diskfd>=0)close(diskfd);
    diskfd=-1;consent=0;
}
static void refuse(const char *s){release(); stage(REFUSED,s);}
static void inspect(void){
    Disk *d=&drives[choice];Disk now;struct stat st;
    stage(CHECK,"Looking for existing data");
    if(!eligible(d->path+5,&now)||now.id!=d->id||now.size!=d->size||strcmp(now.model,d->model))
        return refuse("The selected drive changed. Rescan before continuing.");
    diskfd=open(d->path,O_RDWR|O_EXCL|O_NOFOLLOW|O_CLOEXEC);
    if(diskfd<0||fstat(diskfd,&st)||st.st_rdev!=d->id)
        return refuse("Drive is busy or unavailable. No changes were made.");
    memset(other,0,sizeof other);
    for(unsigned long long off=0;off<d->size;){
        size_t n=d->size-off<CHUNK?d->size-off:CHUNK;
        if(pread(diskfd,block,n,off)!=(ssize_t)n||memcmp(block,other,n))
            return refuse("Existing data or a read error was found. No changes were made.");
        off+=n;progress(off,d->size);
    }
    extra=0;stage(REVIEW,"");
}
static int transfer(int verify){
    gzFile z=gzopen("SadiqueOS.raw.gz","rb");if(!z)return 0;
    const unsigned long long size=8589934592ULL;
    int ok=1;
    for(unsigned long long off=0;off<size;off+=CHUNK){
        if(gzread(z,block,CHUNK)!=CHUNK){ok=0;break;}
        if(verify){
            if(pread(diskfd,other,CHUNK,off)!=CHUNK||memcmp(block,other,CHUNK)){ok=0;break;}
        }else if(pwrite(diskfd,block,CHUNK,off)!=CHUNK){ok=0;break;}
        progress(off+CHUNK,size);
    }
    ok=ok&&gzread(z,block,1)==0&&gzeof(z);
    return gzclose(z)==Z_OK&&ok;
}
static int configure(void){
    if(extra>available()||fsync(diskfd))return 0;
    int fd=dup(diskfd);if(fd<0)return 0;
    char cmd[512],resize[180]="";
    if(extra)snprintf(resize,sizeof resize,"-d 5 -n 5:%llu:%llu -t 5:8300 -c 5:sdqdata",first,first+base+extra*2048-1);
    snprintf(cmd,sizeof cmd,"sgdisk -e -G %s /proc/self/fd/%d && sgdisk -v /proc/self/fd/%d",resize,fd,fd);
    int ok=system(cmd)==0;
    close(fd);
    return ok&&!fsync(diskfd);
}
static void install(void){
    if(!consent||diskfd<0||page!=REVIEW)return;
    stage(CHECK,"Checking the installation image");
    if(system("sha256sum -c SHA256SUMS")!=0)return refuse("Installer checksum failed. No changes were made.");
    stage(WRITE,"Writing OpenHarmony and the PC kernel");
    int ok=transfer(0)&&!fsync(diskfd);
    if(ok){
        stage(VERIFY,"Comparing the installed data with the image");
        ok=transfer(1)&&configure();
    }
    release();sync();
    stage(ok?DONE:FAILED,ok?"":"Installation incomplete. Do not boot this disk.");
}
#include "events.h"
