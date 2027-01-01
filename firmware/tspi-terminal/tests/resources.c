#include "../src/resources.c"
#include <unistd.h>
#define CHECK(expr) do{if(!(expr)){fprintf(stderr,"line %d: %s\n",__LINE__,#expr);return 1;}}while(0)
int main(void){
    metrics_t m;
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
