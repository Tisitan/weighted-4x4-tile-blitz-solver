"""Exact weighted 4x4 tile solver."""

import gc
import os

SHIFTS = (0, 1, 2, 4, 5, 6, 8, 9, 10)


def rotations():
    # Only the four bits in the block determine which bits change.
    tables = []
    cw, ccw = [0] * 52, [0] * 52
    for r in range(4):
        for s in range(4):
            x = r | (s << 4)
            y = (x & 1) << 1 | (x & 2) << 4 | (x & 32) >> 1 | (x & 16) >> 4
            cw[x] = ccw[y] = x ^ y
    for k in SHIFTS:
        for diffs in (cw, ccw):
            tables.append((k, [v << k for v in diffs]))
    return tables


def projection(tables):
    # A boundary turn shifts one bit sideways and brings in either
    # bit from outside. Store reverse edges with their forward prices.
    outer = []
    for row in range(16):
        arcs = []
        for i in range(3):
            a, b = 1 << i, 2 << i
            if bool(row & a) != bool(row & b):
                arcs.extend(((row ^ a, 2*i), (row ^ b, 2*i + 1),
                             (row ^ a ^ b, 2*i), (row ^ a ^ b, 2*i + 1)))
            else:
                arcs.extend(((row ^ b, 2*i), (row ^ a, 2*i + 1)))
        outer.append(arcs)

    # Merge parallel arcs so each group is priced just once per case.
    pairs = []
    unique = {}

    def merge(options):
        adj = {}
        for y, i in options:
            if y in adj:
                pair = adj[y], i
                if pair not in unique:
                    unique[pair] = 12 + len(pairs)
                    pairs.append(pair)
                i = unique[pair]
            adj[y] = i
        return list(adj.items())

    boundary = [merge([(y, i + 6) for y, i in arcs]) for arcs in outer]
    graph = [None] * 256
    turns = [(i ^ 1, k, diff) for i, (k, diff) in enumerate(tables[:6])]
    for x in range(128):
        options = [(y << 4 | (x & 15), i) for y, i in boundary[x >> 4]]
        for i, k, diff in turns:
            y = x ^ diff[x >> k & 51]
            if x != y:
                options.append((y, i))
        graph[x] = merge(options)
        # Complementing all the bits commutes with every turn.
        graph[x ^ 255] = [(y ^ 255, i) for y, i in graph[x]]
    outer = [merge(arcs) for arcs in outer]
    return graph, pairs, outer


def lookup(source, target, weights, graph):
    """Search backwards to the source pattern and cap the remaining estimates."""
    if source == target:
        return [0] * 256
    dist = [1601] * 256
    dist[target] = 0
    step = weights[0]
    if weights.count(step) == len(weights):
        # With a single edge price, first discovery fixes the distance.
        queue = [target]
        for x in queue:
            d = dist[x] + step
            for y, _ in graph[x]:
                if dist[y] == 1601:
                    if y == source:
                        return [v if v < d else d for v in dist]
                    dist[y] = d
                    queue.append(y)

    # Every differing bit on the outer row must be covered by a turn.
    # Discount one unit from nonzero cover costs to break ties in A*.
    a, b, c = min(weights[:2]), min(weights[2:4]), min(weights[4:6])
    ab, bc = min(a, b), min(b, c)
    cover = [0, a, ab, a, bc, a + bc, min(b, a + c), a + bc,
             c, a + c, c + ab, a + c, c, a + c, c + ab, a + c]
    row = source & 15
    penalty = [cover[i ^ row] - 1 if i != row else 0 for i in range(16)]
    potential = penalty * 16
    first = potential[target]
    # Labels are at most 1600, and two disjoint pairs cover any row.
    buckets = [None] * 1800
    buckets[first] = [target]
    for priority in range(first, 1601):
        layer = buckets[priority]
        if layer:
            for x in layer:
                d = dist[x]
                if d + potential[x] != priority:
                    continue
                if x == source:
                    # Cap in priority space, then undo the potential.
                    caps = [d - p for p in penalty] * 16
                    return [v if v < cap else cap for v, cap in zip(dist, caps)]
                for y, i in graph[x]:
                    value = d + weights[i]
                    if value < dist[y]:
                        dist[y] = value
                        k = value + potential[y]
                        if buckets[k] is None:
                            buckets[k] = []
                        buckets[k].append(y)


FLIP = [(i >> 4) | ((i & 15) << 4) for i in range(256)]


def outer_row(target, weights, outer):
    # If the boundary moves are free, only the outer row matters.
    dist = [1601] * 16
    dist[target] = 0
    queue = [target]
    for x in queue:
        d = dist[x]
        for y, i in outer[x]:
            value = d + weights[i]
            if value < dist[y]:
                dist[y] = value
                queue.append(y)
    return dist


def halves(start, goal, prices, graph):
    # Charge the full boundary price to either side. The opposite
    # outer row can be added without charging any move twice.
    adj, pairs, outer = graph
    top = prices[:12]
    # A vertical reflection exchanges clockwise and counterclockwise.
    bottom = [prices[i ^ 1] for i in (12, 13, 14, 15, 16, 17, 6, 7, 8, 9, 10, 11)]
    for weights in (top, bottom):
        for i, j in pairs:
            a, b = weights[i], weights[j]
            weights.append(a if a < b else b)
    low = lookup(start & 255, goal & 255, top, adj)
    high = lookup(FLIP[start >> 8], FLIP[goal >> 8], bottom, adj)
    north = outer_row(goal & 15, top, outer)
    south = outer_row(goal >> 12, bottom, outer)
    return low, [high[i] for i in FLIP], north * 16, [v for v in south for _ in range(16)]


