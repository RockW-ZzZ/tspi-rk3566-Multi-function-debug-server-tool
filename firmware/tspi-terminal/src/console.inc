/* Read only USB keyboard interfaces, only while the local terminal is in the foreground. */
#ifdef __linux__
#include <linux/input.h>
#include <fcntl.h>
#include <sys/ioctl.h>
#include <errno.h>
static int keyboard_fd=-1,us_shift,us_control,us_alt,us_caps;
static uint32_t last_scan;
static void keyboard_close(void){
    if(keyboard_fd>=0)close(keyboard_fd);
    keyboard_fd=-1;us_shift=us_control=us_alt=us_caps=0;
}
static int has_key(const unsigned char *bits,int key){return (bits[key/8]>>(key%8))&1;}
static void keyboard_open(void){
    if(keyboard_fd>=0||lv_tick_elaps(last_scan)<900)return;
    last_scan=lv_tick_get();
    for(int i=0;i<64;i++){
        char name[64];snprintf(name,sizeof name,"/dev/input/event%d",i);
        int fd=open(name,O_RDONLY|O_CLOEXEC|O_NONBLOCK);if(fd<0)continue;
        struct input_id id;unsigned char bits[KEY_MAX/8+1]={0};
        if(!ioctl(fd,EVIOCGID,&id)&&id.bustype==BUS_USB&&ioctl(fd,EVIOCGBIT(EV_KEY,sizeof bits),bits)>0
           &&has_key(bits,KEY_A)&&has_key(bits,KEY_ENTER)&&has_key(bits,KEY_SPACE)&&!ioctl(fd,EVIOCGRAB,1)){
            keyboard_fd=fd;break;
        }
        close(fd);
    }
}
static int physical_key(int code,int value){
    if(code==KEY_LEFTSHIFT||code==KEY_RIGHTSHIFT){us_shift=value!=0;return 0;}
    if(code==KEY_LEFTCTRL||code==KEY_RIGHTCTRL){us_control=value!=0;return 0;}
    if(code==KEY_LEFTALT||code==KEY_RIGHTALT){us_alt=value!=0;return 0;}
    if(code==KEY_CAPSLOCK&&value==1)us_caps^=1;
    if(!value)return 0;
    static const int codes[]={KEY_ESC,KEY_TAB,KEY_BACKSPACE,KEY_ENTER,KEY_UP,KEY_DOWN,KEY_RIGHT,KEY_LEFT,
        KEY_HOME,KEY_END,KEY_INSERT,KEY_DELETE,KEY_PAGEUP,KEY_PAGEDOWN,KEY_F1,KEY_F2,KEY_F3,KEY_F4,KEY_F5,KEY_F6,
        KEY_F7,KEY_F8,KEY_F9,KEY_F10,KEY_F11,KEY_F12,KEY_KPENTER};
    for(int i=0;i<(int)(sizeof codes/sizeof codes[0]);i++)if(code==codes[i])return i==26?603:600+i;
    if(code==KEY_SPACE)return 32;
    const int first[]={KEY_1,KEY_Q,KEY_A,KEY_Z,KEY_GRAVE,KEY_BACKSLASH,KEY_KP7,KEY_KP4,KEY_KP1,KEY_KP0};
    const char *normal[]={"1234567890-=","qwertyuiop[]","asdfghjkl;'","zxcvbnm,./","`","\\","789","456","123","0."};
    const char *shifted[]={"!@#$%^&*()_+","QWERTYUIOP{}","ASDFGHJKL:\"","ZXCVBNM<>?","~","|","789","456","123","0."};
    for(int i=0;i<10;i++){
        int j=code-first[i];
        if(j>=0&&j<(int)strlen(normal[i])){
            char ch=normal[i][j];int alpha=ch>='a'&&ch<='z';
            return (us_shift^(alpha&&us_caps))?shifted[i][j]:ch;
        }
    }
    switch(code){case KEY_KPPLUS:return '+';case KEY_KPMINUS:return '-';case KEY_KPASTERISK:return '*';case KEY_KPSLASH:return '/';}
    return 0;
}
#else
static void keyboard_close(void){}
#endif
static int term_keys,term_layer,term_shift,term_ctrl,term_alt,term_dialog;
LV_FONT_DECLARE(font_term_14)
LV_FONT_DECLARE(font_term_17)
LV_FONT_DECLARE(font_term_20)
LV_FONT_DECLARE(font_term_24)
static const lv_font_t *const tty_fonts[]={&font_term_14,&font_term_17,&font_term_20,&font_term_24};
static const int tty_px[]={14,17,20,24};
static int tty_zoom=1;
static const char *const tty_pref="/var/lib/tspi-panel/terminal-size";
static void tty_load(void){
    FILE *f=fopen(tty_pref,"r");if(!f)return;
    int size=0;
    if(fscanf(f,"%d",&size)==1)
        for(int i=0;i<4;i++)if(size==tty_px[i])tty_zoom=i;
    fclose(f);
}
static void tty_scale(int delta){
    int target=tty_zoom+delta;
    if(target<0||target>3)return;
    tty_zoom=target;
    if(!work_live)return;
    char path[]="/var/lib/tspi-panel/.term-XXXXXX";
    int fd=mkstemp(path);if(fd<0)return;
    char value[8];int n=snprintf(value,sizeof value,"%d\n",tty_px[tty_zoom]);
    int ok=write(fd,value,n)==n && fsync(fd)==0;
    if(close(fd)||!ok||rename(path,tty_pref))unlink(path);
}
static void tty_header(void){
    if(term_dialog)return;
    int x=wide?618:302,y=wide?8:49;
    char px[18];snprintf(px,sizeof px,wide?"%d px":"%d",tty_px[tty_zoom]);
    R(root,px,20,BLUE,x-12,y+37);
    button(x,y,78,74,"A-",tty_zoom>0?T_SMALL:-1,0);
    button(x+90,y,78,74,"A+",tty_zoom<3?T_LARGE:-1,0);
}
static char typed[513];
static const char *const special[]={
    "\033","\t","\177","\r","\033[A","\033[B","\033[C","\033[D",
    "\033[H","\033[F","\033[2~","\033[3~","\033[5~","\033[6~",
    "\033OP","\033OQ","\033OR","\033OS","\033[15~","\033[17~","\033[18~",
    "\033[19~","\033[20~","\033[21~","\033[23~","\033[24~"};
