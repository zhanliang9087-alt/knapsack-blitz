"""Exact 0/1 knapsack solver (Python 3.13, standard library only).

Reads one batch from /input/<id>.in and writes one answer per case to
/output/<id>.out. Standard input is closed and standard output is not read
on the grader, so this program works purely on those two files.

Input format: first line T, then per case a line "N W", then N lines
"weight value". Output: one line per case, the maximum total value of a
subset of items whose total weight is at most W. Exact optimal values only.

Method per case (after dropping items heavier than W and value-0 items,
which can never help):
- every usable item fits -> the answer is the sum of their values;
- otherwise pick the cheapest exact method by estimated cost:
  DP over capacities (list-comprehension inner loop), DP over values
  (minimum weight for each value), or meet-in-the-middle for n <= 30.
  A per-weight cap keeps, for each weight w, only the best floor(W / w)
  items of that weight: no feasible solution can hold more of them, and
  swapping a kept item in for a dropped one of the same weight never hurts.
"""

import os
from bisect import bisect_right

INF = 1 << 62


def _dp_capacity(items, W):
    """Max value for each capacity 0..W; inner loop as a list comprehension
    over a snapshot of the previous row, so each item is used at most once."""
    dp = [0] * (W + 1)
    for w, v in items:
        dp[w:] = [a if a >= b + v else b + v for a, b in zip(dp[w:], dp)]
    return dp[W]


def _dp_value(items, total_value, W):
    """Minimum weight achieving each value 0..total_value; the answer is the
    largest value whose minimum weight fits in W."""
    dp = [INF] * (total_value + 1)
    dp[0] = 0
    for w, v in items:
        dp[v:] = [a if a <= b + w else b + w for a, b in zip(dp[v:], dp)]
    for value in range(total_value, -1, -1):
        if dp[value] <= W:
            return value
    return 0


def _subsets(items, W):
    """All Pareto-optimal (weight, value) pairs of subsets of one half:
    sorted by weight with strictly increasing values."""
    pairs = [(0, 0)]
    for w, v in items:
        pairs += [(sw + w, sv + v) for sw, sv in pairs if sw + w <= W]
    pairs.sort()
    weights = []
    values = []
    best = -1
    # Pairs sort by (weight, value): within one weight only the last pair
    # (the largest value) can survive, then values must strictly increase.
    n = len(pairs)
    for i, (w, v) in enumerate(pairs):
        if i + 1 < n and pairs[i + 1][0] == w:
            continue
        if v > best:
            best = v
            weights.append(w)
            values.append(v)
    return weights, values


def _meet_in_middle(items, W):
    """Split the items in two halves, enumerate both Pareto frontiers, and
    combine each left pair with the best right pair that still fits."""
    half = len(items) // 2
    lw, lv = _subsets(items[:half], W)
    rw, rv = _subsets(items[half:], W)
    best = 0
    for w, v in zip(lw, lv):
        j = bisect_right(rw, W - w) - 1
        if j >= 0:
            total = v + rv[j]
            if total > best:
                best = total
    return best


def _pareto(items, W):
    """Exact fallback: keep the Pareto frontier of (weight, value) pairs.
    Used only when no bounded method applies (the rules guarantee one
    always does); the frontier can grow, but it never allocates by W."""
    frontier = [(0, 0)]
    for w, v in items:
        new = [(fw + w, fv + v) for fw, fv in frontier if fw + w <= W]
        merged = sorted(frontier + new)
        pruned = []
        best = -1
        # Within one weight only the largest value survives; then values
        # must strictly increase with weight.
        m = len(merged)
        for i, (fw, fv) in enumerate(merged):
            if i + 1 < m and merged[i + 1][0] == fw:
                continue
            if fv > best:
                best = fv
                pruned.append((fw, fv))
        frontier = pruned
    return max(v for _, v in frontier)


def _solve_case(n, W, items):
    """items is a list of (weight, value); returns the optimal total value."""
    usable = [(w, v) for w, v in items if w <= W and v > 0]
    if not usable:
        return 0
    total_weight = 0
    total_value = 0
    for w, v in usable:
        total_weight += w
        total_value += v
    if total_weight <= W:
        return total_value
    # Per-weight cap: at most W // w items of weight w fit in any solution.
    usable.sort(key=lambda p: (p[0], -p[1]))
    kept = []
    i = 0
    m = len(usable)
    while i < m:
        w = usable[i][0]
        cap = W // w
        j = i
        while j < m and usable[j][0] == w and j - i < cap:
            kept.append(usable[j])
            j += 1
        i = j
        while i < m and usable[i][0] == w:
            i += 1
    n2 = len(kept)
    if n2 == 1:
        # One usable item left: it fits by construction, so take it.
        return kept[0][1]
    # Recompute the value sum over the kept items: the DP-over-values
    # table only needs to run up to what the kept items can reach.
    total_value = 0
    for _, v in kept:
        total_value += v
    cap_cost = n2 * W
    val_cost = n2 * total_value
    mitm_cost = (1 << (n2 // 2 + 1)) * 8 if n2 <= 34 else None
    # Only methods whose guaranteed bound the case meets are feasible:
    # DP over capacities needs n2 * W <= 2,000,000, DP over values needs
    # n2 * total_value <= 2,000,000, meet-in-the-middle needs n2 <= 34.
    # The rules guarantee at least one of the four bounds holds, so a
    # feasible method always exists; the Pareto fallback covers anything
    # else instead of ever allocating a table the case cannot afford.
    options = []
    if cap_cost <= 2000000:
        options.append((cap_cost, 0))
    if val_cost <= 2000000:
        options.append((val_cost, 1))
    if mitm_cost is not None:
        options.append((mitm_cost, 2))
    if not options:
        return _pareto(kept, W)
    options.sort()
    if options[0][1] == 2:
        return _meet_in_middle(kept, W)
    if options[0][1] == 0:
        return _dp_capacity(kept, W)
    return _dp_value(kept, total_value, W)


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    names = sorted(f for f in os.listdir(in_dir) if f.endswith(".in"))
    name = names[0]
    with open(os.path.join(in_dir, name), "rb") as f:
        nums = list(map(int, f.read().split()))
    pos = 0
    t = nums[pos]
    pos += 1
    answers = []
    for _ in range(t):
        n = nums[pos]
        W = nums[pos + 1]
        pos += 2
        items = [(nums[pos + 2 * k], nums[pos + 2 * k + 1]) for k in range(n)]
        pos += 2 * n
        answers.append(str(_solve_case(n, W, items)))
    os.makedirs(out_dir, exist_ok=True)
    out_name = name[:-3] + ".out"
    with open(os.path.join(out_dir, out_name), "w") as f:
        f.write("\n".join(answers))
        f.write("\n")


if __name__ == "__main__":
    main()
