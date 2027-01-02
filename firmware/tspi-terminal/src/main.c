#include "view.h"
#include "rotation.h"
#include "language.h"
#include "mirror.h"
#include <sys/mman.h>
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
    rotation_init(d,NULL,NULL);
    update_ui();
    const char *suffix[]={"","-ivory","-pink"};
    for(int theme=0;theme<THEME_COUNT;theme++){
    ui_render_theme(theme);
    for(int lang=0;lang<2;lang++){
    language_set(lang);
    for(int angle=0;angle<360;angle+=90){
      rotation_set(angle);
      int width=lv_display_get_horizontal_resolution(d),height=lv_display_get_vertical_resolution(d);
      for(int i=0;i<COUNT;i++){
        draw_page(i);lv_refr_now(d);
        if(!hits)return 10;
        for(int h=0;h<hits;h++){
            hit_t z=hit[h];
            int minimum=(i==HID_KEYS||i==BROWSER||i==VIEWER||i==MB_EDIT)?38:(i==WIFI_ENTRY||i==TARGET_EDIT)&&z.y>=(width==800?170:370)&&z.y<(width==800?390:690)?39:72;
            bool strip=i==FILES&&width==480&&lv_obj_get_parent(z.obj)!=lv_screen_active();
            if(z.x<0||z.y<0||(z.x+z.w>width&&!strip)||z.w>width||
               (z.y+z.h>height&&lv_obj_get_parent(z.obj)==lv_screen_active())||z.w<minimum||z.h<minimum)return 11;
            for(int j=0;j<h;j++){
                hit_t r=hit[j];if(lv_obj_get_parent(z.obj)!=lv_obj_get_parent(r.obj))continue;
                if(r.x<z.x+z.w&&z.x<r.x+r.w&&r.y<z.y+z.h&&z.y<r.y+r.h)return 12;
            }
            lv_obj_send_event(z.obj,LV_EVENT_CLICKED,NULL);if(!ui_pending())return 13;
        }
        if(capture){
            char name[40];
            if(angle)snprintf(name,sizeof name,"screen-%02d-%d%s%s.rgb",i,angle,lang?"-en":"",suffix[theme]);
            else snprintf(name,sizeof name,"screen-%02d%s%s.rgb",i,lang?"-en":"",suffix[theme]);
            FILE *f=fopen(name,"wb");if(!f)return 14;
            for(int k=0;k<480*800;k++){uint32_t p=buf[k];fputc(p>>16,f);fputc(p>>8,f);fputc(p,f);}
            if(fclose(f))return 15;
        }
    }
      printf("LVGL 9.0.0 / %s / %d live screen layouts at %d degrees OK\n",lang?"en":"zh",COUNT,angle);
    }
    }
    }
    return 0;
}
static uint8_t *fb;
static size_t stride;
static int bytes;
static void panel_flush(lv_display_t *d,const lv_area_t *a,uint8_t *pixels){
    mirror_flush(d,a,pixels,bytes);
    rotation_blit(fb,stride,a,pixels,bytes,rotation_angle());
    lv_display_flush_ready(d);
}
int main(int argc,char **argv){
    lv_init();lv_tick_set_cb(ms);
    if(argc==2&&(!strcmp(argv[1],"--test")||!strcmp(argv[1],"--render")))return test(!strcmp(argv[1],"--render"));
    if(argc!=3){fputs("Use tspi_ui /dev/fbN /dev/input/eventN\n",stderr);return 1;}
    struct fb_var_screeninfo v;
    int fd=open(argv[1],O_RDWR);
    if(fd<0||ioctl(fd,FBIOGET_VSCREENINFO,&v)<0||v.xres!=480||v.yres!=800||(v.bits_per_pixel!=32&&v.bits_per_pixel!=16))return 2;
    struct fb_fix_screeninfo f;
    if(ioctl(fd,FBIOGET_FSCREENINFO,&f)<0)return 3;
    bytes=v.bits_per_pixel/8;stride=f.line_length;
    size_t offset=(size_t)v.yoffset*stride+(size_t)v.xoffset*bytes;
    if(((size_t)v.xoffset+PANEL_W)*bytes>stride ||
       offset+(PANEL_H-1)*stride+PANEL_W*bytes>f.smem_len)return 3;
    fb=mmap(NULL,f.smem_len,PROT_READ|PROT_WRITE,MAP_SHARED,fd,0);
    if(fb==MAP_FAILED)return 3;
    fb+=offset;
    ioctl(fd,FBIOBLANK,FB_BLANK_UNBLANK);
    close(fd);
    lv_display_t *display=lv_display_create(PANEL_W,PANEL_H);
    lv_display_set_color_format(display,bytes==4?LV_COLOR_FORMAT_XRGB8888:LV_COLOR_FORMAT_RGB565);
    lv_display_set_flush_cb(display,panel_flush);
    lv_display_set_buffers(display,buf,NULL,800*64*bytes,LV_DISPLAY_RENDER_MODE_PARTIAL);
    lv_indev_t *dev=lv_evdev_create(LV_INDEV_TYPE_POINTER,argv[2]);if(!dev)return 4;
    lv_indev_set_display(dev,display);
    rotation_init(display,dev,"/var/lib/tspi-panel");
    ui_set_touch(dev);
    lv_display_trigger_activity(display);
    if(!mirror_init(display,"/run/tspi-panel/screen.sock"))perror("panel mirror");
    ui_start(LANGUAGE_PATH);
    lv_refr_now(display);
    uint32_t last=ms();
    for(;;){
        lv_timer_handler();
        bool released=lv_indev_get_state(dev)==LV_INDEV_STATE_RELEASED;
        if(ui_due(ms()-last,released)){
            update_ui();lv_refr_now(display);last=ms();
        }
        mirror_poll(display,released);
        usleep(8000);
    }
}
