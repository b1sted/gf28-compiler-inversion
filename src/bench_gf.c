/* SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0 */

#define _POSIX_C_SOURCE 200809L

#include <inttypes.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define GF_AES_POLY 0x011BU
#define BENCH_RUNS 15
#define BENCH_POOL_CAPACITY 1000000U
#define BENCH_BATCH_COUNT 4

typedef struct {
    uint8_t a;
    uint8_t b;
} bench_pair_t;

typedef enum {
    BENCH_ALGO_NAIVE,
    BENCH_ALGO_PEASANT,
    BENCH_ALGO_PEASANT_BRANCHLESS,
    BENCH_ALGO_LOOKUP,
    BENCH_ALGO_COUNT
} bench_algo_t;

static uint8_t s_exp_table[512] = {0};
static uint8_t s_log_table[256] = {0};
static volatile uint32_t s_bench_sink = 0;

static uint8_t gf_peasant(uint8_t a, uint8_t b)
{
    uint8_t p = 0;
    uint8_t cur_a = a;
    uint8_t cur_b = b;
    int i = 0;

    for (i = 0; i < 8; i++) {
        if ((cur_b & 0x01U) != 0U) {
            p ^= cur_a;
        }

        bool hi = (cur_a & 0x80U) != 0U;
        cur_a = (uint8_t)(cur_a << 1);
        if (hi) {
            cur_a ^= 0x1BU;
        }

        cur_b = (uint8_t)(cur_b >> 1);
    }

    return p;
}

static uint8_t gf_naive(uint8_t a, uint8_t b)
{
    uint16_t p = 0;
    uint16_t cur_a = (uint16_t)a;
    uint8_t cur_b = b;
    int i = 0;

    for (i = 0; i < 8; i++) {
        if ((cur_b & 0x01U) != 0U) {
            p ^= cur_a;
        }

        cur_a = (uint16_t)(cur_a << 1);
        cur_b = (uint8_t)(cur_b >> 1);
    }

    for (i = 14; i >= 8; i--) {
        if ((p & (uint16_t)(1U << i)) != 0U) {
            p ^= (uint16_t)(GF_AES_POLY << (i - 8));
        }
    }

    return (uint8_t)(p & 0xFFU);
}

/* Branchless constant-time реализация на битовых масках */
static uint8_t gf_peasant_branchless(uint8_t a, uint8_t b)
{
    uint8_t p = 0;
    uint8_t cur_a = a;
    uint8_t cur_b = b;
    int i = 0;

    for (i = 0; i < 8; i++) {
        uint8_t mask_b = (uint8_t)(0U - (uint8_t)(cur_b & 0x01U));
        p ^= (uint8_t)(cur_a & mask_b);

        uint8_t mask_hi = (uint8_t)(0U - (uint8_t)((cur_a >> 7) & 0x01U));
        cur_a = (uint8_t)((uint8_t)(cur_a << 1) ^ (uint8_t)(0x1BU & mask_hi));

        cur_b = (uint8_t)(cur_b >> 1);
    }

    return p;
}

static void gf_build_tables(void)
{
    uint8_t x = 1;
    int i = 0;

    for (i = 0; i < 255; i++) {
        s_exp_table[i] = x;
        s_exp_table[i + 255] = x;
        s_log_table[x] = (uint8_t)i;
        x = gf_peasant(x, 0x03U);
    }

    s_exp_table[510] = s_exp_table[0];
}

static inline uint8_t gf_lookup(uint8_t a, uint8_t b)
{
    if (a == 0U || b == 0U) {
        return 0U;
    }

    return s_exp_table[s_log_table[a] + s_log_table[b]];
}

/* Переносимый и быстрый PRNG (XorShift32) */
static inline uint32_t bench_prng_next(uint32_t *state)
{
    uint32_t x = *state;

    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    *state = x;

    return x;
}

static double bench_time_diff_ms(const struct timespec *start, const struct timespec *end)
{
    double sec = (double)(end->tv_sec - start->tv_sec);
    double nsec = (double)(end->tv_nsec - start->tv_nsec);

    return (sec * 1000.0) + (nsec / 1000000.0);
}

static int bench_compare_double(const void *a, const void *b)
{
    double da = *(const double *)a;
    double db = *(const double *)b;

    if (da < db) {
        return -1;
    }

    if (da > db) {
        return 1;
    }

    return 0;
}

static uint32_t bench_exec_naive(const bench_pair_t *pool, size_t pool_size, size_t count)
{
    uint32_t acc = 0;
    size_t passes = count / pool_size;
    size_t rem = count % pool_size;
    size_t p = 0;
    size_t i = 0;

    for (p = 0; p < passes; p++) {
        for (i = 0; i < pool_size; i++) {
            acc ^= gf_naive(pool[i].a, pool[i].b);
        }
    }

    for (i = 0; i < rem; i++) {
        acc ^= gf_naive(pool[i].a, pool[i].b);
    }

    return acc;
}

static uint32_t bench_exec_peasant(const bench_pair_t *pool, size_t pool_size, size_t count)
{
    uint32_t acc = 0;
    size_t passes = count / pool_size;
    size_t rem = count % pool_size;
    size_t p = 0;
    size_t i = 0;

    for (p = 0; p < passes; p++) {
        for (i = 0; i < pool_size; i++) {
            acc ^= gf_peasant(pool[i].a, pool[i].b);
        }
    }

    for (i = 0; i < rem; i++) {
        acc ^= gf_peasant(pool[i].a, pool[i].b);
    }

    return acc;
}

