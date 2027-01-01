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
    puts("Keypad input, bounds and port binding OK");
    return 0;
}
