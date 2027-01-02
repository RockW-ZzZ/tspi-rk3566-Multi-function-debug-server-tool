/* Local touchscreen only. Leave the Cockpit pointer free to navigate and preview. */
#include <fcntl.h>
#include <poll.h>
#include <errno.h>
enum {H_LEFT=900,H_RIGHT,H_MIDDLE,H_DRAG,H_SHIFT,H_CTRL,H_ALT,H_GUI,H_SYMBOL,H_FN,H_CLEAR,H_LOCK,H_HIDE,H_WIPE,H_SHORT,H_QUICK,
      H_KEY=1000,H_ASCII=1200,H_LIMIT=1328};
static int hid_mod,hid_layer,hid_drag,hid_ready,hid_retry,hid_feedback,hid_locked;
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
    hid_drag=hid_mod=hid_layer=hid_locked=0;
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
static char hid_line[129],hid_combo[48];
static int hid_hidden;
static uint32_t hid_stamp;
static const struct shortcut {const char *name;uint8_t mods,key;} shortcuts[]={
    {"Ctrl+C",1,6},{"Ctrl+V",1,25},{"Ctrl+X",1,27},
    {"Ctrl+A",1,4},{"Ctrl+Z",1,29},{"Ctrl+S",1,22},
    {"Ctrl+Shift+Esc",3,41},{"Ctrl+Alt+Del",5,76},
    {"Alt+Tab",4,43},{"Alt+F4",4,61},{"Ctrl+Alt+T",5,23}
};
static void preview_clear(void){
    explicit_bzero(hid_line,sizeof hid_line);
    explicit_bzero(hid_combo,sizeof hid_combo);
}
static void mod_text(char *dst,size_t size,int mask){
    snprintf(dst,size,"%s%s%s%s",mask&1?"Ctrl+":"",mask&4?"Alt+":"",
             mask&2?"Shift+":"",mask&8?"Win+":"");
}
/* This is a local echo of accepted reports. The host's IME and editor are private. */
static void preview_key(int mods,int usage){
    hid_stamp=lv_tick_get();
    hid_combo[0]=0;
    size_t n=strlen(hid_line);
    if(usage==42&&!mods){
        if(n)hid_line[n-1]=0;
        return;
    }
    if(usage==40&&!mods){preview_clear();return;}
    if(!(mods&~2)){
        for(int c=32;c<127;c++){
            int m=0;
            if(hid_usage(c,&m)!=usage||m!=mods||!usage)continue;
            if(n==sizeof hid_line-1){memmove(hid_line,hid_line+1,n);n--;}
            hid_line[n]=(char)c;hid_line[n+1]=0;
            return;
        }
    }
    if(!usage&&mods==8){strcpy(hid_combo,"Win");return;}
    mod_text(hid_combo,sizeof hid_combo,mods);
    char key[16]="";
    if(usage>=4&&usage<=29)key[0]='A'+usage-4;
    else if(usage>=58&&usage<=69)snprintf(key,sizeof key,"F%d",usage-57);
    else {
        static const char *names[83]={[40]="Enter",[41]="Esc",[42]="BS",[43]="Tab",[44]="Space",
          [57]="Caps",[70]="PrtSc",[73]="Insert",[74]="Home",[75]="PgUp",[76]="Del",
          [77]="End",[78]="PgDn",[79]="Right",[80]="Left",[81]="Down",[82]="Up"};
        if(usage<83&&names[usage])snprintf(key,sizeof key,"%s",names[usage]);
        else for(int c=33;c<127;c++){
            int m=0;
            if(hid_usage(c,&m)==usage&&!m){key[0]=c;break;}
        }
    }
    strncat(hid_combo,key,sizeof hid_combo-strlen(hid_combo)-1);
}
static void hid_send(int mods,int usage){
    if(usage<0||usage>101||(!usage&&!mods)||hid_retry||!hid_ready)return;
    uint8_t report[8]={mods,0,usage};
    if(hid_write(1,report)){
        hid_up(1);
        preview_key(mods,usage);
    }else hid_notice(2);
}
static void hid_type(int action){
    int mods=hid_mod;
    int usage=action>=H_ASCII?hid_usage(action-H_ASCII,&mods):action-H_KEY;
    if(!hid_locked||!usage)hid_mod=0;
    hid_send(mods,usage);
}
static void hid_action(int action,int local){
    if(!local){hid_notice(1);return;}
    hid_feedback=0;
    if(action==H_CLEAR){hid_clear();hid_combo[0]=0;return;}
    if(action==H_WIPE){preview_clear();return;}
    if(action==H_HIDE){hid_hidden=!hid_hidden;return;}
    if(action==H_SHORT){hid_layer=hid_layer==3?0:3;hid_mod=hid_locked=0;hid_combo[0]=0;return;}
    if(action==H_SYMBOL||action==H_FN){
        int layer=action==H_SYMBOL?1:2;
        hid_layer=hid_layer==layer?0:layer;
        return;
    }
    if(!hid_ready){hid_notice(2);return;}
    if(action>=H_QUICK&&action<H_QUICK+(int)(sizeof shortcuts/sizeof *shortcuts)){
        const struct shortcut *s=&shortcuts[action-H_QUICK];
        hid_send(s->mods,s->key);return;
    }
    if(action>=H_SHIFT&&action<=H_GUI)hid_combo[0]=0;
    switch(action){
        case H_LOCK:hid_locked=!hid_locked;if(!hid_locked)hid_mod=0;break;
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
    int step=wide?71:42,height=wide?42:79;
    int w=step*units-4,h=height-4;
    lv_obj_t *b=box(root,11+col*step,(wide?139:210)+row*height,w,h,lit?GREEN:PANEL,EDGE,9,target);
    span(b,label,20,lit?BG:target<H_KEY?BLUE:WHITE,1,w-2,h/2-1,1);
}
static void hid_cap(int x,int y,int w,int h,const char *label,int action,int lit){
    lv_obj_t *b=box(root,x,y,w,h,lit?GREEN:PANEL,EDGE,10,action);
    span(b,label,20,lit?BG:WHITE,3,w-4,h/2-1,1);
}
static void hid_preview(void){
    int y=wide?91:136,h=wide?44:66,w=wide?594:302;
    private_box=box(root,11,y,w,h,TEAL,EDGE,10,-1);
    char mods[32],mask[sizeof hid_line];
    mod_text(mods,sizeof mods,hid_mod);
    if(hid_hidden){
        memset(mask,'*',strlen(hid_line));mask[strlen(hid_line)]=0;
    }
    int hot=*hid_combo&&lv_tick_elaps(hid_stamp)<1200;
    int left=12;
    if(*mods&&!hot){
        int width=text_width(mods,&font_20);
        span(private_box,mods,20,BLUE,left,left+width,h/2-1,0);
        left+=width+6;
    }
    const char *s=hot?hid_combo:hid_hidden?mask:hid_line;
    if(!*s&&!*mods)s=tr("输入预览");
    while(*s&&text_width(s,&font_20)>w-left-20)s++;
    span(private_box,s,20,hot?GREEN:*hid_line?WHITE:DIM,left,w-16,h/2-1,0);
    if(!hot)box(private_box,LV_MIN(w-12,left+text_width(s,&font_20)+2),h/2-11,2,22,GREEN,0,1,-1);
    int x=w+18,bw=wide?85:71;
    hid_cap(x,y,bw,h,hid_hidden?"显示":"隐藏",H_HIDE,hid_hidden);
    hid_cap(x+bw+6,y,bw,h,"清空",H_WIPE,0);
}
static void hid_keyboard(void){
    hid_preview();
    const char *normal[]={"1234567890","qwertyuiop[","asdfghjkl;'","zxcvbnm,./]"};
    const char *shift[]={"!@#$%^&*()","QWERTYUIOP{","ASDFGHJKL:\"","ZXCVBNM<>?}"};
    const char *symbols[]={"!@#$%^&*()","-_=+[]{}\\|`","~;:'\",./?<>","1234567890/"};
    if(hid_layer==3){
        int col[]={0,4,8,0,4,8,0,6,0,4,8};
        int units[]={4,4,3,4,4,3,6,5,4,4,3};
        for(int i=0;i<11;i++)hk(i<6?i/3:i<8?2:3,col[i],units[i],shortcuts[i].name,H_QUICK+i,0);
    }else if(hid_layer==2){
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
    int step=wide?196:116;
    int y=wide?396:695,h=wide?74:89;
    hid_cap(11,y,step-7,h,"快捷键",H_SHORT,hid_layer==3);
    hid_cap(11+step,y,step-7,h,hid_locked?"已锁定":"锁定组合",H_LOCK,hid_locked);
    hid_cap(11+step*2,y,step-7,h,"取消组合",H_CLEAR,0);
    hid_cap(11+step*3,y,step-7,h,"触控板",HID_PAD,1);
}
static void input_page(void){
    hid_ready=hid_connected();
    if(!hid_ready||(lv_tick_elaps(hid_stamp)>60000&&*hid_line))preview_clear();
    if(!hid_ready|| (hid_drag&&lv_tick_elaps(hid_activity)>15000))hid_clear();
    if(hid_ready&&hid_retry)hid_clear();
    if(lv_tick_elaps(hid_message_time)>1800)hid_feedback=0;
    const char *state=hid_feedback==1?"仅限本机触摸":hid_feedback==2?"检查 OTG":hid_ready?"已连接":"未连接";
    int color=hid_ready&&!hid_feedback?GREEN:AMBER;
    if(!wide)tag(root,302,63,164,48,state,color,TEAL);
    else span(root,state,20,color,335,500,44,1);
    if(page==HID_PAD)pad_page();else hid_keyboard();
}
