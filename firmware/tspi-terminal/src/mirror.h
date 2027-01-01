#pragma once
#include "lvgl.h"
bool mirror_init(lv_display_t *display,const char *path);
void mirror_flush(lv_display_t *display,const lv_area_t *area,const uint8_t *pixels,int bytes);
void mirror_poll(lv_display_t *display,bool released);
