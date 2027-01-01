/* Local touchscreen only. Leave the Cockpit pointer free to navigate and preview. */
#include <fcntl.h>
#include <poll.h>
#include <errno.h>
enum {H_LEFT=900,H_RIGHT,H_MIDDLE,H_DRAG,H_SHIFT,H_CTRL,H_ALT,H_GUI,H_SYMBOL,H_FN,H_CLEAR,
      H_KEY=1000,H_ASCII=1200,H_LIMIT=1328};
static int hid_mod,hid_layer,hid_drag,hid_ready,hid_retry,hid_feedback;
static uint32_t hid_activity,hid_message_time;
static void hid_notice(int state){
    hid_feedback=state;
    hid_message_time=lv_tick_get();
}
#ifdef TSPI_UI_TEST
static int (*hid_test_sink)(int keyboard,const uint8_t *report,size_t length);
#endif
static int hid_write(int keyboard,const uint8_t *report){
    size_t n=keyboard?8:4;
#ifdef TSPI_UI_TEST
    return hid_test_sink&&hid_test_sink(keyboard,report,n);
#else
    if(!work_live)return 0;
    int fd=open(keyboard?"/run/tspi-hid/keyboard":"/run/tspi-hid/mouse",O_WRONLY|O_NONBLOCK|O_CLOEXEC);
    if(fd<0)return 0;
    ssize_t written=write(fd,report,n);
    if(written<0&&errno==EAGAIN){
        struct pollfd p={.fd=fd,.events=POLLOUT};
        if(poll(&p,1,32)>0&&(p.revents&POLLOUT))written=write(fd,report,n);
    }
    close(fd);
    return written==(ssize_t)n;
#endif
}
static int hid_connected(void){
#ifdef TSPI_UI_TEST
    return hid_test_sink!=NULL;
#else
    if(!work_live)return 0;
    char state[24]={0};
    FILE *f=fopen("/run/tspi-hid/state","r");
    if(!f)return 0;
    int ready=fgets(state,sizeof state,f)&&!strcmp(state,"configured\n");
    fclose(f);
    return ready&&access("/run/tspi-hid/keyboard",W_OK)==0&&access("/run/tspi-hid/mouse",W_OK)==0;
#endif
}
static void hid_up(int keyboard){
    uint8_t neutral[8]={0};
    if(hid_write(keyboard,neutral))hid_retry&=~(1<<keyboard);
    else {hid_retry|=1<<keyboard;hid_notice(2);}
}
static void hid_clear(void){
    if(hid_drag||hid_retry&1)hid_up(0);
    if(hid_retry&2)hid_up(1);
    hid_drag=hid_mod=hid_layer=0;
}
/* A busy endpoint must not leave a button down after navigation. */
static void hid_tick(void){
    static uint32_t last;
    if(hid_drag&&lv_tick_elaps(hid_activity)>15000)hid_clear();
    if(!hid_retry||lv_tick_elaps(last)<80)return;
    last=lv_tick_get();
    if(hid_connected())hid_clear();
}
static int hid_pointer(int buttons,int dx,int dy,int scroll){
    uint8_t report[]={buttons,(uint8_t)dx,(uint8_t)dy,(uint8_t)scroll};
    if(!hid_ready||hid_retry)return 0;
    if(!hid_write(0,report)){hid_notice(2);return 0;}
    hid_activity=lv_tick_get();return 1;
}
static void hid_tap(int buttons){
    if(hid_drag){hid_clear();return;}
    if(hid_pointer(buttons,0,0,0))hid_up(0);
}
static int hid_usage(int c,int *modifiers){
    if(c>='a'&&c<='z')return 4+c-'a';
    if(c>='A'&&c<='Z'){*modifiers|=2;return 4+c-'A';}
    const char *plain="1234567890-=[]\\;'`,./",*upper="!@#$%^&*()_+{}|:\"~<>?";
    static const uint8_t ids[]={30,31,32,33,34,35,36,37,38,39,45,46,47,48,49,51,52,53,54,55,56};
    if(c==' ')return 44;
    if(c<=0||c>126)return 0;
    const char *p=strchr(plain,c);
    if(p)return ids[p-plain];
    p=strchr(upper,c);
    if(p){*modifiers|=2;return ids[p-upper];}
    return 0;
}
static void hid_type(int action){
    int mods=hid_mod;
    int usage=action>=H_ASCII?hid_usage(action-H_ASCII,&mods):action-H_KEY;
    hid_mod=0;
    if(usage<0||usage>101||(!usage&&!mods)||hid_retry||!hid_ready)return;
    uint8_t report[8]={mods,0,usage};
    if(hid_write(1,report))hid_up(1);else hid_notice(2);
}
static void hid_action(int action,int local){
    if(!local){hid_notice(1);return;}
    hid_feedback=0;
    if(action==H_CLEAR){hid_clear();return;}
    if(action==H_SYMBOL||action==H_FN){
        int layer=action==H_SYMBOL?1:2;
        hid_layer=hid_layer==layer?0:layer;
        return;
    }
    if(!hid_ready){hid_notice(2);return;}
    switch(action){
        case H_LEFT:hid_tap(1);break;
        case H_RIGHT:hid_tap(2);break;
        case H_MIDDLE:hid_tap(4);break;
        case H_DRAG:
            if(hid_drag)hid_clear();
            else hid_drag=hid_pointer(1,0,0,0);
            break;
        case H_SHIFT:hid_mod^=2;break;
        case H_CTRL:hid_mod^=1;break;
        case H_ALT:hid_mod^=4;break;
        case H_GUI:
            if(hid_mod==8)hid_type(H_KEY);
            else hid_mod^=8;
            break;
        default:if(action>=H_KEY)hid_type(action);break;
    }
}
typedef struct {int x,y,x0,y0,wheel,moved,down;} pad_motion;
static pad_motion finger;
static void hid_motion(lv_event_code_t ev,int wheel,int x,int y){
    if(ev==LV_EVENT_PRESSED){
        finger=(pad_motion){.x=x,.y=y,.x0=x,.y0=y,.down=1};
        return;
    }
    if(!finger.down)return;
    if(ev==LV_EVENT_PRESS_LOST){finger.down=0;return;}
    if(ev==LV_EVENT_PRESSING||ev==LV_EVENT_RELEASED){
        if(abs(x-finger.x0)+abs(y-finger.y0)>5)finger.moved=1;
        if(finger.moved){
            int dx=x-finger.x,dy=y-finger.y;
            finger.x=x;finger.y=y;
            if(wheel){
                finger.wheel-=dy;
                int notches=finger.wheel/24;
                if(notches&&hid_pointer(hid_drag,0,0,notches))finger.wheel-=notches*24;
            }else if(dx||dy){
                int gain=abs(dx)+abs(dy)>12?3:2;
                hid_pointer(hid_drag,LV_CLAMP(-127,dx*gain,127),LV_CLAMP(-127,dy*gain,127),0);
            }
        }
        if(ev==LV_EVENT_RELEASED){
            if(!finger.moved&&!wheel)hid_tap(1);
            finger.down=0;
        }
    }
}
static void hid_surface(lv_event_t *event){
    lv_indev_t *dev=lv_indev_active();
    if(!dev||dev!=physical_touch)return;
    lv_point_t p;lv_indev_get_point(dev,&p);
    hid_motion(lv_event_get_code(event),(int)(intptr_t)lv_event_get_user_data(event),p.x,p.y);
}
static lv_obj_t *touch_surface(int x,int y,int w,int h,int wheel){
    lv_obj_t *b=box(root,x,y,w,h,wheel?TEAL:PANEL,EDGE,18,-1);
    lv_obj_add_flag(b,LV_OBJ_FLAG_CLICKABLE|LV_OBJ_FLAG_PRESS_LOCK);
    lv_event_code_t events[]={LV_EVENT_PRESSED,LV_EVENT_PRESSING,LV_EVENT_RELEASED,LV_EVENT_PRESS_LOST};
    for(int i=0;i<4;i++)lv_obj_add_event_cb(b,hid_surface,events[i],(void*)(intptr_t)wheel);
    return b;
}
static void pad_page(void){
    int x=wide?12:14,y=wide?94:136,w=wide?567:364,h=wide?286:434;
    lv_obj_t *pad=touch_surface(x,y,w,h,0);
    int cx=w/2,cy=h/2;
    for(int i=-2;i<=2;i++)for(int j=-1;j<=1;j++)box(pad,cx+i*20-3,cy+j*20-35,6,6,BLUE,0,3,-1);
    C(pad,hid_drag?"拖动中 · 轻触松开":"滑动移动 · 轻触左键",24,hid_drag?GREEN:WHITE,cx,cy+32);
    C(pad,"仅限本机触摸",20,DIM,cx,cy+72);
    lv_obj_t *wheel=touch_surface(x+w+10,y,78,h,1);
    C(wheel,"↑",29,GREEN,38,38);
    C(wheel,"滚动",20,WHITE,38,h/2);
    C(wheel,"↓",24,GREEN,38,h-39);
    const char *txt[]={"左键",hid_drag?"松开":"拖动","右键"};
    int actions[]={H_LEFT,H_DRAG,H_RIGHT};
    for(int i=0;i<3;i++)button(wide?679:14+i*154,wide?94+i*99:582,wide?109:144,wide?88:96,
                               txt[i],actions[i],i==1&&hid_drag);
    footer(0,2,"中键",H_MIDDLE,0);
    footer(1,2,"屏幕键盘",HID_KEYS,1);
}
static void hk(int row,int col,int units,const char *label,int target,int lit){
    int step=wide?71:42,height=wide?49:91;
    int w=step*units-4,h=height-5;
    lv_obj_t *b=box(root,11+col*step,(wide?94:136)+row*height,w,h,lit?GREEN:PANEL,EDGE,9,target);
    span(b,label,20,lit?BG:target<H_KEY?BLUE:WHITE,1,w-2,h/2-1,1);
}
static void hid_keyboard(void){
    const char *normal[]={"1234567890","qwertyuiop[","asdfghjkl;'","zxcvbnm,./]"};
    const char *shift[]={"!@#$%^&*()","QWERTYUIOP{","ASDFGHJKL:\"","ZXCVBNM<>?}"};
    const char *symbols[]={"!@#$%^&*()","-_=+[]{}\\|`","~;:'\",./?<>","1234567890/"};
    if(hid_layer==2){
        for(int i=0;i<12;i++){
            char key[6];snprintf(key,sizeof key,"F%d",i+1);
            hk(i/5,(i%5)*2,2,key,H_KEY+58+i,0);
        }
        hk(0,10,1,"BS",H_KEY+42,0);
        hk(1,10,1,"Esc",H_KEY+41,0);
        hk(2,4,2,"Home",H_KEY+74,0);hk(2,6,2,"End",H_KEY+77,0);hk(2,8,3,"Insert",H_KEY+73,0);
        hk(3,0,3,"PgUp",H_KEY+75,0);hk(3,3,3,"PgDn",H_KEY+78,0);
        hk(3,6,3,"Caps",H_KEY+57,0);hk(3,9,2,"PrtSc",H_KEY+70,0);
    }else{
        for(int r=0;r<4;r++){
            const char *keys=hid_layer?symbols[r]:(hid_mod&2)?shift[r]:normal[r];
            for(int j=0;keys[j];j++){
                char cap[2]={keys[j],0};
                hk(r,j,1,cap,H_ASCII+keys[j],0);
            }
        }
        hk(0,10,1,"BS",H_KEY+42,0);
    }
    hk(4,0,1,"Ctl",H_CTRL,hid_mod&1);hk(4,1,1,"Alt",H_ALT,hid_mod&4);
    hk(4,2,2,"Shift",H_SHIFT,hid_mod&2);hk(4,4,2,"Win",H_GUI,hid_mod&8);
    hk(4,6,1,"Esc",H_KEY+41,0);hk(4,7,1,"←",H_KEY+80,0);hk(4,8,1,"↑",H_KEY+82,0);
    hk(4,9,1,"↓",H_KEY+81,0);hk(4,10,1,"→",H_KEY+79,0);
    hk(5,0,1,"Fn",H_FN,hid_layer==2);hk(5,1,1,"#+",H_SYMBOL,hid_layer==1);
    hk(5,2,2,"Tab",H_KEY+43,0);hk(5,4,3,"Space",H_ASCII+32,0);
    hk(5,7,2,"Del",H_KEY+76,0);hk(5,9,2,"Enter",H_KEY+40,1);
    footer(0,2,"清除组合键",H_CLEAR,0);footer(1,2,"触控板",HID_PAD,1);
}
static void input_page(void){
    hid_ready=hid_connected();
    if(!hid_ready|| (hid_drag&&lv_tick_elaps(hid_activity)>15000))hid_clear();
    if(hid_ready&&hid_retry)hid_clear();
    if(lv_tick_elaps(hid_message_time)>1800)hid_feedback=0;
    const char *state=hid_feedback==1?"仅限本机触摸":hid_feedback==2?"检查 OTG":hid_ready?"已连接":"未连接";
    int color=hid_ready&&!hid_feedback?GREEN:AMBER;
    if(!wide)tag(root,302,63,164,48,state,color,TEAL);
    else span(root,state,20,color,335,500,44,1);
    if(page==HID_PAD)pad_page();else hid_keyboard();
}
