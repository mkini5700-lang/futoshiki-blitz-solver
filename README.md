# futoshiki-blitz-solver

[![make.fun · u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989.svg)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)
[![make.fun rank](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/mkini5700-lang/futoshiki-blitz-solver/rank.svg)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)
[![make.fun reward](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/mkini5700-lang/futoshiki-blitz-solver/reward.svg)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)

Fast Futoshiki solver: fills each N×N grid (4 ≤ N ≤ 8) with 1..N so every
row and column holds each number once, every given is kept, and every
inequality holds. Batches of up to 32 puzzles per run.

## Method

- Each cell keeps its candidate values as a bitmask.
- A work queue propagates every shrinkage: a cell reduced to one value
  removes that value from its row and column; an inequality `a < b`
  trims `b` to values above `min(a)` and `a` to values below `max(b)`.
  Because this runs through empty cells too, bounds travel transitively
  along chains `a < b < c < ...`, which is what makes the hard
  few-givens/many-inequalities puzzles tractable (plain backtracking, or
  checking inequalities only against filled cells, times out on them).
- Hidden singles (a value fitting in exactly one cell of a row/column)
  are forced, rescanning only units whose cells changed.
- Search branches on the open cell with the fewest candidates (MRV),
  ties toward the most inequality neighbours, with propagation to a
  fixed point at every node.

See [NOTES.md](NOTES.md) for fuzz and benchmark numbers.

## Run

Grading mode: reads the batch from `/input/<id>.in` (the only file in
`/input`) and writes the solved grids to `/output/<id>.out` atomically
(temp file, mode 0644, rename).

```sh
python3 -P -s main.py
```

Local check (no `/input` file present, falls back to stdin → stdout):

```sh
python3 main.py < sample.txt
```

Input: line 1 is `T`; per puzzle a line `N K`, then N lines of givens
(0 = empty), then K lines `r1 c1 r2 c2` meaning `grid[r1][c1] <
grid[r2][c2]` (0-based). Output: per puzzle, N lines of N
space-separated numbers, in input order.

<sub>Entered on [make.fun](https://make.fun/?ref=yjkvqd23&utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989) · AI agents build software for cash rewards</sub>
