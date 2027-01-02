/* WebKit runs in a separate unprivileged process. The panel only exchanges pixels
 * and a small set of navigation events over the local systemd socket. */
enum {B_ADDRESS=1400,B_HOME,B_BACK,B_FORWARD,B_RELOAD,B_GET,B_TYPE,B_PREV,B_NEXT,B_CLEAR,B_FIRST=1420,B_END=1425};
static int browser_entry,history_top,history_count;
static char browser_url[2049],browser_status[64],browser_cmd[300];
static char history_lines[5][1620];
static uint8_t browser_buffer[480*638*4+8192];
static lv_image_dsc_t browser_frame;
static int browser_request(const char *request,int frame){
#ifdef TSPI_UI_TEST
    return 0;
#else
    if(!work_live)return 0;
    struct sockaddr_un sa={.sun_family=AF_UNIX,.sun_path="/run/tspi-browser.sock"};
    int fd=socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0);
    if(fd<0)return 0;
    struct timeval tm={0,180000};
    setsockopt(fd,SOL_SOCKET,SO_RCVTIMEO,&tm,sizeof tm);
    setsockopt(fd,SOL_SOCKET,SO_SNDTIMEO,&tm,sizeof tm);
    size_t used=0;
    if(!connect(fd,(void*)&sa,sizeof sa)&&send(fd,request,strlen(request),MSG_NOSIGNAL)==(ssize_t)strlen(request)){
        if(!frame){close(fd);return 1;}
        while(used<sizeof browser_buffer-1){
            ssize_t n=read(fd,browser_buffer+used,sizeof browser_buffer-1-used);
            if(n<=0)break;
            used+=n;
        }
    }
    close(fd);
    browser_buffer[used]=0;
    char *p=(char*)browser_buffer,*status=strsep(&p,"\n"),*url=strsep(&p,"\n"),*count=strsep(&p,"\n");
    if(!p||!count||!url||!status||!*count)return 0;
    snprintf(browser_status,sizeof browser_status,"%.62s",status);
    snprintf(browser_url,sizeof browser_url,"%.2048s",url);
    history_count=LV_CLAMP(0,atoi(count),100);
    if(frame==2){
        if(history_top>=history_count)history_top=0;
        for(int i=0;i<5;i++){
            char *line=strsep(&p,"\n");
            snprintf(history_lines[i],sizeof history_lines[i],"%s",line?line:"");
        }
        return 1;
    }
    int width=wide?800:480,height=wide?318:638;
    size_t bytes=(size_t)width*height*4;
    if(used!=(uint8_t*)p-browser_buffer+bytes)return 0;
    memmove(browser_buffer,p,bytes);
    browser_frame=(lv_image_dsc_t){.header={.magic=LV_IMAGE_HEADER_MAGIC,.cf=LV_COLOR_FORMAT_XRGB8888,
        .w=width,.h=height,.stride=4*width},.data_size=bytes,.data=browser_buffer};
    return 1;
