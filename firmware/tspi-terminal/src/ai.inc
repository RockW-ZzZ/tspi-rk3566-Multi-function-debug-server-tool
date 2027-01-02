enum {AI_PREV=1750,AI_NEXT};
static int ai_index;
static const char *ai_state(const char *s){
    if(!strcmp(s,"running"))return "执行中";
    if(!strcmp(s,"done"))return "已完成";
    if(!strcmp(s,"failed"))return "执行失败";
    if(!strcmp(s,"stopped"))return "已停止";
    return "空闲";
}
static void ai_page(void){
    work_read("ai\n");
    int w=wide?800:480,cy=wide?112:166,count=LV_MAX(0,linecount-3);
    if(ai_index>=count)ai_index=0;
    char out[124],id[64]="",state[20]="idle";
    long long stamp=0;
    unsigned long long tokens[4]={0};
    snprintf(out,sizeof out,"OpenCode  ·  %.25s",*lines[1]?lines[1]:"--");
    span(root,out,24,BLUE,16,w-149,cy,0);
    span(root,*lines[0]?ai_state(lines[0]):"后台未连接",20,GREEN,w-152,w-15,cy,2);
    if(count&&sscanf(lines[3+ai_index],"%63s %lld %llu %llu %llu %llu %19s",id,&stamp,
        &tokens[0],&tokens[1],&tokens[2],&tokens[3],state)==7){
        time_t when=stamp/1000;char date[20]="";
        struct tm tm;
        if(localtime_r(&when,&tm))strftime(date,sizeof date,"%m-%d %H:%M",&tm);
        snprintf(out,sizeof out,"%d / %d    %s    %s",ai_index+1,count,date,id);
        span(root,out,20,DIM,16,w-137,wide?151:226,0);
        span(root,!strcmp(id,lines[2])?ai_state(lines[0]):ai_state(state),20,GREEN,w-135,w-14,wide?151:226,2);
    }else C(root,"暂无会话",20,DIM,w/2,wide?151:226);
    const char *label[]={"输入 Token","输出 Token","思考 Token","缓存读取"};
    int bw=(w-42)/2,bh=wide?84:150;
    for(int i=0;i<4;i++){
        lv_obj_t *card=box(root,14+i%2*(bw+14),(wide?178:275)+i/2*(bh+12),bw,bh,PANEL,EDGE,14,-1);
        span(card,label[i],20,DIM,14,bw-14,bh/4,0);
        snprintf(out,sizeof out,"%llu",tokens[i]);
        span(card,count?out:"--",29,i%2?GREEN:BLUE,15,bw-15,bh*2/3,0);
    }
    C(root,"$ opencode",20,DIM,w/2,wide?373:643);
    footer(0,3,"上一页",ai_index?AI_PREV:-1,0);
    footer(1,3,"终端",SSH,1);
    footer(2,3,"下一页",ai_index+1<count?AI_NEXT:-1,0);
}
