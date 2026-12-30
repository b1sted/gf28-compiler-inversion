# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

# Компиляторы и утилиты
CC             ?= gcc
CROSS_COMPILE  ?= arm-linux-gnueabihf-
ARM_CC         := $(CROSS_COMPILE)gcc
OBJDUMP        ?= objdump
ARM_OBJDUMP    := $(CROSS_COMPILE)objdump

# Настройки Luckfox Pico Mini (для полуавтоматического деплоя через scp)
LUCKFOX_IP     ?= 172.32.0.93
LUCKFOX_USER   ?= root
LUCKFOX_DIR    ?= /root

# Директории
SRC_DIR        := src
BUILD_DIR      := build
RESULTS_DIR    := results
DISASM_DIR     := disassembly

BENCH_SRC      := $(SRC_DIR)/bench_gf.c
POINTER_SRC    := $(SRC_DIR)/pointer_chasing.c

# Флаги строгого стандарта C99 согласно Style Guide
CFLAGS_COMMON  := -std=c99 -pedantic -Wall -Wextra -Werror -D_POSIX_C_SOURCE=200809L

# Архитектурные флаги для Cortex-A7 (RV1103 на Luckfox Pico)
ARM_ARCH_FLAGS := -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard

# Уровни оптимизации
OPT_LEVELS     := 0 1 2 3

# Списки бинарников
X86_BINS       := $(foreach opt,$(OPT_LEVELS),$(BUILD_DIR)/bench_x86_O$(opt))
ARM_BINS       := $(foreach opt,$(OPT_LEVELS),$(BUILD_DIR)/bench_arm_O$(opt))
POINTER_X86_BIN := $(BUILD_DIR)/pointer_chasing_x86
POINTER_ARM_BIN := $(BUILD_DIR)/pointer_chasing_arm

.PHONY: all x86 arm pointer-chasing pointer-chasing-x86 pointer-chasing-arm \
        run-x86 deploy-arm disasm-x86 disasm-arm clean help

all: x86

help:
	@echo "Доступные цели:"
	@echo "  make x86                 - Скомпилировать бенчмарк для x86_64 (-O0, -O1, -O2, -O3)"
	@echo "  make arm                 - Скомпилировать бенчмарк для ARM Cortex-A7"
	@echo "  make pointer-chasing     - Собрать утилиту замера латентности памяти для x86_64"
	@echo "  make pointer-chasing-arm - Собрать утилиту замера латентности для ARM"
	@echo "  make run-x86             - Запустить бенчмарк всех версий на x86_64"
	@echo "  make deploy-arm          - Скопировать ARM-бинарники на плату через scp"
	@echo "  make disasm-x86          - Сгенерировать дампы дизассемблера для x86_64"
	@echo "  make disasm-arm          - Сгенерировать дампы дизассемблера для ARM"
	@echo "  make clean               - Удалить скомпилированные бинарники и временные файлы"
	@echo ""
	@echo "Переменные: CROSS_COMPILE (по умолчанию $(CROSS_COMPILE)),"
	@echo "           LUCKFOX_IP, LUCKFOX_USER, LUCKFOX_DIR."

# -----------------------------------------------------------------------------
# Сборка под x86_64
# -----------------------------------------------------------------------------
x86: $(X86_BINS)

$(BUILD_DIR)/bench_x86_O%: $(BENCH_SRC) | $(BUILD_DIR)
	@echo "[CC x86]  -O$* -> $@"
	$(CC) $(CFLAGS_COMMON) -O$* $< -o $@

# -----------------------------------------------------------------------------
# Кросс-компиляция под ARM Cortex-A7 (Luckfox)
# -----------------------------------------------------------------------------
arm: $(ARM_BINS)

$(BUILD_DIR)/bench_arm_O%: $(BENCH_SRC) | $(BUILD_DIR)
	@echo "[CROSS CC ARM] -O$* -> $@"
	$(ARM_CC) $(CFLAGS_COMMON) $(ARM_ARCH_FLAGS) -O$* $< -o $@

