#include "view.h"
#include <stdio.h>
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
#define col(v) lv_color_hex(v)
static const char * const titles[]={"调试工作台","串口助手","网络测试","系统更新","远程终端","服务器","工业协议","文件管理","系统设置","TF 数据盘","EC20 蜂窝网络","确认拨号","OTG 虚拟网卡","关闭 OTG","格式化 TF 卡","系统日志","确认系统更新","网络共享","HEX 发送"};
static const char digits[]="0123456789ABCDEF";
static char tx_hex[33],tx_dev[32];
static int tx_size;
static uint32_t share_since;
static const lv_image_dsc_t * const icons[]={NULL,&ico_uart,&ico_net,&ico_flash,&ico_ssh,&ico_server,&ico_protocol,&ico_files,&ico_settings};

hit_t hit[24];int hits;
static int page=HOME, pending=-1;
enum {PING_GW=100,CONNECT,DISCONNECT,OPEN,CLOSE,LOGGER,NEXT_PORT,NEXT_RATE,
      USB_OFF,USB_RNDIS,USB_NCM,MOUNT_CARD,FORMAT_CARD,VERIFY,APPLY,
      LOG_KERNEL,LOG_SERIAL,LOG_PAUSE,LOG_OLDER,LOG_NEWER,
      HEX_CLEAR,HEX_BACK,HEX_WRITE,HEX_KEY=200};
enum {USB_STATE=32,USB_IP,PC_IP,USB_MODE,USB_ENABLED,SD_STATE,SD_DEV,SD_FS,SD_MB,
      SD_CID,SD_TOKEN,SD_MOUNT,SD_FORMAT,DATE_STR,SYNCED,VERSION,HASH,PORT_NAMES,FIELDS};
static char port_names[16][32];
static char confirmed[65],log_buffer[50000],log_rows[2048][53];
static int log_count,log_offset,paused,serial_source;
static char raw[8192], *v[FIELDS], devs[16][32], command[128], hint[92], target[25];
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
    if(sel>=ndev)sel=0;
    logon=atoi(v[21]);has=atoi(v[11]);online=atoi(v[12]);
    card=!strcmp(v[6],"mounted")?1:!strcmp(v[6],"readonly")?2:0;
}
static lv_obj_t *root;
static void clicked(lv_event_t *e){pending=(int)(intptr_t)lv_event_get_user_data(e);}