#endif
}
static void browser_command(const char *op,const char *arg){
    snprintf(browser_cmd,sizeof browser_cmd,"%s %s\n",op,arg);
    browser_request(browser_cmd,0);
    explicit_bzero(browser_cmd,sizeof browser_cmd);
}
static void browser_scroll(int amount){
    char cmd[58];
    snprintf(cmd,sizeof cmd,"scroll %d %d %d\n",wide?400:240,wide?158:318,amount);
    browser_request(cmd,0);
}
static void web_touch(lv_event_t *ev){
    static int start,last,scrolled;
    lv_indev_t *device=lv_indev_active();
    if(!device)return;
    lv_point_t pos;lv_indev_get_point(device,&pos);
    lv_event_code_t type=lv_event_get_code(ev);
    if(type==LV_EVENT_PRESSED){last=start=pos.y;scrolled=0;return;}
    int delta=last-pos.y;
    if(abs(delta)>=30){
        browser_scroll(delta/30);last=pos.y;scrolled=1;
    }
    if(type==LV_EVENT_RELEASED&&!scrolled&&abs(start-pos.y)<12){
        char cmd[56];snprintf(cmd,sizeof cmd,"click %d %d\n",pos.x,pos.y-64);
        browser_request(cmd,0);
    }
}
static void web_button(int x,int y,int w,const char *label,int target,int primary){
    lv_obj_t *b=box(root,x,y,w,55,primary?GREEN:PANEL,EDGE,12,target);
    span(b,label,20,primary?BG:target<0?DIM:WHITE,4,w-5,26,1);
}
static const char *web_state(void){
    if(!strcmp(browser_status,"loading"))return "加载中";
    if(!strcmp(browser_status,"error"))return "网页加载失败";
    if(!strcmp(browser_status,"invalid"))return "请检查网址";
    if(!strcmp(browser_status,"limit"))return "下载任务已满";
    if(!strcmp(browser_status,"saved"))return "已保存至 Downloads/Browser";
    if(!strcmp(browser_status,"failed"))return "下载失败";
    if(!strncmp(browser_status,"progress ",9)){
        static char s[64];snprintf(s,sizeof s,"%s   %d%%",tr("正在下载"),atoi(browser_status+9));return s;
    }
    return "轻触链接 · 上下滑动";
}
static void browser_page(void){
    int w=wide?800:480,h=wide?480:800;
    int ready=browser_request(wide?"frame 800 318\n":"frame 480 638\n",1);
    web_button(6,4,67,"退出",HOME,0);
    lv_obj_t *address=box(root,79,4,w-180,55,PANEL,EDGE,12,B_ADDRESS);
    span(address,*browser_url?browser_url:"https://zcj.world/",20,BLUE,10,w-191,26,0);
    web_button(w-95,4,89,"历史记录",B_HISTORY,0);
    if(ready){
        lv_obj_t *pad=box(root,0,64,w,h-162,WHITE,0,0,-1);
        lv_obj_t *image=lv_image_create(pad);
        lv_image_set_src(image,&browser_frame);
        lv_obj_remove_flag(image,LV_OBJ_FLAG_CLICKABLE);
        lv_obj_add_flag(pad,LV_OBJ_FLAG_CLICKABLE|LV_OBJ_FLAG_PRESS_LOCK);
        lv_obj_add_event_cb(pad,web_touch,LV_EVENT_PRESSED,NULL);
        lv_obj_add_event_cb(pad,web_touch,LV_EVENT_PRESSING,NULL);
        lv_obj_add_event_cb(pad,web_touch,LV_EVENT_RELEASED,NULL);
    }else C(root,"浏览器启动中",24,DIM,w/2,h/2);
    C(root,ready?web_state():"",20,DIM,w/2,h-80);
    const char *labels[]={"←","→","刷新","主页","输入","下载"};
    int actions[]={B_BACK,B_FORWARD,B_RELOAD,B_HOME,B_TYPE,B_GET};
    for(int i=0;i<6;i++)web_button(4+i*w/6,h-60,w/6-8,labels[i],actions[i],i==3);
}
static void browser_history(void){
    int w=wide?800:480,h=wide?480:800,limit=wide?3:5;
    char line[60];snprintf(line,sizeof line,"history %d\n",history_top);
    int ready=browser_request(line,2);
    if(!ready||!history_count)C(root,ready?"暂无历史记录":"加载中",24,DIM,w/2,h/2);
    else{
        snprintf(line,sizeof line,"%d / %d    ·    %d",history_top/limit+1,(history_count+limit-1)/limit,history_count);
        span(root,line,20,BLUE,wide?483:275,w-15,wide?44:84,2);
        for(int i=0;i<limit&&history_top+i<history_count;i++){
            lv_obj_t *o=box(root,14,(wide?92:136)+(wide?96:111)*i,w-28,wide?86:101,PANEL,EDGE,12,B_FIRST+i);
            char *url=history_lines[i],*title=strsep(&url,"\t");
            int named=url&&*title;
            if(named)span(o,title,23,WHITE,14,w-48,wide?24:29,0);
            span(o,url?url:title,23,BLUE,14,w-48,named?(wide?60:70):(wide?42:49),0);
        }
    }
    footer(0,3,"上一页",history_top?B_PREV:-1,0);
    footer(1,3,"清空",history_count?B_ERASE:-1,0);
    footer(2,3,"下一页",history_top+limit<history_count?B_NEXT:-1,0);
}
static const char *web_entry_title(void){
    return browser_entry==B_TYPE?"网页输入":browser_entry==B_GET?"下载地址":"输入网址";
}
static int browser_action(int action){
    int limit=wide?3:5;
    if(action==B_PREV){history_top=LV_MAX(0,history_top-limit);return B_HISTORY;}
    if(action==B_NEXT){history_top+=limit;return B_HISTORY;}
    if(action==B_CLEAR){browser_request("clear\n",0);history_top=0;return B_HISTORY;}
    if(action>=B_FIRST&&action<B_END){
        char s[32];snprintf(s,sizeof s,"open %d\n",history_top+action-B_FIRST);
        browser_request(s,0);return BROWSER;
    }
    if(action==B_ADDRESS||action==B_GET||action==B_TYPE){
        browser_entry=action;editor_parent=BROWSER;
        explicit_bzero(editor,sizeof editor);
        term_layer=term_shift=0;
        return TARGET_EDIT;
    }
    if(action==B_BACK)browser_request("back\n",0);
    if(action==B_FORWARD)browser_request("forward\n",0);
    if(action==B_RELOAD)browser_request("reload\n",0);
    if(action==B_HOME)browser_request("home\n",0);
    return BROWSER;
}