static void push_key(int code,int ctrl,int alt){
    char word[3]={(char)code,0,0};
    if(strlen(typed)>490)return;
    if(ctrl&&code<128){
        if(code==' '||code=='@'){strcat(typed,"00");return;}
        if(code>=64&&code<128)word[0]=(char)(code&31);
    }
    const char *p=code>=600&&code<=625?special[code-600]:word;
    if(strlen(typed)+2*strlen(p)+2>512)return;
    if(alt)strcat(typed,"1b");
    while(*p){snprintf(typed+strlen(typed),3,"%02x",(unsigned char)*p);p++;}
}
static int read_keyboard(void){
#ifdef __linux__
    if(!work_live||term_dialog)return 0;
    keyboard_open();
    if(keyboard_fd<0)return 0;
    struct input_event ev;
    while(strlen(typed)<490){
        ssize_t r=read(keyboard_fd,&ev,sizeof ev);
        if(r!=sizeof ev){if(r==0||(r<0&&errno!=EAGAIN&&errno!=EINTR))keyboard_close();break;}
        if(ev.type==EV_KEY){
            int code=physical_key(ev.code,ev.value);
            if(code)push_key(code,us_control,us_alt);
        }
    }
    return !!*typed;
#else
    return 0;
#endif
}
static void soft_key(int row,int col,int width,const char *label,int action,int active){
    int unit=wide?71:42,h=wide?43:63;
    int x=(wide?10:9)+col*unit,y=(wide?170:370)+row*h;
    lv_obj_t *b=box(root,x,y,unit*width-3,h-4,active?GREEN:PANEL,EDGE,8,action);
    span(b,label,20,active?BG:action<400?BLUE:WHITE,2,unit*width-5,h/2-2,1);
}
static void key_grid(void){
    int editing=page==AI_CHAT||page==TARGET_EDIT||page==WIFI_ENTRY;
    const char *alpha[]={"1234567890","qwertyuiop","asdfghjkl;","zxcvbnm,./"};
    const char *upper[]={"!@#$%^&*()","QWERTYUIOP","ASDFGHJKL:","ZXCVBNM<>?"};
    const char *chars[]={"-_=+[]{}\\|","!@#$%^&*()","`~'\":;,.<>","/?01234567"};
    for(int r=0;r<4;r++){
        const char *p=term_layer?chars[r]:term_shift?upper[r]:alpha[r];
        for(int j=0;j<10;j++){
            char s[5]={p[j],0};
            if(!editing&&term_layer&&r==3&&j>=2){
                const char *edit[]={"Hm","End","Ins","Del","PgU","PgD","F1","F2"};
                soft_key(r,j,1,edit[j-2],608+j-2,0);
            }else soft_key(r,j,1,s,T_CHAR+(unsigned char)p[j],0);
        }
    }
    if(editing){
        soft_key(0,10,1,"BS",602,0);
        soft_key(1,10,1,"-",T_CHAR+'-',0);soft_key(2,10,1,"_",T_CHAR+'_',0);
        soft_key(3,10,1,":",T_CHAR+':',0);
        soft_key(4,0,2,term_layer?"abc":"#+",T_LAYER,term_layer);
        soft_key(4,2,2,"Shift",T_SHIFT,term_shift);
        soft_key(4,4,4,page==AI_CHAT||page==WIFI_ENTRY||editor_parent==BROWSER?"Space":".",
                 T_CHAR+(page==AI_CHAT||page==WIFI_ENTRY||editor_parent==BROWSER?32:'.'),0);
        soft_key(4,8,3,"Enter",603,1);
        return;
    }
    soft_key(0,10,1,"BS",602,0);soft_key(1,10,1,"Tab",601,0);
    soft_key(2,10,1,"^",604,0);soft_key(3,10,1,"v",605,0);
    soft_key(4,0,1,term_layer?"abc":"#+",T_LAYER,term_layer);
    soft_key(4,1,1,"Sh",T_SHIFT,term_shift);
    soft_key(4,2,1,"Ctl",T_CTRL,term_ctrl);soft_key(4,3,1,"Alt",T_ALT,term_alt);
    soft_key(4,4,1,"Esc",600,0);soft_key(4,5,2,"Space",T_CHAR+32,0);
    soft_key(4,7,1,"<",607,0);soft_key(4,8,1,">",606,0);
    soft_key(4,9,2,"Enter",603,1);
}
static int terminal_action(int a){
    switch(a){
    case T_SMALL:case T_LARGE:tty_scale(a==T_LARGE?1:-1);break;
    case T_KEYS:term_keys=!term_keys;break;
    case T_LAN:term_dialog=1;keyboard_close();break;
    case T_END:term_dialog=2;keyboard_close();break;
    case T_NEW:strcpy(typed,"new");term_dialog=0;break;
    case T_CLOSE:strcpy(typed,"end");term_dialog=term_keys=term_ctrl=term_alt=term_shift=term_layer=0;break;
    case T_SHIFT:term_layer=0;term_shift^=1;break;
    case T_CTRL:term_ctrl^=1;break;
    case T_ALT:term_alt^=1;break;
    case T_LAYER:term_shift=0;term_layer^=1;break;
    default:
        if(a>=T_CHAR&&a<=625){
            push_key(a>=600?a:a-T_CHAR,term_ctrl,term_alt);
            term_ctrl=term_alt=term_shift=0;
        }
    }
    return SSH;
}
static void term_page(void){
    int x=wide?12:14,c=wide?400:240,w=wide?776:452;
    int top=wide?84:137,base=term_keys?(wide?169:369):(wide?386:684);
    /* Hide the regular title and status on short screens with a keyboard. */
    if(term_dialog==1){
        C(root,"局域网终端",29,WHITE,c,wide?128:215);
        work_read("address\n");
        const char *ip=*lines[0]?lines[0]:*v[1]?v[1]:*v[USB_IP]?v[USB_IP]:"tspi-terminal.local";
        char cmd[220];snprintf(cmd,sizeof cmd,"ssh nas@%.120s",ip);
        C(root,cmd,24,GREEN,c,wide?192:316);
        snprintf(cmd,sizeof cmd,"https://%.120s:9090",ip);
        C(root,cmd,24,BLUE,c,wide?256:396);
        C(root,"在电脑浏览器打开网页终端",20,DIM,c,wide?319:486);
        footer(0,1,"返回终端",SSH,1);return;
    }
    if(term_dialog==2){
        C(root,"结束当前终端会话？",29,AMBER,c,wide?190:337);
        C(root,"前台程序可能会退出",20,DIM,c,wide?259:420);
        footer(0,2,"取消",SSH,1);footer(1,2,"结束会话",T_CLOSE,0);return;
    }
    if(term_keys&&wide)top=4;
    else tty_header();
    int cell=lv_font_get_glyph_width(tty_fonts[tty_zoom],'M',0);
    const lv_font_t *font=tspi_font(tty_fonts[tty_zoom],tty_px[tty_zoom],cell);
    int pitch=font->line_height+1;
    int cols=(w-12)/cell,rows=(base-top-3)/pitch;
    char req[580];snprintf(req,sizeof req,"term %d %d %s\n",cols,rows,*typed?typed:"-");
    work_read(req);*typed=0;
    int linked=!strcmp(lines[0],"ok"),live=linked&&atoi(lines[1]);
    lv_obj_t *p=box(root,x,top,w,base-top,0x030B13,EDGE,10,-1);
    if(!linked)C(p,"后台未连接",20,AMBER,w/2,(base-top)/2);
    else if(live){
        for(int j=0;j<rows;j++){
            lv_obj_t *l=lv_label_create(p);lv_obj_remove_style_all(l);
            lv_obj_set_style_text_font(l,font,0);
            lv_obj_set_style_text_color(l,ink(WHITE),0);
            lv_obj_set_pos(l,5,1+pitch*j);
            lv_label_set_text(l,lines[5+j]);
        }
        int cy=atoi(lines[4]),cx=LV_MIN(cols-1,atoi(lines[3]));
        if(live&&cy>=0&&cy<rows)box(p,5+cell*cx,(cy+1)*pitch-2,cell,2,GREEN,0,0,-1);
    }
    if(term_keys)key_grid();
    footer(0,3,term_keys?"隐藏键盘":"屏幕键盘",T_KEYS,term_keys);
    footer(1,3,live?"结束会话":"新建会话",live?T_END:T_NEW,!live);
    footer(2,3,"局域网",T_LAN,0);
}
