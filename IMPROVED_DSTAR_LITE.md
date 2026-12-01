# Improved D* Lite (branch `improved-dstar-lite`)

This branch adds an improved D* Lite next to the original. The original `src/dstar_lite.py` is unchanged.
Everything else in the system still works, and all the other algorithms are still compared.
For why this exists and what the thesis objectives now say, see `HANDOFF_OBJECTIVES.md`.

## What is added

| File | What it is |
|---|---|
| `src/dstar_lite_improved.py` | The improved D* Lite. It builds on the original `dstar_lite.py` |
| `src/benchmark.py` | Runs every algorithm on the same starts and closures, and prints the comparison |
| `tests/test_improved.py` | Checks that each claim about the improvement holds |
| `results/` | Benchmark output (CSV with every case, and the last printed run) |
| `run_benchmark.bat` | Runs the benchmark on Windows |

The improvement has three parts:

- **A, incremental neighbor update:** one comparison per road instead of rescanning every road.
  Koenig and Likhachev's optimized D* Lite already does this, so it is cited, not claimed.
- **C, lean first search:** before anything changes, D* Lite's repair branches can never run, so the first search skips them and computes each junction's guide once.
  It leaves exactly the same saved state as the original.
- **D, landmark guide:** the straight-line guess is replaced by a lower bound from real travel times to and from a few landmark junctions.
  These are computed once with all roads open. Closures only make trips longer, so the bound never overestimates.

Four D* Lite versions are compared: the original, + lean first search (A + C), + landmarks (D), and all three.

## Running

- **Page:** same as before (`run_windows.bat` or `bash run_mac.sh`), then open http://127.0.0.1:8000.
  The table shows all four D* Lite versions. Only the full version has a map line (thin black).
- **Benchmark:** double-click `run_benchmark.bat`, or run `python src/benchmark.py --repeats 5 --landmarks 2,4,8,16 --random 30`
  (on Mac: `.venv/bin/python src/benchmark.py`). It takes about 3 minutes.
- **Tests:** `python -m pytest tests -q`.

The number of landmarks is set by `LANDMARK_COUNT` in `src/config.py` (default 8).

## Results so far (demo data)

Median of 5 runs, 40 starting points per travel mode (10 demo points + 30 fixed random junctions), 8 landmarks.
"Repair" = the middle road of the route closes 3 times in a row, then every road reopens.

| Mode | | Original D* Lite | Improved D* Lite |
|---|---|---|---|
| Vehicle | First search | 84 junctions, 1.30 ms | 48 junctions, 0.37 ms |
| Vehicle | Repair | 78 junctions, 1.30 ms | 54 junctions, 0.71 ms |
| Walking | First search | 93 junctions, 2.04 ms | 36 junctions, 0.35 ms |
| Walking | Repair | 46 junctions, 1.21 ms | 31 junctions, 0.75 ms |

Every exact algorithm matched a full Dijkstra recomputation in every case (195/195 vehicle, 200/200 walking).
About 8 landmarks is the sweet spot: 16 doubles the setup time and memory without better repairs.
Full output: `results/last_run.txt`.

## Important

The starting points, destinations and speeds are **demo data**.
Benchmark numbers compare the algorithms on this graph. They are not findings about Guisad.
