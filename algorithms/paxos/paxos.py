"""Single-Decree Paxos classroom simulation.
No network, persistence, elections, or log replication; NOT production consensus.
"""
from dataclasses import dataclass
from typing import Any

@dataclass
class Acceptor:
    name: str
    online: bool = True
    promised: int = -1
    accepted_n: int = -1
    accepted_value: Any = None

    def prepare(self, ballot: int):
        if not self.online or ballot <= self.promised: return None
        self.promised = ballot
        return (self.accepted_n, self.accepted_value)

    def accept(self, ballot: int, value):
        if not self.online or ballot < self.promised: return False
        self.promised = ballot
        self.accepted_n = ballot
        self.accepted_value = value
        return True

class Paxos:
    def __init__(self, count=5):
        if count < 3 or count%2==0: raise ValueError('Use odd count >= 3')
        self.acceptors = [Acceptor(f'A{i}') for i in range(count)]
        self.chosen = None
        self.logs = []

    def propose(self, ballot: int, value):
        majority = len(self.acceptors)//2 + 1
        promises = []
        for a in self.acceptors:
            answer = a.prepare(ballot)
            if answer is not None: promises.append((a,answer))
        self.logs.append(f'Prepare ballot={ballot}, Promises={len(promises)}/{len(self.acceptors)}')
        if len(promises)<majority:
            self.logs.append('No majority: proposal rejected')
            return False, None
        # Paxos safety rule: carry forward highest accepted proposal value.
        accepted = [v for _, (n, v) in promises if n >= 0]
        if accepted:
            n, chosen_value = max((n,v) for _, (n,v) in promises if n >= 0)
            value = chosen_value
        votes = sum(a.accept(ballot,value) for a,_ in promises)
        success = votes>=majority
        if success: self.chosen = value
        self.logs.append(f'Accept ballot={ballot}, votes={votes}, chosen={value if success else None}')
        return success, value if success else None

if __name__ == '__main__':
    p = Paxos(5)
    p.acceptors[-1].online=False
    print('提案 100:',p.propose(100,'租车成功'))
    print('更高提案 200:',p.propose(200,'租车失败（不能覆盖已选值）'))
    print('\n'.join(p.logs))
