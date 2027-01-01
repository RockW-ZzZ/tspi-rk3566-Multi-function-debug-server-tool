#ifndef LV_CONF_H
#define LV_CONF_H
#include <stdint.h>
#define LV_COLOR_DEPTH 32
#define LV_MEM_SIZE (1536U*1024U)
#define LV_USE_STDLIB_MALLOC LV_STDLIB_CLIB
#define LV_USE_LOG 1
#define LV_LOG_PRINTF 1
#define LV_USE_THEME_DEFAULT 0
#define LV_BUILD_EXAMPLES 0
#define LV_BUILD_DEMOS 0
#define LV_USE_DRAW_SW 1
#define LV_DRAW_SW_COMPLEX 1
#define LV_USE_LABEL 1
#define LV_FONT_SIMSUN_16_CJK 1
#define LV_USE_IMAGE 1
#define LV_USE_QRCODE 1
#define LV_USE_FONT_COMPRESSED 0
#define LV_FONT_FMT_TXT_LARGE 1
#ifdef __linux__
#define LV_USE_LINUX_FBDEV 1
#define LV_USE_EVDEV 1
#endif
#endif
