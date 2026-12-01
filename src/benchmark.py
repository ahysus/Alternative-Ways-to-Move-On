"""Benchmark: the original D* Lite against the improved versions, with the other algorithms
for context. Run from the system folder:

    python src/benchmark.py                   (default: 5 repeats, landmark counts 2,4,8,16)
    python src/benchmark.py --repeats 9 --landmarks 4,8 --random 50

Starting points: the 10 demo points, plus a fixed set of random junctions (--random, default 30).
The demo points are mostly close to a destination, so their searches are short. The random
junctions add longer searches, which show the differences between versions more clearly.

What it measures, for every starting point in both travel modes:
    First search   a brand-new planner finds the route with no roads closed.
    Repairs        the road in the middle of the current route closes (3 times in a row),
                   then every road reopens. D* Lite versions repair their earlier work;
                   the one-time searches start again from nothing each time.
For each one: junctions checked, search time (median of the repeats), and whether the
travel time matches a full Dijkstra recomputation.

IMPORTANT: the starting points, destinations and speeds are DEMO DATA. These numbers show
how the algorithms compare on this graph; they are not findings about Guisad itself.
"""

import argparse
import csv
import gc
import random
import statistics
import time

import config
from analysis import route_from_node
from dstar_lite_improved import VARIANTS, Landmarks, make_planner
from network import MODES, load_network
from searches import SEARCHES

NAMES = {
    "dijkstra": "Dijkstra", "astar": "A*", "greedy": "Greedy Best-First", "bidirectional": "Bidirectional Dijkstra",
    "dstar": "D* Lite (original)", "dstar_lean": "D* Lite + lean first search",
    "dstar_landmarks": "D* Lite + landmarks", "dstar_improved": "Improved D* Lite (all three)",
}
TOLERANCE = 1e-6
BLOCKS = 3  # how many times in a row the current route gets blocked


