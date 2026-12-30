# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

# Compilers and utilities
CC             ?= gcc
CROSS_COMPILE  ?= arm-linux-gnueabihf-
ARM_CC         := $(CROSS_COMPILE)gcc
OBJDUMP        ?= objdump
ARM_OBJDUMP    := $(CROSS_COMPILE)objdump

# Luckfox Pico Mini settings (for semi-automatic deployment via scp)
LUCKFOX_IP     ?= 172.32.0.93
LUCKFOX_USER   ?= root
LUCKFOX_DIR    ?= /root

# Directories
SRC_DIR        := src
BUILD_DIR      := build
RESULTS_DIR    := results
DISASM_DIR     := disassembly

BENCH_SRC      := $(SRC_DIR)/bench_gf.c
POINTER_SRC    := $(SRC_DIR)/pointer_chasing.c

# Strict C99 standard flags according to the style guide
CFLAGS_COMMON  := -std=c99 -pedantic -Wall -Wextra -Werror -D_POSIX_C_SOURCE=200809L

# Architectural flags for Cortex-A7 (RV1103 on Luckfox Pico)
ARM_ARCH_FLAGS := -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard

# Optimization levels
OPT_LEVELS     := 0 1 2 3

# Binary lists
X86_BINS       := $(foreach opt,$(OPT_LEVELS),$(BUILD_DIR)/bench_x86_O$(opt))
ARM_BINS       := $(foreach opt,$(OPT_LEVELS),$(BUILD_DIR)/bench_arm_O$(opt))
POINTER_X86_BIN := $(BUILD_DIR)/pointer_chasing_x86
POINTER_ARM_BIN := $(BUILD_DIR)/pointer_chasing_arm

.PHONY: all x86 arm pointer-chasing pointer-chasing-x86 pointer-chasing-arm \
        run-x86 deploy-arm disasm-x86 disasm-arm clean help

all: x86

help:
	@echo "Available targets:"
	@echo "  make x86                 - Build the x86_64 benchmark (-O0, -O1, -O2, -O3)"
	@echo "  make arm                 - Build the ARM Cortex-A7 benchmark"
	@echo "  make pointer-chasing     - Build the x86_64 memory-latency probe"
	@echo "  make pointer-chasing-arm - Build the ARM memory-latency probe"
	@echo "  make run-x86             - Run all x86_64 benchmark builds"
	@echo "  make deploy-arm          - Copy ARM binaries to the board via scp"
	@echo "  make disasm-x86          - Generate disassembly dumps for x86_64"
	@echo "  make disasm-arm          - Generate disassembly dumps for ARM"
	@echo "  make clean               - Remove build binaries and temporary files"
	@echo ""
	@echo "Variables: CROSS_COMPILE (default: $(CROSS_COMPILE)),"
	@echo "           LUCKFOX_IP, LUCKFOX_USER, LUCKFOX_DIR."

# -----------------------------------------------------------------------------
# x86_64 build
# -----------------------------------------------------------------------------
x86: $(X86_BINS)

$(BUILD_DIR)/bench_x86_O%: $(BENCH_SRC) | $(BUILD_DIR)
	@echo "[CC x86]  -O$* -> $@"
	$(CC) $(CFLAGS_COMMON) -O$* $< -o $@

# -----------------------------------------------------------------------------
# ARM Cortex-A7 cross-compilation (Luckfox)
# -----------------------------------------------------------------------------
arm: $(ARM_BINS)

$(BUILD_DIR)/bench_arm_O%: $(BENCH_SRC) | $(BUILD_DIR)
	@echo "[CROSS CC ARM] -O$* -> $@"
	$(ARM_CC) $(CFLAGS_COMMON) $(ARM_ARCH_FLAGS) -O$* $< -o $@

# -----------------------------------------------------------------------------
# Memory-latency probe (pointer chasing)
#
# Working-set sizes are selected in the source via architecture macros:
# x86_64 goes up to 64 MiB (L1/L2/L3/DRAM), ARM uses the original series up to 2 MiB.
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
# Automated benchmark run on the host (x86_64)
# -----------------------------------------------------------------------------
run-x86: x86 | $(RESULTS_DIR)
	@echo "=== Running the full x86_64 benchmark suite ==="
	@for opt in $(OPT_LEVELS); do \
		echo "\n------------------------------------------------------------"; \
		echo ">>> Running: bench_x86_O$$opt"; \
		echo "------------------------------------------------------------"; \
		./$(BUILD_DIR)/bench_x86_O$$opt; \
		if [ -f results.csv ]; then \
			mv results.csv $(RESULTS_DIR)/results_o$${opt}_x86.csv; \
			echo "[OK] Saved to $(RESULTS_DIR)/results_o$${opt}_x86.csv"; \
		fi \
	done
	@echo "\n=== All x86_64 runs completed successfully. Results are in $(RESULTS_DIR)/ ==="

# -----------------------------------------------------------------------------
# Semi-automatic binary deployment to Luckfox
# -----------------------------------------------------------------------------
deploy-arm: arm pointer-chasing-arm
	@echo "Copying binaries to Luckfox Pico ($(LUCKFOX_USER)@$(LUCKFOX_IP):$(LUCKFOX_DIR))..."
	scp $(ARM_BINS) $(POINTER_ARM_BIN) $(LUCKFOX_USER)@$(LUCKFOX_IP):$(LUCKFOX_DIR)/
	@echo "[OK] Binaries copied. Use ssh to run them on the board."

# -----------------------------------------------------------------------------
# Disassembly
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
# Utility targets
# -----------------------------------------------------------------------------
$(BUILD_DIR) $(RESULTS_DIR) $(DISASM_DIR):
	mkdir -p $@

clean:
	rm -rf $(BUILD_DIR) results.csv
	@echo "[OK] Build directory cleaned."
