import random
from decimal import Decimal

import pytest

from app.heap.indexed_min_heap import IndexedMinHeap


def D(x) -> Decimal:
    return Decimal(str(x))


def assert_heap_invariant(h: IndexedMinHeap) -> None:
    heap = h._heap
    for i in range(1, len(heap)):
        parent = (i - 1) // 2
        assert heap[parent][:2] <= heap[i][:2], f"heap property violated at {i}"
    assert len(h._positions) == len(heap)
    for key, idx in h._positions.items():
        assert heap[idx][2] == key, f"stale position for {key}"


def test_empty_heap():
    h = IndexedMinHeap()
    assert len(h) == 0
    with pytest.raises(IndexError):
        h.peek_min()
    with pytest.raises(IndexError):
        h.pop_min()


def test_single_element():
    h = IndexedMinHeap()
    h.push("a", D(5))
    assert len(h) == 1
    assert "a" in h
    assert h.peek_min() == "a"
    assert h.value_of("a") == D(5)
    assert h.pop_min() == "a"
    assert len(h) == 0
    assert "a" not in h


def test_duplicate_push_rejected():
    h = IndexedMinHeap()
    h.push("a", D(1))
    with pytest.raises(KeyError):
        h.push("a", D(2))


def test_min_selection_across_push_orders():
    for order in ([3, 1, 2], [1, 2, 3], [3, 2, 1], [2, 3, 1]):
        h = IndexedMinHeap()
        for v in order:
            h.push(f"n{v}", D(v))
        assert_heap_invariant(h)
        assert h.peek_min() == "n1"


def test_ties_broken_by_insertion_order():
    h = IndexedMinHeap()
    h.push("first", D(10))
    h.push("second", D(10))
    h.push("third", D(10))
    assert h.peek_min() == "first"
    h.increment("first", D(1))
    assert h.peek_min() == "second"


def test_update_the_current_min_upward():
    h = IndexedMinHeap()
    for name, v in [("a", 1), ("b", 2), ("c", 3)]:
        h.push(name, D(v))
    h.update("a", D(100))
    assert_heap_invariant(h)
    assert h.peek_min() == "b"
    assert h.value_of("a") == D(100)


def test_update_a_leaf_downward_to_become_min():
    h = IndexedMinHeap()
    for name, v in [("a", 1), ("b", 2), ("c", 3), ("d", 4)]:
        h.push(name, D(v))
    h.update("d", D(-5))
    assert_heap_invariant(h)
    assert h.peek_min() == "d"


def test_update_to_same_value_is_stable():
    h = IndexedMinHeap()
    for name, v in [("a", 1), ("b", 2)]:
        h.push(name, D(v))
    h.update("a", D(1))
    assert_heap_invariant(h)
    assert h.peek_min() == "a"


def test_increment_negative_delta():
    h = IndexedMinHeap()
    h.push("a", D(10))
    h.push("b", D(1))
    h.increment("a", D(-9.5))
    assert h.value_of("a") == D("0.5")
    assert h.peek_min() == "a"
    assert_heap_invariant(h)


def test_remove_root():
    h = IndexedMinHeap()
    for name, v in [("a", 1), ("b", 2), ("c", 3)]:
        h.push(name, D(v))
    h.remove("a")
    assert_heap_invariant(h)
    assert "a" not in h
    assert h.peek_min() == "b"


def test_remove_last_element_in_array():
    h = IndexedMinHeap()
    for name, v in [("a", 1), ("b", 2), ("c", 3)]:
        h.push(name, D(v))
    last_key = h._heap[-1][2]
    h.remove(last_key)
    assert_heap_invariant(h)
    assert last_key not in h
    assert len(h) == 2


def test_remove_only_element():
    h = IndexedMinHeap()
    h.push("a", D(1))
    h.remove("a")
    assert len(h) == 0
    assert "a" not in h


def test_remove_middle_requires_sift_up():
    h = IndexedMinHeap()
    for name, v in [("a", 0), ("b", 50), ("c", 10), ("d", 60), ("e", 70), ("f", 11)]:
        h.push(name, D(v))
    h.remove("b")
    assert_heap_invariant(h)
    assert h.peek_min() == "a"


def test_remove_missing_key_raises():
    h = IndexedMinHeap()
    h.push("a", D(1))
    with pytest.raises(KeyError):
        h.remove("nope")


def test_pop_min_drains_in_sorted_order():
    h = IndexedMinHeap()
    values = {f"n{i}": D(v) for i, v in enumerate([9, 3, 7, 1, 8, 2, 6])}
    for k, v in values.items():
        h.push(k, v)
    drained = [h.pop_min() for _ in range(len(values))]
    assert [values[k] for k in drained] == sorted(values.values())


def test_snapshot_matches_values():
    h = IndexedMinHeap()
    for name, v in [("a", 1), ("b", 2), ("c", 3)]:
        h.push(name, D(v))
    h.increment("b", D(10))
    assert h.snapshot() == {"a": D(1), "b": D(12), "c": D(3)}


def test_randomized_against_naive_reference():
    rng = random.Random(1234)
    for trial in range(30):
        h = IndexedMinHeap()
        reference: dict[str, Decimal] = {}
        for _ in range(300):
            op = rng.choice(["push", "push", "update", "increment", "remove", "peek"])
            if op == "push":
                key = f"k{rng.randrange(60)}"
                if key in reference:
                    continue
                value = D(rng.randrange(-500, 500))
                h.push(key, value)
                reference[key] = value
            elif not reference:
                continue
            elif op == "update":
                key = rng.choice(list(reference))
                value = D(rng.randrange(-500, 500))
                h.update(key, value)
                reference[key] = value
            elif op == "increment":
                key = rng.choice(list(reference))
                delta = D(rng.randrange(-100, 100))
                h.increment(key, delta)
                reference[key] += delta
            elif op == "remove":
                key = rng.choice(list(reference))
                h.remove(key)
                del reference[key]
            elif op == "peek":
                expected_min = min(reference.values())
                assert h.value_of(h.peek_min()) == expected_min

            assert_heap_invariant(h)
            assert h.snapshot() == reference
