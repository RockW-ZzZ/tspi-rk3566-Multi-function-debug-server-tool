#include "language.h"
#include <string.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <fcntl.h>

static bool en;
bool english(void){return en;}
void language_set(bool value){en=value;}
/* /run is cleared at boot. A service restart within the same boot keeps the choice. */
bool language_load(const char *path){
    en=false;
    if(!path)return false;
    int fd=open(path,O_RDONLY|O_NOFOLLOW|O_CLOEXEC|O_NONBLOCK);
    if(fd<0)return false;
    char s[4];
    ssize_t n=read(fd,s,sizeof s);
    close(fd);
    if(n!=3 || s[2]!='\n')return false;
    en=!memcmp(s,"en",2);
    return en || !memcmp(s,"zh",2);
}
bool language_save(const char *path){
    if(!path)return true;
    char name[512];
    if(snprintf(name,sizeof name,"%s.XXXXXX",path)>=(int)sizeof name)return false;
    int fd=mkstemp(name);
    if(fd<0)return false;
    bool ok=write(fd,en?"en\n":"zh\n",3)==3;
    if(close(fd)!=0 || !ok || rename(name,path)){unlink(name);return false;}
    return true;
}

typedef struct {const char *source,*target;} entry_t;
static const entry_t dictionary[]={
#include "english.inc"
};
static int compare(const void *s,const void *row){
    return strcmp(s,((const entry_t*)row)->source);
}
const char *tr(const char *s){
    if(!en||!*s)return s;
    const entry_t *e=bsearch(s,dictionary,sizeof dictionary/sizeof dictionary[0],sizeof(entry_t),compare);
    if(e)return e->target;
    if(!strncmp(s,"网关 ",strlen("网关 "))){
        static char gateway[96];
        snprintf(gateway,sizeof gateway,"Gateway %s",tr(s+strlen("网关 ")));
        return gateway;
    }
    return s;
}
