#include "rotation.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>

static lv_display_t *screen;
static lv_indev_t *touch;
static int angle;
static const char *state_dir;

int rotation_angle(void){return angle;}

static bool valid(int n){return n==0 || n==90 || n==180 || n==270;}

int rotation_load(const char *directory){
    if(!directory)return 0;
    char path[512],s[8]={0};
    if(snprintf(path,sizeof path,"%s/rotation",directory)>=(int)sizeof path)return 0;
    int fd=open(path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK);
    if(fd<0)return 0;
    ssize_t n=read(fd,s,sizeof s);
    close(fd);
    if(n>0 && s[n-1]=='\n')n--;
    if(n==2 && !memcmp(s,"90",2))return 90;
    if(n==3 && !memcmp(s,"180",3))return 180;
    if(n==3 && !memcmp(s,"270",3))return 270;
    return 0;
}

/* Store only a confirmed angle. Interrupted previews never change the startup value. */
bool rotation_save(void){
    if(!state_dir)return false;
    char tmp[512],path[512],s[8];
    if(snprintf(tmp,sizeof tmp,"%s/.rotation.XXXXXX",state_dir)>=(int)sizeof tmp ||
       snprintf(path,sizeof path,"%s/rotation",state_dir)>=(int)sizeof path)return false;
    int fd=mkstemp(tmp);
    if(fd<0)return false;
    int n=snprintf(s,sizeof s,"%d\n",angle);
    bool ok=write(fd,s,n)==n && fsync(fd)==0;
    if(close(fd)!=0 || !ok || rename(tmp,path)!=0){unlink(tmp);return false;}
    int dir=open(state_dir,O_RDONLY|O_DIRECTORY|O_CLOEXEC);
    if(dir>=0){fsync(dir);close(dir);}
    return true;
}

/* The panel is always 480x800. Angles denote clockwise rotation of its content.
   LVGL evdev swaps raw axes before applying these (possibly descending) ranges. */
touch_axes_t rotation_axes(int degrees){
    bool swap=degrees==90 || degrees==270;
    int x=(swap?PANEL_H:PANEL_W)-1,y=(swap?PANEL_W:PANEL_H)-1;
    bool flip_x=degrees==180 || degrees==270,flip_y=degrees==90 || degrees==180;
    return (touch_axes_t){swap,flip_x?x:0,flip_y?y:0,flip_x?0:x,flip_y?0:y};
}
void rotation_set(int degrees){
    if(!valid(degrees))degrees=0;
    angle=degrees;
    touch_axes_t a=rotation_axes(angle);
    lv_display_set_resolution(screen,a.swap?PANEL_H:PANEL_W,a.swap?PANEL_W:PANEL_H);
    if(touch){
        lv_evdev_set_swap_axes(touch,a.swap);
        lv_evdev_set_calibration(touch,a.x0,a.y0,a.x1,a.y1);
        lv_indev_reset(touch,NULL);
        lv_indev_wait_release(touch);
    }
    lv_obj_invalidate(lv_display_get_screen_active(screen));
}
void rotation_init(lv_display_t *display,lv_indev_t *pointer,const char *directory){
    screen=display;touch=pointer;state_dir=directory;
    rotation_set(rotation_load(directory));
}

/* LVGL supplies a tightly packed dirty rectangle. Write physical rows in order,
   including when a logical row becomes a physical column. No extra full screen. */
void rotation_blit(uint8_t *fb,size_t stride,const lv_area_t *a,
                   const uint8_t *pixels,int bytes,int degrees){
    int w=lv_area_get_width(a),h=lv_area_get_height(a);
    if(!degrees){
        for(int y=0;y<h;y++)
            memcpy(fb+(a->y1+y)*stride+a->x1*bytes,pixels+y*w*bytes,w*bytes);
        return;
    }
    int left,top,cols,rows,base,dx,dy;
    if(degrees==90){
        left=PANEL_W-1-a->y2;top=a->x1;cols=h;rows=w;
        base=(h-1)*w;dx=-w;dy=1;
    }else if(degrees==180){
        left=PANEL_W-1-a->x2;top=PANEL_H-1-a->y2;cols=w;rows=h;
        base=w*h-1;dx=-1;dy=-w;
    }else{
        left=a->y1;top=PANEL_H-1-a->x2;cols=h;rows=w;
        base=w-1;dx=w;dy=-1;
    }
    for(int y=0;y<rows;y++){
        uint8_t *dst=fb+(top+y)*stride+left*bytes;
        int src=base+y*dy;
        if(bytes==4){
            for(int x=0;x<cols;x++,src+=dx)memcpy(dst+4*x,pixels+4*src,4);
        }else{
            for(int x=0;x<cols;x++,src+=dx)memcpy(dst+2*x,pixels+2*src,2);
        }
    }
}
