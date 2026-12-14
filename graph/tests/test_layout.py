"""The layered layout `draw --svg` draws with and Mermaid's declaration order follows: the crossing count on small
hand-made drawings, the order that cuts crossings on planted cases, and the positions along each layer."""
import itertools
import random

import pytest

from specgraph import layout


# ---------- the count ----------
@pytest.mark.parametrize("order, pieces, expected", [
    ([["a", "b"], ["c", "d"]], [("a", "c"), ("b", "d")], 0),                     # parallel
    ([["a", "b"], ["c", "d"]], [("a", "d"), ("b", "c")], 1),                     # an X
    ([["a", "b"], ["c", "d"]], [("d", "a"), ("c", "b")], 1),                     # either way round
    ([["a", "b"], ["c"]], [("a", "c"), ("b", "c")], 0),                          # a shared end never crosses
    ([["a"], ["c", "d"]], [("a", "d"), ("a", "c")], 0),
    ([["a", "b", "c"], ["x", "y", "z"]], [(u, v) for u in "abc" for v in "xyz"], 9),   # K3,3: 3 x 3 pairs
    ([["a", "b"], ["c", "d"], ["e", "f"]], [("a", "d"), ("b", "c"), ("c", "e"), ("d", "f")], 1),  # per gap
])
def test_crossings_on_hand_made_drawings(order, pieces, expected):
    assert layout.crossings(order, pieces) == expected


def test_a_piece_must_join_neighbouring_layers():
    with pytest.raises(ValueError):
        layout.crossings([["a"], ["b"], ["c"]], [("a", "c")])


def test_a_long_link_is_split_at_every_layer_it_passes():
    rank = {"a": 0, "b": 3, "c": 1}
    chains, pieces = layout.split(rank, [("a", "b"), ("b", "c")])
    assert chains[0][0] == "a" and chains[0][-1] == "b" and len(chains[0]) == 4
    assert all(layout.is_waypoint(k) for k in chains[0][1:-1])
    assert chains[1] == ["c", layout.waypoint(1, 2), "b"]                         # from its upper end down
    assert len(pieces) == 3 + 2
    with pytest.raises(ValueError):
        layout.split({"a": 1, "b": 1}, [("a", "b")])


def test_a_long_link_crosses_what_it_passes():
    # a over two layers, from the left of the top to the right of the bottom; b-e on the middle layer's right
    rank = {"a": 0, "b": 0, "m": 1, "x": 2, "y": 2}
    chains, pieces = layout.split(rank, [("a", "y"), ("b", "m"), ("m", "x")])
    w = chains[0][1]
    assert layout.crossings([["a", "b"], ["m", w], ["x", "y"]], pieces) == 1     # a's waypoint right of m: a-w x b-m
    assert layout.crossings([["a", "b"], [w, "m"], ["x", "y"]], pieces) == 1     # left of it: w-y x m-x
    assert layout.crossings([["b", "a"], ["m", w], ["x", "y"]], pieces) == 0


# ---------- the order ----------
def planted(layers=5, width=6, seed=1):
    """A drawing with an order that has no crossing (a ladder of chains with rungs to the next chain), its layers
    shuffled."""
    rnd = random.Random(seed)
    good = [[f"n{j}-{i}" for i in range(width)] for j in range(layers)]
    pieces = [(good[j][i], good[j + 1][i]) for j in range(layers - 1) for i in range(width)]
    pieces += [(good[j][i], good[j + 1][i + 1]) for j in range(layers - 1) for i in range(width - 1) if (i + j) % 2]
    assert layout.crossings(good, pieces) == 0
    return [rnd.sample(layer, len(layer)) for layer in good], pieces


def test_the_order_removes_every_crossing_of_a_planted_drawing():
    shuffled, pieces = planted()
    assert layout.crossings(shuffled, pieces) > 20
    order, n = layout.order_layers(shuffled, pieces)
    assert n == 0 == layout.crossings(order, pieces)
    assert [sorted(a) for a in order] == [sorted(a) for a in shuffled]          # every key kept, on its layer


def test_the_order_never_ends_worse_than_it_began_and_is_the_same_every_time():
    rnd = random.Random(5)
    for _ in range(20):
        layers = [[f"{j}.{i}" for i in range(rnd.randint(1, 6))] for j in range(4)]
        pieces = list({(rnd.choice(layers[j]), rnd.choice(layers[j + 1])) for j in range(3) for _ in range(6)})
        order, n = layout.order_layers(layers, pieces)
        assert n == layout.crossings(order, pieces) <= layout.crossings(layers, pieces)
        assert layout.order_layers(layers, pieces) == (order, n)


def test_the_order_finds_the_fewest_crossings_of_small_drawings():
    # every order of two small layers tried: the layout reaches the least of them
    rnd = random.Random(2)
    for _ in range(15):
        top, bottom = list("abcd"), list("wxyz")
        pieces = list({(rnd.choice(top), rnd.choice(bottom)) for _ in range(7)})
        least = min(layout.crossings([list(t), list(b)], pieces)
                    for t in itertools.permutations(top) for b in itertools.permutations(bottom))
        assert layout.order_layers([top, bottom], pieces)[1] == least


# ---------- the positions ----------
def test_positions_keep_the_order_and_the_gap_and_pull_links_straight():
    order = [["a", "b"], ["c"], ["d", "e"]]
    pieces = [("a", "c"), ("c", "e")]
    size = {"a": 100, "b": 60, "c": 80, "d": 50, "e": 50}.get
    x = layout.positions(order, pieces, size, 20)
    for layer in order:
        for u, v in zip(layer, layer[1:]):
            assert x[v] - x[u] >= (size(u) + size(v)) / 2 + 20 - 1e-6
    assert min(x[k] - size(k) / 2 for k in x) == pytest.approx(0)
    assert abs(x["c"] - (x["a"] + x["e"]) / 2) < 1                              # between what it joins
