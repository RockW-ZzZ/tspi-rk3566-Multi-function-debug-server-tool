#include "view.h"
#include <time.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <stdlib.h>
#include <stdint.h>
#include <fcntl.h>
#include <linux/fb.h>
#include <sys/ioctl.h>
static uint32_t ms(void){
    struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);
    return (uint32_t)((uint64_t)t.tv_sec*1000+t.tv_nsec/1000000);
}
static uint32_t buf[480*800];
static void flush(lv_display_t *d,const lv_area_t *a,uint8_t *p){lv_display_flush_ready(d);}
static int test(int capture){
    lv_display_t *d=lv_display_create(480,800);
    lv_display_set_color_format(d,LV_COLOR_FORMAT_XRGB8888);
    lv_display_set_flush_cb(d,flush);lv_display_set_buffers(d,buf,NULL,sizeof buf,LV_DISPLAY_RENDER_MODE_FULL);
    update_ui();
    for(int i=0;i<COUNT;i++){
        draw_page(i);lv_refr_now(d);
        if(!hits)return 10;
        for(int h=0;h<hits;h++){
            hit_t z=hit[h];
            if(z.x<0||z.y<0||z.x+z.w>480||z.y+z.h>800||z.w<72||z.h<72)return 11;
            for(int j=0;j<h;j++){
                hit_t r=hit[j];
                if(r.x<z.x+z.w&&z.x<r.x+r.w&&r.y<z.y+z.h&&z.y<r.y+r.h)return 12;
            }
            lv_obj_send_event(z.obj,LV_EVENT_CLICKED,NULL);if(!ui_pending())return 13;
        }
        if(capture){
            char name[32];snprintf(name,sizeof name,"screen-%02d.rgb",i);
            FILE *f=fopen(name,"wb");if(!f)return 14;
            for(int k=0;k<480*800;k++){uint32_t p=buf[k];fputc(p>>16,f);fputc(p>>8,f);fputc(p,f);}
            if(fclose(f))return 15;
        }
    }
    printf("LVGL 9.0.0 / %d live screen layouts OK\n",COUNT);return 0;
}
int main(int argc,char **argv){
    lv_init();lv_tick_set_cb(ms);
    if(argc==2&&(!strcmp(argv[1],"--test")||!strcmp(argv[1],"--render")))return test(!strcmp(argv[1],"--render"));
    if(argc!=3){fputs("Use tspi_ui /dev/fbN /dev/input/eventN\n",stderr);return 1;}
    struct fb_var_screeninfo v;
    int fd=open(argv[1],O_RDWR);
    if(fd<0||ioctl(fd,FBIOGET_VSCREENINFO,&v)<0||v.xres!=480||v.yres!=800||(v.bits_per_pixel!=32&&v.bits_per_pixel!=16))return 2;
    close(fd);
    lv_display_t *display=lv_linux_fbdev_create();lv_linux_fbdev_set_file(display,argv[1]);
    if(lv_display_get_horizontal_resolution(display)!=480||lv_display_get_vertical_resolution(display)!=800)return 3;
    lv_indev_t *dev=lv_evdev_create(LV_INDEV_TYPE_POINTER,argv[2]);if(!dev)return 4;
    lv_indev_set_display(dev,display);
    update_ui();uint32_t last=ms();
    for(;;){
        lv_timer_handler();
        if(ui_pending()||(ms()-last>=1800&&lv_indev_get_state(dev)==LV_INDEV_STATE_RELEASED)){
            update_ui();last=ms();
        }
        usleep(8000);
    }
}
