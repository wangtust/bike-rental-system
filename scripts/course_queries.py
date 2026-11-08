"""Equivalent 3-table JOIN before/after index optimization; save every sample and plan."""
import statistics
import time
from course_common import engine, text, save, require_oceanbase, digest_rows

# Fixed card cohort; same predicates, grouping and deterministic ordering.
BASE = '''SELECT u.id, u.full_name, COUNT(r.id) AS total_rides, SUM(r.amount) AS total_spend
FROM users u JOIN rfid_cards c ON c.user_id=u.id
JOIN rental_records r {hint} ON {join_condition}
WHERE c.card_no IN ('RFID-PERF-0000001','RFID-PERF-0001000','RFID-PERF-0010000')
AND r.status='finished'
GROUP BY u.id,u.full_name ORDER BY u.id'''

def measure(c, sql, repeats):
    rows=c.execute(text(sql)).fetchall()  # warmup and equality evidence
    samples=[]
    for _ in range(repeats):
        begin=time.perf_counter()
        actual=c.execute(text(sql)).fetchall()
        samples.append(round((time.perf_counter()-begin)*1000,4))
        assert digest_rows(actual)==digest_rows(rows)
    return {'sql':sql,'rows':len(rows),'result_sha256':digest_rows(rows),
            'samples_ms':samples,'median_ms':statistics.median(samples),
            'explain':[list(r) for r in c.execute(text('EXPLAIN '+sql))]}

def main():
    version=require_oceanbase()
    with engine.connect() as c:
        counts={t:c.scalar(text(f'SELECT COUNT(*) FROM {t}')) for t in
                ['users','rfid_cards','bicycles','recharge_terminals','rental_records','recharge_records']}
        assert min(counts.values())>=100000, counts
        # Hide both rental secondary indexes to provide a scan baseline.
        before=measure(c,BASE.format(hint='IGNORE INDEX (ix_rental_card_started, ix_rental_bike_status)',join_condition='(r.card_id + 0)=c.id'),5)
        after=measure(c,BASE.format(hint='FORCE INDEX (ix_rental_card_started)',join_condition='r.card_id=c.id'),5)
        assert before['rows']>0 and before['result_sha256']==after['result_sha256']
        index={}
        for name,hint in [('without_index','IGNORE INDEX (ix_rental_card_started, ix_rental_bike_status)'),
                          ('with_index','FORCE INDEX (ix_rental_card_started)')]:
            index[name]=measure(c,f'SELECT COUNT(*) FROM rental_records {hint} WHERE card_id = '
                "(SELECT id FROM rfid_cards WHERE card_no='RFID-PERF-0001000')",30)
        assert index['without_index']['result_sha256']==index['with_index']['result_sha256']
        save('queries',{'version':version,'counts':counts,'join':{'before':before,'after':after,
             'speedup':before['median_ms']/after['median_ms']},'index':index,
             'method':'Warm each query once; fetch all rows; 5 JOIN / 30 index samples. JOIN removes a numeric expression from the join key and enables the suitable index; single-table experiment isolates index effect. Not an optimizer failure claim.'})
if __name__=='__main__':main()
