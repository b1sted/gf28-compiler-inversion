# Multiplication in GF(2⁸): Compilers vs Tables

> Russian version: [README_RU.md](README_RU.md).

A cross-architecture study of multiplication in the finite field $GF(2^8)$: how four different
algorithms behave when compiled by GCC with `-O0`, `-O1`, `-O2`, and `-O3` on a low-end ARM
processor and on a modern x86_64 CPU.

**Detailed walkthrough with disassembly, microarchitectural explanations, and all tables:**

> [The Myth of Fast Lookup Tables: Optimizing GF(2⁸) Multiplication on ARM and x86](https://basted.dev/internals/gf28-compiler-inversion)

## Key results

- **ARM Cortex-A7** (Luckfox Pico Mini B): at `-O3`, the bitwise Russian peasant algorithm beats
  the log table by **17.5%** when working from DRAM ($N = 10^6$) and by almost **1.8×** inside
  the L1D cache ($N = 10^4$). The reason is GCC auto-vectorization for NEON (`vld2.8`, `vbsl`),
  while the table-based code remains scalar.
- **AMD Zen 4** (x86_64): `-O3` pushes the Russian peasant algorithm to **1783.61 Mops/s** at
  $N = 10^5$, but at $N = 10^6$ throughput drops to **238.62 Mops/s** — almost **5× slower**
  than at `-O2`. The culprit is not cache memory but the loss of auto-vectorization in the loop
  over full pool passes.
- **Constant-Time Branchless** at `-O0` on x86 turned out to be **3.3× faster** than the regular
  branching algorithm: the branch predictor cannot cope with random data, while the bit-mask
  version has no branches.

## Algorithms under test

All implementations are written in strict ISO C99 and multiply field elements modulo the AES
irreducible polynomial $P(x) = x^8 + x^4 + x^3 + x + 1$ (`0x11B`).

| Algorithm | Function | Idea |
| :--- | :--- | :--- |
| Naive bitwise | `gf_naive` | 15-bit product via shifts and XOR, then reduction modulo the polynomial |
| Russian peasant | `gf_peasant` | Step-by-step `xtime` with reduction by `0x1B`, branching via `if` |
| Russian peasant (branchless) | `gf_peasant_branchless` | The same, but conditions replaced by bit masks (constant-time) |
| Log table | `gf_lookup` | $a \cdot b = \operatorname{exp}[\operatorname{log}[a] + \operatorname{log}[b]]$ |

## Repository structure

```text
.
├── src/
│   ├── bench_gf.c              # main benchmark (C99, POSIX clock_gettime)
│   └── pointer_chasing.c       # memory-latency probe for cache-size checks
├── scripts/
│   ├── plot_benchmarks.py      # build plots from results/*.csv
│   ├── plot_i18n.py            # localized text for English/Russian plots
│   └── requirements.txt        # Python dependencies for plotting
├── results/                    # reference CSV results (x86_64 and ARM, -O0…-O3)
├── disassembly/                # objdump dumps for all optimization levels
├── plots/
│   ├── en/                     # English plots in PDF, EPS, SVG and PNG (600 DPI)
│   └── ru/                     # Russian plots in the same formats
├── Makefile
├── README.md
├── README_RU.md
├── LICENSE                     # PolyForm Noncommercial 1.0.0 (code)
└── LICENSE-CONTENT             # CC BY-NC 4.0 (texts, plots, results)
```

## Building and running

Requires GCC with C99 support, GNU Make, and a POSIX-compatible system (for `clock_gettime`).

### x86_64

```bash
make x86        # build/bench_x86_O0 … build/bench_x86_O3
make run-x86    # full run, CSVs are saved to results/
```

`make run-x86` creates `results/results_o{0,1,2,3}_x86.csv`. Note that these overwrite the
reference results stored in the repository.

### ARM (cross-compilation)

The default toolchain prefix is `arm-linux-gnueabihf-`. For the original Luckfox Pico Mini B
board (RV1103, uClibc), point the build at that toolchain:

```bash
make arm CROSS_COMPILE=/path/to/arm-rockchip830-linux-uclibcgnueabihf-
```

Binaries are copied to the board via `scp`:

```bash
make deploy-arm \
    CROSS_COMPILE=/path/to/arm-rockchip830-linux-uclibcgnueabihf- \
    LUCKFOX_IP=172.32.0.93
```

Running on the board itself (it is convenient to archive results by optimization level):

```bash
for opt in 0 1 2 3; do
    ./bench_arm_O$opt
    mv results.csv results_o${opt}_arm.csv
done
```

### Memory-latency probe

`pointer_chasing.c` builds a linked list of 64-byte blocks in random order (Sattolo's algorithm)
and measures random-read latency for different buffer sizes. The program adapts to the
architecture via compiler macros:

- **x86_64** — a series from 4 KiB to 64 MiB to cross L1D, L2, and L3 boundaries and reach DRAM
  latency;
- **ARM** — the original series from 4 KiB to 2 MiB, covering the Cortex-A7 L1D (32 KiB) and L2
  (128 KiB).

The first output line shows the selected profile.

```bash
make pointer-chasing
taskset -c 0 ./build/pointer_chasing_x86
```

`taskset` pins the process to a single core: otherwise migration between cores and frequency
scaling add noise. For the ARM board, the utility is cross-compiled and copied together with the
benchmarks:

```bash
make pointer-chasing-arm CROSS_COMPILE=/path/to/arm-rockchip830-linux-uclibcgnueabihf-
./pointer_chasing_arm   # on the board itself, after make deploy-arm
```

### Disassembly

```bash
make disasm-x86
make disasm-arm CROSS_COMPILE=/path/to/arm-rockchip830-linux-uclibcgnueabihf-
```

Dumps are written to `disassembly/` and match the files referenced by the article.

### Plots

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r scripts/requirements.txt
python3 scripts/plot_benchmarks.py
```

The script reads `results/results_o*_{x86,arm}.csv` and saves three figures in four formats —
PDF, EPS, SVG, and 600 DPI PNG — for both languages. By default they go to `plots/en/` and
`plots/ru/`; use `--lang en|ru|both` and `--out-dir DIR` to select a language or output root.

## Methodology

- Each algorithm is called for $N \in \{10^4, 10^5, 10^6, 10^7\}$ operations; 15 independent runs
  are performed and the median is recorded.
- Input byte pairs are generated by a portable XorShift32 with a fixed seed, so the data is
  bit-identical on ARM and x86.
- The pool of 1,000,000 pairs (`BENCH_POOL_CAPACITY`) is allocated once; for $N > 10^6$ it is
  read cyclically. The limit is due to the Luckfox's 64 MiB of RAM.
- To prevent the compiler from eliminating calculations as dead code, results are accumulated in
  XOR accumulators and published through the `volatile` sink `s_bench_sink`.
- x86_64 is built with the baseline profile (SSE2, without `-march=native`); ARM is built with
  `-mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard`.
- All builds use `-std=c99 -pedantic -Wall -Wextra -Werror`.

Reference results were obtained on:

| Platform | Device | Compiler |
| :--- | :--- | :--- |
| x86_64 | AMD Ryzen 7 7840H (Zen 4), Lenovo ThinkBook 14 G5+ APO | GCC 16.2.1 |
| ARM | Luckfox Pico Mini B, Cortex-A7 @ 1.104 GHz | GCC 8.3.0 (crosstool-NG 1.24.0) |

Absolute values depend on the specific hardware, compiler version, and system settings; the
valuable part is relative comparisons within one platform.

## Licenses

- **Code** (`src/`, `Makefile`, `scripts/`) — [PolyForm Noncommercial 1.0.0](LICENSE).
  SPDX: `PolyForm-Noncommercial-1.0.0`.
- **Content** (README, plots, results tables, disassembly dumps) — [CC BY-NC 4.0](LICENSE-CONTENT).
  SPDX: `CC-BY-NC-4.0`.

Commercial use without a separate permission from the author is not allowed.

Author: **Nikita Mandrykin** · [basted.dev](https://basted.dev)
