enum {AI_PREV=1750,AI_NEXT,AI_OC,AI_CX,AI_NEW,AI_RESUME,AI_ZH,AI_EN,AI_STOP,AI_ABORT,
      AI_MODE,AI_KEYS,AI_CLEAR,AI_SEND,AI_UP,AI_DOWN,AI_CANCEL,AI_QUERY,
      AI_PICK=AI_QUERY+4,AI_REFRESH,AI_TYPE,AI_EDIT_CANCEL,AI_EDIT_CLEAR,AI_FILTER,AI_APPLY,
      AI_LIST_PREV,AI_LIST_NEXT,AI_USE_DEFAULT,AI_ITEM,AI_END=AI_ITEM+6};
static int ai_index,ai_engine,ai_keys,ai_fresh=1,ai_sheet,ai_running,ai_has_chat;
static int ai_voice,ai_local;
static char ai_cloud[17];
static uint32_t ai_started;
static char ai_draft[1025],ai_sid[66],ai_answer[96008],ai_prompt[1025],ai_task[20]="idle";
static const char *ai_note;
static const char *ai_state(const char *s){
    if(!strcmp(s,"running"))return "执行中";
    if(!strcmp(s,"done"))return "已完成";
    if(!strcmp(s,"failed"))return "执行失败";
    if(!strcmp(s,"stopped"))return "已停止";
    return "空闲";
}
static const char *ai_app(void){return ai_engine?"Codex":"OpenCode";}
static const char *ai_code(void){return ai_engine?"codex":"opencode";}
/* The screen model applies to the next turn. Neither CLI's global configuration is edited. */
static char ai_model[160],ai_default[160],ai_filter[160],ai_edit[160],ai_options[6][160];
static char ai_pending[2][160];
static int ai_changed[2],ai_editing,ai_offset,ai_total;
static int ai_per_page(void){return wide?3:6;}
static const char *ai_selected(void){
    return *ai_model?ai_model:*ai_default?ai_default:tr("默认模型");
}
static void ai_load_model(void){
    char cmd[56];snprintf(cmd,sizeof cmd,"ai %s meta\n",ai_code());
    work_read(cmd);
    *ai_default=*ai_model=0;
    if(!strcmp(lines[0],"models")){
        if(strcmp(lines[1],"-"))snprintf(ai_default,sizeof ai_default,"%.159s",lines[1]);
        if(!ai_fresh&&strcmp(lines[2],"-"))snprintf(ai_model,sizeof ai_model,"%.159s",lines[2]);
    }
    if(!ai_fresh&&ai_changed[ai_engine])strcpy(ai_model,ai_pending[ai_engine]);
}
static void ai_model_button(int y){
    const int w=(wide?800:480)-12-(wide?295:236);
    lv_obj_t *p=box(root,wide?295:236,y,w,74,PANEL,EDGE,16,AI_PICK);
    span(p,"切换模型",20,BLUE,12,w-34,19,0);
    span(p,ai_selected(),23,WHITE,12,w-34,49,0);
    R(p,"→",20,GREEN,w-11,36);
}
static int ai_fetch_models(int refresh){
    char cmd[232];
    snprintf(cmd,sizeof cmd,"ai %s %s %d %s\n",ai_code(),refresh?"refresh":"list",ai_offset,ai_filter);
    work_read(cmd);
    memset(ai_options,0,sizeof ai_options);
    ai_total=0;
    if(strcmp(lines[0],"models"))return 0;
    if(strcmp(lines[1],"-"))snprintf(ai_default,sizeof ai_default,"%.159s",lines[1]);
    ai_total=atoi(lines[4]);
    if(ai_offset&&ai_offset>=ai_total){ai_offset=0;return ai_fetch_models(0);}
    for(int i=0;i<6;i++)snprintf(ai_options[i],sizeof ai_options[i],"%.159s",lines[i+5]);
    return 1;
}
static int ai_id_char(int c){
    return (c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')||
           (c>0&&c<128&&strchr(".:_+/@-",c));
}
static int ai_id_valid(const char *s){
    return *s&&!strchr(".:_+/@-",*s)&&!strstr(s,"..");
}
static void ai_model_page(void){
    int w=wide?800:480;
    if(ai_editing){
        C(root,"搜索或输入模型 ID",24,BLUE,w/2,wide?29:69);
        lv_obj_t *field=box(root,14,wide?57:127,w-28,76,PANEL,EDGE,15,-1);
        const char *tail=ai_edit;
        while(*tail&&text_width(tail,&font_24)>w-64)tail++;
        span(field,*ai_edit?tail:tr("模型名称"),23,WHITE,14,w-42,38,0);
        key_grid();
        footer(0,4,"取消",AI_EDIT_CANCEL,0);
        footer(1,4,"清空",AI_EDIT_CLEAR,0);
        footer(2,4,"筛选",AI_FILTER,0);
        footer(3,4,"使用",ai_id_valid(ai_edit)?AI_APPLY:-1,ai_id_valid(ai_edit));
        return;
    }
    if(!wide)status();
    if(wide)title("切换模型",AI_CHAT);
    else{
        lv_obj_t *back=box(root,12,49,76,74,PANEL,EDGE,17,AI_CHAT);img(back,&ico_back,18,18);
        span(root,"切换模型",29,WHITE,104,324,85,0);
    }
    int y=wide?8:49;
    button(wide?414:332,y,wide?166:134,74,"刷新",AI_REFRESH,0);
    if(wide)button(592,y,194,74,"输入模型",AI_TYPE,0);
    int ok=ai_fetch_models(0),count=ai_per_page(),top=wide?119:241;
    const char *state=!ok?"后台未连接":!strcmp(lines[3],"loading")?"正在获取模型":
        !strcmp(lines[3],"manual")?"请手动输入模型":!strcmp(lines[3],"error")?"获取失败，可手动输入":
        !ai_total?"没有匹配模型":"下一条消息生效";
    char info[110];snprintf(info,sizeof info,"%s  ·  %s",ai_app(),tr(state));
    if(!wide)button(14,135,452,72,*ai_filter?ai_filter:"输入模型",AI_TYPE,0);
    span(root,info,20,DIM,16,w-104,top-19,0);
    snprintf(info,sizeof info,"%d / %d",ai_total?ai_offset/count+1:0,(ai_total+count-1)/count);
    R(root,info,20,DIM,w-16,top-19);
    for(int i=0;i<count&&ai_options[i][0];i++){
        int active=!strcmp(ai_options[i],ai_selected());
        lv_obj_t *item=box(root,14,top+i*(wide?88:75),w-28,wide?80:72,active?GREEN:PANEL,active?0:EDGE,15,AI_ITEM+i);
        span(item,ai_options[i],23,active?BG:WHITE,14,w-56,wide?40:36,0);
    }
    footer(0,3,"上一页",ai_offset>0?AI_LIST_PREV:-1,0);
    footer(1,3,"恢复默认",AI_USE_DEFAULT,0);
    footer(2,3,"下一页",ai_offset+count<ai_total?AI_LIST_NEXT:-1,0);
}
static int ai_choose(const char *model){
    strcpy(ai_model,model);
    if(!ai_fresh){
        ai_changed[ai_engine]=1;
        strcpy(ai_pending[ai_engine],model);
    }
    ai_note="下一条消息生效";
    ai_editing=term_layer=term_shift=0;
    return AI_CHAT;
}
static int ai_model_action(int key){
    if(key>=AI_ITEM&&key<AI_ITEM+6&&*ai_options[key-AI_ITEM])return ai_choose(ai_options[key-AI_ITEM]);
    if(key==AI_USE_DEFAULT)return ai_choose("");
    if(key==AI_LIST_PREV)ai_offset=LV_MAX(0,ai_offset-ai_per_page());
    if(key==AI_LIST_NEXT&&ai_offset+ai_per_page()<ai_total)ai_offset+=ai_per_page();
    if(key==AI_REFRESH){ai_offset=0;*ai_filter=0;ai_fetch_models(1);}
    if(key==AI_TYPE){
        ai_editing=1;term_layer=term_shift=0;strcpy(ai_edit,ai_filter);
    }else if(ai_editing){
        size_t n=strlen(ai_edit);
        if(key==AI_APPLY&&ai_id_valid(ai_edit))return ai_choose(ai_edit);
        if(key==AI_FILTER||key==603){strcpy(ai_filter,ai_edit);ai_offset=ai_editing=term_layer=term_shift=0;}
        else if(key==AI_EDIT_CANCEL)ai_editing=term_layer=term_shift=0;
        else if(key==AI_EDIT_CLEAR)*ai_edit=0;
        else if(key==T_SHIFT){term_shift^=1;term_layer=0;}
        else if(key==T_LAYER){term_layer^=1;term_shift=0;}
        else if(key==602&&n)ai_edit[n-1]=0;
        else if(key>=T_CHAR&&ai_id_char(key-T_CHAR)&&n<sizeof ai_edit-1){
            ai_edit[n]=key-T_CHAR;ai_edit[n+1]=0;term_shift=0;
        }
    }
    return AI_MODELS;
}

static void ai_poll(const char *op){
    char req[2304];snprintf(req,sizeof req,"ai %s %s\n",ai_code(),op);
    work_read(req);
    if(!work_live)return;
    if(strcmp(lines[0],"ok")){
        ai_note=!strcmp(lines[1],"login")?"请先完成官方登录":!strcmp(lines[1],"busy")?"正在执行任务":
            !strcmp(lines[1],"model")?"模型不可用":!strcmp(lines[1],"session")?"会话已失效":"后台未连接";
        return;
    }
    ai_running=!strcmp(lines[1],"running");
    ai_has_chat=strcmp(lines[1],"idle")!=0;
    if(!ai_fresh){
        snprintf(ai_task,sizeof ai_task,"%.19s",lines[1]);
        snprintf(ai_sid,sizeof ai_sid,"%.65s",lines[2]);
        snprintf(ai_answer,sizeof ai_answer,"%s",strcmp(lines[3],"-")?lines[3]:"");
        snprintf(ai_prompt,sizeof ai_prompt,"%s",strcmp(lines[4],"-")?lines[4]:"");
    }
}
static void ai_page(void){
    ai_poll("poll");
    int w=wide?800:480,count=LV_MAX(0,linecount-5),top=wide?93:138;
    if(ai_index>=count)ai_index=0;
    int bw=wide?185:220;
    button(14,top,bw,74,"OpenCode",AI_OC,!ai_engine);
    button(wide?210:246,top,bw,74,"Codex",AI_CX,ai_engine);
    button(wide?406:14,wide?top:595,bw,74,"新建会话",ai_running?-1:AI_NEW,1);
    button(wide?602:246,wide?top:595,bw,74,"终端",SSH,0);
    char out[136],id[64]="",state[20]="idle",tokens[4][24]={{0}};
    long long stamp=0;
    int cy=wide?191:244;
    if(count&&sscanf(lines[5+ai_index],"%63s %lld %23s %23s %23s %23s %19s",id,&stamp,
        tokens[0],tokens[1],tokens[2],tokens[3],state)==7){
        time_t when=stamp/1000;char date[20]="";
        struct tm tm;
        if(localtime_r(&when,&tm))strftime(date,sizeof date,"%m-%d %H:%M",&tm);
        snprintf(out,sizeof out,"%d/%d   %s   %.8s",ai_index+1,count,date,id+LV_MAX(0,(int)strlen(id)-8));
        span(root,out,20,DIM,16,w-128,cy,0);
        span(root,!strcmp(id,lines[2])?ai_state(lines[1]):ai_state(state),20,GREEN,w-124,w-14,cy,2);
    }else C(root,work_live&&strcmp(lines[0],"ok")?"后台未连接":ai_running?"执行中":"暂无会话",20,DIM,w/2,cy);
    const char *label[]={"输入 Token","输出 Token","思考 Token","缓存读取"};
    int bh=wide?146:141;
    for(int i=0;i<4;i++){
        lv_obj_t *card=box(root,14+(wide?i:i%2)*(bw+11),(wide?221:278)+(wide?0:i/2)*(bh+12),bw,bh,PANEL,EDGE,14,-1);
        span(card,label[i],20,DIM,14,bw-14,bh/4,0);
        span(card,*tokens[i]&&strcmp(tokens[i],"-")?tokens[i]:"--",29,i%2?GREEN:BLUE,14,bw-14,bh*2/3,0);
    }
    footer(0,4,"上一页",ai_index?AI_PREV:-1,0);
    footer(1,4,ai_running?"执行中":"当前对话",ai_has_chat?AI_RESUME:-1,ai_running);
    footer(2,4,"余额",AI_BALANCE,0);
    footer(3,4,"下一页",ai_index+1<count?AI_NEXT:-1,0);
}
static const char *const ai_providers[]={"fan","mimo","deepseek","custom"};
static void ai_balances(void){
    work_read("ai balance poll\n");
    const char *names[]={"APIKEY.FAN","MiMo","DeepSeek","自定义"};
    int w=wide?800:480,h=wide?80:143;
    for(int i=0;i<4;i++){
        int y=(wide?92:137)+i*(h+6);
        char state[24]="",amount[186]="";
        long long stamp=0;
        sscanf(lines[i],"%23s %lld %185[^\n]",state,&stamp,amount);
        int ok=!strcmp(state,"done"),busy=!strcmp(state,"running"),missing=!strcmp(state,"missing")||!*state;
        const char *s=ok?amount:busy?"查询中":missing?"请在网页配置":!strcmp(state,"denied")?"授权失败":
                      !strcmp(state,"idle")?"待查询":"查询失败";
        lv_obj_t *card=box(root,14,y,w-28,h,PANEL,EDGE,15,-1);
        span(card,names[i],24,WHITE,12,wide?205:280,wide?h/2:36,0);
        span(card,s,wide?24:20,ok?GREEN:busy?BLUE:DIM,wide?209:12,wide?w-278:304,wide?h/2:84,0);
        if(ok&&stamp){
            char date[24];time_t when=stamp;struct tm tm;
            if(localtime_r(&when,&tm)){
                strftime(date,sizeof date,"%H:%M:%S",&tm);
                span(card,date,20,DIM,wide?w-271:12,wide?w-150:304,wide?h/2:118,0);
            }
        }
        button(w-153,y+(h-66)/2,126,66,"查询",busy||missing?-1:AI_QUERY+i,!missing&&!busy);
    }
    C(root,"在网页 AI 中设置查询地址和密钥",20,DIM,w/2,wide?456:759);
}
static void ai_voice_result(void){
    if(!strcmp(lines[0],"recording")){ai_voice=1;return;}
    if(!strcmp(lines[0],"decoding")){ai_voice=2;return;}
    if(!strcmp(lines[0],"uploading")){ai_voice=3;return;}
    if(!strcmp(lines[0],"fallback")){ai_voice=4;return;}
    ai_voice=0;
    if(!strcmp(lines[0],"ready")||!strcmp(lines[0],"cloud")||!strcmp(lines[0],"recovered")){
        size_t n=strlen(ai_draft);
        if(n+!!n+strlen(lines[1])>=sizeof ai_draft)ai_note="文字过长，请分段";
        else{
            if(n)ai_draft[n++]=' ';
            strcpy(ai_draft+n,lines[1]);ai_note=!strcmp(lines[0],"cloud")?"云端识别完成":!strcmp(lines[0],"recovered")?"已回退本地":"本地识别完成";
        }
    }else if(!strcmp(lines[0],"silent"))ai_note="未识别到语音";
    else if(!strcmp(lines[0],"device"))ai_note="麦克风不可用";
    else if(!strcmp(lines[0],"long"))ai_note="文字过长，请分段";
    else if(!strcmp(lines[0],"busy"))ai_note="正在执行任务";
    else ai_note="语音识别失败";
}
static void ai_voice_cmd(const char *cmd){
    char request[40];snprintf(request,sizeof request,"voice %s\n",cmd);work_read(request);
    if(!strcmp(cmd,"cancel")){ai_voice=0;return;}
    int lost=!*lines[0];
    ai_voice_result();
    if(lost)work_read("voice cancel\n");
}
static void ai_text(const char *value,int y,int height){
    int width=(wide?800:480)-112;
    lv_obj_t *b=box(root,12,y,width,height,PANEL,EDGE,14,-1);
    const lv_font_t *face=tspi_font(&font_24,24,0);
    lv_obj_t *label=lv_label_create(b);lv_obj_remove_style_all(label);
    lv_obj_set_width(label,width-24);
    lv_obj_set_style_text_font(label,face,0);
    lv_obj_set_style_text_color(label,ink(WHITE),0);
    lv_label_set_text(label,value);
    lv_obj_update_layout(b);
    int step=LV_MAX(1,(height-16)/face->line_height)*face->line_height;
    int last=LV_MAX(0,(lv_obj_get_height(label)-1)/step);
    ai_sheet=LV_MIN(ai_sheet,last);
    lv_obj_set_pos(label,11,6-ai_sheet*step);
    int half=(height-6)/2;
    button(width+20,y,78,half,"↑",ai_sheet?AI_UP:-1,0);
    button(width+20,y+half+6,78,half,"↓",ai_sheet<last?AI_DOWN:-1,0);
}
static void ai_chat(void){
    int w=wide?800:480;
    if(ai_keys){
        int cut=wide?163:359;
        ai_text(*ai_draft?ai_draft:tr("输入消息"),4,cut-6);
        key_grid();
        footer(0,2,"清空",AI_CLEAR,0);
        footer(1,2,"完成",AI_KEYS,1);
        return;
    }
    if(ai_voice)ai_voice_cmd("poll");
    else if(!ai_fresh)ai_poll("poll");
    if(!wide)status();
    lv_obj_t *back=box(root,12,wide?8:49,76,74,PANEL,EDGE,17,AI);img(back,&ico_back,18,18);
    const char *status=ai_note?ai_note:ai_fresh?"新建会话":ai_state(ai_task);
    char timer[90];
    if(ai_voice==1){
        snprintf(timer,sizeof timer,"%s  %u / 20 s",tr(*ai_cloud&&!ai_local?"云端录音":"本地录音"),(unsigned)LV_MIN(20,lv_tick_elaps(ai_started)/1000));
        status=timer;
    }else if(ai_voice)status=ai_voice==3?"云端识别中":ai_voice==4?"已回退本地":"本地识别中";
    if(ai_voice){
        span(root,ai_app(),wide?29:24,WHITE,104,wide?330:262,wide?44:85,0);
        span(root,status,20,ai_voice==1?RED:BLUE,wide?345:270,w-14,wide?44:85,2);
    }else{
        span(root,ai_app(),24,WHITE,100,wide?284:226,wide?28:69,0);
        span(root,status,20,ai_note?AMBER:BLUE,100,wide?284:226,wide?61:102,0);
        ai_model_button(wide?8:49);
    }
    static char msg[98000];
    if(*ai_draft)snprintf(msg,sizeof msg,"%s",ai_draft);
    else if(!ai_fresh&&*ai_prompt)snprintf(msg,sizeof msg,"> %s\n\n%s",ai_prompt,*ai_answer?ai_answer:tr(ai_state(ai_task)));
    else if(!ai_fresh&&*ai_sid)snprintf(msg,sizeof msg,"%s",tr("可继续上次对话"));
    else snprintf(msg,sizeof msg,"%s",tr("选择中英混说或英语录音，也可使用键盘。确认文字后发送。"));
    int y=wide?92:137,base=wide?305:603;
    ai_text(msg,y,base-y-12);
    if(ai_voice){
        button(12,base,w-24,74,ai_voice==1?"停止录音":status,ai_voice==1?AI_STOP:-1,1);
        footer(0,1,"取消",AI_ABORT,0);
    }else if(ai_running&&!ai_fresh){
        C(root,"执行中",24,BLUE,w/2,base+38);
        footer(0,1,"停止",AI_CANCEL,0);
    }else{
        int bw=(w-40)/3;
        int online=*ai_cloud&&!ai_local;
        button(12,base,bw,74,online?"云端优先":"仅本地",*ai_cloud?AI_MODE:-1,online);
        button(20+bw,base,bw,74,"中英混说",AI_ZH,0);
        button(28+bw*2,base,bw,74,"English",AI_EN,0);
        footer(0,3,"键盘",AI_KEYS,0);
        footer(1,3,"清空",*ai_draft?AI_CLEAR:-1,0);
        footer(2,3,"发送",*ai_draft?AI_SEND:-1,!!*ai_draft);
    }
}
static void ai_reset(void){
    if(ai_voice)ai_voice_cmd("cancel");
    ai_keys=term_shift=term_layer=ai_sheet=0;
    ai_note=NULL;
    *ai_draft=*ai_sid=*ai_answer=*ai_prompt=0;
    strcpy(ai_task,"idle");
    ai_fresh=1;
}
static int ai_action(int key){
    if(page==AI_MODELS)return ai_model_action(key);
    if(key==AI_PICK&&!ai_voice){ai_offset=ai_editing=0;*ai_filter=0;return AI_MODELS;}
    if(page==AI_BALANCE && key>=AI_QUERY && key<AI_QUERY+4){
        char req[64];snprintf(req,sizeof req,"ai balance query %s\n",ai_providers[key-AI_QUERY]);
        work_read(req);
        return AI_BALANCE;
    }
    if(page==AI){
        if(key==AI_PREV||key==AI_NEXT)ai_index=LV_MAX(0,ai_index+(key==AI_PREV?-1:1));
        if(key==AI_OC||key==AI_CX){ai_engine=key==AI_CX;ai_index=0;ai_reset();}
        if(key==AI_NEW||key==AI_RESUME){
            ai_reset();ai_fresh=key==AI_NEW;ai_index=0;ai_load_model();
            work_read("voice info\n");
            *ai_cloud=0;
            if(!strcmp(lines[0],"info")&&strlen(lines[1])==16&&strspn(lines[1],"0123456789abcdef")==16)memcpy(ai_cloud,lines[1],17);
            return AI_CHAT;
        }
        return AI;
    }
    ai_note=NULL;
    if(key==AI_MODE){
        if(!local_click)ai_note="请在设备上操作";
        else if(*ai_cloud)ai_local=!ai_local;
    }else if(key==AI_ZH||key==AI_EN){
        if(!local_click)ai_note="请在设备上录音";
        else{
            char action[22];int upload=*ai_cloud&&!ai_local;
            snprintf(action,sizeof action,"%s%s%s",key==AI_ZH?"zh":"en",upload?" ":"",upload?ai_cloud:"");
            ai_started=lv_tick_get();ai_sheet=0;ai_voice_cmd(action);
        }
    }else if(key==AI_STOP)ai_voice_cmd("stop");
    else if(key==AI_ABORT)ai_voice_cmd("cancel");
    else if(key==AI_KEYS||key==603){ai_keys=!ai_keys;ai_sheet=term_shift=term_layer=0;}
    else if(key==AI_CLEAR){*ai_draft=0;ai_sheet=0;}
    else if(key==AI_CANCEL)ai_poll("stop");
    else if(key==AI_UP)ai_sheet=LV_MAX(0,ai_sheet-1);
    else if(key==AI_DOWN)ai_sheet++;
    else if(key==AI_SEND&&*ai_draft&&!ai_running&&!ai_voice){
        char op[2284];int n=snprintf(op,sizeof op,"send %s ",ai_fresh||!*ai_sid?"-":ai_sid);
        for(const unsigned char *p=(const unsigned char *)ai_draft;*p;p++)n+=snprintf(op+n,sizeof op-n,"%02x",*p);
        if(*ai_model)snprintf(op+n,sizeof op-n," %s",ai_model);
        ai_poll(op);
        if(!strcmp(lines[0],"ok")){*ai_draft=0;ai_fresh=ai_sheet=ai_changed[ai_engine]=0;}
    }else if(ai_keys){
        size_t n=strlen(ai_draft);
        if(key==T_SHIFT){term_shift^=1;term_layer=0;}
        else if(key==T_LAYER){term_layer^=1;term_shift=0;}
        else if(key==602&&n){
            do{n--;}while(n&&((unsigned char)ai_draft[n]&0xc0)==0x80);
            ai_draft[n]=0;ai_sheet=10000;
        }else if(key>=T_CHAR+32&&key<=T_CHAR+126&&n<sizeof ai_draft-1){
            ai_draft[n]=key-T_CHAR;ai_draft[n+1]=0;term_shift=0;ai_sheet=10000;
        }
    }
    return AI_CHAT;
}
