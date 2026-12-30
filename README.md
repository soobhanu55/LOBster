# Limit Order Book & Market-Making Simulator

[![Tests](https://github.com/soobhanu55/LOBster/actions/workflows/tests.yml/badge.svg)](https://github.com/soobhanu55/LOBster/actions/workflows/tests.yml)

A price-time-priority limit order book, a simplified inventory-aware market maker, and an execution simulator that drives synthetic order flow against them, written in C++20. Python and pandas were deliberately left out of the core: the point of this project is to demonstrate the language, tooling, and performance discipline that a Python-only quant portfolio doesn't cover.

## Demo

A Streamlit dashboard visualizes the output of a real `lob_demo.exe` run — mid price vs. market-maker quotes, inventory over time, realized vs. mark-to-market P&L, and the latency benchmark table. Every number is loaded straight from `simulation_results.csv`, written by the C++ binary itself; nothing here is mocked for the UI.

![Dashboard walkthrough](docs/demo_ui.gif)

```bash
./build/lob_demo.exe          # writes simulation_results.csv
pip install -r requirements-dashboard.txt
streamlit run app.py           # launches the dashboard at localhost:8501
```

A terminal-only recording of the real build — tests, demo run, and benchmarks — is also available for reference:

![Terminal recording of tests, demo, and benchmarks running end to end](docs/demo.gif)

## What's actually here

- **Order book** (`include/lob/order_book.hpp`, `src/order_book.cpp`): price-time-priority matching for limit and market orders, O(1) cancel via an order-id index, integer tick pricing (not floating point — see below), best bid/ask, spread, mid-price, microprice, depth, volume imbalance, and VWAP.
- **Market maker** (`include/lob/market_maker.hpp`, `src/market_maker.cpp`): quotes around the book's microprice, skews the quoted midpoint based on current inventory (to mean-revert position rather than run an unbounded book), widens spread with recent volatility, and tracks realized/mark-to-market P&L with proper weighted-average-cost position accounting (including correct handling of a position flipping from long to short in one fill).
- **Execution simulator** (`include/lob/execution_simulator.hpp`, `src/execution_simulator.cpp`): a reference price random-walks each step; a market-order aggressor arrives with some probability and is biased toward the side that's adversely selecting the market maker (i.e. informed-ish flow), a simplified but genuine adverse-selection setup.
- **29 unit tests** (GoogleTest, fetched via CMake `FetchContent`): matching logic, FIFO priority within a price level, cancel/modify semantics, microprice weighting, VWAP, and market-maker P&L accounting including the long→short flip case.
- **Benchmarks**: both a Google Benchmark target and a dependency-free `std::chrono`-based harness (see below for why both exist).

## Why integer ticks, not `double`, for price

Prices are stored as `int64_t` ticks (`include/lob/types.hpp`), converted to a display price only at the edge. A `double` mid-price accumulates rounding error across millions of updates and can eventually produce a bid that's numerically greater than the ask it should sit below — a real bug class in naive order book implementations. Ticks avoid it entirely.

## Building and running

```bash
cmake -S . -B build -G "MinGW Makefiles" -DCMAKE_BUILD_TYPE=Release
cmake --build build -j 4

./build/lob_tests.exe            # 29 unit tests
./build/lob_demo.exe             # runs a 5000-step simulation, writes simulation_results.csv
./build/lob_custom_bench.exe     # latency/throughput benchmarks
```

## Test results

```
[==========] 29 tests from 2 test suites ran.
[  PASSED  ] 29 tests.
```

Two real bugs were caught by these tests before this ever compiled cleanly, not after:

1. **A position-flip P&L bug.** The original `on_fill` logic reset the average entry price by comparing the *new* inventory's sign to the incoming fill's sign — which is true by construction whenever a flip happens, so the check could never actually fire. A dedicated flip test (long 10 @ 100, then sell 15 @ 110 → closes the long and opens a 5-unit short) caught it: the fix compares against the position's *original* sign captured before the fill is applied.
2. **A self-crossing test fixture bug.** A test helper that built a book with `bid == ask` to get a clean microprice value would, in a real order book, immediately match those two orders against each other rather than leave them resting — the test was silently checking an empty book. Fixed by using non-crossing prices with matching quantities on each side instead.

## Benchmark results

Google Benchmark is wired into the CMake build and compiles cleanly, but its own internal startup is unstable on this specific MinGW/UCRT toolchain (see the `ofstream` note below — the same root cause). Rather than paper over that with a third-party library issue, `benchmarks/custom_bench.cpp` is a small dependency-free harness using `std::chrono` directly, verified reliable across repeated runs:

```
add_non_crossing_limit_order             n=100000  mean=    97.7ns  p50=100.0ns  p95=200.0ns  p99=300.0ns
cancel_order                             n=100000  mean=    66.8ns  p50=100.0ns  p95=100.0ns  p99=100.0ns
best_bid_ask (1000-level book)           n=1000000 mean=    28.1ns  p50=  0.0ns  p95=100.0ns  p99=100.0ns
market_order_walking_5_levels            n=50000   mean=   462.9ns  p50=500.0ns  p95=500.0ns  p99=600.0ns
mixed_workload_throughput                500000 ops in 4.566s  =>  109,499 ops/sec
```

## An honest debugging story: the `std::ofstream` crash

`lob_demo` intermittently segfaulted after a full 5000-step simulation completed successfully — but only in Release builds (`-O2`), never in Debug, and the crash produced no output at all despite the program logically finishing. That combination (optimization-dependent, silent, after otherwise-correct execution) usually means heap corruption manifesting somewhere unrelated to its actual cause. Bisection process:

1. Confirmed the crash was deterministic-per-binary but **not** deterministic across separate process launches of the *same* binary — a strong signal of a memory-layout-dependent bug, not a logic bug.
2. Added `stderr`-flushed checkpoints (bypassing buffered `stdout`, which loses its contents on a hard crash) and narrowed the crash to construction of a single `std::ofstream`.
3. Ruled out generic heap corruption: 10,000 unrelated heap allocations (`std::string`/`std::vector`) immediately after the same simulation run never crashed, across 10 runs.
4. Ruled out file I/O generally: replacing the write with plain C `fopen`/`fprintf`/`fclose` succeeded reliably across 10 runs in the exact same position.
5. Conclusion: the instability is specific to `std::ofstream` construction on this MinGW/libstdc++/UCRT combination, not a bug in this project's matching or simulation logic (which ran correctly in every single trial, instrumented or not).

The fix in `src/main.cpp` uses the C stdio API instead of `std::ofstream`, verified reliable across repeated runs. This is documented in the source rather than silently swapped, since a future reader deserves to know *why*.

## Simulation results

A 5000-step run against the default config (base half-spread 5 ticks, inventory skew 0.02 ticks/unit, volatility multiplier 1.5, max inventory 1000):

```
Final mid price:        98.8804
Final inventory:        370
Final realized P&L:     -352.9583
Final mark-to-mkt P&L:  -451.4423
```

The market maker ends up carrying a sizeable long inventory (370) and a negative mark-to-market P&L in this run. That's an honest result from a simplified heuristic quoting model (inventory skew + volatility widening) against biased, adversarial synthetic flow, not a tuned strategy — the simulator's job here is to be a correct, instrumented test bed for a market-making model, not to demonstrate a profitable one. `simulation_results.csv` has the full step-by-step trace.

## Stack

C++20, CMake (`FetchContent` for GoogleTest/Google Benchmark, no manual dependency installation required beyond a compiler and CMake), MinGW-w64 GCC 16 on Windows. GoogleTest for unit tests, a custom `std::chrono` harness for benchmarks (see above for why alongside Google Benchmark).
