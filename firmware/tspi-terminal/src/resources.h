#pragma once
#include <stdint.h>
#include <stdbool.h>

#define TEMP_UNAVAILABLE INT32_MIN

typedef struct {
    int cpu, gpu, gpu_mhz;  /* -1 for unavailable readings */
    int soc_mc, gpu_mc;    /* millidegrees Celsius, or TEMP_UNAVAILABLE */
    uint64_t ram_used, ram_total, disk_used, disk_total; /* bytes */
    int64_t rx, tx; /* bytes/s, -1 until two readings exist */
    uint64_t uptime;
} metrics_t;

/* Home keeps only counter baselines warm for the first dashboard frame. */
void resources_sample(metrics_t *out);
