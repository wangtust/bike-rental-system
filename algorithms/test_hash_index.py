import pytest
from algorithms.hash_index import HashIndex


def test_collision_update_and_delete():
    index = HashIndex(8)
    for key in [0, 8, 16]:
        index.insert(key, key + 1)
    assert len(index.buckets[0]) == 3
    index.insert(8, None)
    assert len(index) == 3
    assert index.delete(8)
    assert not index.delete(8)
    assert index.get(0) == 1 and index.get(16) == 17
    assert index.get(999) is None


def test_resize_preserves_all_values():
    index = HashIndex()
    for key in range(-500, 500):
        index.insert(key, key * key)
    assert len(index.buckets) > 8
    assert len(index) == 1000
    for key in range(-500, 500):
        assert index.get(key) == key * key
        assert index.delete(key)
    assert len(index) == 0


def test_invalid_capacity_and_key():
    with pytest.raises(ValueError):
        HashIndex(3)
    with pytest.raises(TypeError):
        HashIndex().insert('card', 1)