static uint32_t bench_exec_peasant_branchless(const bench_pair_t *pool, size_t pool_size,
                                              size_t count)
{
    uint32_t acc = 0;
    size_t passes = count / pool_size;
    size_t rem = count % pool_size;
    size_t p = 0;
    size_t i = 0;

    for (p = 0; p < passes; p++) {
        for (i = 0; i < pool_size; i++) {
            acc ^= gf_peasant_branchless(pool[i].a, pool[i].b);
        }
    }

    for (i = 0; i < rem; i++) {
        acc ^= gf_peasant_branchless(pool[i].a, pool[i].b);
    }

    return acc;
}

static uint32_t bench_exec_lookup(const bench_pair_t *pool, size_t pool_size, size_t count)
{
    uint32_t acc = 0;
    size_t passes = count / pool_size;
    size_t rem = count % pool_size;
    size_t p = 0;
    size_t i = 0;

    for (p = 0; p < passes; p++) {
        for (i = 0; i < pool_size; i++) {
            acc ^= gf_lookup(pool[i].a, pool[i].b);
        }
    }

    for (i = 0; i < rem; i++) {
        acc ^= gf_lookup(pool[i].a, pool[i].b);
    }

    return acc;
}

static uint32_t bench_dispatch(bench_algo_t algo, const bench_pair_t *pool, size_t pool_size,
                               size_t count)
{
    switch (algo) {
    case BENCH_ALGO_NAIVE:
        return bench_exec_naive(pool, pool_size, count);
    case BENCH_ALGO_PEASANT:
        return bench_exec_peasant(pool, pool_size, count);
    case BENCH_ALGO_PEASANT_BRANCHLESS:
        return bench_exec_peasant_branchless(pool, pool_size, count);
    case BENCH_ALGO_LOOKUP:
        return bench_exec_lookup(pool, pool_size, count);
    case BENCH_ALGO_COUNT:
    default:
        break;
    }
    return 0;
}

static const char *bench_algo_name(bench_algo_t algo)
{
    switch (algo) {
    case BENCH_ALGO_NAIVE:
        return "Наивный битовый";
    case BENCH_ALGO_PEASANT:
        return "Русский крестьянин";
    case BENCH_ALGO_PEASANT_BRANCHLESS:
        return "Крестьянин (branchless)";
    case BENCH_ALGO_LOOKUP:
        return "Таблица логарифмов";
    case BENCH_ALGO_COUNT:
    default:
        break;
    }
    return "Неизвестный";
}

int main(void)
{
    const size_t batch_sizes[BENCH_BATCH_COUNT] = {10000U, 100000U, 1000000U, 10000000U};
    bench_pair_t *pool = NULL;
    FILE *csv_file = NULL;
    uint32_t prng_state = 2463534242U;
    size_t i = 0;
    int exit_code = EXIT_FAILURE;

    gf_build_tables();

    pool = malloc(sizeof(bench_pair_t) * BENCH_POOL_CAPACITY);
    if (pool == NULL) {
        fprintf(stderr, "[ERROR] Не удалось выделить память под пул данных\n");
        goto cleanup;
    }

    for (i = 0; i < BENCH_POOL_CAPACITY; i++) {
        uint32_t r = bench_prng_next(&prng_state);
        pool[i].a = (uint8_t)(r & 0xFFU);
        pool[i].b = (uint8_t)((r >> 8) & 0xFFU);
    }

    csv_file = fopen("results.csv", "w");
    if (csv_file == NULL) {
        fprintf(stderr, "[ERROR] Не удалось открыть results.csv для записи\n");
        goto cleanup;
    }

    fprintf(csv_file, "algorithm,batch_size,median_ms,throughput_Mops\n");
    printf("Запуск бенчмарка умножения в GF(2^8) (C99 ISO)...\n");

    for (int algo_idx = 0; algo_idx < (int)BENCH_ALGO_COUNT; algo_idx++) {
        bench_algo_t algo = (bench_algo_t)algo_idx;
        const char *name = bench_algo_name(algo);

        for (size_t b = 0; b < BENCH_BATCH_COUNT; b++) {
            size_t n = batch_sizes[b];
            double run_times[BENCH_RUNS] = {0.0};
            uint32_t local_dummy = 0;

            for (int r = 0; r < BENCH_RUNS; r++) {
                struct timespec ts_start = {0};
                struct timespec ts_end = {0};

                if (clock_gettime(CLOCK_MONOTONIC, &ts_start) != 0) {
                    fprintf(stderr, "[ERROR] Ошибка вызова clock_gettime\n");
                    goto cleanup;
                }

                local_dummy ^= bench_dispatch(algo, pool, BENCH_POOL_CAPACITY, n);

                if (clock_gettime(CLOCK_MONOTONIC, &ts_end) != 0) {
                    fprintf(stderr, "[ERROR] Ошибка вызова clock_gettime\n");
                    goto cleanup;
                }

                run_times[r] = bench_time_diff_ms(&ts_start, &ts_end);
            }
            s_bench_sink ^= local_dummy;

            qsort(run_times, BENCH_RUNS, sizeof(double), bench_compare_double);
            double median_ms = run_times[BENCH_RUNS / 2];
            double mops = ((double)n / (median_ms / 1000.0)) / 1000000.0;

            printf("%-26s | N=%-8zu | %9.3f ms | %8.2f Mops/s\n", name, n, median_ms, mops);
            fprintf(csv_file, "%s,%zu,%.5f,%.2f\n", name, n, median_ms, mops);
        }
    }

    printf("Результаты успешно сохранены в results.csv\n");
    printf("DCE guard sink value: %" PRIu32 "\n", s_bench_sink);
    exit_code = EXIT_SUCCESS;

cleanup:
    if (csv_file != NULL) {
        fclose(csv_file);
        csv_file = NULL;
    }

    if (pool != NULL) {
        free(pool);
        pool = NULL;
    }

    return exit_code;
}