static lv_obj_t *box(lv_obj_t *parent,int x,int y,int w,int h,int c,int edge,int radius,int next){
    lv_obj_t *o=lv_obj_create(parent);lv_obj_remove_style_all(o);
    lv_obj_set_pos(o,x,y);lv_obj_set_size(o,w,h);
    lv_obj_set_style_radius(o,radius,0);
    lv_obj_set_style_bg_color(o,col(c),0);lv_obj_set_style_bg_opa(o,LV_OPA_COVER,0);
    if(edge){lv_obj_set_style_border_width(o,1,0);lv_obj_set_style_border_color(o,col(edge),0);}
    lv_obj_remove_flag(o,LV_OBJ_FLAG_SCROLLABLE|LV_OBJ_FLAG_CLICKABLE);
    if(next>=0){
        if(hits>=24)abort();hit[hits++]=(hit_t){x,y,w,h,next,o};lv_obj_add_flag(o,LV_OBJ_FLAG_CLICKABLE);
        lv_obj_set_style_bg_color(o,col(c==GREEN?0x3FC39E:0x284764),LV_STATE_PRESSED);
        lv_obj_add_event_cb(o,clicked,LV_EVENT_CLICKED,(void*)(intptr_t)next);
    }
    return o;
}
static void img(lv_obj_t *o,const lv_image_dsc_t *d,int x,int y){
    lv_obj_t *i=lv_image_create(o);lv_image_set_src(i,d);
    lv_obj_remove_flag(i,LV_OBJ_FLAG_CLICKABLE);lv_obj_set_pos(i,x,y);
}
static void text(lv_obj_t *o,const char *s,int sz,int color,int x,int cy,int align){
    const lv_font_t *f=sz==36?&font_36:sz==29?&font_29:sz==24?&font_24:&font_20;
    lv_obj_t *l=lv_label_create(o);lv_obj_remove_style_all(l);
    lv_obj_set_size(l,LV_SIZE_CONTENT,LV_SIZE_CONTENT);
    lv_obj_set_style_text_font(l,f,0);lv_obj_set_style_text_color(l,col(color),0);
    lv_label_set_text(l,s);lv_obj_remove_flag(l,LV_OBJ_FLAG_CLICKABLE);
    int w=lv_text_get_width(s,(uint32_t)strlen(s),f,0);
    lv_obj_set_pos(l,x-(align==2?w:align==1?w/2:0),cy-f->line_height/2);
}
#define L(o,s,z,c,x,y) text(o,s,z,c,x,y,0)
#define C(o,s,z,c,x,y) text(o,s,z,c,x,y,1)
#define R(o,s,z,c,x,y) text(o,s,z,c,x,y,2)
static void tag(lv_obj_t *p,int x,int y,int w,int h,const char *s,int color,int bg){
    lv_obj_t *q=box(p,x,y,w,h,bg,0,h/2,-1);C(q,s,20,color,w/2,h/2);
}
static void title(const char *s,int back){
    lv_obj_t *b=box(root,12,49,76,74,PANEL,EDGE,17,back);img(b,&ico_back,18,18);
    L(root,s,36,WHITE,106,85);
}
static void action(int x,int y,int w,const char *s,int to,int primary){
    lv_obj_t *b=box(root,x,y,w,88,primary?GREEN:PANEL,primary?0:EDGE,18,to);
    C(b,s,24,primary?BG:WHITE,w/2-1,43);
}
static void row(int y,const char *s,const char *v,int color,int to){
    lv_obj_t *b=box(root,14,y,452,89,PANEL,EDGE,16,to);
    L(b,s,24,WHITE,19,43);R(b,v,20,color,to<0?430:394,43);
    if(to>=0)img(b,&ico_next,407,30);
}
static void status(void){
    L(root,available?v[0]:"--:--",24,WHITE,18,24);
    if(!available)tag(root,101,9,95,30,"离线",AMBER,PANEL);
    img(root,&ico_eth,192,12);
    char spd[20];snprintf(spd,20,"%dM",atoi(v[2]));
    R(root,!atoi(v[24])?"断开":atoi(v[2])?spd:"在线",20,atoi(v[24])?WHITE:DIM,304,24);
    int power=atoi(v[13]);for(int i=0;i<4;i++)box(root,324+i*7,28-4*i,4,5+i*4,power>i*25?GREEN:EDGE,0,1,-1);
    R(root,online?"4G 在线":has?"4G 待机":"无 4G",20,online?GREEN:DIM,462,24);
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
static void home(void){
    L(root,titles[0],36,WHITE,18,86);
    int on=atoi(v[USB_ENABLED]);
    lv_obj_t *u=box(root,243,51,225,73,on?TEAL:PANEL,on?0x185550:EDGE,16,OTG);
    L(u,"OTG",20,on?GREEN:DIM,15,20);
    R(u,usb_state(),20,*v[PC_IP]?GREEN:DIM,207,20);
    L(u,*v[USB_IP]?v[USB_IP]:"USB Ethernet",20,WHITE,15,50);
    img(u,&ico_next,186,36);
    for(int i=0;i<8;i++){
        lv_obj_t *b=box(root,12+(i%2)*233,132+(i/2)*145,223,135,PANEL,EDGE,19,i+1);
        img(b,icons[i+1],65,15);
        C(b,titles[i+1],29,WHITE,110,101);
    }
    lv_obj_t *b=box(root,12,715,456,75,card==1?TEAL:0x30251E,card==1?0x104144:0x65402F,16,STORAGE);
    img(b,&ico_sd,15,17);L(b,"TF 数据盘",24,WHITE,59,36);
    char size[28];snprintf(size,sizeof size,"%.1f GiB",atoi(v[9])/1024.0);
    C(b,card?size:"--",24,WHITE,250,36);
    int color=card==1?GREEN:AMBER;
    box(b,332,30,12,12,color,0,6,-1);
    R(b,card==1?"已挂载":card==2?"只读":"未挂载",24,color,435,36);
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
                    while(line[n]&&n<52){
                        int w=lv_font_get_glyph_width(&font_20,(unsigned char)line[n],0);
                        if(width+w>425)break;
                        width+=w;n++;
                    }
                    if(!n)break;
                    memcpy(log_rows[log_count],line,n);
                    log_rows[log_count++][n]=0;line+=n;
                }
            }
        }
    }
    action(14,133,220,"内核消息",LOG_KERNEL,!serial_source);
    action(246,133,220,"DEBUG 串口",LOG_SERIAL,serial_source);
    lv_obj_t *q=box(root,14,235,452,392,0x0B1724,EDGE,16,-1);
    if(serial_source&&!*v[17]){
        C(q,"请在串口助手打开 USB 串口",20,WHITE,225,158);
        C(q,"1500000  /  8N1",24,GREEN,225,215);
    }else if(!log_count)C(q,"等待日志",24,DIM,225,195);
    else {
        int end=log_count-log_offset,first=end>13?end-13:0;
        for(int i=first;i<end;i++){
            const char *s=log_rows[i];
            int color=strstr(s,"error")||strstr(s,"fail")||strstr(s,"warn")?AMBER:s[0]=='['?GREEN:WHITE;
            L(q,s,20,color,11,22+29*(i-first));
        }
    }
    char pos[60];snprintf(pos,sizeof pos,"%s    %d / %d",paused?"已暂停":"实时",log_count-log_offset,log_count);
    C(root,pos,20,paused?AMBER:DIM,240,660);
    action(14,696,142,"上一页",log_count-log_offset>13?LOG_OLDER:-1,0);
    action(169,696,142,paused?"继续":"暂停",LOG_PAUSE,1);
    action(324,696,142,"下一页",log_offset?LOG_NEWER:-1,0);
}
static int valid_hex(void){
    return available&&*tx_dev&&!strcmp(tx_dev,v[17])&&tx_size&&!(tx_size%2);
}
static void hex_page(void){
    char s[64];
    const char *name=v[17];
    for(int i=0;i<ndev;i++)if(!strcmp(name,devs[i]))name=port_names[i];
    lv_obj_t *q=box(root,14,133,452,136,0x0B1724,EDGE,16,-1);
    L(q,*name?name:"串口未打开",20,*name?GREEN:AMBER,16,25);
    snprintf(s,sizeof s,"%d / 16 B",tx_size/2);R(q,s,20,DIM,434,25);
    if(!tx_size)L(q,"输入十六进制数据",24,DIM,16,83);
    for(int line=0;line<2;line++){
        int n=0;
        for(int j=0;j<16&&line*16+j<tx_size;j++){
            if(j&&j%2==0)s[n++]=' ';
            s[n++]=tx_hex[line*16+j];
        }
        s[n]=0;L(q,s,24,WHITE,16,67+line*39);
    }
    const char *keys="123A456B789C0DEF";
    for(int i=0;i<16;i++){
        char key[]={keys[i],0};
        int id=(int)(strchr(digits,key[0])-digits);
        lv_obj_t *k=box(root,14+(i%4)*115,282+(i/4)*84,107,77,id>=10?MUTE:PANEL,EDGE,14,HEX_KEY+id);
        C(k,key,29,id>=10?BLUE:WHITE,53,37);
    }
    const char *msg=*hint?hint:!*v[17]||strcmp(tx_dev,v[17])?"请返回并打开串口":
        tx_size%2?"请补齐一个字节":tx_size==32?"已达到 16 字节":"每两位发送一个字节";
    C(root,msg,20,valid_hex()?DIM:AMBER,240,655);
    action(14,696,126,"清空",HEX_CLEAR,0);
    action(151,696,126,"退格",HEX_BACK,0);
    action(288,696,178,"发送",valid_hex()?HEX_WRITE:-1,valid_hex());
}
static void detail(void){
    char a[60],b[60],c[60];
    const char *ip=*v[1]?v[1]:"未连接";
    const char *state=card==1?"已挂载":card==2?"只读":"未挂载";
    int busy=*v[5]!=0;
    int can_format=atoi(v[SD_FORMAT])&&!logon&&!busy&&strlen(v[SD_TOKEN])==24;
    title(titles[page==CONFIRM?CELL:page],page==CONFIRM?CELL:page==CELL?NET:
          page==ERASE||page==SHARE?STORAGE:page==OTG_STOP?OTG:page==LOGS?SETTINGS:page==UPDATE?FLASH:page==HEX_SEND?UART:HOME);
    switch(page){
    case UART:{
        int opened=*v[17]!=0;
        snprintf(a,sizeof a,"%d  /  8N1",opened?atoi(v[18]):rates[rate]);
        const char *name=opened?v[17]:ndev?port_names[sel]:"未接入";
        if(opened)for(int i=0;i<ndev;i++)if(!strcmp(devs[i],v[17]))name=port_names[i];
        row(136,"串口",name,opened?GREEN:DIM,!opened&&ndev>1?NEXT_PORT:-1);
        row(234,"波特率",a,WHITE,opened?-1:NEXT_RATE);
        lv_obj_t *q=box(root,14,333,452,215,0x0B1724,EDGE,18,-1);
        snprintf(b,sizeof b,"RX %d B    TX %d B",atoi(v[19]),atoi(v[20]));L(q,b,20,BLUE,17,29);
        for(int i=0;i<5;i++){snprintf(c,26,"%.24s",v[i+27]);L(q,c,20,WHITE,18,64+31*i);}
        action(14,559,220,"HEX 发送",HEX_SEND,opened);
        action(246,559,220,"日志监控",LOG_SERIAL,0);
        action(14,696,220,logon?"停止记录":"记录到 TF",opened&&(logon||atoi(v[10]))?LOGGER:-1,0);
        action(246,696,220,opened?"关闭串口":"打开串口",opened?CLOSE:ndev?OPEN:-1,opened||ndev);
        break;}
    case HEX_SEND:hex_page();break;
    case NET:
        row(142,"以太网",ip,WHITE,-1);
        row(244,"网关",*v[3]?v[3]:"--",DIM,-1);
        row(346,"EC20 · 4G",online?"已连接":has?"待机":"未检测到",online?GREEN:DIM,CELL);
        row(448,"网关延迟",*v[4]?v[4]:"--",BLUE,-1);
        row(550,"OTG 网卡",*v[USB_IP]?v[USB_IP]:usb_state(),*v[PC_IP]?GREEN:BLUE,OTG);
        action(14,696,452,"测试有线网关延迟",*v[3]&&!busy?PING_GW:-1,*v[3]!=0);break;
    case OTG:case OTG_STOP:{
        int on=atoi(v[USB_ENABLED]);
        lv_obj_t *q=box(root,14,142,452,174,on?TEAL:PANEL,on?0x185550:EDGE,18,-1);
        L(q,"泰山派 IP",20,DIM,20,30);
        R(q,usb_state(),20,*v[PC_IP]?GREEN:AMBER,430,30);
        C(q,*v[USB_IP]?v[USB_IP]:"--",36,WHITE,225,84);
        snprintf(a,sizeof a,"ssh nas@%s",v[USB_IP]);
        C(q,*v[USB_IP]?a:"USB Ethernet",20,on?GREEN:DIM,225,140);
        row(330,"电脑 IP",*v[PC_IP]?v[PC_IP]:"--",GREEN,-1);
        row(432,"开机自启",!strcmp(v[USB_MODE],"ncm")?"NCM":"RNDIS",BLUE,-1);
        if(page==OTG_STOP){
            C(root,"关闭后将断开 USB 上的 SSH 和网页",20,AMBER,240,566);
            C(root,"下次开机自动开启",20,WHITE,240,607);
            action(14,696,220,"取消",OTG,0);
            action(246,696,220,"确认关闭",on&&!busy?USB_OFF:-1,0);
        }else if(on){
            C(root,"使用 Type-C 数据线连接电脑",20,DIM,240,565);
            C(root,"电脑使用 DHCP 自动获取地址",20,DIM,240,605);
            action(14,696,452,"关闭 OTG 网卡",busy?-1:OTG_STOP,0);
        }else{
            C(root,"选择网卡模式，开机自动开启",20,DIM,240,564);
            C(root,"Windows 11 也可使用 NCM",20,DIM,240,605);
            action(14,696,220,"开启 RNDIS",available&&!busy?USB_RNDIS:-1,1);
            action(246,696,220,"开启 NCM",available&&!busy?USB_NCM:-1,0);
        }break;}
    case CELL:case CONFIRM:
        snprintf(a,sizeof a,"%d %%",atoi(v[13]));
        row(142,"Quectel EC20",online?"已连接":has?"待机":"未检测到",online?GREEN:AMBER,-1);
        row(244,"信号质量",has&&strcmp(v[13],"-")?a:"--",BLUE,-1);
        row(346,"自动拨号","关闭",DIM,-1);
        if(page==CONFIRM){
            C(root,"连接后会消耗 SIM 卡流量",24,AMBER,240,519);
            C(root,"确认使用 EC20 拨号？",24,WHITE,240,569);
            action(14,696,220,"取消",CELL,0);action(246,696,220,"确认连接",CONNECT,1);
        }else{
            C(root,"请在网页查看接口流量",24,DIM,240,535);
            action(14,696,452,online?"断开连接":"手动拨号",has&&!*v[5]?(online?DISCONNECT:CONFIRM):-1,has);
        }break;
    case STORAGE:case FILES:{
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
        C(root,strlen(message)>58?"请在网页查看详情":message,20,*hint||*v[23]?AMBER:DIM,240,548);
        int mount=atoi(v[SD_MOUNT])&&!busy&&!card;
        action(14,585,220,card?"已挂载":"一键挂载",mount?MOUNT_CARD:-1,mount);
        lv_obj_t *f=box(root,246,585,220,88,PANEL,can_format?RED:EDGE,18,can_format?ERASE:-1);
        C(f,"格式化",24,can_format?RED:DIM,109,43);
        action(14,696,220,"串口助手",UART,0);
        action(246,696,220,"网络共享",SHARE,1);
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
        snprintf(b,sizeof b,"\\\\%s\\TF",v[1]);
        row(142,"OTG",*v[USB_IP]?a:"--",BLUE,-1);
        row(244,"以太网",*v[1]?b:"--",BLUE,-1);
        row(346,"用户名","nas",WHITE,-1);
        lv_obj_t *q=box(root,14,448,452,125,TEAL,0x185550,16,-1);
        L(q,"共享密码",20,DIM,18,27);
        C(q,*secret?secret:"等待共享服务",24,GREEN,225,77);
        explicit_bzero(secret,sizeof secret);
        C(root,card?"在 Windows 文件管理器输入路径":"请先挂载 TF 卡",20,card?WHITE:AMBER,240,609);
        C(root,"45 秒后自动返回",20,DIM,240,654);
        action(14,696,452,"返回数据盘",STORAGE,1);break;}
    case ERASE:{
        int same=can_format&&*target&&!strcmp(target,v[SD_TOKEN]);
        snprintf(a,sizeof a,"%.2f GiB",atoi(v[SD_MB])/1024.0);
        row(142,"目标分区",v[SD_DEV],WHITE,-1);
        row(244,"容量",a,WHITE,-1);
        row(346,"卡号末位",v[SD_CID],BLUE,-1);
        C(root,"将清除分区中的全部数据",24,RED,240,490);
        C(root,"格式化为 exFAT 并自动挂载",20,WHITE,240,544);
        C(root,same?"请先备份，操作无法撤销":"请返回并重新确认 TF 卡",20,AMBER,240,603);
        action(14,696,220,"取消",STORAGE,1);
        lv_obj_t *f=box(root,246,696,220,88,PANEL,same?RED:EDGE,18,same?FORMAT_CARD:-1);
        C(f,"确认清除",24,same?RED:DIM,109,43);break;}
    case SERVER:case SETTINGS:
        snprintf(a,sizeof a,"%d MiB",atoi(v[14]));snprintf(b,sizeof b,"%.2f GiB",atoi(v[15])/1024.0);
        snprintf(c,sizeof c,"%d min",atoi(v[16]));
        row(142,"系统","Ubuntu 22.04  /  R1.2",WHITE,-1);
        if(page==SETTINGS){
            snprintf(c,sizeof c,"%s  %s",v[DATE_STR],v[0]);
            row(244,"北京时间",c,WHITE,-1);
            row(346,"联网校时",atoi(v[SYNCED])?"已同步":"等待同步",atoi(v[SYNCED])?GREEN:AMBER,-1);
        }else{
            row(244,"运行时间",c,DIM,-1);row(346,"可用内存",a,GREEN,-1);
        }
        row(448,"系统盘可用",b,WHITE,-1);
        row(550,"数据盘",state,card==1?GREEN:AMBER,STORAGE);
        action(14,696,220,"网页终端",SSH,0);action(246,696,220,"系统日志",LOGS,1);break;
    case LOGS:logs();break;
    case FLASH:case UPDATE:{
        int ready=card&&!busy&&!logon&&strlen(v[HASH])==64;
        row(142,"TF 数据盘",state,card?GREEN:AMBER,STORAGE);
        row(244,"目标版本",*v[VERSION]?v[VERSION]:"未校验",ready?GREEN:DIM,-1);
        if(page==FLASH){
            C(root,"将两个文件复制到 TF 卡",24,WHITE,240,393);
            C(root,"/data/firmware",24,BLUE,240,447);
            C(root,"update.img  +  update.json",24,WHITE,240,495);
            C(root,logon?"请先停止记录":"仅支持本机签名固件",20,DIM,240,558);
            action(14,696,220,"校验固件",card&&!busy?VERIFY:-1,card&&!busy&&!ready);
            action(246,696,220,"系统更新",ready?UPDATE:-1,ready);
        }else{
            snprintf(a,sizeof a,"SHA256  %.16s",v[HASH]);
            C(root,a,20,BLUE,240,377);
            C(root,"将重装系统并清除系统盘数据",24,RED,240,447);
            C(root,"请先备份设置和文件",24,WHITE,240,506);
            C(root,"更新中请勿断电或拔卡",20,AMBER,240,552);
            action(14,696,452,"取消",FLASH,1);
            action(14,589,452,"确认重启更新",ready&&!strcmp(confirmed,v[HASH])?APPLY:-1,0);
        }
        if(page==FLASH)C(root,*hint?hint:strlen(v[23])<55?v[23]:"请在网页查看详情",20,AMBER,240,636);break;}
    case SSH:case PROTOCOL:
        C(root,page==SSH?"局域网网页终端":"Modbus RTU",29,WHITE,240,242);
        C(root,page==SSH?"使用电脑浏览器访问":"请在网页串口页发送十六进制帧",20,AMBER,240,314);
        snprintf(a,sizeof a,"https://%s:9090",*v[1]?v[1]:*v[USB_IP]?v[USB_IP]:"tspi-terminal.local");
        C(root,a,24,GREEN,240,416);
        C(root,"SSH   /   TCP 22",20,DIM,240,492);
        action(14,696,452,"查看网络",NET,1);break;
    }
    if(page==UART||page==CELL||page==CONFIRM||page==NET||page==OTG){
        const char *msg=*hint?hint:v[23];
        if(page==OTG&&!*hint&&strncmp(msg,"OTG",3)&&strcmp(v[5],"otg"))msg="";
        if(strlen(msg)>54)msg="请在网页查看详情";
        if(page==UART&&!*msg)msg=logon?"日志写入中":atoi(v[10])?"日志已停止":"数据盘不可写";
        C(root,available?msg:"后台未连接",20,AMBER,240,page==NET?665:page==UART?670:652);
    }
}
void draw_page(int id){
    page=id;pending=-1;hits=0;
    root=lv_screen_active();lv_obj_clean(root);
    lv_obj_remove_style_all(root);lv_obj_remove_flag(root,LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_set_style_bg_color(root,col(BG),0);
    lv_obj_set_style_bg_opa(root,255,0);
    status();if(id==HOME)home();else detail();
    lv_obj_update_layout(root);
}
void update_ui(void){
    int next=pending>=0?pending:page;
    command[0]=hint[0]=0;
    if(next>=HEX_KEY&&next<HEX_KEY+16){
        if(tx_size<32)tx_hex[tx_size++]=digits[next-HEX_KEY];
        tx_hex[tx_size]=0;next=HEX_SEND;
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
        if(page!=SHARE)share_since=lv_tick_get();
        else if(lv_tick_elaps(share_since)>=45000){next=STORAGE;share_since=0;}
        break;
    case LOGS:if(page!=LOGS)paused=serial_source=log_offset=0;break;
    case LOG_KERNEL:case LOG_SERIAL:serial_source=next==LOG_SERIAL;paused=0;next=LOGS;break;
    case LOG_OLDER:paused=1;if(log_count-log_offset>13)log_offset+=13;next=LOGS;break;
    case LOG_NEWER:paused=1;log_offset=log_offset>13?log_offset-13:0;next=LOGS;break;
    case LOG_PAUSE:paused=!paused;next=LOGS;break;
    case VERIFY:strcpy(command,"[\"verify\"]\n");next=FLASH;break;
    case UPDATE:if(page!=UPDATE)snprintf(confirmed,sizeof confirmed,"%.64s",v[HASH]);break;
    case APPLY:
        if(*confirmed&&!strcmp(confirmed,v[HASH]))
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
    case PING_GW:strcpy(command,"[\"ping\"]\n");next=NET;break;
    case CONNECT:case DISCONNECT:snprintf(command,sizeof command,"[\"%s\",\"EC20\"]\n",next==CONNECT?"up":"down");next=CELL;break;
    case NEXT_PORT:sel=ndev?(sel+1)%ndev:0;next=UART;break;
    case NEXT_RATE:rate=(rate+1)%(sizeof rates/sizeof rates[0]);next=UART;break;
    case OPEN:if(sel<ndev)snprintf(command,sizeof command,"[\"open\",\"%s\",\"%d\"]\n",devs[sel],rates[rate]);next=UART;break;
    case CLOSE:strcpy(command,"[\"close\"]\n");next=UART;break;
    case LOGGER:snprintf(command,sizeof command,"[\"log\",\"%s\"]\n",logon?"off":"on");next=UART;break;
    }
    if(*command){
        char result[32768];if(!call(command,result,sizeof result)||!strncmp(result,"{\"error\"",8))strcpy(hint,"操作未完成");
        else if(pending==HEX_WRITE){tx_size=0;tx_hex[0]=0;next=UART;}
    }
    refresh();draw_page(next);
}
int ui_pending(void){return pending>=0;}
