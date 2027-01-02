#pragma once
#include "lvgl.h"
#if LVGL_VERSION_MAJOR != 9 || LVGL_VERSION_MINOR != 0
#error LVGL 9.0 required
#endif
enum page { HOME, UART, NET, FLASH, SSH, SERVER, PROTOCOL, FILES, SETTINGS, STORAGE, CELL, CONFIRM, OTG, OTG_STOP, ERASE, LOGS, UPDATE, SHARE, HEX_SEND, ROTATION, RESOURCES, LANGUAGE, BACKUP, RESTORE, ISP, ISP_CONFIRM, PROBE, SPEED, TARGET_EDIT, WIFI, WIFI_ENTRY, MESH, MESH_CONFIRM, HID_PAD, HID_KEYS, BROWSER, B_HISTORY, B_ERASE, MB_EDIT, MB_CONFIRM, MB_RESULT, VIEWER, AI, AI_CHAT, AI_BALANCE, AI_MODELS, COUNT };
typedef struct {int x,y,w,h,next;lv_obj_t *obj;} hit_t;
extern hit_t hit[80];
extern int hits;
enum { THEME_COUNT=3 };
void ui_render_theme(int id);
void draw_page(int id);
bool ui_scroll(int direction);
void update_ui(void);
int ui_pending(void);
int ui_preview_due(bool released);
bool ui_due(uint32_t elapsed,bool released);
void ui_set_touch(lv_indev_t *dev);
void ui_start(const char *language_path);
uint64_t ui_token(void);
bool ui_mask(int x, int y);
