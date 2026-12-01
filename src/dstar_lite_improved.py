"""The improved D* Lite being tested, built on top of the original in dstar_lite.py.

The original D* Lite is NOT changed. This file adds three parts, each of which can be
switched on or off so their effects can be measured separately:

    Part A  Incremental neighbor update. When a junction gets its time during the first
            search, each junction leading into it is updated with ONE comparison,
            instead of rescanning all of that junction's roads. (The "optimized" version
            in Koenig and Likhachev's D* Lite paper already does this. It is cited, not new.)
    Part C  Lean first search. Before anything has changed, a junction's time can only go
            from "unknown" to final, so D* Lite's repair branches can never run. The lean
            loop skips them, and computes each junction's guide only once. It leaves exactly
            the same saved state as the original, so later repairs work unchanged.
    Part D  Landmark guide. The straight-line guide is replaced by a lower bound worked out
            from real road travel times to and from a few landmark junctions.

Parts A and C go together: the lean loop IS the incremental update. So there are four versions:
    original D* Lite             (dstar_lite.DStarLite, unchanged)
    + lean first search (A + C)  lean=True
    + landmarks (D)              landmarks=<Landmarks>
    + all three                  both
"""

import heapq
import time
from operator import sub

import networkx as nx

from dstar_lite import INFINITY, DStarLite

# Keeps the landmark guide safely low despite tiny rounding errors in added-up times.
# Scaling by a number just below 1 keeps every property D* Lite needs.
SAFETY = 0.999999


class Landmarks:
    """Travel times to and from a few landmark junctions, worked out once per graph.

    They are computed with ALL roads open. Closures only make real travel times longer,
    so a lower bound from the open graph is still a lower bound after closures.
    """

    def __init__(self, graph, count):
        started = time.perf_counter()
        # The same graph with every road pointing the other way, for "time TO a landmark".
        backward = graph.reverse(copy=False)
        nodes = list(graph.nodes)
        # from_times[i][node] = time from landmark i to node; to_times[i][node] = node to landmark i.
        from_times, to_times = [], []
        self.chosen = []
        # Farthest-point selection: start near one corner of the map, then keep choosing the
        # junction that is farthest from every landmark chosen so far. This spreads them out.
        first = min(nodes)  # any fixed junction, so the choice is the same on every run
        first_times = nx.single_source_dijkstra_path_length(graph, first, weight="time_s")
        candidate = max(first_times, key=lambda node: first_times[node])
        nearest_landmark = {node: INFINITY for node in nodes}
        for _ in range(count):
            self.chosen.append(candidate)
            times_from = nx.single_source_dijkstra_path_length(graph, candidate, weight="time_s")
            times_to = nx.single_source_dijkstra_path_length(backward, candidate, weight="time_s")
            from_times.append(times_from)
            to_times.append(times_to)
            for node in nodes:
                nearest_landmark[node] = min(nearest_landmark[node], times_from[node] + times_to[node])
            candidate = max(nodes, key=lambda node: nearest_landmark[node])
        # Store each junction's times as one tuple per direction, so the guide is a quick loop.
        self.from_vec = {node: tuple(times[node] for times in from_times) for node in nodes}
        self.to_vec = {node: tuple(times[node] for times in to_times) for node in nodes}
        self.count = count
        self.build_ms = (time.perf_counter() - started) * 1000
        # Numbers kept: 2 directions x count landmarks x junctions.
        self.stored_numbers = 2 * count * len(nodes)

    def lower_bound(self, start_vectors, node):
        """A lower bound on the travel time from the start to node.

        For any landmark L, by the triangle rule:
            time(L -> node) <= time(L -> start) + time(start -> node)
            time(start -> L) <= time(start -> node) + time(node -> L)
        so time(start -> node) is at least both differences. The largest one is used.
        """
        start_from, start_to = start_vectors
        # map(sub, a, b) subtracts the tuples item by item, which Python does quickly.
        best = max(max(map(sub, self.from_vec[node], start_from)),
                   max(map(sub, start_to, self.to_vec[node])), 0.0)
        return SAFETY * best

    def vectors(self, start):
        """The start's own landmark times, looked up once per start."""
        return self.from_vec[start], self.to_vec[start]


