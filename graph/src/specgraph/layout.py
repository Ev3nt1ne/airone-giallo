"""A layered drawing, laid out so that as few links as possible cross. Pure: no I/O, no graph semantics.

The drawing is a stack of layers (rows of `draw --svg`, top to bottom). Each node sits on one layer; a link that spans
several layers is split at each layer it passes through by a waypoint, so every piece of a link joins two neighbouring
layers. Two pieces between the same two layers cross exactly when their ends are in opposite orders, and pieces that
share an end never cross; the drawing's crossings are counted that way (`crossings`), and the order within each layer
is chosen to make that count small (`order_layers`): barycentre sweeps, each followed by transposition of neighbours,
the best order seen kept. The positions along each layer (`positions`) then pull each node towards the mean of its
neighbours, keeping the order and a minimum gap, so links run as straight as the order allows.
"""


def waypoint(link, layer):
    """The key of the waypoint a link passes through on a layer: a tuple, so no node ID can collide with it."""
    return ("·", link, layer)


def is_waypoint(key):
    return isinstance(key, tuple) and key[:1] == ("·",)


def split(rank, links):
    """Each link as its chain of keys, one per layer from its upper end to its lower end, waypoints between.

    rank: {node: layer}; links: [(a, b)] with rank[a] != rank[b]. Returns (chains, pieces): chains[i] is link i's
    keys in layer order, pieces is every (upper key, lower key) of neighbouring layers."""
    chains, pieces = [], []
    for i, (a, b) in enumerate(links):
        if rank[a] == rank[b]:
            raise ValueError(f"a link within one layer cannot be drawn between layers: {a} - {b}")
        top, bottom = (a, b) if rank[a] < rank[b] else (b, a)
        chain = [top] + [waypoint(i, r) for r in range(rank[top] + 1, rank[bottom])] + [bottom]
        chains.append(chain)
        pieces += list(zip(chain, chain[1:]))
    return chains, pieces


def crossings(order, pieces):
    """How many pairs of pieces cross. order: the layers, each a list of keys in drawing order; pieces: (a, b) pairs
    of keys on neighbouring layers. Two pieces cross when their ends are in strictly opposite orders: pieces that share
    an end do not cross."""
    pos, lay = _index(order)
    gaps = {}
    for a, b in pieces:
        if lay[a] > lay[b]:
            a, b = b, a
        if lay[b] != lay[a] + 1:
            raise ValueError(f"a piece must join neighbouring layers: {a} - {b}")
        gaps.setdefault(lay[a], []).append((pos[a], pos[b]))
    total = 0
    for segs in gaps.values():
        segs.sort()
        for i, (a1, b1) in enumerate(segs):
            for a2, b2 in segs[i + 1:]:
                if a1 < a2 and b1 > b2:
                    total += 1
    return total


def _index(order):
    pos, lay = {}, {}
    for j, layer in enumerate(order):
        for i, k in enumerate(layer):
            pos[k], lay[k] = i, j
    return pos, lay


def _neighbours(order, pieces):
    _, lay = _index(order)
    up = {k: [] for layer in order for k in layer}
    down = {k: [] for layer in order for k in layer}
    for a, b in pieces:
        if lay[a] > lay[b]:
            a, b = b, a
        down[a].append(b)
        up[b].append(a)
    return up, down


def _pair_cost(u, v, nbrs, pos):
    """Crossings among the pieces from u and v to one neighbouring layer, with u placed before v."""
    return sum(1 for x in nbrs[u] for y in nbrs[v] if pos[x] > pos[y])


def _transpose(order, up, down, pos):
    """Swap neighbours on a layer while a swap removes crossings with both neighbouring layers."""
    better = True
    while better:
        better = False
        for layer in order:
            for i in range(len(layer) - 1):
                u, v = layer[i], layer[i + 1]
                now = _pair_cost(u, v, up, pos) + _pair_cost(u, v, down, pos)
                swapped = _pair_cost(v, u, up, pos) + _pair_cost(v, u, down, pos)
                if swapped < now:
                    layer[i], layer[i + 1] = v, u
                    pos[u], pos[v] = i + 1, i
                    better = True


