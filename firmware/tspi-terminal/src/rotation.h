#pragma once
#include "lvgl.h"

enum { PANEL_W=480, PANEL_H=800 };
typedef struct {
    bool swap;
    int x0, y0, x1, y1; /* native input endpoints, after axis swap */
} touch_axes_t;

int rotation_angle(void);
touch_axes_t rotation_axes(int degrees);
void rotation_init(lv_display_t *display, lv_indev_t *pointer, const char *directory);
void rotation_set(int degrees);
int rotation_load(const char *directory);
bool rotation_save(void);
void rotation_blit(uint8_t *fb, size_t stride, const lv_area_t *a,
                   const uint8_t *pixels, int bytes, int degrees);
