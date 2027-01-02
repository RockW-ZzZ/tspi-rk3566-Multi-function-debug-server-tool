/* Drive the real LVGL pointer through a private Unix socket. No device files. */
#define TSPI_UI_TEST
#include "../src/view.c"
#include "../src/mirror.h"
#define CHECK(x) do { if(!(x)){fprintf(stderr,"line %d: %s\n",__LINE__,#x);return 1;} } while(0)
static int call(const char *s,char *dst,size_t n){
    if(strcmp(s,"[\"panel\"]\n"))abort();
    return snprintf(dst,n,"08:00\n");
}
static int writes;
static int collect(int keyboard,const uint8_t *data,size_t n){writes++;return 1;}
static uint32_t pixels[800*480];
static void flush(lv_display_t *d,const lv_area_t *a,uint8_t *p){
    mirror_flush(d,a,p,4);
    lv_display_flush_ready(d);
}
static struct sockaddr_un addr={.sun_family=AF_UNIX};
static int request(const char *s,bool released){
    int fd=socket(AF_UNIX,SOCK_SEQPACKET,0);
    if(connect(fd,(struct sockaddr *)&addr,sizeof addr) || send(fd,s,strlen(s),0)<0)abort();
    mirror_poll(lv_display_get_default(),released);
    return fd;
}
static bool tap(int x,int y,uint64_t key,bool released){
    char msg[80],reply[10]={0};
    snprintf(msg,sizeof msg,"tap %llu %d %d",(unsigned long long)key,x,y);
    int fd=request(msg,released);
    int n=recv(fd,reply,sizeof reply,MSG_DONTWAIT);close(fd);
    if(n==2 && !strcmp(reply,"OK")){
        update_ui();lv_refr_now(NULL);
        return true;
    }
    return false;
}
static bool choose(int action){
    for(int i=0;i<hits;i++)if(hit[i].next==action)
    {
        lv_area_t a;lv_obj_get_coords(hit[i].obj,&a);
        return tap((a.x1+a.x2)/2,(a.y1+a.y2)/2,ui_token(),true);
    }
    return false;
}
int main(void){
    char dir[]="/tmp/panel-live-XXXXXX",path[128];
    CHECK(mkdtemp(dir));
    snprintf(addr.sun_path,sizeof addr.sun_path,"%s/screen.sock",dir);
    snprintf(path,sizeof path,"%s/language",dir);
    lv_init();
    lv_display_t *d=lv_display_create(480,800);
    lv_display_set_color_format(d,LV_COLOR_FORMAT_XRGB8888);
    lv_display_set_buffers(d,pixels,NULL,sizeof pixels,LV_DISPLAY_RENDER_MODE_FULL);
    lv_display_set_flush_cb(d,flush);
    rotation_init(d,NULL,NULL);
    CHECK(mirror_init(d,addr.sun_path));
    ui_start(path);lv_refr_now(d);
    CHECK(page==LANGUAGE && hits==2 && boot_left()==10);
    lv_tick_inc(9999);update_ui();CHECK(page==LANGUAGE&&boot_left()==1);
    lv_tick_inc(1);CHECK(ui_due(1,false));update_ui();CHECK(page==HOME&&!english());
    CHECK(language_load(path)&&!english());unlink(path);
    for(int angle=0;angle<360;angle+=90){
        memset(menu_offset,0,sizeof menu_offset);
        rotation_set(angle);ui_start(path);lv_refr_now(d);
        CHECK(page==LANGUAGE && !english());
        uint64_t key=ui_token();
        CHECK(!tap(480,800,key,true)&&!tap(60,80,key,false));
        CHECK(choose(SET_EN)&&page==HOME&&english()&&language_load(path));
        CHECK(!strcmp(tr("系统设置"),"Settings"));
        CHECK(!tap(50,146,key,true)&&page==HOME);
        CHECK(choose(BROWSER)&&page==BROWSER);
        CHECK(choose(B_HISTORY)&&page==B_HISTORY&&choose(BROWSER));
        CHECK(choose(B_ADDRESS)&&page==TARGET_EDIT&&choose(BROWSER)&&choose(HOME));
        if(wide)CHECK(ui_scroll(1));
        CHECK(choose(RESOURCES)&&page==RESOURCES);
        CHECK(tap(70,166,ui_token(),true)&&page==HOME&&!ui_pending());
        move_menu(0);
        CHECK(choose(ISP)&&choose(NEXT_CHIP)&&chip_index==1&&choose(NEXT_CHIP)&&chip_index==2);
        CHECK(choose(NEXT_CHIP)&&chip_index==0&&!choose(ISP_CONFIRM)&&choose(HOME));
        strcpy(workcmd,"home");draw_page(FILES);
        CHECK(menu&&disk_count==2&&ticker_count>0);
        lv_tick_inc(1550);scroll_tick();
        CHECK(tickers[0].position>0);
        int shift=tickers[0].position;
        update_ui();CHECK(tickers[0].position==shift);
        move_menu(0);
        CHECK(ui_scroll(1)&&scroll_position()>0);
        int distance=scroll_position();
        update_ui();CHECK(scroll_position()==distance);
        CHECK(ui_scroll(-1));
        CHECK(choose(F_USB));CHECK(active_disk==0);
        CHECK(choose(F_ASK_EJECT));CHECK(choose(F_CANCEL));
        CHECK(choose(HOME)&&page==HOME);
        hid_test_sink=collect;
        CHECK(choose(HID_PAD)&&page==HID_PAD);
        CHECK(tap(100,200,ui_token(),true)&&choose(H_LEFT)&&hid_feedback==1);
        CHECK(choose(HID_KEYS)&&choose(H_ASCII+'a')&&hid_feedback==1&&!writes);
        CHECK(choose(H_KEY+42)&&hid_feedback==1&&!writes);
        CHECK(choose(HOME)&&page==HOME);
        move_menu(0);if(wide)CHECK(ui_scroll(1));
        CHECK(choose(SETTINGS)&&page==SETTINGS);
        uint64_t old=ui_token();
        CHECK(ui_scroll(1)&&ui_token()!=old);
        int off=lv_obj_get_scroll_y(menu);CHECK(off>0);
        update_ui();CHECK(lv_obj_get_scroll_y(menu)==off);
        CHECK(choose(FLASH)&&choose(BACKUP));
        CHECK(!choose(SAVE_IMAGE)&&choose(ONLY_OS)&&backup_mode==1);
        CHECK(choose(WITH_FILES)&&backup_mode==2);
        space_popup=1;update_ui();CHECK(hits==1&&choose(DISMISS_SPACE)&&!space_popup);
        CHECK(choose(FLASH)&&choose(RESTORE)&&choose(FLASH)&&choose(SETTINGS));
        CHECK(ui_scroll(-1));CHECK(choose(LANGUAGE));
        lv_tick_inc(11000);update_ui();CHECK(page==LANGUAGE&&english());
        CHECK(choose(SET_ZH)&&page==SETTINGS&&!english());
        CHECK(choose(HOME)&&choose(SETTINGS)&&choose(STORAGE)&&choose(SHARE));
        /* Put a bright synthetic label over the password area, then inspect exported RGB. */
        int x=wide?597:240,y=wide?171:525;
        box(root,x-20,y-20,40,40,WHITE,0,0,-1);lv_refr_now(d);
        int fd=request("get 0",true);
        char data[100]={0},ctrl[CMSG_SPACE(sizeof(int))]={0};
        struct iovec io={data,sizeof data};
        struct msghdr msg={.msg_iov=&io,.msg_iovlen=1,.msg_control=ctrl,.msg_controllen=sizeof ctrl};
        CHECK(recvmsg(fd,&msg,MSG_DONTWAIT)>0&&CMSG_FIRSTHDR(&msg));
        int file,w,h;
        CHECK(sscanf(data,"%d %d",&w,&h)==2&&w==(wide?800:480)&&h==(wide?480:800));
        memcpy(&file,CMSG_DATA(CMSG_FIRSTHDR(&msg)),sizeof file);
        uint8_t pixel[3];CHECK(pread(file,pixel,3,(y*w+x)*3)==3&&pixel[0]==10&&pixel[1]==29&&pixel[2]==38);
        close(file);close(fd);
        draw_page(HOME);unlink(path);
    }
    draw_page(HOME);
    ticker_count=0;
    span(root,"A very long value that needs scrolling",24,WHITE,15,95,50,0);
    CHECK(ticker_count==1&&tickers[0].position==0);
    lv_tick_inc(1800);scroll_tick();
    CHECK(tickers[0].position>0);
    int before=tickers[0].position;
    ticker_count=0;span(root,"A very long value that needs scrolling",24,WHITE,15,95,50,0);
    CHECK(tickers[0].position==before);
    CHECK(ticker_offset(100,3500)==100&&ticker_offset(100,6800)==0);
    unlink(addr.sun_path);rmdir(dir);
    puts("Boot timeout, languages, scrolling, mirrored taps and password mask OK");
    return 0;
}
