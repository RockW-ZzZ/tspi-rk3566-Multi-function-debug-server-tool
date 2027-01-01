#pragma once
#include <stdbool.h>

#define LANGUAGE_PATH "/run/tspi-panel/language"
bool english(void);
void language_set(bool en);
bool language_load(const char *path);
bool language_save(const char *path);
const char *tr(const char *s);