def run_sequence(network, mode, start, marks, algorithms):
    """One full test for one starting junction. Returns a list of measurement rows."""
    network.reset()
    goals = network.goals(mode)
    planners = {name: make_planner(name, network, mode, start, goals, marks) for name in algorithms if name in VARIANTS}
    rows = []
    for step in range(BLOCKS + 2):
        phase = "first search" if step == 0 else ("reopen all" if step == BLOCKS + 1 else f"block {step}")
        if step == BLOCKS + 1:
            network.reset()
        reference = route_from_node(network, mode, start, "any")
        for name in algorithms:
            # Python's memory cleanup can pause a search at random moments, which would add
            # noise to the timings. It is paused during each timed search, then turned back on.
            gc.disable()
            try:
                if name in VARIANTS:
                    answer = planners[name].plan(network.closed)
                else:
                    answer = SEARCHES[name](network, mode, start, "any")
            finally:
                gc.enable()
            correct = answer["found"] == reference["found"] and (
                not reference["found"] or abs(answer["time_s"] - reference["time_s"]) < TOLERANCE)
            rows.append({"phase": phase, "step": step, "algorithm": name,
                         "expanded": answer["expanded"], "ms": answer["ms"], "correct": correct})
        # Block the middle road of the current route, if there is still a route to block.
        if 0 <= step < BLOCKS:
            if not reference["found"] or not reference["segments"]:
                break
            network.set_closed(reference["segments"][len(reference["segments"]) // 2], True)
    network.reset()
    return rows


def starting_points(network, mode, extra):
    """The demo points, plus `extra` random junctions. A fixed seed keeps them the same every run."""
    starts = [(point_id, point["node"][mode]) for point_id, point in network.points.items()]
    generator = random.Random(2026)
    junctions = sorted(network.graphs[mode].nodes)
    starts += [(f"R{index + 1}", node) for index, node in enumerate(generator.sample(junctions, extra))]
    return starts


def measure(network, mode, marks, algorithms, repeats, starts, label=""):
    """Runs every start `repeats` times. Keeps junction counts and the median time per case."""
    cases = {}
    for number, (point_id, start) in enumerate(starts, 1):
        # A progress line, so a long run visibly keeps moving.
        print(f"  {label} start {number}/{len(starts)} ({point_id})", flush=True)
        for _ in range(repeats):
            for row in run_sequence(network, mode, start, marks, algorithms):
                key = (point_id, row["step"], row["algorithm"])
                case = cases.setdefault(key, {**row, "point": point_id, "times": []})
                case["times"].append(row["ms"])
                case["correct"] = case["correct"] and row["correct"]
    for case in cases.values():
        case["ms"] = statistics.median(case.pop("times"))
    return list(cases.values())


def summary(cases, algorithms):
    """Median junctions and time per algorithm, separately for first searches and repairs."""
    lines = []
    for name in algorithms:
        first = [c for c in cases if c["algorithm"] == name and c["step"] == 0]
        repair = [c for c in cases if c["algorithm"] == name and c["step"] > 0]
        right = sum(c["correct"] for c in first + repair)
        lines.append((NAMES[name], statistics.median(c["expanded"] for c in first),
                      statistics.median(c["ms"] for c in first),
                      statistics.median(c["expanded"] for c in repair) if repair else float("nan"),
                      statistics.median(c["ms"] for c in repair) if repair else float("nan"),
                      f"{right}/{len(first) + len(repair)}"))
    return lines


def print_table(title, lines):
    print(f"\n{title}")
    header = ("Algorithm", "1st: junctions", "1st: ms", "Repair: junctions", "Repair: ms", "Correct")
    print(f"{header[0]:30s} {header[1]:>15s} {header[2]:>9s} {header[3]:>18s} {header[4]:>11s} {header[5]:>9s}")
    for name, e1, m1, e2, m2, right in lines:
        print(f"{name:30s} {e1:15.0f} {m1:9.2f} {e2:18.0f} {m2:11.2f} {right:>9s}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repeats", type=int, default=5, help="runs per case; the median time is kept")
    parser.add_argument("--landmarks", default="2,4,8,16", help="landmark counts to compare")
    parser.add_argument("--random", type=int, default=30, help="random starting junctions added to the demo points")
    args = parser.parse_args()
    counts = [int(text) for text in args.landmarks.split(",")]

    network = load_network()
    results_dir = config.ROOT / "results"
    results_dir.mkdir(exist_ok=True)
    out_file = results_dir / f"benchmark_{time.strftime('%Y%m%d_%H%M%S')}.csv"
    every_case = []
    print("DEMO DATA: simulated starting points and assumed speeds. Not findings about Guisad.")
    print(f"Median of {args.repeats} runs per case. 'Repair' covers {BLOCKS} route blocks and one reopen-all.")
    print(f"Starts per mode: {len(network.points)} demo points + {args.random} random junctions. Goal: nearest destination of any type.")

    for mode in MODES:
        # 1. Every algorithm, with the landmark count set in config.py.
        starts = starting_points(network, mode, args.random)
        marks = Landmarks(network.graphs[mode], config.LANDMARK_COUNT)
        algorithms = list(SEARCHES) + list(VARIANTS)
        cases = measure(network, mode, marks, algorithms, args.repeats, starts, f"{mode}, all algorithms:")
        print_table(f"=== {mode.upper()}: all algorithms ({config.LANDMARK_COUNT} landmarks, "
                    f"built in {marks.build_ms:.0f} ms) ===", summary(cases, algorithms))
        every_case += [{**c, "mode": mode, "landmarks": config.LANDMARK_COUNT} for c in cases]

        # 2. How the landmark count changes the two landmark versions.
        print(f"\n=== {mode.upper()}: landmark count ===")
        print(f"{'Landmarks':>9s} {'Build ms':>9s} {'Numbers stored':>15s}   then per version: 1st junctions / 1st ms / repair junctions / repair ms")
        for count in counts:
            marks = Landmarks(network.graphs[mode], count)
            chosen = ["dstar_landmarks", "dstar_improved"]
            lines = summary(measure(network, mode, marks, chosen, args.repeats, starts, f"{mode}, {count} landmarks:"), chosen)
            parts = "   ".join(f"{name}: {e1:.0f} / {m1:.2f} / {e2:.0f} / {m2:.2f} ({right})"
                               for name, e1, m1, e2, m2, right in lines)
            print(f"{count:9d} {marks.build_ms:9.0f} {marks.stored_numbers:15d}   {parts}")

    with open(out_file, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=["mode", "landmarks", "point", "step", "phase", "algorithm",
                                                  "expanded", "ms", "correct"])
        writer.writeheader()
        for case in every_case:
            writer.writerow({key: case[key] for key in writer.fieldnames})
    print(f"\nEvery case saved to {out_file}")


if __name__ == "__main__":
    main()
