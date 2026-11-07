"""Conflict serializability by precedence graph and topological sort.
Each operation is (transaction_id, operation ['R'|'W'], data_item).
"""
from collections import defaultdict, deque

def analyze(schedule: list[tuple[str,str,str]]) -> dict:
    transactions = list(dict.fromkeys(op[0] for op in schedule))
    graph = {t:set() for t in transactions}
    conflicts = []
    for i, (t1, mode1, item1) in enumerate(schedule):
        if mode1 not in ('R','W'): raise ValueError('operation must be R or W')
        for t2, mode2, item2 in schedule[i+1:]:
            if t1 != t2 and item1 == item2 and (mode1=='W' or mode2=='W'):
                graph[t1].add(t2)
                conflicts.append((t1,t2,item1))
    indegree = {t:0 for t in transactions}
    for neighbors in graph.values():
        for target in neighbors: indegree[target] += 1
    queue = deque(t for t in transactions if indegree[t] == 0)
    order = []
    while queue:
        t = queue.popleft()
        order.append(t)
        for next_t in sorted(graph[t]):
            indegree[next_t] -= 1
            if indegree[next_t] == 0: queue.append(next_t)
    return {'serializable': len(order)==len(transactions),
            'serial_order': order if len(order)==len(transactions) else None,
            'edges': {t:sorted(v) for t,v in graph.items()}, 'conflicts': conflicts}

if __name__ == '__main__':
    ok = [('T1','R','A'),('T1','W','A'),('T2','R','A'),('T2','W','B')]
    cycle = [('T1','W','A'),('T2','W','A'),('T2','W','B'),('T1','W','B')]
    print('可串行化案例:',analyze(ok))
    print('不可串行化案例:',analyze(cycle))