class ImprovedDStarLite(DStarLite):
    """D* Lite with the lean first search (A + C) and/or the landmark guide (D)."""

    def __init__(self, network, mode, start, goals, lean=True, landmarks=None):
        # These must exist before the original __init__ runs, because it computes keys.
        self.lean = lean
        self.landmarks = landmarks
        self.start_vectors = landmarks.vectors(start) if landmarks else None
        self.h_cache = {}  # each junction's guide, worked out once per start (part C)
        self.first_search_done = False
        self.start = start
        super().__init__(network, mode, start, goals)

    def _h(self, node):
        """The guide: landmark bound (part D) or straight line, cached in lean mode (part C)."""
        if self.lean:
            cached = self.h_cache.get(node)
            if cached is not None:
                return cached
        if self.landmarks is not None:
            value = self.landmarks.lower_bound(self.start_vectors, node)
        else:
            value = super()._h(node)
        if self.lean:
            self.h_cache[node] = value
        return value

    def move_start(self, new_start):
        """Moves the start. Every guide value depends on the start, so they are recomputed."""
        # The original adds the guide from the old start to the new one into km.
        super().move_start(new_start)
        self.h_cache.clear()
        if self.landmarks is not None:
            self.start_vectors = self.landmarks.vectors(new_start)

    def _compute(self):
        """Uses the lean loop for the very first search, and the original loop after that."""
        if self.lean and not self.first_search_done:
            self.first_search_done = True
            self._compute_first_search()
            return
        super()._compute()

    def _compute_first_search(self):
        """The lean first search (parts A and C).

        Why it is safe: before the first search every junction's time g is "unknown"
        (infinity). A queued junction therefore always has g > rhs ("overconsistent"), so
        the original's other branches (outdated key, time got worse) can never run here.
        Settling a junction only ever LOWERS the rhs of the junctions leading into it, so
        rhs = min(rhs, road time + g) gives the same answer as rescanning all their roads.
        """
        g, rhs, queue, queued_key = self.g, self.rhs, self.queue, self.queued_key
        goals, start = self.goals, self.start
        while queue:
            key, node = queue[0]
            # Old entries are left in the heap, as in the original. Skip them.
            if queued_key.get(node) != key:
                heapq.heappop(queue)
                continue
            # Same stopping rule as the original D* Lite.
            if key >= self._key(start) and g.get(start, INFINITY) == rhs.get(start, INFINITY):
                return
            heapq.heappop(queue)
            del queued_key[node]
            # Settle the junction: its time is now final.
            g[node] = rhs[node]
            self.expanded += 1
            settled = g[node]
            # Part A: one comparison per road into this junction.
            for previous in self.graph.predecessors(node):
                if previous in goals:
                    continue
                new_time = self._cost(previous, node) + settled
                if new_time < rhs.get(previous, INFINITY):
                    rhs[previous] = new_time
                    self._push(previous)


# The four versions compared, by the name the page and the benchmark use.
# None means "use the original class unchanged".
VARIANTS = {
    "dstar": None,
    "dstar_lean": {"lean": True, "use_landmarks": False},
    "dstar_landmarks": {"lean": False, "use_landmarks": True},
    "dstar_improved": {"lean": True, "use_landmarks": True},
}


def make_planner(variant, network, mode, start, goals, landmarks):
    """Builds one planner of the chosen version. landmarks is the Landmarks for this mode."""
    options = VARIANTS[variant]
    if options is None:
        return DStarLite(network, mode, start, goals)
    return ImprovedDStarLite(network, mode, start, goals, lean=options["lean"],
                             landmarks=landmarks if options["use_landmarks"] else None)
