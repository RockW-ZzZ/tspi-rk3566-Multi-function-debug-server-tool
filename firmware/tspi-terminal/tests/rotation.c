/* Use the same evdev decoder, screen objects and partial framebuffer path as the panel. */
#define TSPI_UI_TEST
#include "../src/view.c"
#include <linux/input.h>
#include <fcntl.h>
#include <sys/stat.h>
#define CHECK(expr) do{if(!(expr)){fprintf(stderr,"line %d: %s, angle %d, page %d\n", \
    __LINE__,#expr,rotation_angle(),page);exit(1);}}while(0)

static int call(const char *s,char *dst,size_t max){
    if(!strcmp(s,"[\"logs\",\"kernel\",\"panel\"]\n")){
        for(int i=0;i<30;i++)snprintf(dst+3*i,max-3*i,"%02d\n",i);
        return 90;
    }
    CHECK(!strcmp(s,"[\"panel\"]\n"));
    int n=0;
    for(int i=0;i<FIELDS;i++)
        n+=snprintf(dst+n,max-n,"%s\n",i==0?"12:34":i==6?"mounted":i==17?"ttyUSB0":
                    i==22?"ttyUSB0,ttyUSB1":i==PORT_NAMES?"usb0 CH343,usb1 FT232":
                    i==USB_ENABLED||i==SD_FORMAT?"1":i==SD_TOKEN?"0123456789abcdef01234567":"");
    return n;
}
static int fd;
static lv_indev_t *dev;
static uint32_t draw[800*64];
static uint8_t fb[PANEL_H][PANEL_W*4+12];
static void flush(lv_display_t *d,const lv_area_t *a,uint8_t *pixels){
    rotation_blit(&fb[0][0],sizeof fb[0],a,pixels,4,rotation_angle());
    lv_display_flush_ready(d);
}
static void physical(int x,int y,int *px,int *py){
    switch(rotation_angle()){
        case 90:*px=479-y;*py=x;break;
        case 180:*px=479-x;*py=799-y;break;
        case 270:*px=y;*py=799-x;break;
        default:*px=x;*py=y;
    }
}
static void check_blit(int bytes){
    int w=wide?800:480,h=wide?480:800;
    const lv_area_t rects[]={{0,0,0,0},{w-6,h-3,w-1,h-1},{1,19,141,28},{0,44,w-1,84}};
    for(unsigned i=0;i<sizeof rects/sizeof rects[0];i++){
        const lv_area_t *a=&rects[i];
        memset(fb,0,sizeof fb);
        uint8_t *src=(uint8_t *)draw;
        int n=lv_area_get_width(a)*lv_area_get_height(a)*bytes;
        for(int k=0;k<n;k++)src[k]=1+k%255;
        rotation_blit(&fb[0][0],sizeof fb[0],a,src,bytes,rotation_angle());
        for(int y=0;y<h;y++)for(int x=0;x<w;x++){
            int px,py;physical(x,y,&px,&py);
            const uint8_t *p=&fb[py][px*bytes];
            if(x>=a->x1&&x<=a->x2&&y>=a->y1&&y<=a->y2){
                int offset=((y-a->y1)*lv_area_get_width(a)+x-a->x1)*bytes;
                CHECK(!memcmp(p,src+offset,bytes));
            }else CHECK(!p[0]);
        }
        for(int y=0;y<PANEL_H;y++)for(int j=PANEL_W*bytes;j<(int)sizeof fb[0];j++)CHECK(!fb[y][j]);
    }
}
static void input_at(int x,int y,int down){
    int px,py;physical(x,y,&px,&py);
    struct input_event ev[]={
        {.type=EV_ABS,.code=ABS_MT_POSITION_X,.value=px},
        {.type=EV_ABS,.code=ABS_MT_POSITION_Y,.value=py},
        {.type=EV_KEY,.code=BTN_TOUCH,.value=down},
        {.type=EV_SYN,.code=SYN_REPORT}
    };
    CHECK(write(fd,ev,sizeof ev)==sizeof ev);
    lv_tick_inc(35);lv_indev_read(dev);
}
static void tap(int index){
    hit_t b=hit[index];lv_area_t a;
    if(menu&&lv_obj_get_parent(b.obj)==menu)lv_obj_scroll_to_view(b.obj,LV_ANIM_OFF);
    lv_obj_get_coords(b.obj,&a);
    int x=(a.x1+a.x2)/2,y=(a.y1+a.y2)/2;
    lv_indev_read(dev);
    input_at(x,y,1);input_at(x,y,0);
    if(pending!=b.next)fprintf(stderr,"button %d expects %d at %d,%d, got %d\n",index,b.next,x,y,pending);
    CHECK(pending==b.next);
}
static void press(int id){
    for(int i=0;i<hits;i++)if(hit[i].next==id){
        tap(i);update_ui();lv_refr_now(NULL);return;
    }
    fprintf(stderr,"missing action %d\n",id);exit(2);
}
static uint8_t reports[32][8];
static int wrote;
static int collect(int keyboard,const uint8_t *data,size_t n){
    CHECK(n==(keyboard?8:4)&&wrote<32);
    memcpy(reports[wrote++],data,n);
    return 1;
}
static void check_input(void){
    ui_set_touch(dev);hid_test_sink=collect;wrote=0;
    draw_page(HOME);press(HID_PAD);CHECK(page==HID_PAD&&hid_ready);
    input_at(100,200,1);input_at(110,202,1);input_at(110,202,0);
    CHECK(wrote==1&&reports[0][1]==20&&reports[0][2]==4);
    input_at(120,242,1);input_at(120,242,0);
    CHECK(wrote==3&&reports[1][0]==1&&reports[2][0]==0);
    int wheel=wide?620:419;
    input_at(wheel,220,1);input_at(wheel,190,1);input_at(wheel,190,0);
    CHECK(wrote==4&&reports[3][3]==1);
    press(H_RIGHT);press(H_MIDDLE);press(H_DRAG);
    CHECK(wrote==9&&reports[4][0]==2&&reports[6][0]==4&&hid_drag);
    press(HID_KEYS);CHECK(!hid_drag&&wrote==10&&!reports[9][0]);
    press(H_CTRL);press(H_ASCII+'c');
    CHECK(wrote==12&&reports[10][0]==1&&reports[10][2]==6&&!hid_mod);
    press(H_SHIFT);press(H_ASCII+'A');
    CHECK(wrote==14&&reports[12][0]==2&&reports[12][2]==4);
    press(H_FN);press(H_KEY+69);CHECK(wrote==16&&reports[14][2]==69);
    press(H_SYMBOL);press(H_ASCII+'@');
    CHECK(wrote==18&&reports[16][0]==2&&reports[16][2]==31);
    press(H_GUI);press(H_GUI);CHECK(wrote==20&&reports[18][0]==8&&!reports[18][2]);
    for(int i=11;i<20;i+=2)CHECK(!memcmp(reports[i],(uint8_t[8]){0},8));
    CHECK(!strcmp(hid_line,"A@"));
    press(H_WIPE);press(H_SYMBOL);press(H_ASCII+'s');CHECK(!strcmp(hid_line,"s"));
    int backspaces=0;
    for(int i=0;i<hits;i++)if(hit[i].next==H_KEY+42){
        backspaces++;
        CHECK(lv_obj_get_width(hit[i].obj)==(wide?144:96));
        CHECK(lv_obj_get_y(hit[i].obj)==(wide?91:136));
    }
    CHECK(backspaces==1);
    press(H_KEY+42);CHECK(!*hid_line);
    press(H_CTRL);press(H_ALT);press(H_KEY+76);
    CHECK(reports[24][0]==5&&reports[24][2]==76&&!hid_mod&&!strcmp(hid_combo,"Ctrl+Alt+Del"));
    press(H_LOCK);press(H_CTRL);press(H_ASCII+'a');press(H_ASCII+'v');
    CHECK(hid_mod==1&&reports[26][0]==1&&reports[28][0]==1&&!*hid_line);
    press(H_CLEAR);CHECK(!hid_locked&&!hid_mod);
    press(H_SHORT);press(H_QUICK+10);CHECK(reports[30][0]==5&&reports[30][2]==23);
    wrote=0;press(H_SHORT);press(H_ASCII+'k');CHECK(*hid_line);
    press(HID_PAD);CHECK(!*hid_line&&!*hid_combo);
    press(H_DRAG);lv_tick_inc(15100);update_ui();CHECK(!hid_drag&&wrote==4);
    press(HOME);CHECK(page==HOME);
}
static void check_tools(void){
    draw_page(HOME);press(AI);CHECK(page==AI);
    press(AI_BALANCE);CHECK(page==AI_BALANCE);press(AI);CHECK(page==AI);
    press(AI_CX);CHECK(ai_engine);press(AI_NEW);CHECK(page==AI_CHAT&&ai_fresh);
    local_click=0;ai_action(AI_ZH);CHECK(!ai_voice&&ai_note&&!strcmp(ai_note,"请在设备上录音"));
    ai_action(AI_EN);CHECK(!ai_voice&&ai_note&&!strcmp(ai_note,"请在设备上录音"));
    strcpy(workbuf,"recording\n");split_lines();ai_voice_result();CHECK(ai_voice==1);
    strcpy(workbuf,"decoding\n");split_lines();ai_voice_result();CHECK(ai_voice==2);
    strcpy(workbuf,"ready\n你好");split_lines();ai_voice_result();CHECK(!ai_voice&&!strcmp(ai_draft,"你好"));
    strcpy(workbuf,"ready\nhello");split_lines();ai_voice_result();CHECK(!strcmp(ai_draft,"你好 hello")&&ai_fresh);
    ai_action(AI_CLEAR);CHECK(!*ai_draft);
    press(AI_KEYS);CHECK(ai_keys);press(T_CHAR+'x');press(T_CHAR+32);press(T_CHAR+'y');
    CHECK(!strcmp(ai_draft,"x y"));press(602);press(603);CHECK(!ai_keys&&!strcmp(ai_draft,"x "));
    press(AI_PICK);CHECK(page==AI_MODELS);press(AI_TYPE);press(T_CHAR+'a');press(T_CHAR+'-');press(T_CHAR+'1');
    press(AI_FILTER);CHECK(!strcmp(ai_filter,"a-1"));press(AI_TYPE);press(AI_APPLY);
    CHECK(page==AI_CHAT&&!strcmp(ai_model,"a-1")&&!strcmp(ai_draft,"x "));
    press(AI_PICK);press(AI_CHAT);CHECK(!strcmp(ai_model,"a-1"));
    press(AI_PICK);press(AI_USE_DEFAULT);CHECK(page==AI_CHAT&&!*ai_model&&!strcmp(ai_draft,"x "));
    press(AI_CLEAR);CHECK(!*ai_draft);
    ai_fresh=0;ai_running=1;strcpy(ai_sid,"active");strcpy(ai_answer,"partial");
    draw_page(AI_CHAT);press(AI_PICK);press(AI_TYPE);press(T_CHAR+'b');press(AI_APPLY);
    CHECK(page==AI_CHAT&&ai_running&&!strcmp(ai_sid,"active")&&!strcmp(ai_answer,"partial"));
    CHECK(ai_changed[1]&&!strcmp(ai_pending[1],"b")&&!ai_changed[0]);
    press(AI_PICK);press(AI_USE_DEFAULT);CHECK(!*ai_pending[1]&&ai_running);
    ai_running=ai_changed[1]=0;press(AI);press(AI_OC);CHECK(!ai_engine);
    press(AI_NEW);CHECK(page==AI_CHAT);strcpy(ai_draft,"A中");press(AI_KEYS);press(602);
    CHECK(!strcmp(ai_draft,"A"));press(603);press(AI);CHECK(!*ai_draft);press(HOME);
    press(FILES);press(F_ROW);work_state=0;draw_page(FILES);
    press(V_OPEN);CHECK(page==VIEWER);press(FILES);CHECK(page==FILES);press(HOME);
    press(BROWSER);press(B_ADDRESS);
    press(T_CHAR+'a');CHECK(!strcmp(editor,"a"));press(N_SEND);CHECK(page==BROWSER&&!*editor);
    press(B_TYPE);press(T_CHAR+' ');CHECK(!strcmp(editor," "));press(BROWSER);
    press(B_HISTORY);CHECK(page==B_HISTORY);press(BROWSER);press(HOME);
    press(PROTOCOL);press(M_REG);press(M_RESET);press(M_DIGIT);press(M_OK);
    CHECK(page==PROTOCOL&&mb_reg==1);
    press(M_FC);press(M_FC);CHECK(fc_mb[mb_func]==6&&mb_qty==1);
    press(M_FC);press(M_TYPE);press(M_TYPE);press(M_ORDER);
    CHECK(fc_mb[mb_func]==16&&mb_qty==2&&!strcmp(mb_order_name(),"BADC"));
    press(M_PARSE);press(M_DIGIT);press(M_OK);CHECK(page==MB_RESULT);
    press(PROTOCOL);press(M_ROLE);CHECK(mb_role==1);press(M_RESULTS);CHECK(page==MB_RESULT);
    press(PROTOCOL);press(M_ROLE);press(HOME);
    mb_reg=mb_type=mb_order=mb_func=0;mb_qty=1;
}
int main(void){
    char dir[]="/tmp/rot-test-XXXXXX",path[128];
    CHECK(mkdtemp(dir));
    snprintf(path,sizeof path,"%s/events",dir);
    fd=open(path,O_WRONLY|O_CREAT|O_EXCL,0600);CHECK(fd>=0);
    lv_init();
    lv_display_t *d=lv_display_create(480,800);
    lv_display_set_color_format(d,LV_COLOR_FORMAT_XRGB8888);
    lv_display_set_buffers(d,draw,NULL,sizeof draw,LV_DISPLAY_RENDER_MODE_PARTIAL);
    lv_display_set_flush_cb(d,flush);
    dev=lv_evdev_create(LV_INDEV_TYPE_POINTER,path);CHECK(dev);
    lv_indev_set_display(dev,d);unlink(path);
    rotation_init(d,dev,dir);update_ui();
    for(int a=0;a<360;a+=90){
        CHECK(rotation_angle()==a);
        check_blit(2);check_blit(4);
        for(int p=0;p<COUNT;p++){
            draw_page(p);lv_refr_now(d);
            for(int i=0;i<hits;i++){tap(i);pending=-1;}
        }
        check_input();
        check_tools();
        draw_page(LOGS);press(LOG_OLDER);CHECK(log_offset==log_lines());
        press(LOG_NEWER);CHECK(!log_offset);press(LOG_PAUSE);
        draw_page(HOME);press(RESOURCES);CHECK(page==RESOURCES);
        press(HOME);CHECK(page==HOME);
        lv_tick_inc(59999);ui_due(59999,true);CHECK(!ui_pending());
        lv_tick_inc(1);CHECK(ui_due(1,true) && pending==RESOURCES);
        update_ui();CHECK(page==RESOURCES);
        /* First press lands over a live app button. Releasing must not click through. */
        input_at(70,166,1);CHECK(pending==HOME);
        update_ui();CHECK(page==HOME);
        input_at(70,166,0);CHECK(!ui_pending());
        lv_tick_inc(32000);input_at(7,30,1);input_at(7,30,0);
        lv_tick_inc(32000);ui_due(32000,true);CHECK(!ui_pending());
        press(SETTINGS);lv_tick_inc(61000);ui_due(61000,true);CHECK(!ui_pending());
        CHECK(theme==0);
        for(int i=1;i<=THEME_COUNT;i++){
            press(NEXT_THEME);
            CHECK(page==SETTINGS&&theme==i%THEME_COUNT);
            snprintf(path,sizeof path,"%s/theme",dir);
            CHECK(theme_save(path,theme)&&theme_load(path)==theme);
            CHECK(!unlink(path));
        }
        press(ROTATION);
        int choice=(a/90+1)%4;
        press(ANGLE_0+choice);
        CHECK(preview==a && rotation_angle()==choice*90 && rotation_load(dir)==a);
        press(UNDO_ANGLE);CHECK(rotation_angle()==a && preview<0);
        press(ANGLE_0+choice);lv_tick_inc(1100);
        CHECK(ui_preview_due(true) && !ui_preview_due(false));
        lv_tick_inc(14000);CHECK(ui_preview_due(false));
        update_ui();CHECK(rotation_angle()==a && preview<0);
        press(ANGLE_0+choice);press(KEEP_ANGLE);
        CHECK(preview<0 && !save_failed && rotation_load(dir)==choice*90);
        rotation_init(d,dev,dir);CHECK(rotation_angle()==choice*90);
        press(SETTINGS);press(HOME);
    }
    snprintf(path,sizeof path,"%s/rotation",dir);
    FILE *bad=fopen(path,"w");CHECK(bad);fputs("90oops\n",bad);fclose(bad);
    CHECK(rotation_load(dir)==0);unlink(path);rmdir(dir);
    press(SETTINGS);press(ROTATION);press(ANGLE_180);press(KEEP_ANGLE);
    CHECK(save_failed && rotation_angle()==0);
    close(fd);
    puts("Four angles, actual evdev input, RGB565/XRGB8888, persistence and rollback OK");
    return 0;
}
