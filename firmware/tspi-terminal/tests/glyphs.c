/* Exercise the actual LVGL 9 text decoder, fallback chain and A8 renderer. */
#include "lvgl.h"
#include <stdio.h>
#include <string.h>
LV_FONT_DECLARE(font_24)
LV_FONT_DECLARE(font_term_17)
const lv_font_t *tspi_font(const lv_font_t *,int,int);
int main(void){
    lv_init();
    static char input[32768];
    if(!fgets(input,sizeof(input),stdin))return 2;
    const lv_font_t *fonts[]={tspi_font(&font_24,24,0),
        tspi_font(&font_term_17,17,lv_font_get_glyph_width(&font_term_17,'M',0))};
    lv_draw_buf_t *buf=lv_draw_buf_create(48,48,LV_COLOR_FORMAT_A8,LV_STRIDE_AUTO);
    unsigned count=0,failures=0;
    for(uint32_t i=0;input[i] && input[i]!='\n';count++){
        uint32_t cp=_lv_text_encoded_next(input,&i);
        for(int k=0;k<2;k++){
            lv_font_glyph_dsc_t g;
            int visible=0;
            if(lv_font_get_glyph_dsc(fonts[k],&g,cp,0)&&!g.is_placeholder){
                if(cp==0x3000 && g.adv_w)continue;
                if(g.box_w && g.box_h && g.box_w<=48 && g.box_h<=48){
                    lv_draw_buf_reshape(buf,0,g.box_w,g.box_h,LV_STRIDE_AUTO);
                    memset(buf->data,0,buf->header.stride*g.box_h);
                    if(lv_font_get_glyph_bitmap(&g,cp,buf)){
                        for(unsigned j=0;j<buf->header.stride*g.box_h;j++)visible|=((uint8_t *)buf->data)[j];
                    }
                }
            }
            if(!visible && ++failures<=12)fprintf(stderr,"font %d missing U+%04X\n",k,cp);
        }
    }
    lv_draw_buf_destroy(buf);
    printf("%u characters x 2 fonts, %u missing\n",count,failures);
    return count<7445 || failures?1:0;
}
