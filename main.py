#!/usr/bin/env python3
"""Futoshiki Blitz solver.

Reads a batch of Futoshiki puzzles from /input/<id>.in (the only file in
/input during grading) and writes the solved grids to /output/<id>.out.
When no /input file is present it falls back to stdin -> stdout, which is
what the brief's local sample command uses.

Method (correctness first, then speed; see NOTES.md for measurements):
  * Each cell keeps a candidate set as a bitmask (bit v set <=> value v
    still possible).
  * A work queue drives propagation: whenever a cell's candidate set
    shrinks, the consequences are pushed through its neighbours.
      - A cell reduced to one value removes that value from every cell
        in its row and column (forward checking).
      - An inequality a < b trims b to values above min(a) and a to
        values below max(b).  Because this fires for empty cells too,
        bounds travel transitively along chains a < b < c < ...,
        tightening every cell on the chain.  This is the pruning the
        rules require; checking inequalities only against filled cells
        times out on the hidden tests.
      - Hidden singles: if a value fits in exactly one cell of a row or
        column, that cell is forced to it.  Only units whose cells
        changed since the last scan are rescanned (dirty-unit tracking),
        and the queue deduplicates cells already waiting.
  * Search branches on whichever is smaller: the open cell with the
    fewest candidates (MRV, ties toward the most inequality neighbours)
    or, when some value fits in fewer cells of a row/column than that,
    the placements of that value.  Propagation runs to a fixed point at
    every node, so the search tree stays tiny; most puzzles are solved
    by propagation alone.
"""

import os
import sys

# GT[v]: bitmask of values > v.  LT[v]: bitmask of values < v.  (v in 0..9)
GT = tuple(sum(1 << x for x in range(v + 1, 10)) for v in range(10))
LT = tuple(sum(1 << x for x in range(1, v)) for v in range(10))
# Popcount for every possible domain mask (bits 1..8).
POP = tuple(bin(i).count("1") for i in range(512))

# Per-size static structure cache: N -> (peers, units, unit_mask)
_STATIC = {}


