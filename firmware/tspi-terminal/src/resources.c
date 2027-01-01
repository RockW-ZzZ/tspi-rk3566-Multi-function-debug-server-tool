#include "resources.h"
#include <stdio.h>
#include <dirent.h>
#include <string.h>
#include <time.h>
#include <sys/statvfs.h>

typedef unsigned long long counter_t;
typedef struct {counter_t total,idle;} cpu_time_t;
typedef struct {char name[16];counter_t rx,tx;} link_t;
typedef struct {
    uint64_t ms;
    cpu_time_t cpu;
    int count;
    link_t links[32];
} sample_t;
static sample_t last;
static int cpu_percent(cpu_time_t a,cpu_time_t b){
    if(!a.total || b.total<=a.total || b.idle<a.idle)return -1;
    counter_t all=b.total-a.total,idle=b.idle-a.idle;
    if(idle>all)return -1;
    return (int)(((all-idle)*100+all/2)/all);
}
static void cpu_read(sample_t *s){
    FILE *f=fopen("/proc/stat","r");
    if(!f)return;
    counter_t t[8];
    /* user, nice, system, idle, iowait, irq, softirq, steal. Guest already included. */
    if(fscanf(f,"cpu %llu %llu %llu %llu %llu %llu %llu %llu",
              t,t+1,t+2,t+3,t+4,t+5,t+6,t+7)==8){
        for(int i=0;i<8;i++)s->cpu.total+=t[i];
        s->cpu.idle=t[3]+t[4];
    }
    fclose(f);
}
static void links_read(sample_t *s){
    FILE *f=fopen("/proc/net/dev","r");if(!f)return;
    char line[512];
    while(s->count<32 && fgets(line,sizeof line,f)){
        link_t *p=&s->links[s->count];
        if(sscanf(line," %15[^:]: %llu %*s %*s %*s %*s %*s %*s %*s %llu",
                  p->name,&p->rx,&p->tx)!=3)continue;
        /* Physical/gadget NICs only: do not count loopback, bridges and tunnels twice. */
        static const char *const prefix[]={"eth","wlan","otg","usb","wwan","ppp","en","wl","wwp","rmnet"};
        for(unsigned i=0;i<sizeof prefix/sizeof prefix[0];i++)
            if(!strncmp(p->name,prefix[i],strlen(prefix[i]))){s->count++;break;}
    }
    fclose(f);
}
static void link_rate(const sample_t *old,const sample_t *now,metrics_t *m){
    m->rx=m->tx=-1;
    if(!old->ms || now->ms<=old->ms || now->ms-old->ms>5000)return;
    uint64_t rx=0,tx=0;
    int matched=0;
    for(int i=0;i<now->count;i++)for(int j=0;j<old->count;j++){
        const link_t *a=&old->links[j],*b=&now->links[i];
        if(strcmp(a->name,b->name))continue;
        /* Replug/reconfigure can reset counters. Never turn a reset into a burst. */
        if(b->rx>=a->rx && b->tx>=a->tx){
            rx+=b->rx-a->rx;tx+=b->tx-a->tx;matched++;
        }
        break;
    }
    if(matched){
        m->rx=rx*1000/(now->ms-old->ms);
        m->tx=tx*1000/(now->ms-old->ms);
    }
}
static void memory_read(metrics_t *m){
    FILE *f=fopen("/proc/meminfo","r");if(!f)return;
    char line[160];counter_t total=0,avail=0;
    while(fgets(line,sizeof line,f)){
        if(sscanf(line,"MemTotal: %llu",&total)==1)continue;
        if(sscanf(line,"MemAvailable: %llu",&avail)==1 && total && avail<=total){
            m->ram_total=total*1024;m->ram_used=(total-avail)*1024;break;
        }
    }
    fclose(f);
}
static void gpu_read(metrics_t *m){
    FILE *f=fopen("/sys/class/devfreq/fde60000.gpu/load","r");
    int load;unsigned long hz=0;
    if(f){
        int n=fscanf(f,"%d@%luHz",&load,&hz);
        if(n>0 && load>=0 && load<=100)m->gpu=load;
        if(n==2 && hz)m->gpu_mhz=(int)(hz/1000000);
        fclose(f);
    }
    if(m->gpu<0){
        f=fopen("/sys/devices/platform/fde60000.gpu/utilisation","r");
        if(f){
            if(fscanf(f,"%d",&load)==1 && load>=0 && load<=100)m->gpu=load;
            fclose(f);
        }
    }
}
/* Zone numbers can vary with probe order. Match the RK3566 thermal types. */
static void thermal_read(metrics_t *m,const char *base){
    m->soc_mc=m->gpu_mc=TEMP_UNAVAILABLE;
    DIR *dir=opendir(base);
    if(!dir)return;
    struct dirent *entry;
    while((entry=readdir(dir))){
        if(strncmp(entry->d_name,"thermal_zone",12))continue;
        char path[512],type[64];
        int n=snprintf(path,sizeof path,"%s/%s/type",base,entry->d_name);
        if(n<4||n>=(int)sizeof path)continue;
        FILE *f=fopen(path,"r");
        if(!f)continue;
        int ok=fscanf(f,"%63s",type);
        fclose(f);
        if(ok!=1)continue;
        int *target=!strcmp(type,"soc-thermal")?&m->soc_mc:
                    !strcmp(type,"gpu-thermal")?&m->gpu_mc:NULL;
        if(!target)continue;
        strcpy(path+n-4,"temp");
        f=fopen(path,"r");
        if(!f)continue;
        long mc;char extra;
        if(fscanf(f,"%ld %c",&mc,&extra)==1 && mc>=-60000 && mc<150000)*target=(int)mc;
        fclose(f);
    }
    closedir(dir);
}
void resources_sample(metrics_t *out){
    struct timespec time={0};
    clock_gettime(CLOCK_BOOTTIME,&time);
    sample_t now={.ms=(uint64_t)time.tv_sec*1000+time.tv_nsec/1000000};
    cpu_read(&now);links_read(&now);
    if(out){
        *out=(metrics_t){.cpu=-1,.gpu=-1,.gpu_mhz=-1,.uptime=time.tv_sec};
        if(now.ms-last.ms<=5000)out->cpu=cpu_percent(last.cpu,now.cpu);
        link_rate(&last,&now,out);
        memory_read(out);gpu_read(out);
        thermal_read(out,"/sys/class/thermal");
        struct statvfs fs;
        if(!statvfs("/",&fs) && fs.f_blocks>=fs.f_bfree){
            out->disk_total=(uint64_t)fs.f_blocks*fs.f_frsize;
            out->disk_used=(uint64_t)(fs.f_blocks-fs.f_bfree)*fs.f_frsize;
        }
    }
    last=now;
}
