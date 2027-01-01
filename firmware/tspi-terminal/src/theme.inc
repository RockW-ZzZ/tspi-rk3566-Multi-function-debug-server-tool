/* Map the existing semantic palette once, including dashboards and transient dialogs. */
static int theme;
static const char *const theme_names[]={"深色","米白","粉色"};
static const char *const theme_ids[]={"dark","ivory","pink"};
static const char *const theme_path="/var/lib/tspi-panel/theme";

static int palette(int c){
    if(!theme)return c;
    int rose=theme==2;
    switch(c){
    case BG:return rose?0xFBE7EE:0xF4EEDD;
    case PANEL:return rose?0xFFF8FB:0xFFFDF6;
    case EDGE:return rose?0xE3B8C9:0xD6CAB0;
    case WHITE:return 0x000000;
    case DIM:return rose?0x92566F:0x6F6351;
    case GREEN:return rose?0xF091B8:0x8ED8BE;
    case BLUE:return rose?0x80519B:0x226BA3;
    case AMBER:return rose?0xB35333:0x9D6109;
    case PURPLE:return rose?0x853173:0x6C4891;
    case TEAL:return rose?0xF8CBDE:0xD8EFE3;
    case MUTE:return rose?0xF5D6E4:0xE9E0CD;
    case RED:return rose?0xC43762:0xAF3726;
    case 0x030B13:case 0x0B1724:return rose?0xFFF4F8:0xFFFAED;
    case 0x104144:case 0x185550:return rose?0xD489A9:0x8ABDAB;
    case 0x30251E:return rose?0xFFDFDA:0xFCE3BC;
    case 0x65402F:return rose?0xDCA18F:0xD9AC69;
    case 0x3FC39E:return rose?0xE26D99:0x63BC9E;
    case 0x284764:return rose?0xF1B8D1:0xE6D8BA;
    default:return c;
    }
}
#define col(v) lv_color_hex(palette(v))
#define ink(v) lv_color_hex(theme?0x000000:(v))

static int theme_load(const char *path){
    FILE *fp=fopen(path,"r");
    if(!fp)return 0;
    char name[16]={0};
    if(fgets(name,sizeof name,fp))name[strcspn(name,"\r\n")]=0;
    fclose(fp);
    for(int i=1;i<THEME_COUNT;i++)if(!strcmp(name,theme_ids[i]))return i;
    return 0;
}
static int theme_save(const char *path,int index){
    char tmp[512];
    if(snprintf(tmp,sizeof tmp,"%s.XXXXXX",path)>=(int)sizeof tmp)return 0;
    int fd=mkstemp(tmp);
    if(fd<0)return 0;
    const char *s=theme_ids[index];
    int n=strlen(s);
    int ok=write(fd,s,n)==n&&fsync(fd)==0;
    if(close(fd)||!ok||rename(tmp,path)){unlink(tmp);return 0;}
    return 1;
}
void ui_render_theme(int id){
    theme=(id>=0&&id<THEME_COUNT)?id:0;
}
