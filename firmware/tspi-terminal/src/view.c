#include "view.h"
#include "language.h"
#include "rotation.h"
#include "resources.h"
#include <stdio.h>
#include <time.h>
#include <stdlib.h>
#include <unistd.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include "icons.inc"
LV_FONT_DECLARE(font_20)
LV_FONT_DECLARE(font_24)
LV_FONT_DECLARE(font_29)
LV_FONT_DECLARE(font_36)
const lv_font_t *tspi_font(const lv_font_t *base,int pixels,int cell);
#define BG 0x080F1A
#define PANEL 0x142235
#define EDGE 0x25364C
#define WHITE 0xF2F6FE
#define DIM 0xACC1D8
#define GREEN 0x5AF0BC
#define BLUE 0x64BFFF
#define AMBER 0xFFCA70
#define PURPLE 0xC5ACFF
#define TEAL 0x0A2B31
#define MUTE 0x1C3046
#define RED 0xFFA282
#include "theme.inc"
static const char * const titles[]={"调试工作台","串口助手","网络","固件更新","终端","Docker","物联网","文件管理","系统设置","TF 数据盘","EC20 蜂窝网络","确认拨号","OTG 虚拟网卡","关闭 OTG","格式化 TF 卡","系统日志","确认系统更新","网络共享文件夹","HEX 发送","屏幕旋转","系统资源","语言","手动备份","恢复固件","串口烧录","确认烧录","Ping / 延迟","网络测速","自定义目标","Wi-Fi 设置","连接 Wi-Fi","Tailscale","Tailscale","虚拟键鼠","虚拟键鼠","浏览器","历史记录","清空历史记录","输入参数","确认写入","收发记录","文件预览","AI","AI","余额查询","切换模型"};
static const char digits[]="0123456789ABCDEF";
static char tx_hex[33],tx_dev[32];
static int tx_size;
static uint32_t share_since,preview_since;
static int wide,row_index,preview=-1,save_failed,shown_seconds;
static int seconds_left(void){
    uint32_t elapsed=lv_tick_elaps(preview_since);
    return elapsed>=15000?0:15-(int)(elapsed/1000);
}
int ui_preview_due(bool released){
    if(preview<0)return 0;
    int left=seconds_left();
    return !left || (released && left!=shown_seconds);
}
static int log_lines(void){return wide?9:13;}
static const lv_image_dsc_t * const icons[]={NULL,&ico_uart,&ico_net,&ico_flash,&ico_ssh,&ico_server,&ico_protocol,&ico_files,&ico_settings};

hit_t hit[80];int hits;
static int page=HOME, pending=-1, return_page=HOME;
static bool choosing_boot;
static const char *lang_file;
static int shown_countdown;
static time_t shown_time;
static uint32_t boot_since;
static int boot_left(void){
    uint32_t ms=lv_tick_elaps(boot_since);
    return ms>=10000?0:10-(int)(ms/1000);
}
static uint64_t revision;
static lv_obj_t *menu;
static int menu_top,menu_offset[COUNT][2];
static void scroll_tick(void);
static int read_keyboard(void);
static void hid_tick(void);
static int view_anim;
bool ui_due(uint32_t elapsed,bool released){
    hid_tick();
    scroll_tick();
    if(page==LANGUAGE && choosing_boot){
        int left=boot_left();
        return ui_pending() || !left || (released && left!=shown_countdown);
    }
    if(ui_pending() || ui_preview_due(released))return true;
    if(!released || (menu && lv_obj_is_scrolling(menu)))return false;
    if(page==BROWSER)return elapsed>=220;
    if(page==VIEWER)return elapsed>=(view_anim?92U:500U);
    if(page==SSH&&(read_keyboard()||elapsed>=110))return true;
    if((page==FILES||page==SERVER)&&elapsed>=650)return true;
    if(page==HOME && lv_display_get_inactive_time(lv_display_get_default())>=60000){
        pending=RESOURCES;
        return true;
    }
    return (elapsed>=100U && page!=LANGUAGE && time(NULL)!=shown_time) || elapsed>=(page==RESOURCES?1000U:1800U);
}
enum {CONNECT=101,DISCONNECT,OPEN,CLOSE,LOGGER,NEXT_PORT,NEXT_RATE,
      USB_OFF,USB_RNDIS,USB_NCM,MOUNT_CARD,FORMAT_CARD,VERIFY,APPLY,
      LOG_KERNEL,LOG_SERIAL,LOG_PAUSE,LOG_OLDER,LOG_NEWER,
      HEX_CLEAR,HEX_BACK,HEX_WRITE,KEEP_ANGLE,UNDO_ANGLE,ANGLE_0,ANGLE_90,ANGLE_180,ANGLE_270,SET_ZH,SET_EN,ONLY_OS,WITH_FILES,SAVE_IMAGE,NEXT_IMAGE,VERIFY_IMAGE,DISMISS_SPACE,NEXT_CHIP,ISP_CHECK,ISP_BURN,SYNC_NOW,NEXT_THEME,HEX_KEY=200};
enum {USB_STATE=32,USB_IP,PC_IP,USB_MODE,USB_ENABLED,SD_STATE,SD_DEV,SD_FS,SD_MB,
      SD_CID,SD_TOKEN,SD_MOUNT,SD_FORMAT,DATE_STR,SYNCED,VERSION,HASH,PORT_NAMES,BACKUPS,VERIFIED_BACKUP,SPACE_ALERT,ISP_CHIP,ISP_PORT,ISP_FILE,ISP_SIZE,ISP_TOKEN,
      LINK_NAME,LINK_ADDR,LINK_GATE,P_IF,P_HOST,P_IP,P_MIN,P_AVG,P_MAX,P_DEV,P_LOSS,P_COUNT,P_PHASE,S_IF,S_HOST,S_DOWN,S_UP,S_PHASE,
      CELL_IF,CELL_RX,CELL_TX,CELL_TOTAL,CELL_RX_RATE,CELL_TX_RATE,FIELDS};
static char port_names[16][32];
static const char *const chip_id[]={"esp32s3","ch584m","ch585"};
static const char *const chip_label[]={"ESP32-S3","CH584M","CH585"};
static int chip_index;
static char burn_token[25];
static int flash_parent=HOME,backup_mode,backup_count;
static char backup_names[12][40],selected[40],seen_alert[24],confirm_name[40];
static int space_popup;
static char confirmed[65],log_buffer[50000],log_rows[2048][86];
static int log_count,log_offset,paused,serial_source;
static char raw[8192], *v[FIELDS], devs[16][32], command[384], hint[92], target[25];
static int ndev,sel,rate=4,available,logon,has,online,card;
static const int rates[]={9600,19200,38400,57600,115200,230400,460800,921600,1500000};
#ifdef TSPI_UI_TEST
static int call(const char *s,char *dst,size_t max);
#else
static int call(const char *s,char *dst,size_t max){
    int fd=socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0);
    if(fd<0)return 0;
    struct timeval t={.tv_sec=0,.tv_usec=350000};
    setsockopt(fd,SOL_SOCKET,SO_RCVTIMEO,&t,sizeof t);
    setsockopt(fd,SOL_SOCKET,SO_SNDTIMEO,&t,sizeof t);
    struct sockaddr_un a={.sun_family=AF_UNIX,.sun_path="/run/tspi/core.sock"};
    int used=0;
    if(!connect(fd,(void*)&a,sizeof a)&&send(fd,s,strlen(s),MSG_NOSIGNAL)==(ssize_t)strlen(s)){
        int r;
        while(used<(int)max-1&&(r=read(fd,dst+used,max-1-used))>0)used+=r;
    }
    close(fd);dst[used]=0;return used;
}
#endif
static void refresh(void){
    available=call("[\"panel\"]\n",raw,sizeof raw)>0 && raw[0]!='{';
    if(!available)raw[0]=0;
    char *p=raw;
    for(int i=0;i<FIELDS;i++){char *s=strsep(&p,"\n");v[i]=s?s:"";}
    ndev=0;p=v[22];
    while(p&&ndev<16){char *d=strsep(&p,",");if(*d&&strspn(d,"ttyUSBACM0123456789")==strlen(d))snprintf(devs[ndev++],32,"%s",d);}
    p=v[PORT_NAMES];
    for(int i=0;i<ndev;i++){
        char *name=strsep(&p,",");snprintf(port_names[i],32,"%.31s",name&&*name?name:devs[i]);
    }
    backup_count=0;p=v[BACKUPS];
    int found=0;
    while(p && backup_count<12){
        char *s=strsep(&p,",");
        if(strlen(s)!=32 || strspn(s,"abcdefghijklmnopqrstuvwxyz0123456789-")!=32)continue;
        if(!strcmp(s,selected))found=1;
        strcpy(backup_names[backup_count++],s);
    }
    if(!found)snprintf(selected,sizeof selected,"%s",backup_count?backup_names[0]:"");
    if(*v[SPACE_ALERT] && strcmp(v[SPACE_ALERT],"0") && strcmp(v[SPACE_ALERT],seen_alert)){
        snprintf(seen_alert,sizeof seen_alert,"%.23s",v[SPACE_ALERT]);space_popup=1;
    }
    if(sel>=ndev)sel=0;
    logon=atoi(v[21]);has=atoi(v[11]);online=atoi(v[12]);
    card=!strcmp(v[6],"mounted")?1:!strcmp(v[6],"readonly")?2:0;
}
static lv_obj_t *root,*private_box;
static lv_area_t private_area;
static lv_indev_t *physical_touch;
static int local_click;
void ui_set_touch(lv_indev_t *dev){physical_touch=dev;}
static void clicked(lv_event_t *e){
    local_click=physical_touch&&lv_indev_active()==physical_touch;
    pending=(int)(intptr_t)lv_event_get_user_data(e);
}

