/* Exercise the real LVGL hit targets with a local, simulated serial broker. */
#define TSPI_UI_TEST
#include "../src/view.c"
static char sent[128];
static int call(const char *s,char *dst,size_t max){
    if(strcmp(s,"[\"panel\"]\n")){
        snprintf(sent,sizeof sent,"%s",s);
        return snprintf(dst,max,"{}");
    }
    int n=0;
    for(int i=0;i<FIELDS;i++)
        n+=snprintf(dst+n,max-n,"%s\n",i==17?"ttyUSB0":i==18?"1500000":
                    i==22?"ttyUSB0,ttyUSB1":i==PORT_NAMES?"usb0 CH343,usb1 FT232":"");
    return n;
}
static int press(int to){
    for(int i=0;i<hits;i++)if(hit[i].next==to){
        lv_obj_send_event(hit[i].obj,LV_EVENT_CLICKED,NULL);
        update_ui();
        return 1;
    }
    return 0;
}
int main(void){
    lv_init();
    lv_display_create(480,800);
    update_ui();
    if(!press(UART)||strcmp(port_names[0],"usb0 CH343")||!press(HEX_SEND))return 1;
    if(press(HEX_WRITE)||!press(HEX_KEY+10)||press(HEX_WRITE))return 2;
    if(!press(HEX_BACK)||tx_size||!press(HEX_KEY+9)||!press(HEX_CLEAR)||tx_size)return 3;
    for(int i=0;i<33;i++)if(!press(HEX_KEY+i%16))return 4;
    if(tx_size!=32||!press(HEX_WRITE)||page!=UART||tx_size)return 5;
    if(strcmp(sent,"[\"hex\",\"0123456789ABCDEF0123456789ABCDEF\",\"ttyUSB0\"]\n"))return 6;
    draw_page(NET);
    if(!press(WIFI)||!press(NET)||!press(MESH)||!press(NET))return 20;
    if(!press(PROBE)||!press(N_TARGET)||preset!=1||!press(N_CUSTOM))return 21;
    if(!press(T_CHAR+'a')||!press(T_CHAR+'.')||!press(T_CHAR+'b')||!press(N_SEND))return 22;
    if(page!=PROBE||preset!=5||strcmp(custom,"a.b")||editor[0])return 23;
    if(!press(NET)||!press(SPEED))return 24;
    for(int k=1;k<=4;k++)if(!press(N_NODE)||node_index!=k%4)return 28;
    if(!press(N_CUSTOM)||!press(T_CHAR+'1')||!press(602)||!press(SPEED))return 29;
    if(!press(NET)||!press(OTG)||!press(NET)||!press(SHARE)||!press(NET))return 25;
    draw_page(WIFI_ENTRY);
    if(!press(T_SHIFT)||!press(T_CHAR+'A')||!press(T_LAYER)||!press(T_CHAR+'-')||strcmp(editor,"A-"))return 26;
    if(!press(WIFI)||editor[0]||term_layer||term_shift)return 27;
    draw_page(SSH);
    if(!press(T_LARGE)||tty_zoom!=2||!press(T_LARGE)||tty_zoom!=3||press(T_LARGE))return 14;
    if(!press(T_SMALL)||!press(T_SMALL)||!press(T_SMALL)||tty_zoom!=0||press(T_SMALL))return 15;
    if(!press(T_LARGE)||tty_zoom!=1)return 16;
    if(!press(T_KEYS)||!term_keys||!press(T_SHIFT)||!press(T_CHAR+'A')||term_shift)return 7;
    if(!press(T_LAYER)||!press(611)||!press(T_LAYER)||!press(T_LAN)||term_dialog!=1)return 8;
    if(!press(SSH)||term_dialog||!press(T_KEYS)||term_keys)return 9;
    if(!press(HOME)||!press(FILES)||!press(F_TF)||press(F_TF))return 10;
    if(!press(SHARE)||share_parent!=FILES||!press(FILES)||!press(F_SYSTEM))return 30;
    if(!press(F_TF)||!press(SHARE))return 31;
    lv_tick_inc(45001);update_ui();
    if(page!=FILES||!press(F_SYSTEM)||!press(F_USB)||active_disk!=0)return 32;
    if(!press(F_ASK_EJECT)||!press(F_CANCEL)||!press(F_ASK_EJECT)||!press(F_EJECT))return 33;
    if(!press(F_USB+1)||!press(SHARE)||!press(FILES)||active_disk!=1||!press(F_SYSTEM)||!press(HOME)||!press(SERVER))return 34;
#ifdef __linux__
    if(physical_key(KEY_Q,1)!='q'||physical_key(KEY_Q,0))return 11;
    physical_key(KEY_LEFTSHIFT,1);
    if(physical_key(KEY_1,1)!='!'||physical_key(KEY_Q,1)!='Q')return 12;
    physical_key(KEY_LEFTSHIFT,0);
    push_key(physical_key(KEY_C,1),1,0);
    push_key(physical_key(KEY_UP,1),0,0);
    push_key(physical_key(KEY_ENTER,1),0,0);
    if(strcmp(typed,"031b5b410d"))return 13;
#endif
    puts("Hex pad, terminal, USB key mapping and navigation OK");
    return 0;
}
