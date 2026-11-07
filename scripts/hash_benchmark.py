"""Compare scan, educational B+ tree, and hash index on equality lookups."""
import random
import statistics
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from algorithms.hash_index import HashIndex
from algorithms.bplus_tree.bplus_tree import BPlusTree


def benchmark(n=10000, queries=1000):
    records=list(range(n))
    tree=BPlusTree(32)
    h=HashIndex()
    for x in records:
        tree.insert(x, x*x)
        h.insert(x, x*x)
    rng=random.Random(42)
    keys=[rng.randint(0,n-1) for _ in range(queries)]
    def timing(f):
        st=time.perf_counter()
        for key in keys: assert f(key)==key*key
        return round((time.perf_counter()-st)*1000,3)
    methods={'linear_scan':lambda x: next((i*i for i in records if i==x),None),
             'bplus_tree':tree.get,'hash_index':h.get}
    for name,fn in methods.items(): print(f'{name}: {timing(fn):.3f}ms / {queries} exact searches')
    print('B+ tree additionally supports ordered range queries; hash table does not.')

if __name__=='__main__': benchmark()
