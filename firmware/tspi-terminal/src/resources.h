#pragma once
#include <stdint.h>
#include <stdbool.h>

typedef struct {
    int cpu, gpu, cpu_temp, gpu_mhz;  /* -1 for unavailable readings */
    uint64_t ram_used, ram_total, disk_used, disk_total; /* bytes */
    int64_t rx, tx; /* bytes/s, -1 until two readings exist */
    uint64_t uptime;
} metrics_t;

/* Home keeps only counter baselines warm for the first dashboard frame. */
void resources_sample(metrics_t *out);
