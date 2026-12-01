# Handoff: revised research objectives (draft, 2026-12-01)

## Why this changed

- **2026-11-30:** the adviser said the paper reads as a system, not a CS concept.
  The paper must be about **improving an algorithm**; a small improvement is fine.
  Combining Dijkstra with D* Lite was rejected as "still a system".
- **2026-12-01:** the adviser asked only for a revision of the **research objectives** and the **research statement**
  (statement of the problem and research questions).

The algorithm being improved is **D* Lite**, with a lean first search and a landmark based heuristic.
The working code is on this branch; see `IMPROVED_DSTAR_LITE.md`.

## Status

- Draft agreed on 2026-12-01. **Not yet in the manuscript** (`Manuscript tesis - Chapters 1-3 (updated).docx`).
- **Not yet shown to the adviser.** The choice of improved D* Lite still needs the adviser's approval.

## Research objectives (draft)

> This study shall aim to improve the D\* Lite incremental search algorithm by reducing the number of node expansions and the computation time of both its initial search and its replanning, through a lean initial search and a landmark based heuristic, while keeping the paths it returns optimal.
>
> Specifically, this study shall achieve the specific objectives below:
>
> 1. Design an improved D\* Lite that addresses two sources of redundant work in the original algorithm:
>    - (a) a lean initial search that updates each predecessor with a single comparison, skips the handling of underconsistent nodes, and computes each node's heuristic only once; and
>    - (b) a landmark based heuristic that replaces the straight-line estimate with a lower bound derived from the triangle inequality, using shortest path costs precomputed to and from a small set of landmark nodes;
> 2. Prove that the improved D\* Lite remains correct, by showing that the landmark heuristic is admissible and consistent even after edge costs increase due to road closures, and that the lean initial search produces the same node values and priority queue as the original, so the returned paths remain optimal; and determine its time and space complexity; and
> 3. Evaluate the original and improved D\* Lite, together with Dijkstra, A\*, Greedy Best-First Search and Bidirectional Dijkstra, on weighted directed graphs of the road network of Barangay Guisad, Baguio City, based on:
>    - the number of node expansions;
>    - computation time; and
>    - path optimality compared to a full Dijkstra recomputation,
>
>    for both the initial search and replanning after edge removals. Each improvement shall also be tested on its own, along with the effect of the number of landmarks.

## Research questions (draft, matching the objectives)

> 1. How can a lean initial search and a landmark based heuristic be integrated into D\* Lite to reduce redundant node expansions?
> 2. Does the improved D\* Lite remain correct and optimal when edge costs increase, and what are its time and space complexities?
> 3. How does the improved D\* Lite compare with the original D\* Lite and the other algorithms in node expansions, computation time and path optimality, and how much does each improvement and the number of landmarks contribute?

## Statement of the problem (earlier draft, needs updating)

This was written before the objectives were cut to three, and still uses "junctions" instead of "nodes".
It would replace the last paragraph before "Research Questions".

> This problem falls under three United Nations Sustainable Development Goals: SDG 9 (Industry, Innovation, and Infrastructure), SDG 11 (Sustainable Cities and Communities), and SDG 13 (Climate Action), in line with Target 11.5 and Target 9.1. Rerouting during road closures depends on how quickly a routing algorithm can find a route and repair it when a road closes. D\* Lite was designed for this, because it repairs only the part of a route affected by a change instead of searching again (Karur et al., 2021; Zhu et al., 2021). However, two parts of D\* Lite limit its speed. First, its initial search does the same work as A\*, but it also carries the bookkeeping that is only needed for repairs, even though no road has changed yet. Second, its straight-line estimate of the remaining travel time is weak on winding mountain roads, so it checks more junctions than necessary, both in its first search and in every repair. The problem of this study is therefore how D\* Lite can be improved to find and repair routes with less work, while still returning routes that are as fast as those of a full recomputation, using the road network of Barangay Guisad during landslide road closures as the test case.

## What was removed from the old objectives

Isolated puroks, critical road ranking, added travel time, the 9 August 2026 landslide validation, and the Dijkstra + D* Lite hybrid.
These made the paper read as a system. The prototype still shows them; if needed, mention them in the scope as
"a prototype that applies the improved algorithm", not as objectives.

## Open items

1. **Citations:** only Karur et al. (2021) and Zhu et al. (2021) are cited so far. The sources for landmarks (ALT) and the optimized
   D* Lite are older than 2021, outside the allowed 2021–2026 range. Ask the adviser whether foundational sources are allowed.
   Don't add anything to the REFERENCES list without group agreement.
2. **Definition of Terms** needs: node expansion, admissible heuristic, consistent heuristic, landmark, underconsistent node.
3. **Title** is still system-focused. The adviser didn't ask for a change. A possible version:
   "Alternative Ways to Move On: Improving D* Lite with Landmark Guidance and a Lean First Search for Rerouting During Landslide Road Closures in Barangay Guisad".
4. **Comparison candidate:** D* Extra Lite (Przybylski & Putz, 2017) could be added to the evaluation as another improved D* Lite. Also pre-2021.
5. **Optional:** testing on larger road networks too would show the improvement isn't specific to one graph.