# -----------------------------------------------------------------------------
# Утилита замера латентности памяти (pointer chasing)
#
# Размеры рабочего набора выбираются в исходнике по макросам архитектуры:
# для x86_64 — до 64 МБ (L1/L2/L3/DRAM), для ARM — исходный ряд до 2 МБ.
# -----------------------------------------------------------------------------
pointer-chasing: pointer-chasing-x86

pointer-chasing-x86: $(POINTER_X86_BIN)

$(POINTER_X86_BIN): $(POINTER_SRC) | $(BUILD_DIR)
	@echo "[CC x86]  $< -> $@"
	$(CC) $(CFLAGS_COMMON) -O2 $< -o $@

pointer-chasing-arm: $(POINTER_ARM_BIN)

$(POINTER_ARM_BIN): $(POINTER_SRC) | $(BUILD_DIR)
	@echo "[CROSS CC ARM] $< -> $@"
	$(ARM_CC) $(CFLAGS_COMMON) $(ARM_ARCH_FLAGS) -O2 $< -o $@

# -----------------------------------------------------------------------------
# Автоматический запуск тестов на хосте (x86_64)
# -----------------------------------------------------------------------------
run-x86: x86 | $(RESULTS_DIR)
	@echo "=== Запуск полного цикла тестов на x86_64 ==="
	@for opt in $(OPT_LEVELS); do \
		echo "\n------------------------------------------------------------"; \
		echo ">>> Запуск: bench_x86_O$$opt"; \
		echo "------------------------------------------------------------"; \
		./$(BUILD_DIR)/bench_x86_O$$opt; \
		if [ -f results.csv ]; then \
			mv results.csv $(RESULTS_DIR)/results_o$${opt}_x86.csv; \
			echo "[OK] Сохранено в $(RESULTS_DIR)/results_o$${opt}_x86.csv"; \
		fi \
	done
	@echo "\n=== Все тесты x86_64 успешно выполнены. Результаты в $(RESULTS_DIR)/ ==="

# -----------------------------------------------------------------------------
# Полуавтоматический перенос бинарников на Luckfox
# -----------------------------------------------------------------------------
deploy-arm: arm pointer-chasing-arm
	@echo "Отправка бинарников на Luckfox Pico ($(LUCKFOX_USER)@$(LUCKFOX_IP):$(LUCKFOX_DIR))..."
	scp $(ARM_BINS) $(POINTER_ARM_BIN) $(LUCKFOX_USER)@$(LUCKFOX_IP):$(LUCKFOX_DIR)/
	@echo "[OK] Бинарники скопированы. Для запуска на плате используйте ssh."

# -----------------------------------------------------------------------------
# Дизассемблирование
# -----------------------------------------------------------------------------
disasm-x86: x86 | $(DISASM_DIR)
	@for opt in $(OPT_LEVELS); do \
		echo "[OBJDUMP x86] -O$$opt -> $(DISASM_DIR)/asm_x86_o$$opt.txt"; \
		$(OBJDUMP) -d -M intel $(BUILD_DIR)/bench_x86_O$$opt > $(DISASM_DIR)/asm_x86_o$$opt.txt; \
	done

disasm-arm: arm | $(DISASM_DIR)
	@for opt in $(OPT_LEVELS); do \
		echo "[OBJDUMP ARM] -O$$opt -> $(DISASM_DIR)/asm_arm_o$$opt.txt"; \
		$(ARM_OBJDUMP) -d $(BUILD_DIR)/bench_arm_O$$opt > $(DISASM_DIR)/asm_arm_o$$opt.txt; \
	done

# -----------------------------------------------------------------------------
# Служебные цели
# -----------------------------------------------------------------------------
$(BUILD_DIR) $(RESULTS_DIR) $(DISASM_DIR):
	mkdir -p $@

clean:
	rm -rf $(BUILD_DIR) results.csv
	@echo "[OK] Каталог сборки очищен."
