/* Network pages are the common entry point for adapters, tests and remote links. */
enum { N_TARGET=700,N_CUSTOM,N_INTERNET,N_NODE,N_RUN,N_CLEAR,N_SCAN,N_SEND,N_UP,N_DOWN,N_ALLOW,N_BLOCK,N_LOGOUT,N_CONFIRM,N_AP=730 };
static const char *const hosts[]={"gateway","google","baidu","aliyun","github"};
static const char *const host_label[]={"网关","谷歌","百度","阿里云","GitHub","自定义"};
static const char *const speed_ids[]={"cloudflare","shanghai","kunshan","nanjing"};
static const char *const speed_labels[]={"Cloudflare","上海 · 电信","昆山 · 杜克大学","南京 · 南航"};
static int node_index;
static int preset,mesh_confirm,otg_parent=HOME,share_parent=STORAGE;
static char editor[254],custom[254],server[254],wifi_req[196],mesh_req[32];
typedef struct {char id[25],name[132],mode[10];int saved,active;} access_t;
static access_t aps[60],picked;
static int ap_count;
#include "browser.inc"
static void net_home(void){
    int wifi=!strncmp(v[LINK_NAME],"wl",2)&&*v[LINK_ADDR];
    open_menu(wide?94:136,wide?384:686);
    row(0,"以太网",*v[1]?v[1]:"未连接",atoi(v[24])?GREEN:DIM,-1);
    row(0,"Wi-Fi 设置",wifi?v[LINK_ADDR]:"无线网络",wifi?GREEN:BLUE,WIFI);
    row(0,"Tailscale","异地组网",GREEN,MESH);
    row(0,"OTG 网卡",*v[USB_IP]?v[USB_IP]:usb_state(),*v[PC_IP]?GREEN:BLUE,OTG);
    row(0,"EC20 · 4G",online?"已连接":has?"待机":"未检测到",online?GREEN:DIM,CELL);
    row(0,"网络共享文件夹","Samba",BLUE,SHARE);
    row(0,"测试接口",*v[LINK_ADDR]?v[LINK_NAME]:"未连接",WHITE,-1);
    row(0,"网关",*v[LINK_GATE]?v[LINK_GATE]:"--",DIM,-1);
    footer(0,2,"Ping / 延迟",PROBE,1);
    footer(1,2,"网络测速",SPEED,0);
}
static const char *metric(int field){return *v[field]?v[field]:"--";}
static void measurement(void){
    int ping=page==PROBE,busy=*v[5],ready=*v[LINK_ADDR]&&!busy;
    char line[128];
    const char *phase=v[ping?P_PHASE:S_PHASE];
    row(0,"测试接口",*v[LINK_ADDR]?v[LINK_NAME]:"未连接",GREEN,-1);
    if(ping){
        row(0,"切换目标",preset==5?custom:host_label[preset],BLUE,busy?-1:N_TARGET);
        row(0,"上次目标",metric(P_HOST),WHITE,-1);
        snprintf(line,sizeof line,"%s   %s",metric(P_COUNT),metric(P_LOSS));
        row(0,"响应 / 丢包",line,WHITE,-1);
        snprintf(line,sizeof line,"%s / %s / %s",metric(P_MIN),metric(P_AVG),metric(P_MAX));
        row(0,"低 / 均 / 高 ms",line,GREEN,-1);
        row(0,"波动 ms",metric(P_DEV),BLUE,-1);
    }else{
        row(0,"测速服务器",*server?server:speed_labels[node_index],BLUE,busy?-1:*server?N_CUSTOM:N_NODE);
        row(0,"上次目标",metric(S_HOST),WHITE,-1);
        row(0,"下载 Mbps",metric(S_DOWN),GREEN,-1);
        row(0,"上传 Mbps",metric(S_UP),GREEN,-1);
        row(0,*server?"局域网":"预计流量",*server?"iperf3  TCP 5201":"<= 12 MiB",AMBER,-1);
    }
    const char *msg=*hint?hint:*phase?phase:"有线优先，无网线使用 Wi-Fi";
    snprintf(line,sizeof line,"%s  %s",v[ping?P_IF:S_IF],tr(msg));
    C(root,line,20,AMBER,wide?400:240,wide?374:674);
    footer(0,2,ping?"输入 IP / 域名":*server?"公网测速":"局域网测速",busy?-1:!ping&&*server?N_INTERNET:N_CUSTOM,0);
    footer(1,2,busy?"处理中":ping?"开始测试":"开始测速",ready?N_RUN:-1,ready);
}
static void wifi_page(void){
    work_read(*wifi_req?wifi_req:"wifi list\n");
    explicit_bzero(wifi_req,sizeof wifi_req);
    int busy=atoi(lines[1]),w=wide?382:452;
    const char *phase=*lines[0]?lines[0]:linecount<2?"后台未连接":*lines[2]?"选择无线网络":"未发现网络";
    open_menu(wide?94:136,wide?354:640);
    int previous=ap_count;
    ap_count=0;
    for(int i=2;i<linecount&&ap_count<60&&*lines[i];i++){
        char *p=lines[i],*f[6];
        for(int j=0;j<6;j++)f[j]=p?strsep(&p,"\t"):"";
        if(strlen(f[0])!=24)continue;
        int n=ap_count++;
        access_t *ap=&aps[n];
        if(strcmp(ap->id,f[0]))revision++;
        snprintf(ap->id,sizeof ap->id,"%.24s",f[0]);
        snprintf(ap->name,sizeof ap->name,"%.128s",f[1]);
        snprintf(ap->mode,sizeof ap->mode,"%.9s",f[3]);
        ap->saved=atoi(f[4]);ap->active=atoi(f[5]);
        int x=wide?12+(n%2)*394:14,y=(wide?n/2:n)*90;
        lv_obj_t *b=box(menu,x,y,w,80,ap->active?TEAL:PANEL,ap->active?GREEN:EDGE,16,busy||ap->active?-1:N_AP+n);
        span(b,ap->name,23,WHITE,16,w-92,24,0);
        char line[90];
        snprintf(line,sizeof line,"%s  %s",ap->mode,tr(ap->active?"已连接":ap->saved?"已保存":""));
        L(b,line,20,ap->active?GREEN:DIM,16,56);
        snprintf(line,sizeof line,"%d%%",atoi(f[2]));R(b,line,20,GREEN,w-16,39);
    }
    if(previous!=ap_count)revision++;
    C(root,phase,20,AMBER,wide?400:240,wide?374:666);
    footer(0,1,"扫描网络",busy?-1:N_SCAN,!busy);
}
static void editor_page(void){
    int pass=page==WIFI_ENTRY,x=wide?400:240;
    const char *tip=pass?(picked.saved?"留空使用已保存的密码":!strcmp(picked.mode,"OPEN")?"开放网络，无需密码":"输入 Wi-Fi 密码"):
                         editor_parent==BROWSER?web_entry_title():editor_parent==PROBE?"输入 IP 或域名":"同网段 iperf3 服务器";
    char mask[66]={0};
    if(pass)memset(mask,'*',strlen(editor));
    lv_obj_t *b=box(root,14,wide?89:143,wide?772:452,wide?72:204,PANEL,EDGE,15,-1);
    if(pass)span(b,picked.name,23,BLUE,14,wide?358:438,wide?19:35,wide?0:1);
    span(b,*hint?hint:tip,20,*hint?AMBER:DIM,pass&&wide?365:12,x*2-44,wide?19:pass?86:52,1);
    span(b,pass?mask:editor,24,GREEN,16,x*2-46,wide?50:148,2);
    key_grid();
    footer(0,3,"取消",pass?WIFI:editor_parent,0);
    footer(1,3,"清空",N_CLEAR,0);
    footer(2,3,pass?"连接":"确定",N_SEND,1);
}
static int editor_event(int key){
    int pass=page==WIFI_ENTRY,back=pass?WIFI:editor_parent;
    size_t n=strlen(editor);
    if(key==page)return page;
    if(key==N_CLEAR)explicit_bzero(editor,sizeof editor);
    else if(key==T_SHIFT){term_shift^=1;term_layer=0;}
    else if(key==T_LAYER){term_layer^=1;term_shift=0;}
    else if(key==602){if(n)editor[n-1]=0;}
    else if(key>=T_CHAR+32&&key<=T_CHAR+126){
        char c=key-T_CHAR;
        if(n<(pass?64:253)&&(pass||back==BROWSER||strchr("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.:-",c))){
            editor[n]=c;editor[n+1]=0;
        }
        term_shift=0;
    }else if(key==N_SEND||key==603){
        if(pass){
            if(!n&&!picked.saved&&strcmp(picked.mode,"OPEN")){strcpy(hint,"输入 Wi-Fi 密码");return page;}
            int start=snprintf(wifi_req,sizeof wifi_req,"wifi join %s ",picked.id);
            for(size_t i=0;i<n;i++)snprintf(wifi_req+start+2*i,3,"%02x",(unsigned char)editor[i]);
            strcat(wifi_req,n?"\n":"-\n");
        }else{
            if(back==BROWSER){
                if(!n){strcpy(hint,"请检查网址");return page;}
                browser_command(browser_entry==B_TYPE?"paste":browser_entry==B_GET?"download":"visit",editor);
                return BROWSER;
            }
            if(!n){strcpy(hint,"请检查 IP 或域名");return page;}
            if(back==PROBE){strcpy(custom,editor);preset=5;}else strcpy(server,editor);
        }
        return back;
    }else if(key==back)return back;
    return page;
}
static const char *mesh_state(const char *s){
    if(!strcmp(s,"Off"))return "已关闭";
    if(!strcmp(s,"Running"))return "已连接";
    if(!strcmp(s,"NeedsLogin"))return "待登录";
    if(!strcmp(s,"NeedsMachineAuth"))return "等待管理员批准";
    if(!strcmp(s,"Stopped"))return "已断开";
    if(!strcmp(s,"Starting"))return "正在连接";
    return "读取中";
}
static void mesh_page(void){
    int x=wide?400:240;
    if(page==MESH_CONFIRM){
        C(root,mesh_confirm==N_LOGOUT?"退出登录":mesh_confirm==N_DOWN?"断开连接":"允许异地访问本机",29,WHITE,x,wide?160:280);
        C(root,mesh_confirm==N_ALLOW?"请先修改出厂密码并限制访问规则":"远程会话可能断开",20,AMBER,x,wide?233:380);
        footer(0,2,"取消",MESH,0);footer(1,2,"确定",N_CONFIRM,1);
        return;
    }
    work_read(*mesh_req?mesh_req:"mesh status\n");mesh_req[0]=0;
    int up=!strcmp(lines[0],"Running"),allow=!strcmp(lines[3],"allow");
    if(*lines[4]){
        int w=wide?270:340;
        private_box=box(root,x-w/2,wide?94:180,w,w,0xffffff,0,12,-1);
        lv_obj_t *qr=lv_qrcode_create(private_box);
        lv_qrcode_set_size(qr,w-48);
        lv_qrcode_update(qr,lines[4],strlen(lines[4]));lv_obj_center(qr);
        C(root,"扫码登录",20,GREEN,x,wide?378:586);
        footer(0,1,"取消登录",N_DOWN,0);
        return;
    }
    row(0,"连接状态",mesh_state(lines[0]),up?GREEN:AMBER,-1);
    row(0,"虚拟 IP",*lines[1]?lines[1]:"--",GREEN,-1);
    row(0,"设备名称",*lines[7]?lines[7]:"--",WHITE,-1);
    row(0,"在线设备",*lines[2]?lines[2]:"--",WHITE,-1);
    row(0,"异地访问",up?(allow?"已开启":"已关闭"):"--",allow?AMBER:DIM,up?(allow?N_BLOCK:N_ALLOW):-1);
    row(0,"版本",*lines[6]?lines[6]:"--",DIM,-1);
    C(root,*lines[5]?lines[5]:"登录后可加入异地网络",20,BLUE,x,wide?374:674);
    int known=up||!strcmp(lines[0],"Stopped")||!strcmp(lines[0],"NeedsMachineAuth");
    int on=*lines[0]&&strcmp(lines[0],"Off");
    footer(0,2,known?"退出登录":"关闭 Tailscale",known?N_LOGOUT:on?N_DOWN:-1,0);
    footer(1,2,up?"关闭 Tailscale":"登录并连接",up?N_DOWN:N_UP,!up);
}
static int network_action(int action){
    switch(action){
    case N_TARGET:preset=(preset+1)%5;return PROBE;
    case N_CUSTOM:
        editor_parent=page;strcpy(editor,page==PROBE?custom:server);return TARGET_EDIT;
    case N_INTERNET:server[0]=0;return SPEED;
    case N_NODE:node_index=(node_index+1)%(sizeof speed_ids/sizeof speed_ids[0]);return SPEED;
    case N_RUN:
        if(page==PROBE)snprintf(command,sizeof command,"[\"ping\",\"%s\"]\n",preset==5?custom:hosts[preset]);
        else snprintf(command,sizeof command,"[\"speed\",\"%s\"]\n",*server?server:speed_ids[node_index]);
        return page;
    case N_SCAN:strcpy(wifi_req,"wifi scan\n");return WIFI;
    case N_DOWN:case N_LOGOUT:case N_ALLOW:mesh_confirm=action;return MESH_CONFIRM;
    case N_UP:case N_BLOCK:case N_CONFIRM:
        if(action==N_CONFIRM)action=mesh_confirm;
        snprintf(mesh_req,sizeof mesh_req,"mesh %s\n",action==N_UP?"connect":action==N_BLOCK?"block":action==N_ALLOW?"allow":action==N_LOGOUT?"logout":"down");
        return MESH;
    default:
        if(action>=N_AP&&action<N_AP+ap_count){
            picked=aps[action-N_AP];
            explicit_bzero(editor,sizeof editor);
            return WIFI_ENTRY;
        }
        return page;
    }
}
