"""Exact weighted 4x4 tile solver."""

import gc
import os
from sys import byteorder


def rotations():
    # Construct the 16-bit permutation table a byte at a time. Doubling
    # appends the outputs for boards with the next input bit set.
    add = [bytes(range(bit, 256)) + bytes(bit) for bit in (1 << i for i in range(8))]
    tables = []
    for corner in (0, 1, 2, 4, 5, 6, 8, 9, 10):
        ring = [corner, corner + 1, corner + 5, corner + 4]
        for direction in (1, -1):
            dest = list(range(16))
            for j, k in enumerate(ring):
                dest[k] = ring[(j + direction) % 4]
            packed = bytearray(131072)
            for offset in (0, 8):
                data = bytes(1)
                for bit in dest:
                    if offset <= bit < offset + 8:
                        data += data.translate(add[bit - offset])
                    else:
                        data *= 2
                lane = (offset // 8) ^ (byteorder == 'big')
                packed[lane::2] = data
            tables.append(memoryview(packed).cast('H'))
    return tables


def projection(tables):
    # Internal rotations and boundary shifts on a two-row board.
    # The outside tile entering the boundary can take either value.
    options = [(i ^ 1, tables[i]) for i in range(6)]
    for col in range(3):
        i = 4 + col
        mask = 3 << i
        for direction in (0, 1):
            if direction == 0:
                change = [(x & ~mask) | ((x << 1) & (2 << i)) for x in range(256)]
                bit = 1 << i
            else:
                change = [(x & ~mask) | ((x >> 1) & (1 << i)) for x in range(256)]
                bit = 2 << i
            key = 6 + 2 * col + (direction ^ 1)
            options.extend(((key, change), (key, [x | bit for x in change])))
    # Merge parallel arcs. Price each group just once per case.
    pairs = []
    unique = {}
    graph = []
    for x in range(256):
        adj = {}
        for i, change in options:
            y = change[x]
            if x == y:
                continue
            if y in adj:
                pair = adj[y], i
                if pair not in unique:
                    unique[pair] = 12 + len(pairs)
                    pairs.append(pair)
                i = unique[pair]
            adj[y] = i
        graph.append(list(adj.items()))
    return graph, pairs


def lookup(source, target, weights, graph, pairs):
    """Reverse Dijkstra, capped at the distance of the source pattern."""
    if source == target:
        return [0] * 256
    for i, j in pairs:
        a, b = weights[i], weights[j]
        weights.append(a if a < b else b)
    dist = [1601] * 256
    dist[target] = 0
    buckets = [None] * 1601
    buckets[0] = [target]
    for d, layer in enumerate(buckets):
        if layer:
            for x in layer:
                if dist[x] != d:
                    continue
                if x == source:
                    # Unsettled patterns cost at least d. The resulting
                    # capped distance function is still consistent.
                    return [v if v < d else d for v in dist]
                for y, i in graph[x]:
                    value = d + weights[i]
                    if value < dist[y]:
                        dist[y] = value
                        if buckets[value] is None:
                            buckets[value] = []
                        buckets[value].append(y)


FLIP = [(i >> 4) | ((i & 15) << 4) for i in range(256)]


def halves(start, goal, prices, graph):
    # Charge a boundary rotation once in total, even for odd prices.
    top = prices[:6] + [w // 2 for w in prices[6:12]]
    low = lookup(start & 255, goal & 255, top, *graph)
    # Reflect the bottom half vertically to reuse the same graph.
    other = [prices[i ^ 1] for i in range(12, 18)]
    other.extend((prices[i ^ 1] + 1) // 2 for i in range(6, 12))
    high = lookup(FLIP[start >> 8], FLIP[goal >> 8], other, *graph)
    return low, [high[i] for i in FLIP]


TRANSPOSE = [sum(((x >> i) & 1) << (i % 4 * 4 + i // 4) for i in range(8))
             for x in range(256)]


def transpose(x):
    return TRANSPOSE[x & 255] | (TRANSPOSE[x >> 8] << 2)


def transpose_prices(prices):
    # Reflection exchanges clockwise and counterclockwise.
    return [prices[i + j] for i in (0, 6, 12, 2, 8, 14, 4, 10, 16) for j in (1, 0)]


# When blocks are disjoint, choose the order with smaller last move.
MASKS = [51 << k for k in (0, 1, 2, 4, 5, 6, 8, 9, 10) for _ in range(2)]
FOLLOW = [[i for i in range(18)
           if i != (j ^ 1) and (i < j or MASKS[i] & MASKS[j])]
          for j in range(18)]
FOLLOW.append(range(18))


def solve(start, goal, prices, tables, dist, graph, base):
    # Try the split with more compulsory transfers first.
    rows = abs((start & 255).bit_count() - (goal & 255).bit_count())
    cols = abs((start & 0x3333).bit_count() - (goal & 0x3333).bit_count())
    if cols > rows:
        start, goal = transpose(start), transpose(goal)
        prices = transpose_prices(prices)

    # A turn can always be replaced by three opposite turns.
    moves = [(w, tables[i], i) if w < 3 * prices[i ^ 1] else None
             for i, w in enumerate(prices)]
    allowed = [[moves[i] for i in indices if moves[i]] for indices in FOLLOW]
    low, high = halves(start, goal, prices, graph)
    dist[start] = base
    queue = [None] * 1601
    bound = low[start & 255] + high[start >> 8]
    queue[bound] = [(start, base, 18)]
    # Only the timing of the second lookup depends on this threshold.
    budget = 128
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
                    west, east = halves(transpose(start), transpose(goal), weights, graph)
            if not budget:
                t = transpose(x)
                k = label - base + west[t & 255] + east[t >> 8]
                if k > cost:
                    if k < 1600:
                        if queue[k] is None:
                            queue[k] = []
                        queue[k].append((x, label, prev))
                    continue

            for weight, move, i in allowed[prev]:
                y = move[x]
                value = label + weight
                if value < dist[y]:
                    dist[y] = value
                    k = value - base + low[y & 255] + high[y >> 8]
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
    with open(os.path.join(dst, name[:-3] + '.out'), 'w') as stream:
        stream.write('\n'.join(answers) + '\n')


if __name__ == '__main__':
    # All search structures are acyclic and local to this short-lived run.
    gc.disable()
    main()
