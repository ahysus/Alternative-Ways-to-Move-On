"""Checks for the improved D* Lite (dstar_lite_improved.py).

Each test matches one claim the thesis makes about the improvement:
    1. The landmark guide never overestimates, even after closures.
    2. The landmark guide is consistent, which D* Lite needs.
    3. The lean first search leaves exactly the same saved state as the original.
    4. Every version finds the same travel time as Dijkstra, through closures,
       reopenings and a moving start.

Run from the system folder with:  python -m pytest tests -q
"""

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import networkx as nx
import pytest

from analysis import dijkstra_route
from dstar_lite import INFINITY, DStarLite
from dstar_lite_improved import VARIANTS, Landmarks, make_planner
from network import MODES, load_network

# Allowed difference between two travel times that should be equal, in seconds.
TOLERANCE = 1e-6


@pytest.fixture(scope="module")
def guisad():
    return load_network()


@pytest.fixture(scope="module")
def marks(guisad):
    return {mode: Landmarks(guisad.graphs[mode], 8) for mode in MODES}


@pytest.mark.parametrize("mode", MODES)
def test_landmark_guide_never_overestimates_even_after_closures(guisad, marks, mode):
    """Claim 1: the guide is a lower bound on the real travel time, before and after closures."""
    network = guisad
    network.reset()
    generator = random.Random(7)
    graph = network.graphs[mode]
    nodes = sorted(graph.nodes)
    # Close 40 random roads. Real times can only get longer, never shorter.
    for segment_id in generator.sample(sorted(network.segment_edges[mode]), 40):
        network.set_closed(segment_id, True)
    open_graph = network.reversed_open[mode].reverse(copy=False)
    for start in generator.sample(nodes, 15):
        vectors = marks[mode].vectors(start)
        intact = nx.single_source_dijkstra_path_length(graph, start, weight="time_s")
        closed = nx.single_source_dijkstra_path_length(open_graph, start, weight="time_s")
        for node in nodes:
            bound = marks[mode].lower_bound(vectors, node)
            assert bound <= intact[node] + TOLERANCE
            assert bound <= closed.get(node, INFINITY) + TOLERANCE
    network.reset()


@pytest.mark.parametrize("mode", MODES)
def test_landmark_guide_is_consistent(guisad, marks, mode):
    """Claim 2: along any road a -> b, the guide can grow by at most that road's time.

    D* Lite needs this (a "consistent" guide), so each junction is settled only once in
    the first search, and its km correction for a moving start stays correct.
    """
    graph = guisad.graphs[mode]
    generator = random.Random(11)
    for start in generator.sample(sorted(graph.nodes), 10):
        vectors = marks[mode].vectors(start)
        for a, b, data in graph.edges(data=True):
            assert (marks[mode].lower_bound(vectors, b)
                    <= marks[mode].lower_bound(vectors, a) + data["time_s"] + TOLERANCE)


@pytest.mark.parametrize("mode", MODES)
def test_lean_first_search_leaves_exactly_the_original_state(guisad, marks, mode):
    """Claim 3: same settled times g, same rhs, same queue, same junction count.

    Includes closures made BEFORE the first search, which the lean loop must also handle.
    """
    network = guisad
    network.reset()
    generator = random.Random(3)
    for round_number in range(2):
        if round_number == 1:
            for segment_id in generator.sample(sorted(network.segment_edges[mode]), 25):
                network.set_closed(segment_id, True)
        for point in network.points.values():
            start, goals = point["node"][mode], network.goals(mode)
            original = DStarLite(network, mode, start, goals)
            lean = make_planner("dstar_lean", network, mode, start, goals, marks[mode])
            first = original.plan(network.closed)
            second = lean.plan(network.closed)
            assert first["expanded"] == second["expanded"]
            junctions = set(original.g) | set(lean.g) | set(original.rhs) | set(lean.rhs)
            for node in junctions:
                assert original.g.get(node, INFINITY) == lean.g.get(node, INFINITY)
                assert original.rhs.get(node, INFINITY) == lean.rhs.get(node, INFINITY)
            assert original.queued_key == lean.queued_key
    network.reset()


