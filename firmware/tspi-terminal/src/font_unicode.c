/* LVGL 9: retain the fast menu fonts and rasterize other Unicode characters on demand. */
#include "lvgl.h"
#include <string.h>
#ifdef TSPI_FREETYPE
#include <ft2build.h>
#include FT_FREETYPE_H
#include <stdlib.h>
#include <stdio.h>
#endif

typedef struct {
    lv_font_t main, extra;
    int pixels,cell;
} pair_t;
static pair_t pairs[8];

#ifdef TSPI_FREETYPE
static FT_Library library;
static FT_Face faces[5];
static void load_fonts(void){
    if(library || FT_Init_FreeType(&library))return;
    const char *dir="/usr/local/share/fonts/tspi";
#ifdef TSPI_HOST_FONTS
    if(getenv("TSPI_FONT_DIR"))dir=getenv("TSPI_FONT_DIR");
#endif
    const char *files[]={"PlangothicP1-Regular.ttf","PlangothicP2-Regular.ttf",
                         "unifont-18.0.02.otf","unifont_upper-18.0.02.otf"};
    char path[1024];
    for(int i=0;i<4;i++){
        snprintf(path,sizeof path,"%s/%s",dir,files[i]);
        FT_New_Face(library,path,0,&faces[i]);
    }
    FT_New_Face(library,"/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",0,&faces[4]);
}

/* The UI thread owns the font faces. Copy each glyph so another label may
 * change the size on the same FreeType face before LVGL asks for the bitmap. */
typedef struct {
    const pair_t *pair;
    uint32_t code;
    lv_font_glyph_dsc_t glyph;
    uint8_t mask[48*48];
} cached_t;
static cached_t cache[512];
static cached_t *glyph(const lv_font_t *font,uint32_t cp){
    const pair_t *p=font->dsc;
    cached_t *hit=&cache[(cp*31+p->pixels*67+p->cell)&511];
    if(hit->pair==p && hit->code==cp)return hit;
    if(cp<32 || cp>0x10ffff || (cp>=0xd800 && cp<=0xdfff))return NULL;
    /* Large CJK coverage first. Use the full Unicode fonts for symbols. */
    const int han=(cp>=0x3400 && cp<=0x9fff)||(cp>=0x20000 && cp<0x40000);
    static const int order[2][5]={{4,0,1,2,3},{0,1,4,2,3}};
    for(int i=0;i<5;i++){
        FT_Face face=faces[order[han][i]];
        if(!face)continue;
        FT_UInt idx=FT_Get_Char_Index(face,cp);
        if(!idx || FT_Set_Pixel_Sizes(face,0,p->pixels) ||
           FT_Load_Glyph(face,idx,FT_LOAD_RENDER|FT_LOAD_NO_BITMAP))continue;
        FT_GlyphSlot slot=face->glyph;
        FT_Bitmap *b=&slot->bitmap;
        if(b->width>48 || b->rows>48 || b->pixel_mode!=FT_PIXEL_MODE_GRAY)continue;
        int advance=(slot->advance.x+32)>>6;
        int x=slot->bitmap_left;
        if(p->cell && advance){
            advance=p->cell*(han||advance*4>=p->pixels*3?2:1);
            x=(advance-(int)b->width)/2;
        }
        int baseline=font->line_height-font->base_line;
        int y=LV_MAX(0,LV_MIN(baseline-slot->bitmap_top,font->line_height-(int)b->rows));
        hit->glyph=(lv_font_glyph_dsc_t){.adv_w=advance,.box_w=b->width,.box_h=b->rows,
            .ofs_x=x,.ofs_y=baseline-y-(int)b->rows,.bpp=8,.glyph_index=cp};
        for(unsigned j=0;j<b->rows;j++)
            memcpy(hit->mask+j*b->width,b->buffer+(int)j*b->pitch,b->width);
        hit->pair=p;
        hit->code=cp;
        return hit;
    }
    return NULL;
}
static bool metrics(const lv_font_t *f,lv_font_glyph_dsc_t *g,uint32_t cp,uint32_t next){
    (void)next;
    cached_t *hit=glyph(f,cp);
    if(!hit)return false;
    *g=hit->glyph;
    return true;
}
static const void *bitmap(lv_font_glyph_dsc_t *g,uint32_t cp,lv_draw_buf_t *buf){
    cached_t *hit=glyph(g->resolved_font,cp);
    if(!hit || !buf)return NULL;
    for(int j=0;j<g->box_h;j++)
        memcpy((uint8_t *)buf->data+j*buf->header.stride,hit->mask+j*g->box_w,g->box_w);
    return buf;
}
#endif

const lv_font_t *tspi_font(const lv_font_t *base,int pixels,int cell){
    for(size_t n=0;n<sizeof pairs/sizeof pairs[0];n++){
        pair_t *p=pairs+n;
        if(p->pixels==pixels && p->cell==cell)return &p->main;
        if(p->pixels)continue;
        p->pixels=pixels;
        p->cell=cell;
        p->main=*base;
        p->main.fallback=&lv_font_simsun_16_cjk;
#ifdef TSPI_FREETYPE
        load_fonts();
        p->extra=(lv_font_t){.get_glyph_dsc=metrics,.get_glyph_bitmap=bitmap,
            .line_height=base->line_height,.base_line=base->base_line,
            .fallback=&lv_font_simsun_16_cjk,.dsc=p};
        p->main.fallback=&p->extra;
#endif
        return &p->main;
    }
    return base;
}
