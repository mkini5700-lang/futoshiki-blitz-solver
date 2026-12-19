# Notes — futoshiki-blitz-solver

Bounty: `u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989`
(Futoshiki Blitz, fastest solver, cap 1.9 s/test incl. Python startup).
Gate from the rules: `main.py` at repo root, Python 3.13 stdlib only,
run as `python3 -P -s main.py`, reads the single `/input/<id>.in`,
writes `/output/<id>.out`; T 1..32, N 4..8, K inequalities
`r1 c1 r2 c2` meaning `grid[r1][c1] < grid[r2][c2]`, unique solution
per puzzle, output grids row by row in input order. A stdin→stdout
fallback covers the brief's local sample command when no `/input`
file exists. Output is written atomically (temp file in `/output`,
`fchmod 0644` before `os.replace`), and the solver is deterministic
(no randomness), so both grading runs write identical bytes.

## Method

- Candidate sets as bitmasks (bit v = value v possible).
- Queue-driven propagation to a fixed point at every search node:
  - singleton cell ⇒ value removed from its row/column peers;
  - inequality `a < b` ⇒ `b` trimmed to values above `min(a)`, `a`
    trimmed to values below `max(b)`. This fires through empty cells,
    so bounds propagate transitively along chains `a < b < c < ...`
    (the rules state plain backtracking times out on every hidden
    test and filled-cells-only inequality checking on most).
  - hidden singles (value fitting in one cell of a row/column) forced;
    only units whose cells changed are rescanned (dirty-unit bitmask),
    and the work queue deduplicates waiting cells.
- Branching: MRV cell (fewest candidates, tie → most inequality
  neighbours), unless some value fits in fewer cells of a row/column
  than the MRV cell has candidates — then branch on that value's
  placements (counted with once/twice/thrice/fourth bit tricks).
  Values tried ascending. Domain list copied per branch.

## Correctness checks

- Kit examples exact: `ex1-brief`, `ex2-edges`, `p1-practice` all match
  the reference outputs byte for byte, in stdin mode and in simulated
  grading mode (`/input/p1-practice.in` → `/output/p1-practice.out`,
  mode 644, identical md5 across two runs).
- Fuzz vs an independent row-permutation brute force, 7,000 cases
  (N=4,5; half derived from a random Latin square, half arbitrary
  givens/inequalities incl. non-adjacent pairs): 1,994 unique-solution
  cases matched the brute-force solution exactly, 1,956 multi-solution
  cases returned a grid satisfying all givens/inequalities/Latin
  rules, 3,050 unsatisfiable cases correctly returned no solution.
- 286 generated minimal-clue puzzles (below) each verified unique by
  an independent solution counter during generation, and the solver
  reproduced the generating Latin square on every one.

## Benchmarks

Local machine, Python 3.12 (grading is 3.13), subprocess wall time
including ~28 ms interpreter startup, median of 9 runs. Hard batches
were generated like the hidden tests (random Latin square, adjacent
inequalities read off it, givens added until unique, then clues
removed while uniqueness holds), mirroring the ten hidden-test
descriptions; the many-inequalities and long-search batches were made
deliberately harder than the public practice file (givens 3–10,
K 23–37 vs practice K ≤ 22).

| batch | puzzles | median |
|---|---|---|
| 8×8 few givens, many inequalities | 20 | 262 ms |
| mixed 5–8, ⅓ no inequalities | 30 | 38 ms |
| 7/8 more givens, few inequalities | 25 | 38 ms |
| 8×8 minimal | 30 | 49 ms |
| mostly 7×7 | 30 | 39 ms |
| 8×8 longest-search (picked hardest of 40) | 8 | 160 ms |
| 6–8 extra clues kept | 25 | 37 ms |
| mixed 4–8 | 30 | 36 ms |
| 5–8 minimal (×2 batches) | 24+24 | 35 / 50 ms |
| fresh-seed hard pool (extra) | 40 | 216 ms |

Worst batch median 262 ms vs the 1,900 ms cap (~7× headroom, on a
batch harder than the hidden description). Kit practice file
(31 puzzles): 44 ms median end to end. Worst single generated puzzle:
80 ms in-process (8×8, 5 givens, K=28); median puzzle 0.30 ms — most
puzzles are finished by propagation alone (median search nodes = 2).

For scale, the rules report the reference at 1.68 s total CPU over the
10 hidden tests and a queue-driven variant at 0.92 s on a grader-like
machine; the ten hidden-like batches above sum to ~0.74 s of median
wall time locally including startup, despite two batches being
deliberately harder than described.

## Variants measured and rejected

All on the 286 generated puzzles (node counts are deterministic;
times are best-of-reps in-process):

- No hidden singles: 7× slower (117k vs 17k nodes on first pool) —
  hidden singles are essential; root-only hidden singles nearly as bad.
- Dirty-unit rescans + queue dedupe: −26% time vs rescanning all units.
- Unit-value placement branching: consistently faster on both pools.
- Naked pairs: −25% nodes but time-neutral-to-worse (scan cost);
  dropped. Root probing (failed literals): nodes down, time up.
- Value ordering descending / most-constraining: won big on the first
  pool, lost big on a fresh-seed pool — overfit to heavy-tail luck;
  ascending kept. Domain-splitting branching: neutral. Randomized
  restarts: worse (ascending order is already strong; restart repays
  root propagation). dom/deg branching: worse.
