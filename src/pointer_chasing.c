/* SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0 */

#ifndef _POSIX_C_SOURCE
#define _POSIX_C_SOURCE 200809L
#endif

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

#define LINE_SIZE 64U
#define STEPS     4000000U /* steps per size, a multiple of 16 */

typedef struct node {
    struct node *next;
    uint8_t pad[LINE_SIZE - sizeof(void *)];
} node_t;

/*
 * The working-set size series depends on the architecture.
 *
 * Cortex-A7 (Luckfox Pico Mini B) has 32 KiB L1D and 128 KiB L2, so the
 * original 4 KiB ... 2 MiB range is enough to observe both boundaries.
 * x86_64 caches are an order of magnitude larger (L2 is hundreds of KiB,
 * L3 is several or tens of MiB), and a series up to 2 MiB hits a plateau
 * already in L2. Therefore the x86_64 series is extended to 64 MiB: it
 * exposes L1, L2, L3, and the transition to DRAM latency.
 */
#if defined(__x86_64__) || defined(__amd64__) || defined(__i386__)
#define MEM_PROFILE "x86_64"
static const size_t g_sizes[] = {
    4*1024, 8*1024, 16*1024, 24*1024, 32*1024, 48*1024,
    64*1024, 96*1024, 128*1024, 192*1024, 256*1024, 384*1024,
    512*1024, 768*1024,
    1*1024*1024, 2*1024*1024, 3*1024*1024, 4*1024*1024,
    6*1024*1024, 8*1024*1024, 12*1024*1024, 16*1024*1024,
    24*1024*1024, 32*1024*1024, 48*1024*1024, 64*1024*1024
};
#else
#define MEM_PROFILE "arm"
static const size_t g_sizes[] = {
    4*1024, 8*1024, 16*1024, 24*1024, 32*1024,
    48*1024, 64*1024, 96*1024, 128*1024,
    192*1024, 256*1024, 512*1024, 1024*1024, 2048*1024
};
#endif

static uint32_t xorshift32(uint32_t *state)
{
    uint32_t x = *state;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    *state = x;
    return x;
}

static double now_ns(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec * 1e9 + (double)ts.tv_nsec;
}

static void probe_size(size_t bytes)
{
    size_t n = bytes / sizeof(node_t);
    void *raw = malloc(bytes + LINE_SIZE);
    if (!raw) return;

    uintptr_t addr = ((uintptr_t)raw + LINE_SIZE - 1) & ~(uintptr_t)(LINE_SIZE - 1);
    node_t *nodes = (node_t *)addr;

    size_t *perm = malloc(n * sizeof(size_t));
    if (!perm) { free(raw); return; }

    for (size_t i = 0; i < n; i++) perm[i] = i;

    /* Sattolo's algorithm: guarantees exactly one cycle over all n blocks */
    uint32_t rng = 0x12345678U;
    for (size_t i = n - 1; i > 0; i--) {
        size_t j = xorshift32(&rng) % i;
        size_t tmp = perm[i];
        perm[i] = perm[j];
        perm[j] = tmp;
    }
    for (size_t i = 0; i < n; i++) {
        nodes[i].next = &nodes[perm[i]];
    }
    free(perm);

    /* Warm-up */
    volatile node_t *p = &nodes[0];
    for (size_t i = 0; i < n * 2; i++) {
        p = p->next;
    }

    double t0 = now_ns();
    for (size_t i = 0; i < STEPS / 16U; i++) {
        p = p->next; p = p->next; p = p->next; p = p->next;
        p = p->next; p = p->next; p = p->next; p = p->next;
        p = p->next; p = p->next; p = p->next; p = p->next;
        p = p->next; p = p->next; p = p->next; p = p->next;
    }
    double t1 = now_ns();

    volatile const void *sink = p;
    (void)sink;

    printf("%6zu KB : %6.2f ns/load\n", bytes / 1024U, (t1 - t0) / (double)STEPS);
    free(raw);
}

int main(void)
{
    printf("# pointer chasing: %s profile, node = %zu B, %u steps per size\n",
           MEM_PROFILE, sizeof(node_t), (unsigned)STEPS);
    for (size_t i = 0; i < sizeof(g_sizes) / sizeof(g_sizes[0]); i++) {
        probe_size(g_sizes[i]);
    }
    return 0;
}