COLUMN = [(x & 1) | (x & 2) << 3 | (x & 4) << 6 | (x & 8) << 9 for x in range(16)]
TRANSPOSE = [a | (b << 1) for b in COLUMN for a in COLUMN]


def transpose(x):
    return TRANSPOSE[x & 255] | (TRANSPOSE[x >> 8] << 2)


def transpose_prices(prices):
    # Reflection exchanges clockwise and counterclockwise.
    return [prices[i + j] for i in (0, 6, 12, 2, 8, 14, 4, 10, 16) for j in (1, 0)]


# When blocks are disjoint, choose the order with smaller last move.
MASKS = [51 << k for k in SHIFTS for _ in range(2)]
FOLLOW = [[i for i in range(18)
           if i != (j ^ 1) and (i < j or MASKS[i] & MASKS[j])]
          for j in range(18)]
FOLLOW.append(range(18))


def solve(start, goal, prices, tables, dist, graph, base):
    # Prefer more compulsory transfers, expensive crossings and
    # more differences on the outer rows. This only orders the bounds.
    rows = abs((start & 255).bit_count() - (goal & 255).bit_count())
    cols = abs((start & 0x3333).bit_count() - (goal & 0x3333).bit_count())
    delta = start ^ goal
    rows = (80 * rows + 40 * (delta & 0xf00f).bit_count()
            + min(prices[6:8]) + min(prices[10:12]))
    cols = (80 * cols + 40 * (delta & 0x9999).bit_count()
            + min(prices[2:4]) + min(prices[14:16]))
    if cols > rows:
        start, goal = transpose(start), transpose(goal)
        prices = transpose_prices(prices)

    # A turn can always be replaced by three opposite turns.
    moves = [(w, *tables[i], i) if w < 3 * prices[i ^ 1] else None
             for i, w in enumerate(prices)]
    allowed = [[moves[i] for i in indices if moves[i]] for indices in FOLLOW]
    low, high, north, south = halves(start, goal, prices, graph)
    dist[start] = base
    queue = [None] * 1601
    a, b = start & 255, start >> 8
    bound = max(low[a] + south[b], north[a] + high[b])
    queue[bound] = [(start, base, 18)]
    # When one split looks much stronger, delay the perpendicular
    # lookup longer. Neither threshold limits the search.
    budget = 80 if abs(rows - cols) < 220 else 512
    for cost in range(bound, 1600):
        layer = queue[cost]
        while layer:
            x, label, prev = layer.pop()
            if label != dist[x]:
                continue
            if x == goal:
                return cost

            # Add a second lower bound lazily. Check it on removal so
            # that successors discarded in the queue never need it.
            if budget:
                budget -= 1
                if not budget:
                    weights = transpose_prices(prices)
                    west, east, left, right = halves(
                        transpose(start), transpose(goal), weights, graph)
            if not budget:
                t = transpose(x)
                a, b = t & 255, t >> 8
                u = west[a] + right[b]
                v = left[a] + east[b]
                k = label - base + (u if u > v else v)
                if k > cost:
                    if k < 1600:
                        if queue[k] is None:
                            queue[k] = []
                        queue[k].append((x, label, prev))
                    continue

            for weight, shift, diff, i in allowed[prev]:
                y = x ^ diff[x >> shift & 51]
                value = label + weight
                if value < dist[y]:
                    dist[y] = value
                    a, b = y & 255, y >> 8
                    u = low[a] + south[b]
                    v = north[a] + high[b]
                    k = value - base + (u if u > v else v)
                    # After a deferral the first bound alone can point
                    # backwards. Consistency permits this priority floor.
                    if k < cost:
                        k = cost
                    if k < 1600:
                        if queue[k] is None:
                            queue[k] = []
                        queue[k].append((y, value, i))
    return 1600


def main():
    src = os.getenv('MAKEFUN_INPUT_DIR', '/input')
    dst = os.getenv('MAKEFUN_OUTPUT_DIR', '/output')
    name = next(f for f in os.listdir(src) if f.endswith('.in'))
    answers = []
    tables = None
    # Reuse distance storage. Each case gets a lower range of labels
    # than any earlier one. Labels never exceed base + 1599 + 100.
    base = 65 * 1700
    dist = [base] * 65536
    with open(os.path.join(src, name), 'rb') as stream:
        next(stream)
        for line in stream:
            a, b, *prices = line.split()
            # Complement one chessboard colour to turn moves into permutations.
            start = int(a[::-1], 2) ^ 0x5A5A
            goal = int(b[::-1], 2) ^ 0x5A5A
            if start == goal:
                answers.append('0')
            elif start.bit_count() != goal.bit_count():
                answers.append('-1')
            else:
                if tables is None:
                    tables = rotations()
                    graph = projection(tables)
                base -= 1700
                answers.append(str(solve(start, goal, list(map(int, prices)),
                                         tables, dist, graph, base)))
    with open(os.path.join(dst, name[:-3] + '.out'), 'wb') as stream:
        stream.write(('\n'.join(answers) + '\n').encode('utf-8'))


if __name__ == '__main__':
    # All search structures are acyclic and local to this short-lived run.
    gc.disable()
    main()
