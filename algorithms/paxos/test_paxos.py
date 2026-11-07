from algorithms.paxos.paxos import Paxos

def test_majority_and_safety():
    p=Paxos(5)
    p.acceptors[4].online=False
    ok,val=p.propose(10,'A')
    assert ok and val=='A'
    ok,val=p.propose(20,'B')
    assert ok and val=='A'  # Cannot choose different value after majority accepted A

def test_no_majority():
    p=Paxos(5)
    for a in p.acceptors[2:]: a.online=False
    ok,_=p.propose(1,'X')
    assert not ok
    for a in p.acceptors: a.online=True
    ok,val=p.propose(2,'X')
    assert ok and val=='X'
