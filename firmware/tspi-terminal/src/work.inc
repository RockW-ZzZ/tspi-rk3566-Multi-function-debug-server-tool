/* Local workbench protocol. Only opaque file handles and container IDs return to the service. */
enum {F_TF=300,F_SYSTEM,F_HOME,F_UP,F_PREV,F_NEXT,F_PASTE,F_COPY,F_OPEN,F_ASK,F_REMOVE,F_CANCEL,
      F_ROW=320,D_NEXT=330,D_START,D_STOP,D_RESTART,D_LOGS,D_APPLY,D_CANCEL,D_REFRESH,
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
        static int sample_tf;
        if(strstr(request," tf"))sample_tf=1;
        if(strstr(request," emmc")||strstr(request," home"))sample_tf=0;
        snprintf(workbuf,sizeof workbuf,"ok\n%s\n%s\n1\n1\n-\n-\nd\t1\t0\t%s",sample_tf?"tf":"emmc",sample_tf?"/":"/home/nas",sample_tf?"img-update":"Documents");
    }
    if(work_live){
        int fd=socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0);
        if(fd>=0){
            struct sockaddr_un a={.sun_family=AF_UNIX,.sun_path="/run/tspi-work.sock"};
            if(!strncmp(request,"wifi ",5)||!strncmp(request,"mesh ",5))strcpy(a.sun_path,"/run/tspi-network.sock");
            struct timeval tv={.tv_usec=220000};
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
        int deleting=work_mode==2;
        lv_obj_t *b=box(root,x,wide?108:189,w,wide?244:300,PANEL,deleting?RED:EDGE,18,-1);
        C(b,deleting?"确认删除？":work_state?"文件夹":"文件",29,deleting?RED:GREEN,w/2,52);
        span(b,selected_name,23,WHITE,18,w-18,120,1);
        C(b,deleting?"删除后无法撤销":"选择操作",20,deleting?RED:DIM,w/2,191);
        if(deleting){
            footer(0,2,"取消",F_CANCEL,1);footer(1,2,"确认删除",F_REMOVE,0);
        }else{
            int k=work_state?4:3;
            footer(0,k,"取消",F_CANCEL,0);
            if(work_state)footer(1,k,"进入",F_OPEN,1);
            footer(k-2,k,"复制",F_COPY,!work_state);footer(k-1,k,"删除",F_ASK,0);
        }
        return;
    }
    if(strcmp(lines[0],"ok")){
        C(root,!strcmp(lines[0],"busy")?"正在处理文件":"后台未连接",24,AMBER,c,wide?235:380);
        footer(0,1,"刷新",FILES,0);return;
    }
    int tf=!strcmp(lines[1],"tf"),at=atoi(lines[3]),count=atoi(lines[4]),clip=strcmp(lines[5],"-");
    char path[1400],pos[60];snprintf(path,sizeof path,"%s  %s",tf?"TF":"eMMC",lines[2]);
    snprintf(pos,sizeof pos,"%d / %d",at,count);
    int bar=wide?214:124;
    button(x,wide?136:132,bar,wide?72:78,"eMMC",tf?F_SYSTEM:-1,!tf);
    button(wide?x:x+134,wide?210:132,bar,wide?72:78,"TF 卡",tf?-1:F_TF,tf);
    button(wide?x:x+268,wide?284:132,wide?bar:184,wide?72:78,"网络共享文件夹",SHARE,0);
    int label_y=wide?108:230;
    span(root,path,20,BLUE,x+2,x+w-106,label_y,0);R(root,pos,20,DIM,x+w-4,label_y);
    if(wide){x+=226;w-=226;}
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
    char msg[1200];snprintf(msg,sizeof msg,"%s  %s",tr(info),clip?lines[5]:"");
    span(root,msg,20,GREEN,wide?12:14,wide?788:466,wide?374:670,1);
    footer(0,4,"上级",strcmp(lines[2],"/")?F_UP:-1,0);
    footer(1,4,"上页",at>1?F_PREV:-1,0);
    footer(2,4,"下页",at<count?F_NEXT:-1,0);
    footer(3,4,"粘贴",clip?F_PASTE:-1,clip!=0);
}
static int file_action(int a){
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
