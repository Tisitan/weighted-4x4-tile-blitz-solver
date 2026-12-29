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
For each turn, the four bits in its block determine the XOR mask that
updates the board. The program builds these small tables once per batch.

## Exact search

A* uses integer cost buckets. One lower bound adds the cost to solve the
top two rows to the cost to solve the bottom row. Only the moves touching
each region are charged there, and no move touches both. A tile entering
from outside a region may have either value. Every real solution therefore
projects to allowed paths whose costs add up to its price. Exchanging top
and bottom gives another bound, and the search takes the larger of the two.

Each two-row projection has 256 states. A reverse search starts at the
goal pattern. It uses breadth-first search for equal prices. Otherwise,
its A* estimate is the cheapest set of adjacent pairs covering the outer
row bits that differ from the starting pattern, discounted by one unit
when positive. One move can change only bits covered by its own pair on
that row, so the estimate is consistent.

When the starting pattern is settled at cost `D`, a pattern with estimate
`p` gets its distance capped at `D - p`. For unsettled patterns, the
priority is at least `D`, so the cap itself is a valid lower bound.
Both the true distance and the cap are consistent in the forward
direction, as is their minimum.

Transfer counts, edge differences and crossing prices choose whether
to start with rows or columns. Longer searches also check the perpendicular
split when removing a board from the queue. The larger bound can delay
expansion. Consistency lets the search raise a successor's priority to
its parent's priority. The thresholds only control when to build the
second set of tables.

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
