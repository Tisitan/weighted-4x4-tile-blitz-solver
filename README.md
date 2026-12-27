# Weighted 4×4 Tile Blitz

[![make.fun](https://make.fun/badge/u-wu-wu-weighted-4x4-tile-blitz-fastest-minimum-cost-70526ecf.svg)](https://make.fun/bounty/u-wu-wu-weighted-4x4-tile-blitz-fastest-minimum-cost-70526ecf)
[![Rank](https://make.fun/badge/u-wu-wu-weighted-4x4-tile-blitz-fastest-minimum-cost-70526ecf/Tisitan/weighted-4x4-tile-blitz-solver/rank.svg)](https://make.fun/bounty/u-wu-wu-weighted-4x4-tile-blitz-fastest-minimum-cost-70526ecf)
[![Reward](https://make.fun/badge/u-wu-wu-weighted-4x4-tile-blitz-fastest-minimum-cost-70526ecf/Tisitan/weighted-4x4-tile-blitz-solver/reward.svg)](https://make.fun/bounty/u-wu-wu-weighted-4x4-tile-blitz-fastest-minimum-cost-70526ecf)

Run `python3.13 -P -s main.py` with the standard library for [make.fun](https://make.fun/bounty/u-wu-wu-weighted-4x4-tile-blitz-fastest-minimum-cost-70526ecf). The program reads
the single `.in` file in `MAKEFUN_INPUT_DIR` (default `/input`) and writes
the matching `.out` file in `MAKEFUN_OUTPUT_DIR` (default `/output`).

## Board representation

Complement one colour of a checkerboard. Each moving tile changes colour,
so the puzzle's flip cancels out and a move becomes a four-bit permutation.
The transformed population is the kit's complete reachability invariant.
The program builds the 18 permutations as tables in memory once per batch.

## Exact search

A* uses integer cost buckets. For a lower bound, split the board into two
halves of eight cells. A move inside one half pays its full price there.
A boundary move splits its price between the halves, rounding down on one
side and up on the other. Either bit may enter from outside each half.
Every real path projects to two allowed paths whose costs sum to its cost.

Reverse Dijkstra on each 256-state projection stops when it settles the
starting pattern. Giving all unsettled patterns that same distance caps
the exact distances at a constant, preserving both admissibility and
consistency. The two capped distances add to a lower bound.

The split requiring more net transfers runs first. Longer searches also
check the perpendicular split when removing a board from the queue.
The larger bound can delay expansion. Consistency ensures a successor's
priority can safely be raised to its parent's priority. The threshold for
building the second bound never terminates a search.

Three reverse turns can replace a turn costing at least as much. Immediate
inverses cancel. Disjoint turns commute, so the solver skips adjacent
disjoint turns in increasing index order. To see why one predecessor per
board suffices, consider the smallest possible final move index on an
optimal path to that board after removing overpriced turns. If the stored
optimal prefix ends in a smaller disjoint move, swapping the last two
turns gives a smaller final index, a contradiction. Positive prices let
this argument apply inductively to optimal prefixes.

The kit guarantees a reachable path of at most 16 moves, giving an upper
bound of 1,600. The solver returns the first goal removed from the queue
or 1,600 once all cheaper possibilities are exhausted. There is no limit
on the number of moves in an optimal path.
