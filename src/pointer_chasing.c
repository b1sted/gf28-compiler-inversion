/* SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0 */

#ifndef _POSIX_C_SOURCE
#define _POSIX_C_SOURCE 200809L
#endif

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

#define LINE_SIZE 64U

typedef struct node {
    struct node *next;
    uint8_t pad[LINE_SIZE - sizeof(void *)];
} node_t;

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

    /* Алгоритм Саттоло: гарантирует ровно один цикл по всем n блокам */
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

    /* Прогрев */
    volatile node_t *p = &nodes[0];
    for (size_t i = 0; i < n * 2; i++) {
        p = p->next;
    }

    const size_t steps = 4000000U; /* кратно 16 */
    double t0 = now_ns();
    for (size_t i = 0; i < steps / 16U; i++) {
        p = p->next; p = p->next; p = p->next; p = p->next;
        p = p->next; p = p->next; p = p->next; p = p->next;
        p = p->next; p = p->next; p = p->next; p = p->next;
        p = p->next; p = p->next; p = p->next; p = p->next;
    }
    double t1 = now_ns();

    volatile const void *sink = p;
    (void)sink;

    printf("%6zu KB : %6.2f ns/load\n", bytes / 1024U, (t1 - t0) / (double)steps);
    free(raw);
}

int main(void)
{
    const size_t sizes[] = {
        4*1024, 8*1024, 16*1024, 24*1024, 32*1024,
        48*1024, 64*1024, 96*1024, 128*1024,
        192*1024, 256*1024, 512*1024, 1024*1024, 2048*1024
    };
    for (size_t i = 0; i < sizeof(sizes) / sizeof(sizes[0]); i++) {
        probe_size(sizes[i]);
    }
    return 0;
}
