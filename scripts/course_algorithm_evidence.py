"""Run the assignment's algorithm examples and their tests in a real terminal."""
import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('case', choices=['bplus', 'serializability', 'paxos', 'hash'])
    case = parser.parse_args().case
    print('Algorithm:', case, flush=True)
    if case == 'bplus':
        from algorithms.bplus_tree.bplus_tree import BPlusTree
        tree = BPlusTree(4)
        keys = [5, 1, 7, 3, 9, 2, 8, 6, 4]
        for key in keys:
            tree.insert(key, str(key))
        assert tree.check() and tree.get(7) == '7'
        print('Build / insert:', keys)
        print('Lookup 7:', tree.get(7))
        print('Range [3, 5]:', tree.range_query(3, 5))
        for key in keys:
            assert tree.delete(key) and tree.check()
        assert tree.range_query(0, 100) == []
        print('Delete all keys; range [0, 100]:', tree.range_query(0, 100))
        target = 'algorithms/bplus_tree/test_bplus_tree.py'
    elif case == 'serializability':
        from algorithms.serializability.serializability import analyze
        schedules = [ [('T1','R','A'),('T1','W','A'),('T2','R','A')],
                      [('T1','W','A'),('T2','R','A'),('T2','W','B'),('T1','R','B')],
                      [('T1','R','A'),('T2','R','A')] ]
        for schedule, expected in zip(schedules, [True, False, True]):
            result = analyze(schedule)
            assert result['serializable'] == expected
            print('Input:', schedule)
            print('Edges:', result['edges'])
            print('Serializable:', result['serializable'], 'order:', result['serial_order'])
        target = 'algorithms/serializability/test_serializability.py'
    elif case == 'paxos':
        from algorithms.paxos.paxos import Paxos
        p = Paxos(5)
        p.acceptors[-1].online = False
        assert p.propose(10, 'A') == (True, 'A')
        assert p.propose(20, 'B') == (True, 'A')
        print('5 acceptors, 1 offline; propose A then B:')
        print('\n'.join(p.logs))
        p = Paxos(5)
        for a in p.acceptors[2:]: a.online = False
        assert p.propose(1, 'X') == (False, None)
        for a in p.acceptors: a.online = True
        assert p.propose(2, 'X') == (True, 'X')
        print('No majority, then restore online acceptors:')
        print('\n'.join(p.logs))
        target = 'algorithms/paxos/test_paxos.py'
    else:
        from algorithms.hash_index import HashIndex
        index = HashIndex(8)
        for key in [0, 8, 16]: index.insert(key, key + 1)
        print('Colliding keys [0, 8, 16], bucket 0:', index.buckets[0])
        index.insert(8, 99)
        assert index.get(8) == 99 and len(index) == 3
        print('Update key 8:', index.get(8), 'size:', len(index))
        assert index.delete(8) and index.get(8) is None
        print('Delete key 8; remaining bucket:', index.buckets[0])
        for key in range(1000): index.insert(key, key * key)
        assert all(index.get(key) == key * key for key in range(1000))
        print('After inserting 1000 keys: buckets =', len(index.buckets), '; all values verified')
        target = 'algorithms/test_hash_index.py'
    print('Example assertions: PASSED', flush=True)
    command = [sys.executable, '-m', 'pytest', '-v', '--color=no', target]
    print('$ python -m pytest -v', target, flush=True)
    subprocess.run(command, cwd=ROOT, check=True)


if __name__ == '__main__':
    main()
