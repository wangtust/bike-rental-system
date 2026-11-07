import random
from algorithms.bplus_tree.bplus_tree import BPlusTree

def test_basic():
    tree = BPlusTree(order=4)
    for i in [5,1,7,3,9,2,8,6,4]: tree.insert(i,str(i))
    assert tree.check()
    assert tree.get(7) == '7'
    tree.insert(7,'updated')
    assert tree.get(7) == 'updated'
    assert tree.range_query(3,5) == [(3,'3'),(4,'4'),(5,'5')]
    for i in [1,5,9,4,7,2,3,6,8]:
        assert tree.delete(i)
        assert tree.check()
    assert tree.get(7) is None
    assert tree.range_query(0,100) == []

def test_randomized():
    random.seed(2026)
    for order in (3,4,5,8):
        tree = BPlusTree(order)
        keys = list(range(500))
        random.shuffle(keys)
        for k in keys: tree.insert(k,k*k)
        assert tree.check()
        for k in range(500): assert tree.get(k) == k*k
        random.shuffle(keys)
        for k in keys:
            assert tree.delete(k)
            assert tree.check()
        assert tree.range_query(0,1000) == []
