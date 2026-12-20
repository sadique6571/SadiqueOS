// Map the four verified GPT partitions to fixed block nodes before OHOS init.
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <linux/dm-ioctl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
static int control;
static union { struct dm_ioctl header; char buf[4096]; } msg;
static struct dm_ioctl *request(int i) {
    memset(&msg,0,sizeof msg);
    struct dm_ioctl *d=&msg.header;
    d->version[0]=4;
    d->data_size=sizeof msg;
    d->data_start=sizeof *d;
    snprintf(d->name,sizeof d->name,"sadique%d",i);
    return d;
}
static void run(unsigned long op) {
    if(ioctl(control,op,&msg)<0){perror("SadiqueOS device mapper");exit(1);}
}
int main(int argc,char **argv){
    if(argc!=2||getppid()!=1)return 1;
    FILE *f=fopen("/sys/class/misc/device-mapper/dev","r");
    unsigned a,b;
    if(!f||fscanf(f,"%u:%u",&a,&b)!=2)return 2;
    fclose(f);
    if(mknod("/pc/control",S_IFCHR|0600,makedev(a,b)))return 3;
    control=open("/pc/control",O_RDWR);
    if(control<0)return 4;
    unlink("/pc/control");
    for(int i=0;i<4;i++){
        char path[128];unsigned long long size;
        snprintf(path,sizeof path,"/sys/class/block/%s%d/dev",argv[1],i+2);
        f=fopen(path,"r");
        if(!f||fscanf(f,"%u:%u",&a,&b)!=2)return 5;
        fclose(f);
        snprintf(path,sizeof path,"/sys/class/block/%s%d/size",argv[1],i+2);
        f=fopen(path,"r");
        if(!f||fscanf(f,"%llu",&size)!=1||!size)return 6;
        fclose(f);
        struct dm_ioctl *d=request(i);
        run(DM_DEV_CREATE);
        if(minor(d->dev)!=(unsigned)i)return 7;
        d=request(i);
        struct dm_target_spec *t=(void*)(msg.buf+d->data_start);
        strcpy(t->target_type,"linear");
        t->length=size;
        int len=snprintf((char*)(t+1),80,"%u:%u 0",a,b);
        t->next=(sizeof *t+len+8)&~7u;
        d->target_count=1;
        run(DM_TABLE_LOAD);
        request(i);
        run(DM_DEV_SUSPEND);
        printf("SAD_MAP: %s%d mapped to dm-%d\n",argv[1],i+2,i);
    }
    return 0;
}
