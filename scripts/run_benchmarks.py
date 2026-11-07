"""Read-only JOIN and index benchmarks, output JSON for the assignment report."""
import json
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'backend'))
from sqlalchemy import text
from app.db import SessionLocal, IS_SQLITE

Q = {
    'multi_table_join': '''SELECT u.id, u.full_name, COUNT(r.id) AS total_rides, SUM(r.amount) AS total_spend
      FROM users u JOIN rfid_cards c ON c.user_id=u.id
      JOIN rental_records r ON r.card_id=c.id
      WHERE r.status='finished'
      GROUP BY u.id,u.full_name ORDER BY total_rides DESC LIMIT 100''',
    'frequent_bike': '''SELECT b.bike_no, COUNT(r.id) AS cnt FROM bicycles b
      JOIN rental_records r ON r.bicycle_id=b.id
      GROUP BY b.id,b.bike_no ORDER BY cnt DESC LIMIT 100'''
}

def measure(db,statement,repeats=5):
    samples=[]
    for _ in range(repeats):
        start=time.perf_counter()
        db.execute(text(statement)).fetchall()
        samples.append(round((time.perf_counter()-start)*1000,3))
    return {'samples_ms':samples,'median_ms':round(statistics.median(samples),3)}

def main():
    with SessionLocal() as db:
        result={'timestamp':datetime.now().isoformat(),'database':'SQLite' if IS_SQLITE else 'OceanBase','queries':{}}
        for label,query in Q.items():
            stats=measure(db,query)
            explain='EXPLAIN QUERY PLAN '+query if IS_SQLITE else 'EXPLAIN '+query
            plan=db.execute(text(explain)).fetchall()
            result['queries'][label]={**stats,'plan':[str(tuple(x)) for x in plan]}
            print(label,stats['median_ms'],'ms')
    out=Path(__file__).resolve().parents[1] / 'results'
    out.mkdir(exist_ok=True)
    path=out/'query_benchmark.json'
    path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Results:',path)

if __name__=='__main__': main()
