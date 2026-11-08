import sys
from course_common import ROOT,save
sys.path.insert(0,str(ROOT))
from algorithms.bplus_tree.bplus_tree import BPlusTree
from algorithms.serializability.serializability import analyze
from algorithms.paxos.paxos import Paxos
b=BPlusTree(4)
for k in [5,1,7,3,9,2,8,6,4]:b.insert(k,str(k))
assert b.check()
lookup=b.get(7);interval=b.range_query(3,5)
for k in [1,5,9,4,7,2,3,6,8]:assert b.delete(k) and b.check()
p=Paxos(5);p.acceptors[-1].online=False
first=p.propose(10,'A');second=p.propose(20,'B')
f=Paxos(5)
for a in f.acceptors[2:]:a.online=False
rejected=f.propose(1,'X')
for a in f.acceptors:a.online=True
recovered=f.propose(2,'X')
save('algorithms',{'bplus':{'lookup_7':lookup,'range_3_5':interval,'all_deleted_empty':b.range_query(0,100)==[]},
 'serializable':analyze([('T1','R','A'),('T1','W','A'),('T2','R','A')]),
 'cycle':analyze([('T1','W','A'),('T2','R','A'),('T2','W','B'),('T1','R','B')]),
 'paxos':{'first':first,'higher_ballot':second,'no_majority':rejected,'recovery':recovered,'logs':p.logs+f.logs}})
