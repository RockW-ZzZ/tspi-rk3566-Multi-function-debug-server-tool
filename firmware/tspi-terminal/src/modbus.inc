/* RTU commands are confined to an exclusive serial port, outside the UI thread. */
enum {M_ROLE=1600,M_PORT,M_RATE,M_PARITY,M_UNIT,M_FC,M_REG,M_COUNT,M_TYPE,M_ORDER,M_DATA,
      M_ACTION,M_PARSE,M_RESULTS,M_APPLY,M_BS,M_RESET,M_OK,M_LEFT,M_RIGHT,M_REFRESH,
      M_DIGIT=1650,M_END=1670};
static const char *const types_mb[]={"uint16","int16","uint32","int32","float","long","double"};
static const char *const parity_mb[]={"N1","E1","O1","N2"};
static const int fc_mb[]={3,4,6,16},size_mb[]={1,1,2,2,2,4,4};
static const char symbols_mb[]="1234567890ABCDEF-.x,";
static int mb_role,mb_parity,mb_baud,mb_unit=1,mb_func,mb_reg,mb_qty=1,mb_type,mb_order;
static int mb_field,mb_active,mb_busy,mb_top;
static char mb_data[2050]="0",mb_edit[2050],mb_tx[2300],mb_dev[32],mb_state[48];
static const char *mb_order_name(void){
    static const char *names[][4]={{"AB","BA","AB","BA"},{"ABCD","BADC","CDAB","DCBA"},
        {"ABCDEFGH","BADCFEHG","GHEFCDAB","HGFEDCBA"}};
    return names[size_mb[mb_type]==1?0:size_mb[mb_type]==2?1:2][mb_order];
}
static const char *mb_status(void){
    static const char *map[][2]={
        {"ok","操作成功"},{"listening","从机运行中"},{"waiting","等待响应"},{"timeout","响应超时"},
        {"port","串口不可用或被占用"},{"crc","CRC 校验失败"},{"unit","设备地址错误"},
        {"address","寄存器地址越界"},{"quantity","寄存器数量错误"},{"echo","写入回显不符"},
        {"function","功能码错误"},{"alignment","数量与类型不匹配"},{"value","数值越界或无效"},
        {"mismatch","数值个数与数量不符"},{"length","帧长度错误"},{"broadcast","广播已发送"},
        {"stopped","从机已停止"},{"stopping","正在停止"},{"invalid","输入格式错误"}};
    if(!*mb_state||!strcmp(mb_state,"idle"))return "Modbus RTU";
    for(size_t i=0;i<sizeof map/sizeof *map;i++)if(!strcmp(mb_state,map[i][0]))return map[i][1];
    return mb_state;
}
static void mb_read(void){
    if(mb_role&&page==MB_RESULT&&!*mb_tx&&(!strcmp(mb_state,"ok")||!strcmp(mb_state,"listening")||!strcmp(mb_state,"stopped")||!strcmp(mb_state,"idle")))
        snprintf(mb_tx,sizeof mb_tx,"mb peek - 9600 N1 %d %d %d %d %s %d -\n",
                 mb_unit,fc_mb[mb_func],mb_reg,mb_qty,types_mb[mb_type],mb_order);
    work_read(*mb_tx?mb_tx:"mb status\n");mb_tx[0]=0;
    snprintf(mb_state,sizeof mb_state,"%.46s",lines[0]);
    mb_active=atoi(lines[1]);mb_busy=atoi(lines[2]);
    if(mb_active){
        mb_role=1;
        /* A slave started in Cockpit also owns the panel's serial configuration. */
        int baud,unit;
        char mode[3],port[32];
        if(sscanf(lines[3],"%31s %d 8%2s ID %d",port,&baud,mode,&unit)==4){
            mb_unit=unit;
            for(int i=0;i<ndev;i++)if(!strcmp(devs[i],port))sel=i;
            for(size_t i=0;i<sizeof rates/sizeof *rates;i++)if(rates[i]==baud)mb_baud=i;
            for(int i=0;i<4;i++)if(!strcmp(parity_mb[i],mode))mb_parity=i;
        }
    }
}
static void mb_card(int slot,const char *label,const char *value,int action){
    int w=wide?382:222,h=wide?76:85;
    lv_obj_t *b=box(menu,12+slot%2*(w+12),slot/2*(h+9),w,h,PANEL,EDGE,13,action);
    span(b,label,20,DIM,13,w-10,wide?18:20,0);
    span(b,value,24,action<0?WHITE:GREEN,13,w-12,wide?50:56,0);
}
static void mb_panel(void){
    mb_read();
    char val[44];
    int fixed=mb_active||mb_busy,fc=fc_mb[mb_func],write=fc==6||fc==16;
    const char *status=*hint?hint:mb_status();
    span(root,status,20,mb_active?GREEN:BLUE,14,wide?786:466,wide?105:142,1);
    open_menu(wide?126:164,wide?379:680);
    mb_card(0,"工作模式",mb_role?"模拟从机":"主站",fixed?-1:M_ROLE);
    mb_card(1,"串口",mb_active?lines[3]:ndev?port_names[sel]:"未接入",fixed?-1:M_PORT);
    snprintf(val,sizeof val,"%d",rates[mb_baud]);mb_card(2,"波特率",val,fixed?-1:M_RATE);
    snprintf(val,sizeof val,"8%s",parity_mb[mb_parity]);mb_card(3,"串口格式",val,fixed?-1:M_PARITY);
    snprintf(val,sizeof val,"%d",mb_unit);mb_card(4,"设备地址",val,fixed?-1:M_UNIT);
    const char *ops[]={"03  读保持","04  读输入","06  写单个","10  写多个"};
    mb_card(5,"功能码",ops[mb_func],M_FC);
    snprintf(val,sizeof val,"%d   0x%04X",mb_reg,mb_reg);mb_card(6,"寄存器地址",val,M_REG);
    snprintf(val,sizeof val,"%d",mb_qty);mb_card(7,"寄存器数量",val,fc==6?-1:M_COUNT);
    mb_card(8,"数据类型",types_mb[mb_type],M_TYPE);
    mb_card(9,"字节序",mb_order_name(),M_ORDER);
    mb_card(10,"寄存器数值",mb_data,M_DATA);
    mb_card(11,"Modbus RTU",mb_role?"寄存器监视":"收发记录",M_RESULTS);
    int enable=!mb_busy&&(ndev||mb_active);
    footer(0,3,mb_role?(mb_active?"停止":"启动"):write?"写入":"读取",enable?M_ACTION:-1,enable);
    footer(1,3,mb_role?"设置数值":"解析帧",mb_role?M_APPLY:M_PARSE,0);
    footer(2,3,mb_role?"监视":"结果",M_RESULTS,0);
}
static void mb_keypad(void){
    int w=wide?154:92,h=wide?54:104;
    const char *label=mb_field==M_REG?"寄存器地址":mb_field==M_COUNT?"寄存器数量":
        mb_field==M_UNIT?"设备地址":mb_field==M_PARSE?"完整帧含 CRC":"多个值用逗号分隔";
    int y=wide?89:139,bh=wide?68:102;
    lv_obj_t *p=box(root,12,y,wide?653:340,bh,PANEL,EDGE,12,-1);
    L(p,*hint?hint:label,20,*hint?AMBER:DIM,14,wide?17:25);
    const char *tail=mb_edit;
    size_t len=strlen(tail);
    if(len>52)tail+=len-52;
    while(*tail&&text_width(tail,&font_24)>(wide?618:304))tail++;
    span(p,tail,24,GREEN,14,wide?637:320,wide?45:68,2);
    button(wide?678:362,y,wide?108:106,bh,"BS",M_BS,0);
    for(int i=0;i<20;i++){
        char k[2]={symbols_mb[i],0};
        button((wide?16:12)+i%5*w,(wide?166:258)+i/5*h,w-6,h-6,k,M_DIGIT+i,0);
    }
    footer(0,3,"取消",PROTOCOL,0);footer(1,3,"清空",M_RESET,0);footer(2,3,"确定",M_OK,1);
}
static void mb_results(void){
    mb_read();
    int right=wide?784:464,y=wide?101:146;
    char s[100];
    span(root,mb_status(),20,mb_active?GREEN:AMBER,14,wide?330:164,y,0);
    span(root,mb_active?lines[7]:lines[4],20,BLUE,wide?340:169,right,y,2);
    for(int i=0;i<2;i++){
        int cy=y+ (wide?34:47)*(i+1);
        L(root,i?"RX":"TX",20,DIM,14,cy);
        span(root,*lines[5+i]?lines[5+i]:"--",20,WHITE,62,right,cy,0);
    }
    int n=LV_MAX(0,linecount-9),num=wide?4:6;
    if(mb_top>=n)mb_top=0;
    for(int i=0;i<num&&mb_top+i<n;i++){
        int index=mb_top+i;
        lv_obj_t *b=box(root,14,(wide?190:278)+i*(wide?48:65),right-14,wide?44:59,PANEL,0,9,-1);
        snprintf(s,sizeof s,"#%d",index+1);
        span(b,s,20,DIM,12,90,wide?21:28,0);
        span(b,lines[index+8],24,GREEN,90,right-30,wide?21:28,2);
    }
    footer(0,3,"上一页",mb_top?M_LEFT:-1,0);
    footer(1,3,"返回",PROTOCOL,1);
    footer(2,3,"下一页",mb_top+num<n?M_RIGHT:-1,0);
}
static void mb_confirm(void){
    char details[100];
    int cx=wide?400:240;
    C(root,mb_unit?"确认写入寄存器？":"广播写入所有从机？",24,AMBER,cx,wide?129:210);
    snprintf(details,sizeof details,"%s   %d  8%s   ID %d   FC %02X",mb_dev,rates[mb_baud],parity_mb[mb_parity],mb_unit,fc_mb[mb_func]);
    C(root,details,20,WHITE,cx,wide?184:302);
    snprintf(details,sizeof details,"0x%04X  x %d   %s   %s",mb_reg,mb_qty,types_mb[mb_type],mb_order_name());
    C(root,details,20,BLUE,cx,wide?234:380);
    span(root,mb_data,24,GREEN,17,cx*2-17,wide?302:488,1);
    footer(0,2,"取消",PROTOCOL,0);footer(1,2,"确认写入",M_APPLY,0);
}
static int mb_submit(const char *op,const char *payload){
    snprintf(mb_tx,sizeof mb_tx,"mb %s %s %d %s %d %d %d %d %s %d %s\n",op,
             *mb_dev?mb_dev:"-",rates[mb_baud],parity_mb[mb_parity],mb_unit,
             fc_mb[mb_func],mb_reg,mb_qty,types_mb[mb_type],mb_order,*payload?payload:"-");
    mb_top=0;
    return !strcmp(op,"slave")?PROTOCOL:MB_RESULT;
}
static int mb_action(int k){
    int fc=fc_mb[mb_func];
    if(k>=M_DIGIT&&k<M_END){
        size_t n=strlen(mb_edit);
        if(n<sizeof mb_edit-1){mb_edit[n]=symbols_mb[k-M_DIGIT];mb_edit[n+1]=0;}
        return MB_EDIT;
    }
    switch(k){
    case M_ROLE:mb_role^=1;if(mb_role&&!mb_unit)mb_unit=1;break;
    case M_PORT:if(ndev)sel=(sel+1)%ndev;break;
    case M_RATE:mb_baud=(mb_baud+1)%(sizeof rates/sizeof rates[0]);break;
    case M_PARITY:mb_parity=(mb_parity+1)%4;break;
    case M_FC:
        mb_func=(mb_func+1)%4;
        if(fc_mb[mb_func]==6){mb_qty=1;mb_type=0;mb_order=0;}
        break;
    case M_TYPE:
        mb_type=(mb_type+1)%(fc==6?2:7);
        if(mb_qty%size_mb[mb_type])mb_qty=size_mb[mb_type];
        if(size_mb[mb_type]==1)mb_order%=2;
        break;
    case M_ORDER:mb_order=(mb_order+1)%(size_mb[mb_type]==1?2:4);break;
    case M_UNIT:case M_REG:case M_COUNT:case M_PARSE:case M_DATA:
        mb_field=k;mb_edit[0]=0;
        if(k==M_DATA)strcpy(mb_edit,mb_data);
        else if(k!=M_PARSE)snprintf(mb_edit,sizeof mb_edit,"%d",k==M_UNIT?mb_unit:k==M_REG?mb_reg:mb_qty);
        return MB_EDIT;
    case M_RESET:mb_edit[0]=0;return MB_EDIT;
    case M_BS:if(*mb_edit)mb_edit[strlen(mb_edit)-1]=0;return MB_EDIT;
    case M_OK:{
        if(!*mb_edit){strcpy(hint,"输入格式错误");return MB_EDIT;}
        if(mb_field==M_PARSE)return mb_submit("parse",mb_edit);
        if(mb_field==M_DATA){strcpy(mb_data,mb_edit);break;}
        char *end=NULL;
        long n=strtol(mb_edit,&end,!strncmp(mb_edit,"0x",2)?16:10);
        if(*end||n<0||n>65535||(mb_field==M_UNIT&&(n>247||(!n&&mb_role)))||
           (mb_field==M_COUNT&&(n<1||n>(fc==16?123:125)))){
            strcpy(hint,"输入格式错误");return MB_EDIT;
        }
        if(mb_field==M_UNIT)mb_unit=n;
        if(mb_field==M_COUNT)mb_qty=n;
        if(mb_field==M_REG)mb_reg=n;
        break;}
    case M_ACTION:
        if(mb_active){strcpy(mb_tx,"mb stop\n");break;}
        if(!ndev||sel>=ndev)break;
        snprintf(mb_dev,sizeof mb_dev,"%s",devs[sel]);
        if(mb_role)return mb_submit("slave","-");
        if(fc==6||fc==16)return MB_CONFIRM;
        return mb_submit("read","-");
    case M_APPLY:
        if(mb_role)return mb_submit("seed",mb_data);
        if(page==MB_CONFIRM&&ndev&&sel<ndev&&!strcmp(mb_dev,devs[sel]))return mb_submit("write",mb_data);
        strcpy(hint,"串口已变化");break;
    case M_RESULTS:mb_top=0;return mb_role?mb_submit("peek","-"):MB_RESULT;
    case M_LEFT:mb_top=LV_MAX(0,mb_top-(wide?4:6));return MB_RESULT;
    case M_RIGHT:mb_top+=wide?4:6;return MB_RESULT;
    }
    return PROTOCOL;
}
