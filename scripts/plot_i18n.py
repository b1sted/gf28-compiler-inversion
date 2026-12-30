#!/usr/bin/env python3
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Localised text catalogue for generated benchmark figures."""

TEXTS = {
    "en": {
        "algo_naive": "Naive bitwise",
        "algo_peasant": "Russian peasant",
        "algo_peasant_branchless": "Russian peasant (branchless)",
        "algo_lookup": "Log table",
        "xlabel_opt": "GCC optimization level",
        "ylabel_throughput": "Throughput, Mops/s",
        "xlabel_ops": "Number of multiplications per sample, $N$",
        "o2_peasant": "Russian peasant (-O2)",
    },
    "ru": {
        "algo_naive": "Наивный битовый",
        "algo_peasant": "Русский крестьянин",
        "algo_peasant_branchless": "Крестьянин (branchless)",
        "algo_lookup": "Таблица логарифмов",
        "xlabel_opt": "Уровень оптимизации компилятора GCC",
        "ylabel_throughput": "Пропускная способность, млн оп./с",
        "xlabel_ops": "Количество операций умножения в выборке, $N$",
        "o2_peasant": "Русский крестьянин (-O2)",
    },
}

