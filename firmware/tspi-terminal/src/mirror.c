#define _GNU_SOURCE
#include "mirror.h"
#include "view.h"
#include "rotation.h"
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <errno.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>

static int listener=-1,client=-1;
static uint32_t accepted;
static unsigned char rgb[PANEL_W*PANEL_H*3];
static unsigned long long frame;
static lv_indev_t *mouse;
static lv_point_t position;
static bool down;
static void read_mouse(lv_indev_t *dev,lv_indev_data_t *data){
    (void)dev;
    data->point=position;
    data->state=down?LV_INDEV_STATE_PRESSED:LV_INDEV_STATE_RELEASED;
}

/* The systemd runtime directory is owned by tspi:tspi and inaccessible to others. */
bool mirror_init(lv_display_t *display,const char *path){
    struct sockaddr_un addr={.sun_family=AF_UNIX};
    if(strlen(path)>=sizeof addr.sun_path)return false;
    strcpy(addr.sun_path,path);
    listener=socket(AF_UNIX,SOCK_SEQPACKET|SOCK_NONBLOCK|SOCK_CLOEXEC,0);
    if(listener<0)return false;
    unlink(path);
    mode_t old=umask(0117);
    int rc=bind(listener,(struct sockaddr *)&addr,sizeof addr);
    umask(old);
    if(rc<0||listen(listener,8)<0){
        close(listener);listener=-1;return false;
    }
    mouse=lv_indev_create();
    lv_indev_set_type(mouse,LV_INDEV_TYPE_POINTER);
    lv_indev_set_display(mouse,display);
    lv_indev_set_read_cb(mouse,read_mouse);
    lv_indev_set_mode(mouse,LV_INDEV_MODE_EVENT);
    return true;
}

/* Use logical dirty rectangles before panel rotation. No reads from /dev/fb or /dev/input. */
void mirror_flush(lv_display_t *d,const lv_area_t *a,const uint8_t *src,int bytes){
    if(listener<0)return;
    int width=lv_display_get_horizontal_resolution(d);
    for(int y=a->y1;y<=a->y2;y++){
        unsigned char *p=rgb+3*(y*width+a->x1);
        for(int x=a->x1;x<=a->x2;x++,src+=bytes,p+=3){
            if(ui_mask(x,y)){p[0]=10;p[1]=29;p[2]=38;}
            else if(bytes==4){p[0]=src[2];p[1]=src[1];p[2]=src[0];}
            else{
                unsigned v=src[0]+(src[1]<<8);
                p[0]=((v>>11)*255)/31;p[1]=(((v>>5)&63)*255)/63;p[2]=((v&31)*255)/31;
            }
        }
    }
    if(lv_display_flush_is_last(d))frame++;
}

/* Pass an anonymous snapshot, never block LVGL on a slow browser or leave a file on disk. */
static void snapshot(int width,int height,unsigned long long seen){
    int fd=-1;
    if(!frame)return;
    if(seen!=frame){
        fd=memfd_create("panel-rgb",MFD_CLOEXEC);
        if(fd<0)return;
        if(write(fd,rgb,sizeof rgb)!=(ssize_t)sizeof rgb){close(fd);return;}
    }
    char header[128];
    int len=snprintf(header,sizeof header,"%d %d %llu %llu",width,height,frame,(unsigned long long)ui_token());
    struct iovec io={header,(size_t)len};
    struct msghdr msg={.msg_iov=&io,.msg_iovlen=1};
    union {struct cmsghdr align;char bytes[CMSG_SPACE(sizeof(int))];} control={0};
    if(fd>=0){
        msg.msg_control=control.bytes;msg.msg_controllen=sizeof control.bytes;
        struct cmsghdr *c=CMSG_FIRSTHDR(&msg);
        c->cmsg_level=SOL_SOCKET;c->cmsg_type=SCM_RIGHTS;c->cmsg_len=CMSG_LEN(sizeof fd);
        memcpy(CMSG_DATA(c),&fd,sizeof fd);
    }
    sendmsg(client,&msg,MSG_NOSIGNAL);
    if(fd>=0)close(fd);
}

void mirror_poll(lv_display_t *display,bool released){
    if(listener<0)return;
    if(client<0){
        client=accept4(listener,NULL,NULL,SOCK_NONBLOCK|SOCK_CLOEXEC);
        if(client<0)return;
        accepted=lv_tick_get();
    }
    char buf[100]={0};
    ssize_t n=recv(client,buf,sizeof buf-1,MSG_TRUNC);
    if(n<0 && (errno==EAGAIN||errno==EWOULDBLOCK) && lv_tick_elaps(accepted)<150)return;
    int width=lv_display_get_horizontal_resolution(display),height=lv_display_get_vertical_resolution(display);
    unsigned long long key;
    int x,y;
    char extra;
    if(n>0 && n<(ssize_t)sizeof buf && (size_t)n==strlen(buf)){
        if(sscanf(buf,"get %20llu%c",&key,&extra)==1)snapshot(width,height,key);
        else if(sscanf(buf,"scroll %20llu %3d%c",&key,&y,&extra)==2){
            bool valid=released&&!ui_pending()&&key==ui_token()&&ui_scroll(y);
            send(client,valid?"OK":"STALE",valid?2:5,MSG_NOSIGNAL);
        }
        else if(sscanf(buf,"tap %20llu %6d %6d%c",&key,&x,&y,&extra)==3){
            bool valid=released && !ui_pending() && key==ui_token() && x>=0 && y>=0 && x<width && y<height;
            if(valid){
                position=(lv_point_t){x,y};
                down=true;lv_indev_read(mouse);
                down=false;lv_indev_read(mouse);
            }
            send(client,valid?"OK":"STALE",valid?2:5,MSG_NOSIGNAL);
        }
    }
    close(client);client=-1;
}
