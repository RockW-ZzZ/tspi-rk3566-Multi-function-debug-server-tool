/* Local workbench protocol. Only opaque file handles and container IDs return to the service. */
enum {F_TF=300,F_SYSTEM,F_HOME,F_UP,F_PREV,F_NEXT,F_PASTE,F_COPY,F_OPEN,F_ASK,F_REMOVE,F_CANCEL,
      F_ASK_EJECT,F_EJECT,F_USB=800,DRIVES=60,F_ROW=320,D_NEXT=330,D_START,D_STOP,D_RESTART,D_LOGS,D_APPLY,D_CANCEL,D_REFRESH,
      T_KEYS=350,T_LAN,T_NEW,T_END,T_SHIFT,T_CTRL,T_ALT,T_LAYER,T_SMALL,T_CLOSE,T_LARGE,
      T_CHAR=400};
static char workbuf[131073],*lines[136],*part[5][5],workcmd[620],selected_key[26],selected_name[1024];
static int linecount,work_mode,work_selection,work_state;
static uint32_t list_stamp;
static const char *alert;
static int work_live;
static void split_lines(void){
    char *cur=workbuf;
    linecount=0;
    while(cur&&linecount<136)lines[linecount++]=strsep(&cur,"\n");
    for(int i=linecount;i<136;i++)lines[i]="";
}
static void work_read(const char *request){
    workbuf[0]=0;
    /* Offline renders and the hit-target test have no workbench socket. */
    if(!work_live&&!strncmp(request,"file ",5)){
        static const char *sample="emmc";
        if(strstr(request," tf"))sample="tf";
        if(strstr(request," emmc")||strstr(request," home")||strstr(request," eject"))sample="emmc";
        if(strstr(request," volume"))sample=strstr(request,"volume 2")?"sdb1":"sda1";
        int local=!strcmp(sample,"emmc");
        snprintf(workbuf,sizeof workbuf,"ok\n%s\n%s\n1\n1\n-\n-"
                 "\tu\t1\t62914560000\tsda1\tFAT32\tUSB Flash Drive for Embedded Projects"
                 "\tr\t2\t500107862016\tsdb1\tNTFS\tBackup SSD\nd\t1\t0\t%s",
                 sample,local?"/home/nas":"/",local?"Documents":"img-update");
    }
    if(work_live){
        int fd=socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0);
        if(fd>=0){
            struct sockaddr_un a={.sun_family=AF_UNIX,.sun_path="/run/tspi-work.sock"};
            if(!strncmp(request,"wifi ",5)||!strncmp(request,"mesh ",5))strcpy(a.sun_path,"/run/tspi-network.sock");
            if(!strncmp(request,"mb ",3)){strcpy(a.sun_path,"/run/tspi-modbus.sock");request+=3;}
            if(!strncmp(request,"voice ",6)){strcpy(a.sun_path,"/run/tspi-voice.sock");request+=6;}
            /* Allow the socket-activated Python service to start on the first tap. */
            int starting_voice=!strcmp(request,"info\n")||!strncmp(request,"zh",2)||!strncmp(request,"en",2);
            struct timeval tv=starting_voice?(struct timeval){.tv_sec=2}:(struct timeval){.tv_usec=350000};
            setsockopt(fd,SOL_SOCKET,SO_RCVTIMEO,&tv,sizeof tv);
            int n=0,r;
            if(!connect(fd,(void*)&a,sizeof a)&&send(fd,request,strlen(request),MSG_NOSIGNAL)==(ssize_t)strlen(request)){
                while(n<(int)sizeof(workbuf)-1&&(r=read(fd,workbuf+n,sizeof(workbuf)-1-n))>0)n+=r;
            }
            close(fd);workbuf[n]=0;
        }
    }
    split_lines();
}
static void fields(int pos,int n){
    char *s=lines[pos];for(int i=0;i<4;i++)part[n][i]=s?strsep(&s,"\t"):"";
}
static const char *file_error(const char *s){
    if(!strcmp(s,"inuse"))return "卸载失败，请先关闭文件";
    if(!strcmp(s,"denied"))return "权限不足，无法操作";
    if(!strcmp(s,"exists"))return "同名文件已存在";
    if(!strcmp(s,"unsafe"))return "不能操作此路径";
    if(!strcmp(s,"space"))return "目标空间不足";
    return "文件或存储设备已变化";
}
static void notice_box(const char *s,int back){
    int x=wide?400:240,y=wide?240:400;
    lv_obj_t *b=box(root,x-217,y-112,434,224,PANEL,RED,18,-1);
    C(b,s,24,RED,217,65);
    button(x-184,y+5,368,76,"知道了",back,1);
}
typedef struct {char *mode,*key,*bytes,*name,*fs,*label;} drive_t;
static drive_t disks[DRIVES];
static int disk_count,active_disk;
static void drive_button(int x,int y,int w,int h,const char *label,int action,int active){
    lv_obj_t *card=box(menu,x,y,w,h,active?GREEN:PANEL,active?0:EDGE,18,active?-1:action);
    C(card,label,24,active?BG:WHITE,w/2-1,h/2-1);
}
static void drive_strip(int local,int tf){
    char *tail=lines[6];
    strsep(&tail,"\t");
    active_disk=-1;disk_count=0;
    while(tail&&disk_count<DRIVES){
        drive_t *d=&disks[disk_count];
        d->mode=strsep(&tail,"\t");d->key=strsep(&tail,"\t");d->bytes=strsep(&tail,"\t");
        d->name=strsep(&tail,"\t");d->fs=strsep(&tail,"\t");d->label=strsep(&tail,"\t");
        if(!d->label)break;
        if(!strcmp(d->name,lines[1]))active_disk=disk_count;
        disk_count++;
    }
    int start=wide?(disk_count?92:136):132;
    open_menu(start,wide?386:216);
    lv_obj_set_x(menu,wide?12:14);lv_obj_set_width(menu,wide?220:452);
    if(!disk_count)menu_offset[FILES][wide]=0;
    if(disk_count&&(!wide||disk_count>1))lv_obj_set_scrollbar_mode(menu,LV_SCROLLBAR_MODE_ON);
    int w=wide?214:124,h=wide?72:78;
    drive_button(0,0,w,h,"eMMC",F_SYSTEM,local);
    drive_button(wide?0:134,wide?74:0,w,h,"TF 卡",F_TF,tf);
    w=wide?214:184;
    for(int i=0;i<disk_count;i++){
        drive_t *d=&disks[i];
        int active=active_disk==i,failed=*d->mode=='e';
        lv_obj_t *b=box(menu,wide?0:268+194*i,wide?148+74*i:0,w,h,
                      active?GREEN:PANEL,active?0:EDGE,18,failed||active?-1:F_USB+i);
        span(b,d->label,23,active?BG:WHITE,10,w-10,h/2-15,1);
        char cap[48];
        double gib=strtod(d->bytes,NULL)/1073741824.0;
        snprintf(cap,sizeof cap,"USB  %.1f %s",gib>=1024?gib/1024:gib,gib>=1024?"TiB":"GiB");
        C(b,failed?"挂载失败":cap,20,failed?AMBER:active?BG:BLUE,w/2-1,h/2+15);
    }
    drive_button(wide?0:268+194*disk_count,wide?148+74*disk_count:0,w,h,"网络共享文件夹",SHARE,0);
}
static void files_page(void){
    int w=wide?776:452,x=wide?12:14,c=wide?400:240,n=wide?3:5;
    int y=wide?136:250;
    if(!work_mode&&!alert){
        char req[128];snprintf(req,sizeof req,"file %d %.90s\n",n,*workcmd?workcmd:"list");
        work_read(req);workcmd[0]=0;
        if(!strcmp(lines[0],"err"))alert=file_error(lines[1]);
        else if(!strcmp(lines[0],"confirm"))work_mode=2;
        else if(!strcmp(lines[0],"ok")){
            uint32_t key=0;
            for(int j=1;j<linecount;j++)for(const unsigned char *p=(unsigned char *)lines[j];*p;p++)key=key*31+*p;
            if(key!=list_stamp){revision++;list_stamp=key;}
            for(int j=0;j<n;j++)fields(7+j,j);
        }
    }
    if(alert){notice_box(alert,F_CANCEL);return;}
    if(work_mode){
        if(work_mode==3){
            lv_obj_t *b=box(root,x,wide?108:189,w,wide?244:300,PANEL,EDGE,18,-1);
            C(b,"确认卸载分区？",29,WHITE,w/2,59);
            span(b,selected_name,23,GREEN,18,w-18,125,1);
            C(b,"请先关闭文件",20,DIM,w/2,190);
            footer(0,2,"取消",F_CANCEL,1);footer(1,2,"卸载",F_EJECT,0);return;
        }
        int deleting=work_mode==2;
        lv_obj_t *b=box(root,x,wide?108:189,w,wide?244:300,PANEL,deleting?RED:EDGE,18,-1);
        C(b,deleting?"确认删除？":work_state?"文件夹":"文件",29,deleting?RED:GREEN,w/2,52);
        span(b,selected_name,23,WHITE,18,w-18,120,1);
        C(b,deleting?"删除后无法撤销":"选择操作",20,deleting?RED:DIM,w/2,191);
        if(deleting){
            footer(0,2,"取消",F_CANCEL,1);footer(1,2,"确认删除",F_REMOVE,0);
        }else{
            footer(0,4,"取消",F_CANCEL,0);
            footer(1,4,work_state?"进入":"打开",work_state?F_OPEN:V_OPEN_ID,1);
            footer(2,4,"复制",F_COPY,0);footer(3,4,"删除",F_ASK,0);
        }
        return;
    }
    if(strcmp(lines[0],"ok")){
        C(root,!strcmp(lines[0],"busy")?"正在处理文件":"后台未连接",24,AMBER,c,wide?235:380);
        footer(0,1,"刷新",FILES,0);return;
    }
    int tf=!strcmp(lines[1],"tf"),at=atoi(lines[3]),count=atoi(lines[4]),clip=strcmp(lines[5],"-");
    int local=!strcmp(lines[1],"emmc");
    drive_strip(local,tf);
    char path[1400],pos[60];
    if(active_disk>=0){
        drive_t *d=&disks[active_disk];
        snprintf(path,sizeof path,"%s  %s  %s%s",d->name,d->fs,*d->mode=='r'?tr("只读"):"",lines[2]);
    }else snprintf(path,sizeof path,"%s  %s",tf?"TF":"eMMC",lines[2]);
    snprintf(pos,sizeof pos,"%d / %d",at,count);
    if(wide){x+=226;w-=226;}
    int label_y=wide?108:232;
    span(root,path,20,BLUE,x+2,x+w-106,label_y,0);R(root,pos,20,DIM,x+w-4,label_y);
    for(int j=0;j<n&&*part[j][0];j++){
        int dir=part[j][0][0]=='d',normal=part[j][0][0]=='f';
        lv_obj_t *b=box(root,x,y+j*(wide?74:80),w,wide?72:76,PANEL,EDGE,13,F_ROW+j);
        char desc[48];double size=strtod(part[j][2],NULL);
        if(dir)strcpy(desc,"DIR");
        else if(!normal)strcpy(desc,"--");
        else if(size<1024)snprintf(desc,sizeof desc,"%.0f B",size);
        else if(size<1048576)snprintf(desc,sizeof desc,"%.1f KiB",size/1024);
        else snprintf(desc,sizeof desc,"%.1f MiB",size/1048576);
        span(b,part[j][3],23,dir?GREEN:normal?WHITE:DIM,18,w-139,36,0);
        span(b,desc,20,DIM,w-130,w-15,36,2);
    }
    if(linecount<=7)C(root,"目录为空",24,DIM,x+w/2,wide?236:435);
    const char *info=!strcmp(lines[6],"deleted")?"删除成功":!strcmp(lines[6],"pasted")?"粘贴成功":clip?"已复制":"";
    if(!strcmp(lines[6],"gone"))info="USB 设备已断开";
    if(!strcmp(lines[6],"ejected"))info="分区已卸载";
    char msg[1200];snprintf(msg,sizeof msg,"%s  %s",tr(info),clip?lines[5]:"");
    span(root,msg,20,GREEN,x,x+w,wide?374:670,1);
    if(active_disk>=0&&!strcmp(lines[2],"/"))footer(0,4,"卸载",F_ASK_EJECT,0);
    else footer(0,4,"上级",strcmp(lines[2],"/")?F_UP:-1,0);
    footer(1,4,"上页",at>1?F_PREV:-1,0);
    footer(2,4,"下页",at<count?F_NEXT:-1,0);
    footer(3,4,"粘贴",clip!=0?F_PASTE:-1,clip!=0);
}
static int file_action(int a){
    if(a>=F_USB&&a<F_USB+disk_count){
        snprintf(workcmd,sizeof workcmd,"volume %.20s",disks[a-F_USB].key);return FILES;
    }
    if(a==F_EJECT){snprintf(workcmd,sizeof workcmd,"eject %s",selected_key);work_mode=0;return FILES;}
    if(a==F_ASK_EJECT&&active_disk>=0){
        drive_t *d=&disks[active_disk];
        snprintf(selected_key,sizeof selected_key,"%.20s",d->key);
        snprintf(selected_name,sizeof selected_name,"%s  %s",d->name,d->label);
        work_mode=3;return FILES;
    }
    if(a>=F_ROW&&a<F_ROW+5){
        char **p=part[a-F_ROW];
        if(*p[0]=='x'){alert="不能操作此路径";return FILES;}
        snprintf(selected_key,sizeof selected_key,"%.20s",p[1]);
        snprintf(selected_name,sizeof selected_name,"%s",p[3]);
        work_mode=1;work_state=*p[0]=='d';return FILES;
    }
    const char *cmd[]={"tf","emmc","home","up","prev","next","paste","copy","open","ask","remove","list"};
    work_mode=0;alert=NULL;
    if(a>=F_TF&&a<=F_CANCEL)
        snprintf(workcmd,sizeof workcmd,"%s %s",cmd[a-F_TF],a>=F_COPY&&a<=F_REMOVE?selected_key:"");
    return FILES;
}
static int docker_choice,docker_pending;
static char docker_id[68],docker_name[168];
static void docker_page(void){
    int x=wide?12:14,c=wide?400:240,w=wide?776:452;
    if(docker_pending){
        C(root,docker_pending==D_STOP?"确认停止容器？":"确认重启容器？",29,AMBER,c,wide?165:284);
        span(root,docker_name,24,WHITE,x,x+w,wide?256:393,1);
        footer(0,2,"取消",D_CANCEL,1);footer(1,2,"确认",D_APPLY,0);return;
    }
    char req[180];snprintf(req,sizeof req,"docker %.150s\n",*workcmd?workcmd:"poll");workcmd[0]=0;
    work_read(req);
    if(!strcmp(lines[0],"logs")){
        int n=wide?9:17;
        for(int j=0;j<n&&j+1<linecount;j++)
            span(root,lines[LV_MAX(1,linecount-n)+j],20,WHITE,x+6,x+w-6,(wide?110:167)+j*30,0);
        if(linecount<=1||!*lines[1])C(root,"暂无日志",24,DIM,c,wide?230:365);
        footer(0,1,"返回容器",D_REFRESH,1);return;
    }
    if(strcmp(lines[0],"ok")){
        C(root,!strcmp(lines[0],"busy")?"处理中":"Docker 未连接",24,AMBER,c,wide?230:354);
        footer(0,1,"刷新",D_REFRESH,0);return;
    }
    char a[120];snprintf(a,sizeof a,"Engine  %.40s",lines[1]);
    L(root,a,24,WHITE,x+8,wide?118:175);
    snprintf(a,sizeof a,"%s  %s / %s",tr("运行中"),lines[3],lines[2]);R(root,a,20,GREEN,x+w-8,wide?118:175);
    int count=linecount-4;
    if(count<=0){
        C(root,"暂无容器",29,WHITE,c,wide?215:328);
        C(root,"在网页 Docker 面板创建容器",20,DIM,c,wide?278:399);
        footer(0,1,"刷新",D_REFRESH,1);return;
    }
    docker_choice%=count;
    fields(4+docker_choice,0);
    if(strcmp(docker_id,part[0][0]))revision++;
    snprintf(docker_id,sizeof docker_id,"%.64s",part[0][0]);
    snprintf(docker_name,sizeof docker_name,"%.160s",part[0][2]);
    int live=!strcmp(part[0][1],"running");
    lv_obj_t *b=box(root,x,wide?155:230,w,wide?207:337,PANEL,EDGE,18,-1);
    span(b,docker_name,29,WHITE,19,w-20,wide?42:60,0);
    span(b,part[0][3],20,BLUE,19,w-20,wide?100:150,0);
    L(b,part[0][1],20,live?GREEN:AMBER,20,wide?160:252);
    snprintf(a,sizeof a,"%.12s   %d/%d",docker_id,docker_choice+1,count);R(b,a,20,DIM,w-20,wide?160:252);
    footer(0,4,"下一个",count>1?D_NEXT:-1,0);footer(1,4,"日志",D_LOGS,0);
    footer(2,4,"重启",D_RESTART,0);footer(3,4,live?"停止":"启动",live?D_STOP:D_START,!live);
}
static int docker_action(int a){
    if(a==D_NEXT)docker_choice++;
    else if(a==D_STOP||a==D_RESTART)docker_pending=a;
    else{
        if(a==D_APPLY)a=docker_pending;
        docker_pending=0;
        if(a==D_REFRESH)strcpy(workcmd,"list");
        if(a>=D_START&&a<=D_LOGS)snprintf(workcmd,sizeof workcmd,"%s %.64s",
            a==D_START?"start":a==D_STOP?"stop":a==D_RESTART?"restart":"logs",docker_id);
    }
    return SERVER;
}