def _sift(order, up, down, pos):
    """Move each key, one at a time, to the place in its layer where its links cross fewest others."""
    for layer in order:
        for k in sorted(layer, key=lambda k: -(len(up[k]) + len(down[k]))):
            rest = [x for x in layer if x != k]
            # the crossings k adds at each place, relative to the first: passing v adds cost(v, k) - cost(k, v)
            best_at, best_d, d = 0, 0, 0
            for i, v in enumerate(rest):
                d += (_pair_cost(v, k, up, pos) + _pair_cost(v, k, down, pos)
                      - _pair_cost(k, v, up, pos) - _pair_cost(k, v, down, pos))
                if d < best_d:
                    best_at, best_d = i + 1, d
            layer[:] = rest[:best_at] + [k] + rest[best_at:]
            for i, x in enumerate(layer):
                pos[x] = i


def _improve(order, pieces, up, down, sweeps):
    """Barycentre sweeps down and up, each followed by transposition and sifting; the best order seen."""
    best, best_n = [list(layer) for layer in order], crossings(order, pieces)
    for s in range(sweeps):
        if best_n == 0:
            break
        pos, _ = _index(order)
        rng = range(1, len(order)) if s % 2 == 0 else range(len(order) - 2, -1, -1)
        nbrs = up if s % 2 == 0 else down
        for j in rng:
            layer = order[j]
            key = {k: (sum(pos[x] for x in nbrs[k]) / len(nbrs[k]) if nbrs[k] else pos[k]) for k in layer}
            layer.sort(key=lambda k: key[k])        # stable: a tie keeps the order before
            for i, k in enumerate(layer):
                pos[k] = i
        _transpose(order, up, down, pos)
        _sift(order, up, down, pos)
        _transpose(order, up, down, pos)
        n = crossings(order, pieces)
        if n < best_n:
            best, best_n = [list(layer) for layer in order], n
        elif s > 3 and n >= best_n and s % 2:
            break                                   # a down and an up sweep found nothing better
    return best, best_n


def order_layers(order, pieces, sweeps=24, restarts=12):
    """The layers reordered to cut crossings, with the count left: from the order given, then from `restarts`
    shuffles of it, barycentre sweeps down and up, each followed by transposition and sifting; the order with the
    fewest crossings wins. The shuffles are seeded, so the same input always gives the same output."""
    import random
    up, down = _neighbours(order, pieces)
    best, best_n = _improve([list(layer) for layer in order], pieces, up, down, sweeps)
    rnd = random.Random(0)
    for _ in range(restarts):
        if best_n == 0:
            break
        o, n = _improve([rnd.sample(layer, len(layer)) for layer in order], pieces, up, down, sweeps)
        if n < best_n:
            best, best_n = o, n
    return best, best_n


def _isotonic(target, weight):
    """The non-decreasing sequence nearest the targets in weighted least squares (pool adjacent violators)."""
    blocks = []                                     # [value, weight, count]
    for t, w in zip(target, weight):
        blocks.append([t, w, 1])
        while len(blocks) > 1 and blocks[-2][0] > blocks[-1][0]:
            v2, w2, n2 = blocks.pop()
            v1, w1, n1 = blocks.pop()
            blocks.append([(v1 * w1 + v2 * w2) / (w1 + w2), w1 + w2, n1 + n2])
    out = []
    for v, _, n in blocks:
        out += [v] * n
    return out


def positions(order, pieces, size, gap, sweeps=12, waypoint_weight=4.0):
    """Each key's centre along its layer: the order kept, neighbours at least `gap` apart edge to edge (`size(key)`
    is a key's extent along the layer), each pulled to the mean of its neighbours on the layers above and below.
    Waypoints weigh more, so a long link runs straight. Returns {key: centre}, the leftmost edge at 0."""
    up, down = _neighbours(order, pieces)
    x = {}
    for layer in order:
        at = 0.0
        for k in layer:
            x[k] = at + size(k) / 2
            at += size(k) + gap
    for s in range(sweeps):
        for layer in (order if s % 2 == 0 else order[::-1]):
            if not layer:
                continue
            offs, at = [], 0.0
            for i, k in enumerate(layer):
                if i:
                    at += (size(layer[i - 1]) + size(k)) / 2 + gap
                offs.append(at)
            target, weight = [], []
            for k, off in zip(layer, offs):
                ns = up[k] + down[k]
                want = sum(x[n] for n in ns) / len(ns) if ns else x[k]
                target.append(want - off)
                weight.append((waypoint_weight if is_waypoint(k) else 1.0) * (1 if ns else 0.05))
            for k, v, off in zip(layer, _isotonic(target, weight), offs):
                x[k] = v + off
    left = min(x[k] - size(k) / 2 for k in x) if x else 0.0
    return {k: v - left for k, v in x.items()}