static lv_obj_t *box(lv_obj_t *parent,int x,int y,int w,int h,int c,int edge,int radius,int next){
    lv_obj_t *o=lv_obj_create(parent);lv_obj_remove_style_all(o);
    lv_obj_set_pos(o,x,y);lv_obj_set_size(o,w,h);
    lv_obj_set_style_radius(o,radius,0);
    lv_obj_set_style_bg_color(o,col(c),0);lv_obj_set_style_bg_opa(o,LV_OPA_COVER,0);
    if(edge){lv_obj_set_style_border_width(o,1,0);lv_obj_set_style_border_color(o,col(edge),0);}
    lv_obj_remove_flag(o,LV_OBJ_FLAG_SCROLLABLE|LV_OBJ_FLAG_CLICKABLE);
    if(next>=0){
        if(hits>=80)abort();hit[hits++]=(hit_t){x,y,w,h,next,o};lv_obj_add_flag(o,LV_OBJ_FLAG_CLICKABLE);
        lv_obj_set_style_bg_color(o,col(c==GREEN?0x3FC39E:0x284764),LV_STATE_PRESSED);
        lv_obj_add_event_cb(o,clicked,LV_EVENT_CLICKED,(void*)(intptr_t)next);
    }
    return o;
}
static void img(lv_obj_t *o,const lv_image_dsc_t *d,int x,int y){
    lv_obj_t *i=lv_image_create(o);lv_image_set_src(i,d);
    if(theme){
        int accent=d==&ico_uart||d==&ico_server?0x007D6A:d==&ico_net||d==&ico_protocol?0x28679D:
                   d==&ico_flash||d==&ico_files?0x995318:d==&ico_ssh?0x724290:0x3B3A3B;
        if(theme==2)accent=d==&ico_net||d==&ico_protocol?0x684889:d==&ico_files||d==&ico_flash?0xA14352:0x952E62;
        lv_obj_set_style_image_recolor(i,lv_color_hex(accent),0);
        lv_obj_set_style_image_recolor_opa(i,LV_OPA_COVER,0);
    }
    lv_obj_remove_flag(i,LV_OBJ_FLAG_CLICKABLE);lv_obj_set_pos(i,x,y);
}
/* All labels use a bounded viewport. Keep phase across periodic page rebuilds. */
typedef struct {lv_obj_t *label;uint32_t start,key;int travel,position;} ticker_t;
static ticker_t tickers[80];
static int ticker_count;
static uint32_t last_scroll;
static int ticker_offset(int travel,uint32_t elapsed){
    uint32_t run=(uint32_t)travel*25; /* 40 pixels/s with pauses at both ends */
    uint32_t t=elapsed%(2*run+1800);
    if(t<900)return 0;
    t-=900;
    if(t<run)return t/25;
    t-=run;
    if(t<900)return travel;
    return travel-(int)((t-900)/25);
}
static void scroll_tick(void){
    if(!ticker_count || lv_tick_elaps(last_scroll)<32)return;
    last_scroll=lv_tick_get();
    for(int i=0;i<ticker_count;i++){
        ticker_t *t=&tickers[i];
        int offset=ticker_offset(t->travel,lv_tick_elaps(t->start));
        if(offset!=t->position){t->position=offset;lv_obj_set_x(t->label,-offset);}
    }
}
static int text_width(const char *s,const lv_font_t *font){
    return lv_text_get_width(s,(uint32_t)strlen(s),font,0);
}
static void span(lv_obj_t *o,const char *s,int sz,int color,int left,int right,int cy,int align){
    const lv_font_t *f=sz==36?&font_36:sz==29?&font_29:sz==24?&font_24:&font_20;
    if(sz==23)f=&font_24;
    else if(o!=private_box)s=tr(s);
    f=tspi_font(f,f==&font_24?24:f==&font_29?29:f==&font_36?36:20,0);
    int limit=right-left,w=text_width(s,f),x=left,y=cy-f->line_height/2;
    if(limit<=0)return;
    bool scroll=w>limit;
    if(scroll){
        lv_obj_t *clip=box(o,left,y,limit,f->line_height,BG,0,0,-1);
        lv_obj_set_style_bg_opa(clip,LV_OPA_TRANSP,0);
        o=clip;x=y=0;
    }else x+=align==2?limit-w:align==1?(limit-w)/2:0;
    lv_obj_t *l=lv_label_create(o);lv_obj_remove_style_all(l);
    lv_obj_set_size(l,LV_SIZE_CONTENT,LV_SIZE_CONTENT);
    lv_obj_set_style_text_font(l,f,0);lv_obj_set_style_text_color(l,ink(color),0);
    lv_label_set_text(l,s);lv_obj_remove_flag(l,LV_OBJ_FLAG_CLICKABLE);
    if(scroll && ticker_count<(int)(sizeof tickers/sizeof tickers[0])){
        ticker_t *t=&tickers[ticker_count++];
        uint32_t key=(page+1)*1000003U+cy*1024+left;
        for(const unsigned char *p=(const unsigned char*)s;*p;p++)key=key*33U+*p;
        if(key!=t->key || t->travel!=w-limit)t->start=lv_tick_get();
        t->label=l;t->key=key;t->travel=w-limit;
        t->position=ticker_offset(t->travel,lv_tick_elaps(t->start));
        x=-t->position;
    }
    lv_obj_set_pos(l,x,y);
}
static void text(lv_obj_t *o,const char *s,int sz,int color,int x,int cy,int align){
    int width=o==root?(wide?800:480):lv_obj_get_style_width(o,LV_PART_MAIN);
    int gap=o==root?14:6;
    int left=align==0?x:gap,right=align==2?x:width-gap;
    if(align==1){
        int half=LV_MIN(x-left,right-x);
        left=x-half;right=x+half;
    }
    span(o,s,sz,color,left,right,cy,align);
}
#define L(o,s,z,c,x,y) text(o,s,z,c,x,y,0)
#define C(o,s,z,c,x,y) text(o,s,z,c,x,y,1)
#define R(o,s,z,c,x,y) text(o,s,z,c,x,y,2)
static void tag(lv_obj_t *p,int x,int y,int w,int h,const char *s,int color,int bg){
    lv_obj_t *q=box(p,x,y,w,h,bg,0,h/2,-1);C(q,s,20,color,w/2,h/2);
}
static void title(const char *s,int back){
    lv_obj_t *b=box(root,12,wide?8:49,76,74,PANEL,EDGE,17,back);img(b,&ico_back,18,18);
    span(root,s,wide?29:36,WHITE,106,wide?325:464,wide?44:85,0);
}
static void button(int x,int y,int w,int h,const char *s,int to,int primary){
    lv_obj_t *b=box(root,x,y,w,h,primary?GREEN:PANEL,primary?0:EDGE,18,to);
    C(b,s,24,primary?BG:to<0?DIM:WHITE,w/2-1,h/2-1);
}
static void footer(int i,int n,const char *s,int to,int primary){
    int w=((wide?776:452)-12*(n-1))/n;
    button((wide?12:14)+i*(w+12),wide?394:696,w,wide?76:88,s,to,primary);
}
/* Cards retain their native dimensions. Clip just the menu, keeping header and footer fixed. */
static int horizontal_menu(void){return page==FILES&&!wide;}
static int scroll_position(void){
    return horizontal_menu()?lv_obj_get_scroll_x(menu):lv_obj_get_scroll_y(menu);
}
static void move_menu(int position){
    if(horizontal_menu())lv_obj_scroll_to_x(menu,position,LV_ANIM_OFF);
    else lv_obj_scroll_to_y(menu,position,LV_ANIM_OFF);
}
static void scrolled(lv_event_t *e){
    if(lv_event_get_target(e)==menu){
        menu_offset[page][wide]=LV_MAX(0,scroll_position());
        revision++;
    }
}
static void open_menu(int top,int bottom){
    menu_top=top;
    menu=box(root,0,top,wide?800:480,bottom-top,BG,0,0,-1);
    lv_obj_add_flag(menu,LV_OBJ_FLAG_SCROLLABLE|LV_OBJ_FLAG_CLICKABLE);
    lv_obj_remove_flag(menu,LV_OBJ_FLAG_SCROLL_ELASTIC);
    lv_obj_set_scroll_dir(menu,horizontal_menu()?LV_DIR_HOR:LV_DIR_VER);
    lv_obj_set_scrollbar_mode(menu,LV_SCROLLBAR_MODE_AUTO);
    lv_obj_set_style_bg_color(menu,col(BLUE),LV_PART_SCROLLBAR);
    lv_obj_set_style_bg_opa(menu,LV_OPA_COVER,LV_PART_SCROLLBAR);
    lv_obj_set_style_width(menu,5,LV_PART_SCROLLBAR);
    lv_obj_set_style_radius(menu,3,LV_PART_SCROLLBAR);
}
static void browser_scroll(int amount);
bool ui_scroll(int direction){
    if(page==BROWSER&&(direction==1||direction==-1)){browser_scroll(3*direction);return true;}
    if(!menu || (direction!=1&&direction!=-1))return false;
    int before=scroll_position();
    move_menu(before+direction*(page==FILES?(wide?74:194):(wide?99:145)));
    lv_display_trigger_activity(lv_display_get_default());
    return before!=scroll_position();
}
static void row(int y,const char *s,const char *value,int color,int to){
    int slot=row_index++,x=14,w=452,h=89;
    if(wide){
        int grid=page==SERVER||page==SETTINGS||page==NET||page==PROBE||page==SPEED||page==MESH||page==FILES||page==STORAGE;
        int right=page==OTG||page==OTG_STOP;
        x=right||(grid&&slot%2)?406:12;
        y=94+90*(grid?slot/2:slot);w=382;h=80;
    }else if(page==SETTINGS||page==NET||page==PROBE||page==SPEED||page==MESH){
        y=136+slot*89;h=80;
    }
    lv_obj_t *b=box(menu?menu:root,x,menu?y-menu_top:y,w,h,PANEL,EDGE,16,to);
    int end=w-(to<0?22:56);
    int split=LV_MIN(to==SHARE?end-96:end/2,18+text_width(tr(s),&font_24));
    span(b,s,24,WHITE,18,split,h/2-1,0);
    span(b,value,20,color,split+12,end,h/2-1,2);
    if(to>=0)img(b,&ico_next,w-45,h/2-14);
}
static void status(void){
    if(wide&&page==B_HISTORY)return;
    if(wide&&(page==HID_PAD||page==HID_KEYS)){
        R(root,available?v[0]:"--:--:--",24,WHITE,782,44);
        return;
    }
    int x=wide?320:0,y=wide?20:0;
    L(root,available?v[0]:"--:--:--",24,WHITE,x+18,y+24);
    if(!available)tag(root,x+111,y+9,76,30,"离线",AMBER,PANEL);
    if(page==SSH&&wide)return;
    int show_wifi=!atoi(v[24])&&!strncmp(v[LINK_NAME],"wl",2)&&*v[LINK_ADDR];
    if(!show_wifi)img(root,&ico_eth,x+192,y+12);
    char spd[20];snprintf(spd,20,"%dM",atoi(v[2]));
    R(root,show_wifi?"Wi-Fi":!atoi(v[24])?"断开":atoi(v[2])?spd:"在线",20,show_wifi?GREEN:atoi(v[24])?WHITE:DIM,x+304,y+24);
    int power=atoi(v[13]);for(int i=0;i<4;i++)box(root,x+324+i*7,y+28-4*i,4,5+i*4,power>i*25?GREEN:EDGE,0,1,-1);
    R(root,online?"4G 在线":has?"4G 待机":"无 4G",20,online?GREEN:DIM,x+462,y+24);
}
static const char *usb_state(void){
    const char *s=v[USB_STATE];
    if(!available)return "后台未连接";
    if(!strcmp(s,"connected"))return "已连接";
    if(!strcmp(s,"unplugged"))return "等待接线";
    if(!strcmp(s,"waiting"))return "等待分配";
    if(!strcmp(s,"starting"))return "启动中";
    if(!strcmp(s,"failed"))return "启动失败";
    return "已关闭";
}
static void chart_icon(lv_obj_t *parent,int cx,int cy){
    lv_obj_t *o=box(parent,cx-33,cy-24,66,48,PANEL,GREEN,10,-1);
    lv_obj_set_style_border_width(o,3,0);
    for(int i=0;i<4;i++){
        int heights[]={12,24,17,30};
        box(o,9+i*12,36-heights[i],7,heights[i],GREEN,0,3,-1);
    }
}
static void input_icon(lv_obj_t *parent,int cx,int cy){
    lv_obj_t *kbd=box(parent,cx-43,cy-19,60,40,PANEL,BLUE,7,-1);
    lv_obj_set_style_border_width(kbd,2,0);
    for(int r=0;r<2;r++)for(int c=0;c<5;c++)box(kbd,7+c*10,7+r*9,6,5,BLUE,0,2,-1);
    box(kbd,13,26,32,5,BLUE,0,2,-1);
    lv_obj_t *mouse=box(parent,cx+22,cy-23,24,44,PANEL,GREEN,12,-1);
    lv_obj_set_style_border_width(mouse,2,0);
    box(mouse,8,6,4,10,GREEN,0,2,-1);
}
static void browser_icon(lv_obj_t *p,int cx,int cy){
    lv_obj_t *globe=box(p,cx-26,cy-26,52,52,PANEL,BLUE,26,-1);
    lv_obj_set_style_border_width(globe,3,0);
    lv_obj_t *ring=box(globe,11,0,24,46,PANEL,BLUE,12,-1);
    lv_obj_set_style_border_width(ring,3,0);
    box(globe,1,13,44,3,BLUE,0,1,-1);
    box(globe,1,30,44,3,BLUE,0,1,-1);
}
static void tiles(void){
    open_menu(wide?94:132,wide?384:707);
    const int pages[]={UART,NET,ISP,SSH,SERVER,PROTOCOL,FILES,BROWSER,HID_PAD,AI,SETTINGS,RESOURCES};
    for(int i=0;i<(int)(sizeof pages/sizeof pages[0]);i++){
        int id=pages[i],w=wide?252:144,h=wide?90:135;
        int x=12+i%3*(wide?262:156);
        int y=(wide?94:132)+i/3*(wide?99:145);
        lv_obj_t *tile=box(menu,x,y-menu_top,w,h,PANEL,EDGE,19,id);
        int cx=wide?59:w/2-1,cy=44;
        if(id==AI){
            for(int j=-1;j<=1;j++){
                box(tile,cx-34,cy+j*15-2,68,4,BLUE,0,2,-1);
                box(tile,cx+j*15-2,cy-32,4,64,BLUE,0,2,-1);
            }
            lv_obj_t *chip=box(tile,cx-25,cy-25,50,50,PANEL,BLUE,10,-1);
            lv_obj_set_style_border_width(chip,3,0);
            box(chip,8,8,28,28,PANEL,GREEN,5,-1);
            box(chip,15,15,14,14,GREEN,0,4,-1);
        }else if(id==BROWSER)browser_icon(tile,cx,cy);
        else if(id==RESOURCES)chart_icon(tile,cx,cy);
        else if(id==HID_PAD)input_icon(tile,cx,cy);
        else img(tile,id==ISP?&ico_flash:icons[id],cx-46,cy-29);
        span(tile,titles[id],wide&&!english()?29:24,WHITE,
             wide?108:5,w-7,wide?44:101,1);
    }
}
static void gauge(int x,int y,int w,int h,const char *label,int value,int color,const char *sensor,int mc){
    lv_obj_t *p=box(root,x,y,w,h,PANEL,EDGE,19,-1);
    int size=wide?114:130,cx=w/2-1,cy=wide?96:106;
    C(p,label,text_width(label,&font_24)>w-20?20:24,WHITE,cx,23);
    lv_obj_t *arc=lv_arc_create(p);
    lv_obj_remove_style_all(arc);
    lv_obj_remove_flag(arc,LV_OBJ_FLAG_CLICKABLE|LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_set_pos(arc,cx-size/2,cy-size/2);lv_obj_set_size(arc,size,size);
    lv_obj_set_style_arc_width(arc,10,LV_PART_MAIN);
    lv_obj_set_style_arc_width(arc,10,LV_PART_INDICATOR);
    lv_obj_set_style_arc_rounded(arc,true,LV_PART_MAIN);
    lv_obj_set_style_arc_rounded(arc,true,LV_PART_INDICATOR);
    lv_obj_set_style_arc_color(arc,col(EDGE),LV_PART_MAIN);
    lv_obj_set_style_arc_color(arc,col(color),LV_PART_INDICATOR);
    lv_obj_set_style_bg_opa(arc,LV_OPA_TRANSP,LV_PART_KNOB);
    lv_arc_set_rotation(arc,135);lv_arc_set_bg_angles(arc,0,270);
    lv_arc_set_range(arc,0,100);lv_arc_set_value(arc,value<0?0:value);
    char s[16]="--";
    if(value>=0)snprintf(s,sizeof s,"%d%%",value);
    C(p,s,36,value>=0?color:DIM,cx,cy);
    lv_obj_t *temp=box(p,8,h-46,w-18,38,0x30251E,0,12,-1);
    char reading[32];
    if(mc==TEMP_UNAVAILABLE)snprintf(reading,sizeof reading,"%s  -- ℃",sensor);
    else {
        int tenths=(abs(mc)+50)/100;
        snprintf(reading,sizeof reading,"%s  %s%d.%d ℃",sensor,mc<0&&tenths?"-":"",tenths/10,tenths%10);
    }
    C(temp,reading,24,mc==TEMP_UNAVAILABLE?DIM:AMBER,cx-9,18);
}
static void usage_bar(lv_obj_t *p,int y,int w,const char *label,uint64_t used,
                      uint64_t total,int color,int ram){
    char value[48]="--",percent[16]="--";
    int pc=0;
    if(total && used<=total){
        pc=(int)(100.0*used/total+0.5);
        snprintf(percent,sizeof percent,"%d%%",pc);
        if(ram)snprintf(value,sizeof value,"%u / %u MiB",(unsigned)(used>>20),(unsigned)(total>>20));
        else snprintf(value,sizeof value,"%.2f / %.2f GiB",used/1073741824.0,total/1073741824.0);
    }else if(!ram && !strcmp(label,"TF 卡"))strcpy(value,"未挂载");
    span(p,label,20,WHITE,16,96,y,0);
    span(p,value,20,DIM,102,w-90,y,2);
    R(p,percent,20,total?color:DIM,w-18,y);
    box(p,16,y+21,w-34,9,EDGE,0,5,-1);
    int fill=(int)((w-34)*pc/100);
    if(fill>0)box(p,16,y+21,fill,9,color,0,5,-1);
}
static void speed_text(char *dst,size_t len,int64_t rate){
    if(rate<0)snprintf(dst,len,"--");
    else if(rate<1024)snprintf(dst,len,"%d B/s",(int)rate);
    else if(rate<1048576)snprintf(dst,len,"%.1f KiB/s",rate/1024.0);
    else snprintf(dst,len,"%.2f MiB/s",rate/1048576.0);
}
static void cell_quantity(char *buf,size_t size,const char *value){
    if(!*value){snprintf(buf,size,"--");return;}
    double n=strtoull(value,NULL,10);
    const char *unit[]={"B","KiB","MiB","GiB","TiB","PiB","EiB"};
    int i=0;
    while(n>=1024&&i<6){n/=1024;i++;}
    snprintf(buf,size,"%.*f %s",i?2:0,n,unit[i]);
}
static void cell_usage(void){
    int w=wide?382:452,h=wide?260:184;
    lv_obj_t *p=box(root,wide?406:14,wide?94:445,w,h,PANEL,EDGE,16,-1);
    int header=wide?32:24,dy=wide?61:44;
    span(p,"接口流量",24,WHITE,16,w/2,header,0);
    span(p,*v[CELL_IF]?v[CELL_IF]:"--",20,DIM,w/2,w-16,header,2);
    char value[40],rate[40];
    for(int i=0;i<2;i++){
        int y=header+dy*(i+1),color=i?BLUE:GREEN;
        cell_quantity(value,sizeof value,v[CELL_RX+i]);
        const char *speed=v[CELL_RX_RATE+i];
        speed_text(rate,sizeof rate,*speed?strtoll(speed,NULL,10):-1);
        span(p,i?"发送":"接收",20,color,16,101,y,0);
        span(p,value,20,WHITE,103,w-157,y,2);
        span(p,rate,20,color,w-150,w-16,y,2);
    }
    box(p,16,h-dy-8,w-32,1,EDGE,0,0,-1);
    cell_quantity(value,sizeof value,v[CELL_TOTAL]);
    span(p,"接口累计收发",20,DIM,16,w/2,h-dy/2-4,0);
    span(p,value,24,WHITE,w/2,w-16,h-dy/2-4,2);
}
/* A press anywhere dismisses the overlay. Swallow the rest of that gesture. */
static void wake_panel(lv_event_t *event){
    lv_indev_t *pointer=lv_indev_active();
    if(pointer)lv_indev_wait_release(pointer);
    clicked(event);
}
static void dashboard(void){
    metrics_t m;
    resources_sample(&m);
    int width=wide?800:480,height=wide?480:800;
    char s[64]="--";
    L(root,"系统资源",29,WHITE,wide?14:18,34);
    tag(root,english()?183:150,17,72,34,"实时",GREEN,TEAL);
    R(root,*v[0]?v[0]:"--:--:--",29,WHITE,width-18,34);
    gauge(wide?12:14,wide?68:72,wide?188:220,wide?196:214,"CPU",m.cpu,BLUE,"SoC",m.soc_mc);
    if(m.gpu_mhz>=0)snprintf(s,sizeof s,"GPU  %d MHz",m.gpu_mhz);
    else strcpy(s,"GPU");
    gauge(wide?210:246,wide?68:72,wide?188:220,wide?196:214,s,m.gpu,GREEN,"GPU",m.gpu_mc);
    int w=wide?378:452,step=wide?81:74;
    lv_obj_t *disk=box(root,wide?410:14,wide?68:298,w,wide?240:224,PANEL,EDGE,19,-1);
    usage_bar(disk,wide?29:27,w,"内存",m.ram_used,m.ram_total,PURPLE,1);
    usage_bar(disk,(wide?29:27)+step,w,"系统盘",m.disk_used,m.disk_total,BLUE,0);
    uint64_t total=card?strtoull(v[9],NULL,10):0,free_mb=card?strtoull(v[8],NULL,10):0;
    usage_bar(disk,(wide?29:27)+step*2,w,"TF 卡",(total>=free_mb?total-free_mb:0)<<20,total<<20,GREEN,0);
    w=wide?386:452;
    lv_obj_t *net=box(root,wide?12:14,wide?276:534,w,wide?138:125,PANEL,EDGE,19,-1);
    C(net,"实时网速",24,WHITE,w/2,25);
    box(net,w/2-1,52,2,wide?68:56,EDGE,0,1,-1);
    C(net,"下载",20,BLUE,w/4,wide?67:59);
    C(net,"上传",20,GREEN,w*3/4,wide?67:59);
    speed_text(s,sizeof s,m.rx);C(net,s,24,WHITE,w/4,wide?105:95);
    speed_text(s,sizeof s,m.tx);C(net,s,24,WHITE,w*3/4,wide?105:95);
    unsigned long long up=m.uptime;
    snprintf(s,sizeof s,"%02llu:%02llu:%02llu",up/3600,up/60%60,up%60);
    lv_obj_t *clock=box(root,wide?410:14,wide?320:671,wide?378:452,wide?94:75,TEAL,0x185550,18,-1);
    L(clock,"开机时长",24,WHITE,18,wide?46:36);
    R(clock,s,29,GREEN,wide?356:430,wide?46:36);
    C(root,"轻触任意位置返回",20,DIM,width/2,wide?447:772);
    lv_obj_t *wake=box(root,0,0,width,height,BG,0,0,return_page);
    lv_obj_set_style_bg_opa(wake,LV_OPA_TRANSP,0);
    lv_obj_add_event_cb(wake,wake_panel,LV_EVENT_PRESSED,(void*)(intptr_t)return_page);
}
#define V_OPEN_ID 1710
#include "work.inc"
static int editor_parent=PROBE;
#include "console.inc"
#include "hid.inc"
#include "net.inc"
#include "modbus.inc"
#include "viewer.inc"
#include "ai.inc"
static void home(void){
    span(root,titles[0],english()?29:36,WHITE,18,wide?316:231,wide?44:86,0);
    int on=atoi(v[USB_ENABLED]);
    lv_obj_t *u=box(root,wide?12:243,wide?392:51,wide?308:225,wide?76:73,on?TEAL:PANEL,on?0x185550:EDGE,16,OTG);
    L(u,"OTG",20,on?GREEN:DIM,15,20);
    span(u,usb_state(),20,*v[PC_IP]?GREEN:DIM,72,wide?289:207,20,2);
    L(u,*v[USB_IP]?v[USB_IP]:"USB Ethernet",20,WHITE,15,50);
    img(u,&ico_next,wide?268:186,36);
    tiles();
    lv_obj_t *b=box(root,wide?332:12,wide?392:715,456,wide?76:75,card==1?TEAL:0x30251E,card==1?0x104144:0x65402F,16,F_TF);
    img(b,&ico_sd,15,17);span(b,"TF 数据盘",24,WHITE,59,166,36,0);
    char size[28];snprintf(size,sizeof size,"%.1f GiB",atoi(v[9])/1024.0);
    span(b,card?size:"--",24,WHITE,168,302,36,1);
    int color=card==1?GREEN:AMBER;
    box(b,english()?305:332,30,12,12,color,0,6,-1);
    span(b,card==1?"已挂载":card==2?"只读":"未挂载",english()?20:24,color,english()?321:348,443,36,2);
}
static void logs(void){
    if(!paused){
        log_count=log_offset=0;
        const char *request=serial_source?"[\"logs\",\"serial\",\"panel\"]\n":"[\"logs\",\"kernel\",\"panel\"]\n";
        if(call(request,log_buffer,sizeof log_buffer)&&log_buffer[0]!='{'){
            char *p=log_buffer,*line;
            while((line=strsep(&p,"\n"))){
                while(*line&&log_count<2048){
                    int n=0,width=0;
                    while(line[n]&&n<(wide?85:52)){
                        uint32_t end=n,cp=_lv_text_encoded_next(line,&end);
                        int w=lv_font_get_glyph_width(tspi_font(&font_20,20,0),cp,0);
                        if(width+w>(wide?560:425)||end>=sizeof log_rows[0])break;
                        width+=w;n=end>n?(int)end:n+1;
                    }
                    if(!n)break;
                    memcpy(log_rows[log_count],line,n);
                    log_rows[log_count++][n]=0;line+=n;
                }
            }
        }
    }
    int count=log_lines(),center=wide?292:225;
    button(wide?12:14,wide?94:133,wide?174:220,wide?80:88,"内核消息",LOG_KERNEL,!serial_source);
    button(wide?12:246,wide?184:133,wide?174:220,wide?80:88,"DEBUG 串口",LOG_SERIAL,serial_source);
    lv_obj_t *q=box(root,wide?198:14,wide?94:235,wide?590:452,wide?286:392,0x0B1724,EDGE,16,-1);
    if(serial_source&&!*v[17]){
        C(q,"请在串口助手打开 USB 串口",20,WHITE,center,wide?118:158);
        C(q,"1500000  /  8N1",24,GREEN,center,wide?175:215);
    }else if(!log_count)C(q,"等待日志",24,DIM,center,wide?142:195);
    else {
        int end=log_count-log_offset,first=end>count?end-count:0;
        for(int i=first;i<end;i++){
            const char *s=log_rows[i];
            int color=strstr(s,"error")||strstr(s,"fail")||strstr(s,"warn")?AMBER:s[0]=='['?GREEN:WHITE;
            L(q,s,20,color,11,(wide?26:22)+29*(i-first));
        }
    }
    char pos[60];snprintf(pos,sizeof pos,"%d / %d",log_count-log_offset,log_count);
    if(wide){
        C(root,paused?"已暂停":"实时",24,paused?AMBER:GREEN,99,309);
        C(root,pos,20,DIM,99,349);
    }else{
        char label[80];snprintf(label,sizeof label,"%s    %s",tr(paused?"已暂停":"实时"),pos);
        C(root,label,20,paused?AMBER:DIM,240,660);
    }
    footer(0,3,"上一页",log_count-log_offset>count?LOG_OLDER:-1,0);
    footer(1,3,paused?"继续":"暂停",LOG_PAUSE,1);
    footer(2,3,"下一页",log_offset?LOG_NEWER:-1,0);
}
static int valid_hex(void){
    return available&&*tx_dev&&!strcmp(tx_dev,v[17])&&tx_size&&!(tx_size%2);
}
static void hex_page(void){
    char s[64];
    const char *name=v[17];
    for(int i=0;i<ndev;i++)if(!strcmp(name,devs[i]))name=port_names[i];
    lv_obj_t *q=box(root,wide?12:14,wide?94:133,wide?382:452,wide?159:136,0x0B1724,EDGE,16,-1);
    span(q,*name?name:"串口未打开",20,*name?GREEN:AMBER,16,wide?243:307,25,0);
    snprintf(s,sizeof s,"%d / 16 B",tx_size/2);R(q,s,20,DIM,wide?363:434,25);
    if(!tx_size)L(q,"输入十六进制数据",24,DIM,16,83);
    for(int line=0;line<2;line++){
        int n=0;
        for(int j=0;j<16&&line*16+j<tx_size;j++){
            if(j&&j%2==0)s[n++]=' ';
            s[n++]=tx_hex[line*16+j];
        }
        s[n]=0;L(q,s,wide?20:24,WHITE,16,(wide?78:67)+line*39);
    }
    const char *keys="123A456B789C0DEF";
    for(int i=0;i<16;i++){
        char key[]={keys[i],0};
        int id=(int)(strchr(digits,key[0])-digits);
        int w=wide?88:107,h=wide?86:77;
        lv_obj_t *k=box(root,(wide?406:14)+(i%4)*(wide?98:115),(wide?94:282)+(i/4)*(wide?96:84),
                        w,h,id>=10?MUTE:PANEL,EDGE,14,HEX_KEY+id);
        C(k,key,29,id>=10?BLUE:WHITE,w/2-1,h/2-1);
    }
    const char *msg=*hint?hint:!*v[17]||strcmp(tx_dev,v[17])?"请返回并打开串口":
        tx_size%2?"请补齐一个字节":tx_size==32?"已达到 16 字节":"每两位发送一个字节";
    C(root,msg,20,valid_hex()?DIM:AMBER,wide?203:240,wide?284:655);
    button(wide?12:14,wide?314:696,wide?185:126,wide?72:88,"清空",HEX_CLEAR,0);
    button(wide?209:151,wide?314:696,wide?185:126,wide?72:88,"退格",HEX_BACK,0);
    button(wide?12:288,wide?396:696,wide?382:178,wide?72:88,"发送",valid_hex()?HEX_WRITE:-1,valid_hex());
}
static void rotation_page(void){
    int trying=preview>=0;
    char label[96];
    for(int i=0;i<4;i++){
        int active=rotation_angle()==i*90;
        int w=wide?382:452,h=wide?100:96;
        int x=wide?12+394*(i%2):14,y=wide?94+112*(i/2):140+i*108;
        lv_obj_t *b=box(root,x,y,w,h,active?TEAL:PANEL,active?GREEN:EDGE,18,
                        trying||active?-1:ANGLE_0+i);
        int color=active?GREEN:trying?DIM:WHITE;
        int pw=i%2?52:34,ph=i%2?34:52;
        lv_obj_t *p=box(b,48-pw/2,h/2-ph/2,pw,ph,BG,color,6,-1);
        int px[]={16,44,16,6},py[]={6,16,44,16};
        box(p,px[i]-3,py[i]-3,6,6,color,0,3,-1);
        snprintf(label,sizeof label,"%d°",i*90);
        L(b,label,29,color,94,h/2-1);
        span(b,i%2?"横屏":"竖屏",english()?20:24,color,wide?177:207,w-105,h/2-1,0);
        if(active)R(b,trying?"预览":"当前",20,GREEN,w-22,h/2-1);
        else if(!trying)img(b,&ico_next,w-45,h/2-14);
    }
    if(trying){
        shown_seconds=seconds_left();
        snprintf(label,sizeof label,tr("%d 秒后恢复 %d°"),shown_seconds,preview);
        C(root,label,24,AMBER,wide?400:240,wide?351:624);
        footer(0,2,"取消",UNDO_ANGLE,0);
        footer(1,2,"保留方向",KEEP_ANGLE,1);
    }else{
        C(root,save_failed?"保存失败，已恢复原方向":"点击预览，确认后开机自动使用",
          20,save_failed?AMBER:DIM,wide?400:240,wide?351:624);
        footer(0,1,"返回系统设置",SETTINGS,0);
    }
}
static void detail(void){
    char a[60],b[60],c[60];

    const char *state=card==1?"已挂载":card==2?"只读":"未挂载";
    int busy=*v[5]!=0;
    int can_format=atoi(v[SD_FORMAT])&&!logon&&!busy&&strlen(v[SD_TOKEN])==24;
    if(space_popup){
        int x=wide?400:240,y=wide?240:400;
        lv_obj_t *p=box(root,x-220,y-148,440,296,PANEL,RED,20,-1);
        C(p,"空间不足，已终止备份",29,RED,219,48);
        C(p,"请检查 TF 卡和系统临时空间",20,WHITE,219,102);
        C(p,"已有备份不受影响",20,DIM,219,143);
        button(x-195,y+42,390,80,"知道了",DISMISS_SPACE,1);
        return;
    }
    title(page==TARGET_EDIT&&editor_parent==BROWSER?web_entry_title():page==UPDATE&&*confirm_name?"确认恢复":titles[page==CONFIRM?CELL:page],
          page==AI_BALANCE?AI:page==MB_EDIT||page==MB_CONFIRM||page==MB_RESULT?PROTOCOL:
          page==B_HISTORY?BROWSER:page==B_ERASE?B_HISTORY:page==TARGET_EDIT?editor_parent:page==WIFI_ENTRY?WIFI:page==MESH_CONFIRM?MESH:page==OTG?otg_parent:
          page==WIFI||page==MESH||page==SPEED||page==PROBE?NET:page==SHARE?share_parent:
          page==ISP_CONFIRM?ISP:page==FLASH?flash_parent:page==BACKUP||page==RESTORE?FLASH:page==CONFIRM?CELL:page==CELL?NET:
          page==STORAGE?SETTINGS:page==SSH&&term_dialog?SSH:page==ERASE?STORAGE:page==OTG_STOP?OTG:page==ROTATION?(preview>=0?UNDO_ANGLE:SETTINGS):page==LOGS?SETTINGS:page==UPDATE?(*confirm_name?RESTORE:FLASH):page==HEX_SEND?UART:HOME);
    switch(page){
    case B_HISTORY:browser_history();break;
    case B_ERASE:
        C(root,"确定清空浏览历史？",24,AMBER,wide?400:240,wide?214:352);
        footer(0,2,"取消",B_HISTORY,0);footer(1,2,"清空",B_CLEAR,1);break;
    case HID_PAD:case HID_KEYS:input_page();break;
    case ROTATION:rotation_page();break;
    case UART:{
        int opened=*v[17]!=0;
        snprintf(a,sizeof a,"%d  /  8N1",opened?atoi(v[18]):rates[rate]);
        const char *name=opened?v[17]:ndev?port_names[sel]:"未接入";
        if(opened)for(int i=0;i<ndev;i++)if(!strcmp(devs[i],v[17]))name=port_names[i];
        row(136,"串口",name,opened?GREEN:DIM,!opened&&ndev>1?NEXT_PORT:-1);
        row(234,"波特率",a,WHITE,opened?-1:NEXT_RATE);
        lv_obj_t *q=box(root,wide?406:14,wide?94:333,wide?382:452,wide?260:215,0x0B1724,EDGE,18,-1);
        snprintf(b,sizeof b,"RX %d B    TX %d B",atoi(v[19]),atoi(v[20]));L(q,b,20,BLUE,17,29);
        for(int i=0;i<5;i++)L(q,v[i+27],20,WHITE,18,(wide?78:64)+(wide?37:31)*i);
        button(wide?12:14,wide?274:559,wide?185:220,wide?80:88,"HEX 发送",HEX_SEND,opened);
        button(wide?209:246,wide?274:559,wide?185:220,wide?80:88,"日志监控",LOG_SERIAL,0);
        footer(0,2,logon?"停止记录":"记录到 TF",opened&&(logon||atoi(v[10]))?LOGGER:-1,0);
        footer(1,2,opened?"关闭串口":"打开串口",opened?CLOSE:ndev?OPEN:-1,opened||ndev);
        break;}
    case HEX_SEND:hex_page();break;
    case NET:net_home();break;
    case PROBE:case SPEED:measurement();break;
    case WIFI:wifi_page();break;
    case TARGET_EDIT:case WIFI_ENTRY:editor_page();break;
    case MESH:case MESH_CONFIRM:mesh_page();break;
    case OTG:case OTG_STOP:{
        int on=atoi(v[USB_ENABLED]);
        lv_obj_t *q=box(root,wide?12:14,wide?94:142,wide?382:452,174,on?TEAL:PANEL,on?0x185550:EDGE,18,-1);
        L(q,"泰山派 IP",20,DIM,20,30);
        R(q,usb_state(),20,*v[PC_IP]?GREEN:AMBER,wide?360:430,30);
        C(q,*v[USB_IP]?v[USB_IP]:"--",36,WHITE,wide?190:225,84);
        snprintf(a,sizeof a,"ssh nas@%s",v[USB_IP]);
        C(q,*v[USB_IP]?a:"USB Ethernet",20,on?GREEN:DIM,wide?190:225,140);
        row(330,"电脑 IP",*v[PC_IP]?v[PC_IP]:"--",GREEN,-1);
        row(432,"开机自启",!strcmp(v[USB_MODE],"ncm")?"NCM":"RNDIS",BLUE,-1);
        if(page==OTG_STOP){
            C(root,"将断开 USB 网卡和虚拟键鼠",20,AMBER,wide?400:240,wide?294:566);
            C(root,"下次开机自动开启",20,WHITE,wide?400:240,wide?332:607);
            footer(0,2,"取消",OTG,0);
            footer(1,2,"确认关闭",on&&!busy?USB_OFF:-1,0);
        }else if(on){
            C(root,"使用 Type-C 数据线连接电脑",20,DIM,wide?400:240,wide?294:565);
            C(root,"电脑使用 DHCP 自动获取地址",20,DIM,wide?400:240,wide?332:605);
            footer(0,1,"关闭 OTG 网卡",busy?-1:OTG_STOP,0);
        }else{
            C(root,"选择网卡模式，开机自动开启",20,DIM,wide?400:240,wide?294:564);
            C(root,"Windows 11 也可使用 NCM",20,DIM,wide?400:240,wide?332:605);
            footer(0,2,"开启 RNDIS",available&&!busy?USB_RNDIS:-1,1);
            footer(1,2,"开启 NCM",available&&!busy?USB_NCM:-1,0);
        }break;}
    case CELL:case CONFIRM:
        snprintf(a,sizeof a,"%d %%",atoi(v[13]));
        row(142,"Quectel EC20",online?"已连接":has?"待机":"未检测到",online?GREEN:AMBER,-1);
        row(244,"信号质量",has&&strcmp(v[13],"-")?a:"--",BLUE,-1);
        row(346,"自动拨号","关闭",DIM,-1);
        if(page==CONFIRM){
            C(root,"连接后会消耗 SIM 卡流量",24,AMBER,wide?597:240,wide?191:519);
            C(root,"确认使用 EC20 拨号？",24,WHITE,wide?597:240,wide?251:569);
            footer(0,2,"取消",CELL,0);footer(1,2,"确认连接",CONNECT,1);
        }else{
            cell_usage();
            footer(0,1,online?"断开连接":"手动拨号",has&&!*v[5]?(online?DISCONNECT:CONFIRM):-1,has);
        }break;
    case FILES:files_page();break;
    case SSH:term_page();break;
    case SERVER:docker_page();break;
    case STORAGE:{
        snprintf(a,sizeof a,"%.2f GiB",atoi(v[8])/1024.0);
        snprintf(b,sizeof b,"%.2f GiB",atoi(card?v[9]:v[SD_MB])/1024.0);
        snprintf(c,sizeof c,"%s  %s",*v[SD_DEV]?v[SD_DEV]:"--",card?v[7]:v[SD_FS]);
        row(136,"TF 数据盘",card?state:!strcmp(v[SD_STATE],"blocked")?"不可用":*v[SD_DEV]?"未挂载":"未检测到",card==1?GREEN:AMBER,-1);
        row(233,"分区",c,WHITE,-1);
        row(330,"可用空间",card?a:"--",GREEN,-1);
        row(427,"总容量",card||*v[SD_MB]?b:"--",WHITE,-1);
        const char *message=card?(atoi(v[10])?"开机自动挂载至 /data · 日志可写":"数据盘不可写"):
          "一键挂载后，开机自动挂载";
        if(logon)message="格式化前请先停止记录";
        if(*hint||*v[23])message=*hint?hint:v[23];
        C(root,message,20,*hint||*v[23]?AMBER:DIM,wide?400:240,wide?286:548);
        int mount=atoi(v[SD_MOUNT])&&!busy&&!card;
        button(wide?12:14,wide?309:585,wide?382:220,wide?74:88,card?"已挂载":"一键挂载",mount?MOUNT_CARD:-1,mount);
        lv_obj_t *f=box(root,wide?406:246,wide?309:585,wide?382:220,wide?74:88,PANEL,can_format?RED:EDGE,18,can_format?ERASE:-1);
        C(f,"格式化",24,can_format?RED:DIM,wide?190:109,wide?36:43);
        footer(0,2,"串口助手",UART,0);
        footer(1,2,"网络共享文件夹",SHARE,1);
        break;}
    case SHARE:{
        char secret[32]={0};
        /* This file is readable only by the physical panel service. Never send it through the broker. */
        FILE *fp=share_since?fopen("/var/lib/tspi-smb/initial-password","r"):NULL;
        if(fp){
            if(fgets(secret,sizeof secret,fp))secret[strcspn(secret,"\r\n")]=0;
            fclose(fp);
        }
        snprintf(a,sizeof a,"\\\\%s\\TF",v[USB_IP]);
        snprintf(b,sizeof b,"\\\\%s\\TF",v[LINK_ADDR]);
        row(142,"OTG",*v[USB_IP]?a:"--",BLUE,-1);
        row(244,!strncmp(v[LINK_NAME],"wl",2)?"Wi-Fi":"以太网",*v[LINK_ADDR]?b:"--",BLUE,-1);
        row(346,"用户名","nas",WHITE,-1);
        lv_obj_t *q=box(root,wide?406:14,wide?94:448,wide?382:452,125,TEAL,0x185550,16,-1);
        L(q,"共享密码",20,DIM,18,27);
        private_box=q;
        C(q,*secret?secret:tr("等待共享服务"),24,GREEN,wide?190:225,77);
        explicit_bzero(secret,sizeof secret);
        C(root,card?"在 Windows 文件管理器输入路径":"请先挂载 TF 卡",20,card?WHITE:AMBER,wide?597:240,wide?266:609);
        C(root,"45 秒后自动返回",20,DIM,wide?597:240,wide?311:654);
        footer(0,1,share_parent==FILES?"文件管理":share_parent==NET?"查看网络":"返回数据盘",share_parent,1);break;}
    case ERASE:{
        int same=can_format&&*target&&!strcmp(target,v[SD_TOKEN]);
        snprintf(a,sizeof a,"%.2f GiB",atoi(v[SD_MB])/1024.0);
        row(142,"目标分区",v[SD_DEV],WHITE,-1);
        row(244,"容量",a,WHITE,-1);
        row(346,"卡号末位",v[SD_CID],BLUE,-1);
        C(root,"将清除分区中的全部数据",24,RED,wide?597:240,wide?162:490);
        C(root,"格式化为 exFAT 并自动挂载",20,WHITE,wide?597:240,wide?223:544);
        C(root,same?"请先备份，操作无法撤销":"请返回并重新确认 TF 卡",20,AMBER,wide?597:240,wide?282:603);
        footer(0,2,"取消",STORAGE,1);
        lv_obj_t *f=box(root,wide?406:246,wide?394:696,wide?382:220,wide?76:88,PANEL,same?RED:EDGE,18,same?FORMAT_CARD:-1);
        C(f,"确认清除",24,same?RED:DIM,wide?190:109,wide?37:43);break;}
    case SETTINGS:
        snprintf(b,sizeof b,"%.2f GiB",atoi(v[15])/1024.0);
        open_menu(wide?94:136,wide?384:686);
        row(142,"系统","Ubuntu 22.04  /  R1.2",WHITE,-1);
        snprintf(c,sizeof c,"%s  %s",v[DATE_STR],v[0]);
        row(244,"当地时间",c,WHITE,-1);
        int syncing=!strcmp(v[5],"timesync");
        int failed=!strcmp(v[23],"校时失败，请检查网络")||!strcmp(hint,"操作未完成");
        const char *sync=syncing?"正在校时":failed?"校时失败，请检查网络":
            !strcmp(v[23],"校时成功")?"校时成功":atoi(v[SYNCED])?"已同步":"立即校时";
        row(346,"联网校时",sync,syncing?BLUE:failed?AMBER:atoi(v[SYNCED])?GREEN:BLUE,available&&!busy?SYNC_NOW:-1);
        row(0,"界面配色",!strcmp(hint,"配色保存失败")?hint:theme_names[theme],BLUE,NEXT_THEME);
        row(448,"系统盘可用",b,WHITE,-1);
        row(550,"TF 卡管理",state,card==1?GREEN:AMBER,STORAGE);
        snprintf(c,sizeof c,"%d°  %s",rotation_angle(),tr(wide?"横屏":"竖屏"));
        row(581,"屏幕旋转",c,BLUE,ROTATION);
        row(670,"固件更新","TF  /  img-update",BLUE,FLASH);
        footer(0,3,"终端",SSH,0);footer(1,3,"语言",LANGUAGE,0);footer(2,3,"系统日志",LOGS,1);
        break;
    case LOGS:logs();break;
    case ISP:case ISP_CONFIRM:{
        int ok=card&&!busy&&ndev&&!*v[17];
        int ready=ok&&!strcmp(v[ISP_CHIP],chip_id[chip_index])&&!strcmp(v[ISP_PORT],devs[sel])&&strlen(v[ISP_TOKEN])==24;
        int editing=page==ISP&&!busy;
        int x=wide?597:240;
        row(142,"芯片型号",chip_label[chip_index],BLUE,editing?NEXT_CHIP:-1);
        row(244,"串口",ndev?port_names[sel]:"未接入",ndev?WHITE:AMBER,editing&&ndev>1?NEXT_PORT:-1);
        if(page==ISP){
            C(root,"/img-update",24,BLUE,x,wide?122:388);
            snprintf(a,sizeof a,"%s.bin",chip_id[chip_index]);
            C(root,ready?v[ISP_FILE]:a,24,WHITE,x,wide?174:440);
            C(root,chip_index?"也支持同名 HEX 文件":"合并镜像或 ESP-IDF 目录",20,DIM,x,wide?222:493);
            C(root,"进入下载模式  /  115200",20,WHITE,x,wide?278:551);
            const char *msg=*hint?hint:*v[23]?v[23]:*v[17]?"请先关闭当前串口":!card?"请先挂载 TF 卡":!ndev?"未接入":"";
            C(root,msg,20,AMBER,wide?400:240,wide?353:634);
            footer(0,2,"检查固件",ok?ISP_CHECK:-1,ok&&!ready);
            footer(1,2,"串口烧录",ready?ISP_CONFIRM:-1,ready);
        }else{
            snprintf(a,sizeof a,"%s B",v[ISP_SIZE]);
            C(root,ready?v[ISP_FILE]:"请重新校验固件",24,BLUE,x,wide?128:395);
            C(root,ready?a:"--",20,DIM,x,wide?178:455);
            C(root,"将擦写外接芯片的程序区",24,RED,x,wide?241:520);
            C(root,"核对目标板和下载模式",20,AMBER,x,wide?303:585);
            footer(0,2,"取消",ISP,1);
            footer(1,2,"确认烧录",ready&&!strcmp(burn_token,v[ISP_TOKEN])?ISP_BURN:-1,0);
        }
        break;}
    case FLASH:case UPDATE:case BACKUP:case RESTORE:{
        int restore=page==RESTORE || (page==UPDATE && *confirm_name);
        const char *id=restore?(page==UPDATE?confirm_name:selected):"";
        int ready=card&&!busy&&!logon&&strlen(v[HASH])==64&&!strcmp(id,v[VERIFIED_BACKUP])&&(!restore||*id);
        int x=wide?597:240;
        row(142,"TF 数据盘",state,card?GREEN:AMBER,-1);
        if(page==BACKUP){
            snprintf(a,sizeof a,"%.2f GiB",atoi(v[8])/1024.0);
            row(244,"可用空间",card?a:"--",WHITE,-1);
            C(root,"是否备份用户数据",24,WHITE,x,wide?116:390);
            int y=wide?155:435,w=wide?184:220,l=wide?406:14;
            button(l,y,w,77,"仅系统",busy?-1:ONLY_OS,backup_mode==1);
            button(l+w+12,y,w,77,"含用户数据",busy?-1:WITH_FILES,backup_mode==2);
            C(root,backup_mode==2?"包含用户文件、网络和共享密码":"不含个人目录、网络和共享密码",20,DIM,x,wide?267:560);
            C(root,"备份未加密，请妥善保管",20,AMBER,x,wide?309:603);
            int ok=card==1&&!busy&&!logon&&backup_mode;
            footer(0,2,"取消",FLASH,0);
            footer(1,2,"开始备份",ok?SAVE_IMAGE:-1,ok);
        }else{
            row(244,"目标版本",ready?v[VERSION]:"未校验",ready?GREEN:DIM,-1);
            if(page==FLASH){
                C(root,"TF 卡根目录",24,WHITE,x,wide?120:385);
                C(root,"/img-update",29,BLUE,x,wide?172:440);
                C(root,"update.img  +  update.json",24,WHITE,x,wide?227:500);
                C(root,"仅支持本机签名固件",20,DIM,x,wide?283:556);
                footer(0,3,"手动备份",!busy?BACKUP:-1,0);
                footer(1,3,"恢复固件",!busy?RESTORE:-1,0);
                footer(2,3,ready?"系统更新":"校验固件",ready?UPDATE:card&&!busy?VERIFY:-1,card&&!busy);
            }else if(page==RESTORE){
                C(root,"/img-update",24,BLUE,x,wide?120:387);
                C(root,*id?(id[22]=='f'?"含用户数据":"仅系统"):"未找到备份",24,WHITE,x,wide?171:435);
                C(root,*id?id:"--",20,DIM,x,wide?222:498);
                C(root,"只能恢复本机在此卡上的备份",20,AMBER,x,wide?279:561);
                footer(0,2,"下一份备份",backup_count>1&&!busy?NEXT_IMAGE:-1,0);
                footer(1,2,ready?"恢复固件":"校验备份",ready?UPDATE:card&&*id&&!busy?VERIFY_IMAGE:-1,card&&*id&&!busy);
            }else{
                snprintf(a,sizeof a,"SHA256  %.16s",v[HASH]);
                C(root,a,20,BLUE,wide?203:240,wide?298:377);
                C(root,restore?id:"将重装系统并清除系统盘数据",restore?20:24,restore?BLUE:RED,x,wide?136:447);
                C(root,restore?"恢复将覆盖当前系统和用户文件":"请先备份设置和文件",24,restore?RED:WHITE,x,wide?192:506);
                C(root,"更新中请勿断电或拔卡",20,AMBER,x,wide?248:552);
                footer(0,1,"取消",restore?RESTORE:FLASH,1);
                button(wide?406:14,wide?306:589,wide?382:452,wide?76:88,restore?"确认重启恢复":"确认重启更新",ready&&!strcmp(confirmed,v[HASH])?APPLY:-1,0);
            }
        }
        if(page!=UPDATE)C(root,*hint?hint:logon?"请先停止记录":v[23],20,AMBER,wide?400:240,wide?357:651);
        break;}
    case AI:ai_page();break;
    case AI_BALANCE:ai_balances();break;
    case PROTOCOL:mb_panel();break;
    case MB_EDIT:mb_keypad();break;
    case MB_CONFIRM:mb_confirm();break;
    case MB_RESULT:mb_results();break;
    }
    if(page==UART||page==CELL||page==CONFIRM||page==OTG){
        const char *msg=*hint?hint:v[23];
        if(page==OTG&&!*hint&&strncmp(msg,"OTG",3)&&strcmp(v[5],"otg"))msg="";
        if(page==UART&&!*msg)msg=logon?"日志写入中":atoi(v[10])?"日志已停止":"数据盘不可写";
        C(root,available?msg:"后台未连接",20,AMBER,wide?400:240,wide?373:page==UART?670:652);
    }
}
static void language_page(void){
    int center=wide?400:240,top=wide?41:104;
    if(!choosing_boot){
        lv_obj_t *b=box(root,14,wide?13:20,76,74,PANEL,EDGE,17,SETTINGS);
        img(b,&ico_back,18,18);
    }
    C(root,"TAISHAN PI   /   RK3566",20,GREEN,center,top);
    C(root,"选择语言   /   Language",36,WHITE,center,top+63);
    for(int i=0;i<2;i++){
        int w=wide?332:412,h=wide?146:144;
        int x=wide?56+i*356:34, y=wide?178:270+i*166;
        bool selected=english()==i;
        lv_obj_t *b=box(root,x,y,w,h,selected?TEAL:PANEL,selected?GREEN:EDGE,22,i?SET_EN:SET_ZH);
        tag(b,22,22,62,34,i?"EN":"ZH",i?BLUE:GREEN,BG);
        L(b,i?"English":"简体中文",36,WHITE,24,97);
        img(b,&ico_next,w-56,60);
    }
    if(choosing_boot){
        shown_countdown=boot_left();
        int y=wide?375:663, width=wide?490:392;
        char line[96];
        snprintf(line,sizeof line,"%d 秒后进入中文   /   Chinese in %d s",shown_countdown,shown_countdown);
        C(root,line,20,DIM,center,y);
        box(root,center-width/2,y+37,width,6,EDGE,0,3,-1);
        if(shown_countdown)box(root,center-width/2,y+37,width*shown_countdown/10,6,GREEN,0,3,-1);
    }
}
void ui_start(const char *path){
#ifndef TSPI_UI_TEST
    work_live=1;tty_load();theme=theme_load(theme_path);
#endif
    lang_file=path;
    choosing_boot=!language_load(path);
    if(choosing_boot){
        boot_since=lv_tick_get();
        draw_page(LANGUAGE);
    }else update_ui();
}

/* Opaque layout revision. Polling and moving labels never invalidate a tap. */

static int old_page=-1,old_angle=-1,old_hits;
static hit_t old_layout[80];
static void track_layout(void){
    bool changed=old_page!=page || old_angle!=rotation_angle() || old_hits!=hits;
    for(int i=0;i<hits;i++){
        hit_t a=hit[i],b=old_layout[i];
        if(a.x!=b.x||a.y!=b.y||a.w!=b.w||a.h!=b.h||a.next!=b.next)changed=true;
        old_layout[i]=a;
    }
    if(!revision)revision=((uint64_t)lv_tick_get()<<24) | ((unsigned)getpid()&0xffffff);
    if(changed)revision++;
    old_page=page;old_angle=rotation_angle();old_hits=hits;
}
uint64_t ui_token(void){return revision;}
bool ui_mask(int x,int y){
    return private_box && x>=private_area.x1 && x<=private_area.x2 && y>=private_area.y1 && y<=private_area.y2;
}
void draw_page(int id){
    shown_time=time(NULL);
    menu=NULL;
    if(page!=id)memset(tickers,0,sizeof tickers);
    ticker_count=0;private_box=NULL;
    page=id;pending=-1;hits=row_index=0;
    wide=lv_display_get_horizontal_resolution(lv_display_get_default())==800;
    root=lv_screen_active();lv_obj_clean(root);
    lv_obj_remove_style_all(root);lv_obj_remove_flag(root,LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_set_style_bg_color(root,col(BG),0);
    lv_obj_set_style_bg_opa(root,255,0);
    if(id==LANGUAGE)language_page();
    else if(id==BROWSER)browser_page();
    else if(id==VIEWER)view_page();
    else if(id==AI_CHAT)ai_chat();
    else if(id==AI_MODELS)ai_model_page();
    else if(id==RESOURCES)dashboard();
    else if(id==SSH&&term_keys&&wide&&!term_dialog)term_page();
    else {
        status();
        if(id==HOME)home();else detail();
    }
    lv_obj_update_layout(root);
    if(menu){
        move_menu(menu_offset[page][wide]);
        menu_offset[page][wide]=LV_MAX(0,scroll_position());
        lv_obj_add_event_cb(menu,scrolled,LV_EVENT_SCROLL,NULL);
    }
    if(private_box){
        lv_obj_get_coords(private_box,&private_area);
        if(page==SHARE)private_area.y1+=44; /* Leave only the heading in the remote view. */
    }
    track_layout();
}
void update_ui(void){
    int next=pending>=0?pending:page;
    command[0]=hint[0]=0;
    if(page==LANGUAGE){
        if(choosing_boot && !boot_left()){
            next=SET_ZH;
            for(lv_indev_t *d=lv_indev_get_next(NULL);d;d=lv_indev_get_next(d))
                if(lv_indev_get_state(d)==LV_INDEV_STATE_PRESSED)lv_indev_wait_release(d);
        }
        if(next==SET_ZH || next==SET_EN){
            language_set(next==SET_EN);
            if(!language_save(lang_file))fputs("Cannot save session language\n",stderr);
            next=choosing_boot?HOME:SETTINGS;
            choosing_boot=false;
        }
    }
    if(next==LANGUAGE){draw_page(LANGUAGE);return;}
    if(preview>=0){
        if(!seconds_left())next=UNDO_ANGLE;
        if(next==KEEP_ANGLE || next==UNDO_ANGLE){
            save_failed=next==KEEP_ANGLE && !rotation_save();
            if(next==UNDO_ANGLE || save_failed)rotation_set(preview);
            preview=-1;
        }
        next=ROTATION;
    }else if(next>=ANGLE_0 && next<=ANGLE_270){
        preview=rotation_angle();preview_since=lv_tick_get();save_failed=0;
        rotation_set((next-ANGLE_0)*90);next=ROTATION;
    }else if(next!=ROTATION)save_failed=0;
    if(next>=HEX_KEY&&next<HEX_KEY+16){
        if(tx_size<32)tx_hex[tx_size++]=digits[next-HEX_KEY];
        tx_hex[tx_size]=0;next=HEX_SEND;
    }
    if((page==HID_PAD||page==HID_KEYS)&&next>=H_LEFT&&next<H_LIMIT){
        hid_action(next,local_click);
        next=page;
    }else if((next>=AI_PREV&&next<AI_END)||((page==AI_CHAT||page==AI_MODELS)&&next>=T_KEYS&&next<=625)){
        next=ai_action(next);
    }else if(next>=V_OPEN&&next<V_END){
        next=view_action(next);
    }else if(next>=M_ROLE&&next<M_END){
        next=mb_action(next);
    }else if(next>=B_ADDRESS&&next<B_END){
        next=browser_action(next);
    }else if(page==TARGET_EDIT||page==WIFI_ENTRY){
        next=editor_event(next);
        if(next!=page){
            explicit_bzero(editor,sizeof editor);
            term_shift=term_layer=0;
        }
    }else if(next>=N_TARGET&&next<N_AP+60)next=network_action(next);
    else if((next>=F_TF&&next<F_ROW+5)||(next>=F_USB&&next<F_USB+DRIVES))next=file_action(next);
    else if(next>=D_NEXT&&next<=D_REFRESH)next=docker_action(next);
    else if(next>=T_KEYS&&next<=625)next=terminal_action(next);
    else if(pending>=0){
        work_mode=0;alert=NULL;docker_pending=term_dialog=0;
        if(next==FILES)strcpy(workcmd,page==SHARE||page==VIEWER?"list":"home");
        else if(next==SERVER)strcpy(workcmd,"list");
        else workcmd[0]=0;
    }
    if(page==VIEWER&&next!=VIEWER)view_close();
    if((page==AI_CHAT||page==AI_MODELS)&&next!=AI_CHAT&&next!=AI_MODELS)ai_reset();
    if(next==B_HISTORY&&page==BROWSER)history_top=0;
    if(page==BROWSER&&next==HOME){
        browser_request("close\n",0);
        explicit_bzero(browser_url,sizeof browser_url);
        explicit_bzero(browser_buffer,sizeof browser_buffer);
        explicit_bzero(history_lines,sizeof history_lines);
    }
    if((page==HID_PAD||page==HID_KEYS)&&page!=next){
        hid_clear();preview_clear();finger.down=0;hid_feedback=0;
    }
    if(page==SSH&&next!=SSH){
        keyboard_close();term_keys=term_layer=term_ctrl=term_alt=term_shift=0;*typed=0;
    }
    switch(next){
    case HEX_SEND:
        if(page!=HEX_SEND&&strcmp(tx_dev,v[17])){
            tx_size=0;tx_hex[0]=0;snprintf(tx_dev,sizeof tx_dev,"%.31s",v[17]);
        }
        break;
    case HEX_CLEAR:tx_hex[0]=0;tx_size=0;next=HEX_SEND;break;
    case HEX_BACK:if(tx_size)tx_hex[--tx_size]=0;next=HEX_SEND;break;
    case HEX_WRITE:
        if(valid_hex())snprintf(command,sizeof command,"[\"hex\",\"%s\",\"%s\"]\n",tx_hex,tx_dev);
        next=HEX_SEND;break;
    case SHARE:
        if(page!=SHARE){share_since=lv_tick_get();share_parent=page==FILES?FILES:page==NET?NET:STORAGE;}
        else if(lv_tick_elaps(share_since)>=45000){next=share_parent;share_since=0;}
        break;
    case LOGS:if(page!=LOGS)paused=serial_source=log_offset=0;break;
    case LOG_KERNEL:case LOG_SERIAL:serial_source=next==LOG_SERIAL;paused=0;next=LOGS;break;
    case LOG_OLDER:paused=1;if(log_count-log_offset>log_lines())log_offset+=log_lines();next=LOGS;break;
    case LOG_NEWER:paused=1;log_offset=log_offset>log_lines()?log_offset-log_lines():0;next=LOGS;break;
    case LOG_PAUSE:paused=!paused;next=LOGS;break;
    case FLASH:if(page==HOME||page==SETTINGS)flash_parent=page;break;
    case BACKUP:if(page!=BACKUP)backup_mode=0;break;
    case DISMISS_SPACE:space_popup=0;next=BACKUP;break;
    case ONLY_OS:case WITH_FILES:backup_mode=next==ONLY_OS?1:2;next=BACKUP;break;
    case SAVE_IMAGE:
        if(backup_mode)snprintf(command,sizeof command,"[\"backup\",\"%s\",\"SAVE\"]\n",backup_mode==2?"full":"system");
        backup_mode=0;next=BACKUP;break;
    case NEXT_IMAGE:
        for(int i=0;i<backup_count;i++)if(!strcmp(selected,backup_names[i])){
            strcpy(selected,backup_names[(i+1)%backup_count]);break;
        }
        next=RESTORE;break;
    case VERIFY_IMAGE:
        if(*selected)snprintf(command,sizeof command,"[\"verify\",\"%s\"]\n",selected);
        next=RESTORE;break;
    case VERIFY:strcpy(command,"[\"verify\"]\n");next=FLASH;break;
    case UPDATE:
        if(page!=UPDATE){
            snprintf(confirmed,sizeof confirmed,"%.64s",v[HASH]);
            snprintf(confirm_name,sizeof confirm_name,"%.39s",v[VERIFIED_BACKUP]);
        }
        break;
    case APPLY:
        if(*confirmed&&!strcmp(confirmed,v[HASH])&&!strcmp(confirm_name,v[VERIFIED_BACKUP]))
            snprintf(command,sizeof command,"[\"upgrade\",\"%s\",\"APPLY\"]\n",confirmed);
        confirmed[0]=0;next=FLASH;break;
    case USB_OFF:case USB_RNDIS:case USB_NCM:
        snprintf(command,sizeof command,"[\"otg\",\"%s\"]\n",next==USB_OFF?"off":next==USB_NCM?"ncm":"rndis");
        next=OTG;break;
    case ERASE:
        if(page!=ERASE)snprintf(target,sizeof target,"%.24s",v[SD_TOKEN]);
        break;
    case MOUNT_CARD:
        snprintf(command,sizeof command,"[\"mount\",\"%.24s\"]\n",v[SD_TOKEN]);next=STORAGE;break;
    case FORMAT_CARD:
        if(*target&&!strcmp(target,v[SD_TOKEN]))
            snprintf(command,sizeof command,"[\"format\",\"%s\",\"ERASE\"]\n",target);
        target[0]=0;next=STORAGE;break;
    case NEXT_THEME:{
        int chosen=(theme+1)%THEME_COUNT;
        if(!work_live||theme_save(theme_path,chosen)){theme=chosen;revision++;}
        else strcpy(hint,"配色保存失败");
        next=SETTINGS;break;}
    case SYNC_NOW:strcpy(command,"[\"timesync\"]\n");next=SETTINGS;break;
    case OTG:if(page==HOME||page==NET)otg_parent=page;break;
    case WIFI:if(page==NET)strcpy(wifi_req,"wifi scan\n");break;
    case CONNECT:case DISCONNECT:snprintf(command,sizeof command,"[\"%s\",\"EC20\"]\n",next==CONNECT?"up":"down");next=CELL;break;
    case NEXT_CHIP:chip_index=(chip_index+1)%3;next=ISP;break;
    case ISP_CHECK:
        if(ndev)snprintf(command,sizeof command,"[\"isp-check\",\"%s\",\"%s\"]\n",chip_id[chip_index],devs[sel]);
        next=ISP;break;
    case ISP_CONFIRM:
        if(page!=ISP_CONFIRM)snprintf(burn_token,sizeof burn_token,"%.24s",v[ISP_TOKEN]);
        break;
    case ISP_BURN:
        if(*burn_token&&!strcmp(burn_token,v[ISP_TOKEN]))
            snprintf(command,sizeof command,"[\"isp-write\",\"%s\",\"BURN\"]\n",burn_token);
        burn_token[0]=0;next=ISP;break;
    case NEXT_PORT:sel=ndev?(sel+1)%ndev:0;next=page==ISP?ISP:UART;break;
    case NEXT_RATE:rate=(rate+1)%(sizeof rates/sizeof rates[0]);next=UART;break;
    case OPEN:if(sel<ndev)snprintf(command,sizeof command,"[\"open\",\"%s\",\"%d\"]\n",devs[sel],rates[rate]);next=UART;break;
    case CLOSE:strcpy(command,"[\"close\"]\n");next=UART;break;
    case LOGGER:snprintf(command,sizeof command,"[\"log\",\"%s\"]\n",logon?"off":"on");next=UART;break;
    }
    if(*command){
        char result[32768];if(!call(command,result,sizeof result)||!strncmp(result,"{\"error\"",8))strcpy(hint,"操作未完成");
        else if(pending==HEX_WRITE){tx_size=0;tx_hex[0]=0;next=UART;}
    }
    if(next==RESOURCES && page!=RESOURCES)return_page=page;
    if(next==HOME){
        if(page!=HOME)lv_display_trigger_activity(lv_display_get_default());
        resources_sample(NULL);
    }
    if(next!=VIEWER&&next!=BROWSER&&(next!=SSH||page!=SSH||shown_time!=time(NULL))&&(next!=ROTATION || preview<0))refresh();
    draw_page(space_popup?BACKUP:next);
}
int ui_pending(void){return pending>=0;}
