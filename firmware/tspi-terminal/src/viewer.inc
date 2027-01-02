/* Stable file tokens come from workfiles. No user-supplied path goes to a decoder. */
enum {V_OPEN=V_OPEN_ID,V_PREV,V_NEXT,V_TOGGLE,V_LEFT,V_RIGHT,V_UP,V_DOWN,V_END};
static uint8_t view_buffer[480*644*4+128];
static lv_image_dsc_t view_frame;
static const char *view_cmd="frame";
static int view_request(const char *cmd,int w,int h){
    if(!work_live)return 0;
    int fd=socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0);
    if(fd<0)return -1;
    struct sockaddr_un sa={.sun_family=AF_UNIX,.sun_path="/run/tspi-work.sock"};
    struct timeval timeout={.tv_usec=260000};
    setsockopt(fd,SOL_SOCKET,SO_RCVTIMEO,&timeout,sizeof timeout);
    char req[104];
    if(!strcmp(cmd,"open"))snprintf(req,sizeof req,"view open %.20s %d %d\n",selected_key,w,h);
    else snprintf(req,sizeof req,"view %s\n",cmd);
    int n=0,rc;
    if(connect(fd,(void*)&sa,sizeof sa)||send(fd,req,strlen(req),MSG_NOSIGNAL)!=(ssize_t)strlen(req)){
        close(fd);return -1;
    }
    while(n<(int)sizeof(view_buffer)-1&&(rc=read(fd,view_buffer+n,sizeof(view_buffer)-1-n))>0)n+=rc;
    close(fd);view_buffer[n]=0;
    return n;
}
static void view_close(void){
    view_request("close",0,0);
    explicit_bzero(view_buffer,sizeof view_buffer);
    view_cmd="frame";view_anim=0;
}
static void view_page(void){
    int w=wide?800:480,h=wide?342:644;
    int n=view_request(view_cmd,w,h);
    view_cmd="frame";
    web_button(6,4,77,"返回",FILES,0);
    span(root,selected_name,23,WHITE,94,w-178,31,0);
    char kind[20]={0},counter[70];
    int at=0,total=0,level=0,end=0;
    char *header=(char*)view_buffer,*body=n>0?memchr(header,'\n',n):NULL;
    if(body)*body++=0;
    view_anim=0;
    if(!body||sscanf(header,"%19s %d %d %d %d",kind,&at,&total,&level,&end)!=5||
       body-header+w*h*4!=n){
        const char *msg=n<0?"后台未连接":!body||!strcmp(header,"loading")?"加载中":
            !strcmp(header,"denied")?"权限不足，无法操作":!strcmp(header,"large")?"文件过大":
            !strcmp(header,"unsupported")?"不支持此格式":!strcmp(header,"changed")?"文件已变化":"无法打开文件";
        C(root,msg,24,AMBER,w/2,wide?224:395);
        return;
    }
    size_t bytes=(size_t)w*h*4;
    memmove(view_buffer,body,bytes);
    view_frame=(lv_image_dsc_t){.header={.magic=LV_IMAGE_HEADER_MAGIC,.cf=LV_COLOR_FORMAT_XRGB8888,
        .w=w,.h=h,.stride=4*w},.data_size=bytes,.data=view_buffer};
    lv_obj_t *pic=lv_image_create(root);
    lv_image_set_src(pic,&view_frame);lv_obj_set_pos(pic,0,63);
    int y=wide?416:727;
    int video=!strcmp(kind,"video");
    if(video){
        view_anim=!level;
        snprintf(counter,sizeof counter,"%02d:%02d / %02d:%02d",at/600,(at/10)%60,total/600,(total/10)%60);
    }else snprintf(counter,sizeof counter,"%d / %d",at,total);
    span(root,counter,20,BLUE,w-174,w-10,31,2);
    if(!video&&level&&strcmp(kind,"text")){
        const char *labels[]={"←","↑","↓","→",level==1?"4x":"1x"};
        int ids[]={V_LEFT,V_UP,V_DOWN,V_RIGHT,V_TOGGLE};
        for(int i=0;i<5;i++)web_button(i*w/5+5,y,w/5-10,labels[i],ids[i],i==4);
    }else{
        web_button(6,y,w/3-12,video?"-10 s":"上一页",video||at>1?V_PREV:-1,0);
        web_button(w/3+6,y,w/3-12,video?(end?"重播":level?"播放":"暂停"):
                   !strcmp(kind,"text")?(level==2?"还原":"字号"):"2x",V_TOGGLE,1);
        web_button(2*w/3+6,y,w/3-12,video?"+10 s":"下一页",video||at<total?V_NEXT:-1,0);
    }
}
static int view_action(int action){
    const char *cmd[]={"open","prev","next","toggle","left","right","up","down"};
    view_cmd=cmd[action-V_OPEN];work_mode=0;alert=NULL;
    return VIEWER;
}