def static_for(n):
    """Peers (same row/column), units (rows then columns), and for each
    cell a bitmask of its two unit indices, for grid size n."""
    hit = _STATIC.get(n)
    if hit is not None:
        return hit
    peers = []
    for r in range(n):
        for c in range(n):
            ps = [r * n + cc for cc in range(n) if cc != c]
            ps += [rr * n + c for rr in range(n) if rr != r]
            peers.append(tuple(ps))
    units = []
    for r in range(n):
        units.append(tuple(r * n + c for c in range(n)))
    for c in range(n):
        units.append(tuple(r * n + c for r in range(n)))
    unit_mask = tuple(
        (1 << (i // n)) | (1 << (n + i % n)) for i in range(n * n)
    )
    hit = (tuple(peers), tuple(units), unit_mask)
    _STATIC[n] = hit
    return hit


class Puzzle:
    __slots__ = (
        "n", "full", "peers", "units", "unit_mask",
        "greater", "smaller", "degree",
    )

    def __init__(self, n, inequalities):
        self.n = n
        self.full = (1 << (n + 1)) - 2  # bits 1..n
        self.peers, self.units, self.unit_mask = static_for(n)
        # greater[x]: cells that must exceed x; smaller[x]: cells below x.
        greater = [()] * (n * n)
        smaller = [()] * (n * n)
        degree = [0] * (n * n)
        for a, b in inequalities:  # a < b
            greater[a] = greater[a] + (b,)
            smaller[b] = smaller[b] + (a,)
            degree[a] += 1
            degree[b] += 1
        self.greater = greater
        self.smaller = smaller
        self.degree = degree


def propagate(pz, dom, stack, dirty):
    """Run queue-driven propagation to a fixed point.

    dom is mutated in place.  stack holds cells whose domain just shrank;
    dirty is a bitmask of units needing a hidden-single rescan.  Returns
    False on contradiction, True otherwise.
    """
    peers = pz.peers
    greater = pz.greater
    smaller = pz.smaller
    units = pz.units
    full = pz.full
    umask = pz.unit_mask
    inq = bytearray(len(dom))
    for cell in stack:
        inq[cell] = 1
    while stack or dirty:
        while stack:
            cell = stack.pop()
            inq[cell] = 0
            d = dom[cell]
            if d == 0:
                return False
            if d & (d - 1) == 0:
                # Singleton: its value leaves the row and column.
                for p in peers[cell]:
                    pd = dom[p]
                    if pd & d:
                        nd = pd & ~d
                        if nd == 0:
                            return False
                        dom[p] = nd
                        dirty |= umask[p]
                        if not inq[p]:
                            inq[p] = 1
                            stack.append(p)
            # Inequality bounds through this (possibly empty) cell.
            # Every cell greater than `cell` must exceed min(cell);
            # every cell smaller than `cell` must stay below max(cell).
            # Shrinking a neighbour enqueues it, so bounds propagate
            # transitively along inequality chains.
            if greater[cell]:
                keep = GT[(d & -d).bit_length() - 1]
                for g in greater[cell]:
                    gd = dom[g]
                    nd = gd & keep
                    if nd != gd:
                        if nd == 0:
                            return False
                        dom[g] = nd
                        dirty |= umask[g]
                        if not inq[g]:
                            inq[g] = 1
                            stack.append(g)
            if smaller[cell]:
                keep = LT[d.bit_length() - 1]
                for s in smaller[cell]:
                    sd = dom[s]
                    nd = sd & keep
                    if nd != sd:
                        if nd == 0:
                            return False
                        dom[s] = nd
                        dirty |= umask[s]
                        if not inq[s]:
                            inq[s] = 1
                            stack.append(s)
        while dirty and not stack:
            low = dirty & -dirty
            dirty ^= low
            unit = units[low.bit_length() - 1]
            # once/twice: values fitting in >=1 / >=2 cells of the unit.
            once = 0
            twice = 0
            for cell in unit:
                d = dom[cell]
                twice |= once & d
                once |= d
            if once != full:
                return False  # some value fits nowhere in this unit
            hidden = once & ~twice  # values fitting in exactly one cell
            while hidden:
                bit = hidden & -hidden
                hidden ^= bit
                for cell in unit:
                    if dom[cell] & bit:
                        if dom[cell] != bit:
                            dom[cell] = bit
                            dirty |= umask[cell]
                            if not inq[cell]:
                                inq[cell] = 1
                                stack.append(cell)
                        break
    return True


def search(pz, dom):
    """Depth-first search; dom is already propagated to a fixed point.

    Returns a solved domain list, or None if this branch is dead.
    """
    degree = pz.degree
    best = -1
    best_size = 99
    best_degree = -1
    for cell, d in enumerate(dom):
        size = POP[d]
        if size >= 2 and (
            size < best_size
            or (size == best_size and degree[cell] > best_degree)
        ):
            best = cell
            best_size = size
            best_degree = degree[cell]
    if best < 0:
        return dom  # every cell is a singleton: solved
    if best_size >= 3:
        # A value that fits in fewer cells of some row/column than the
        # MRV cell has candidates is a smaller branch: try its
        # placements.  Values fitting in exactly 2 (resp. 3) cells are
        # twice & ~thrice (resp. thrice & ~fourth) in the unit scan.
        branch_unit = None
        branch_bit = 0
        cand3 = None
        for unit in pz.units:
            once = twice = thrice = fourth = 0
            for cell in unit:
                d = dom[cell]
                fourth |= thrice & d
                thrice |= twice & d
                twice |= once & d
                once |= d
            two = twice & ~thrice
            if two:
                branch_unit = unit
                branch_bit = two & -two
                break
            if cand3 is None and best_size > 3:
                three = thrice & ~fourth
                if three:
                    cand3 = (unit, three & -three)
        if branch_unit is None and cand3 is not None:
            branch_unit, branch_bit = cand3
        if branch_unit is not None:
            for cell in branch_unit:
                if dom[cell] & branch_bit and dom[cell] != branch_bit:
                    child = dom[:]
                    child[cell] = branch_bit
                    if propagate(pz, child, [cell], pz.unit_mask[cell]):
                        solved = search(pz, child)
                        if solved is not None:
                            return solved
            return None
    d = dom[best]
    while d:
        bit = d & -d
        d ^= bit
        child = dom[:]
        child[best] = bit
        if propagate(pz, child, [best], pz.unit_mask[best]):
            solved = search(pz, child)
            if solved is not None:
                return solved
    return None


def solve_puzzle(n, givens, inequalities):
    """Solve one puzzle; return the flat list of values, or None."""
    pz = Puzzle(n, inequalities)
    dom = [pz.full] * (n * n)
    # Only givens and inequality endpoints can shrink anything at first;
    # other cells enter the queue when they first shrink.
    stack = []
    seen = bytearray(n * n)
    for i, v in enumerate(givens):
        if v:
            dom[i] = 1 << v
            if not seen[i]:
                seen[i] = 1
                stack.append(i)
    for a, b in inequalities:
        if not seen[a]:
            seen[a] = 1
            stack.append(a)
        if not seen[b]:
            seen[b] = 1
            stack.append(b)
    if not propagate(pz, dom, stack, (1 << (2 * n)) - 1):
        return None
    solved = search(pz, dom)
    if solved is None:
        return None
    return [d.bit_length() - 1 for d in solved]


def solve_batch(data):
    """Parse the whole input batch and return the output text."""
    nums = list(map(int, data.split()))
    pos = 1
    out_lines = []
    for _ in range(nums[0]):
        n = nums[pos]
        k = nums[pos + 1]
        pos += 2
        givens = nums[pos:pos + n * n]
        pos += n * n
        inequalities = []
        for _ in range(k):
            r1, c1, r2, c2 = nums[pos:pos + 4]
            pos += 4
            inequalities.append((r1 * n + c1, r2 * n + c2))
        values = solve_puzzle(n, givens, inequalities)
        if values is None:
            # The brief guarantees a unique solution; never crash.
            values = givens
        for r in range(n):
            row = values[r * n:(r + 1) * n]
            out_lines.append(" ".join(map(str, row)))
    return "\n".join(out_lines) + "\n"


def main():
    in_name = None
    try:
        names = sorted(os.listdir("/input"))
    except OSError:
        names = []
    for name in names:
        if name.endswith(".in"):
            in_name = name
            break
    if in_name is None:
        data = sys.stdin.buffer.read()
        if data.strip():
            sys.stdout.write(solve_batch(data))
        return
    with open(os.path.join("/input", in_name), "rb") as fh:
        data = fh.read()
    text = solve_batch(data)
    os.makedirs("/output", exist_ok=True)
    out_path = os.path.join("/output", in_name[:-3] + ".out")
    tmp_path = out_path + ".tmp"
    fd = os.open(tmp_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    try:
        os.fchmod(fd, 0o644)
        os.write(fd, text.encode())
    finally:
        os.close(fd)
    os.replace(tmp_path, out_path)


if __name__ == "__main__":
    main()