@pytest.mark.parametrize("variant", list(VARIANTS))
@pytest.mark.parametrize("mode", MODES)
def test_every_version_matches_dijkstra_during_random_closures(guisad, marks, mode, variant):
    """Claim 4a: random closures and reopenings, as an officer might report them."""
    network = guisad
    network.reset()
    generator = random.Random(2026)
    segment_ids = sorted(network.segment_edges[mode])
    planners = {point_id: make_planner(variant, network, mode, point["node"][mode], network.goals(mode), marks[mode])
                for point_id, point in network.points.items()}
    for _ in range(40):
        if network.closed and generator.random() < 0.3:
            network.set_closed(generator.choice(sorted(network.closed)), False)
        else:
            network.set_closed(generator.choice(segment_ids), True)
        for point_id, planner in planners.items():
            expected = dijkstra_route(network, mode, point_id)
            actual = planner.plan(network.closed)
            assert actual["found"] == expected["found"]
            if expected["found"]:
                assert actual["time_s"] == pytest.approx(expected["time_s"], abs=TOLERANCE)
    network.reset()


@pytest.mark.parametrize("variant", list(VARIANTS))
@pytest.mark.parametrize("mode", MODES)
def test_every_version_matches_dijkstra_when_the_route_keeps_being_blocked(guisad, marks, mode, variant):
    """Claim 4b: the hardest case, always closing a road ON the current route, then reopening all."""
    network = guisad
    network.reset()
    for point_id, point in network.points.items():
        planner = make_planner(variant, network, mode, point["node"][mode], network.goals(mode), marks[mode])
        for _ in range(15):
            expected = dijkstra_route(network, mode, point_id)
            actual = planner.plan(network.closed)
            assert actual["found"] == expected["found"]
            if not expected["found"] or not expected["segments"]:
                break
            assert actual["time_s"] == pytest.approx(expected["time_s"], abs=TOLERANCE)
            network.set_closed(expected["segments"][len(expected["segments"]) // 2], True)
        network.reset()
        assert planner.plan(network.closed)["time_s"] == pytest.approx(
            dijkstra_route(network, mode, point_id)["time_s"], abs=TOLERANCE)


@pytest.mark.parametrize("variant", list(VARIANTS))
def test_every_version_still_correct_after_start_moves(guisad, marks, variant):
    """Claim 4c: move the start partway along the route, close the road ahead, compare."""
    network = guisad
    network.reset()
    goals = network.goals("vehicle")
    for point in network.points.values():
        planner = make_planner(variant, network, "vehicle", point["node"]["vehicle"], goals, marks["vehicle"])
        route = planner.plan(network.closed)
        if not route["found"] or len(route["nodes"]) < 3:
            continue
        position = len(route["nodes"]) // 2
        middle = route["nodes"][position]
        planner.move_start(middle)
        for segment_id in list(network.graphs["vehicle"][middle][route["nodes"][position + 1]]):
            network.set_closed(segment_id, True)
        result = planner.plan(network.closed)
        fresh = DStarLite(network, "vehicle", middle, goals).plan(network.closed)
        assert result["found"] == fresh["found"]
        if fresh["found"]:
            assert result["time_s"] == pytest.approx(fresh["time_s"], abs=TOLERANCE)
        network.reset()


def test_page_shows_every_dstar_version():
    """The page receives all four D* Lite versions with their numbers."""
    import app as server
    server.network.reset()
    web = server.app.test_client()
    answer = web.get("/api/state", query_string={"mode": "vehicle", "lat": 16.4195, "lon": 120.5825}).get_json()
    for variant in VARIANTS:
        assert answer[variant]["found"] is True
        assert answer[variant]["time_s"] == pytest.approx(answer["dijkstra"]["time_s"], abs=TOLERANCE)
        assert answer[variant]["expanded"] >= 0
