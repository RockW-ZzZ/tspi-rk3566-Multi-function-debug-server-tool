#include "../src/resources.c"
#include <unistd.h>
#include <sys/stat.h>
#include <stdlib.h>
#define CHECK(expr) do{if(!(expr)){fprintf(stderr,"line %d: %s\n",__LINE__,#expr);return 1;}}while(0)
int main(void){
    metrics_t m;
    char dir[]="/tmp/tspi-thermal-XXXXXX";
    CHECK(mkdtemp(dir));
    char old[4096];CHECK(getcwd(old,sizeof old)&&!chdir(dir));
    CHECK(!mkdir("thermal_zone7",0700)&&!mkdir("thermal_zone1",0700));
    const char *paths[]={"thermal_zone7/type","thermal_zone7/temp","thermal_zone1/type","thermal_zone1/temp"};
    const char *data[]={"soc-thermal","51250","gpu-thermal","46111"};
    for(int i=0;i<4;i++){
        FILE *f=fopen(paths[i],"w");CHECK(f);
        fprintf(f,"%s\n",data[i]);CHECK(!fclose(f));
    }
    thermal_read(&m,".");CHECK(m.soc_mc==51250&&m.gpu_mc==46111);
    FILE *bad=fopen(paths[3],"w");CHECK(bad);fputs("47000bad",bad);CHECK(!fclose(bad));
    thermal_read(&m,".");CHECK(m.soc_mc==51250&&m.gpu_mc==TEMP_UNAVAILABLE);
    for(int i=0;i<4;i++)CHECK(!unlink(paths[i]));
    CHECK(!rmdir("thermal_zone7")&&!rmdir("thermal_zone1")&&!chdir(old)&&!rmdir(dir));
    thermal_read(&m,dir);CHECK(m.soc_mc==TEMP_UNAVAILABLE&&m.gpu_mc==TEMP_UNAVAILABLE);
    CHECK(cpu_percent((cpu_time_t){100,75},(cpu_time_t){200,135})==40);
    CHECK(cpu_percent((cpu_time_t){100,75},(cpu_time_t){100,75})==-1);
    CHECK(cpu_percent((cpu_time_t){100,75},(cpu_time_t){5,3})==-1);
    sample_t a={.ms=1000,.count=2,.links={{"wlan0",180,200},{"otg0",400,700}}};
    sample_t b={.ms=3000,.count=3,.links={{"otg0",800,900},{"wlan0",380,400},{"eth0",90000,94000}}};
    link_rate(&a,&b,&m);CHECK(m.rx==300 && m.tx==200);
    b.links[0].rx=1;
    link_rate(&a,&b,&m);CHECK(m.rx==100 && m.tx==100);
    b.ms=9000;link_rate(&a,&b,&m);CHECK(m.rx==-1 && m.tx==-1);
    resources_sample(NULL);usleep(150000);resources_sample(&m);
    CHECK(m.cpu>=0 && m.cpu<=100 && m.gpu>=-1 && m.gpu<=100);
    CHECK(m.uptime && m.ram_total && m.ram_used<=m.ram_total);
    CHECK(m.disk_total && m.disk_used<=m.disk_total);
    printf("CPU %d%%, GPU %d%%, RAM %llu MiB, disk %llu MiB, up %llu s\n",
        m.cpu,m.gpu,(unsigned long long)(m.ram_used>>20),
        (unsigned long long)(m.disk_used>>20),(unsigned long long)m.uptime);
    return 0;
}
