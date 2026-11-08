"""Controlled check/write race versus production row locks, in disposable fixtures only."""
import concurrent.futures
import statistics
import threading
import time
import uuid
from decimal import Decimal
from fastapi import HTTPException
from sqlalchemy import create_engine, select, func, delete
from sqlalchemy.orm import sessionmaker
from course_common import engine, save, require_oceanbase
from app.db import enforce_transaction_mode
from app.models import User,Card,Bicycle,Rental
from app.security import hash_password
from app.services import rent_bike


def trial(n, mode, round_no):
    tag='RACE-'+uuid.uuid4().hex[:12]
    local=create_engine(engine.url,pool_size=n+1,max_overflow=0,pool_timeout=60,pool_pre_ping=True)
    enforce_transaction_mode(local)
    Session=sessionmaker(bind=local,expire_on_commit=False)
    with Session() as s:
        u=User(username=tag,phone=tag,full_name='隔离并发实验',password_hash=hash_password('experiment'),role='customer')
        b=Bicycle(bike_no=tag,location='隔离实验站')
        s.add_all([u,b]);s.flush()
        cards=[Card(card_no=f'{tag}-{i}',user_id=u.id,balance=Decimal('50')) for i in range(n)]
        s.add_all(cards);s.commit()
        uid,bid=u.id,b.id
        ids=[c.id for c in cards]
    barrier=threading.Barrier(n,timeout=90)
    def worker(cid):
        begin=time.perf_counter()
        try:
            if mode=='unsafe':
                # All participants see available before any write is allowed.
                # This explicit rendezvous makes the vulnerable interleaving reproducible.
                with Session() as s:
                    available=s.get(Bicycle,bid).status=='available'
                barrier.wait()
                if not available: return {'outcome':'conflict','ms':(time.perf_counter()-begin)*1000}
                with Session() as s:
                    s.execute(Bicycle.__table__.update().where(Bicycle.id==bid).values(status='rented'))
                    s.add(Rental(card_id=cid,bicycle_id=bid,status='renting'))
                    s.commit()
            else:
                barrier.wait()
                with Session() as s: rent_bike(s,cid,bid)
            return {'outcome':'success','ms':(time.perf_counter()-begin)*1000}
        except HTTPException as e:
            return {'outcome':'conflict' if e.status_code==409 else 'error','error':str(e.detail),'ms':(time.perf_counter()-begin)*1000}
        except Exception as e:
            return {'outcome':'error','error':str(e),'ms':(time.perf_counter()-begin)*1000}
    begin=time.perf_counter()
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=n) as pool:
            results=list(pool.map(worker,ids))
        elapsed=time.perf_counter()-begin
        with Session() as s:
            active=s.scalar(select(func.count()).select_from(Rental).where(Rental.bicycle_id==bid,Rental.status=='renting'))
        latency=sorted(r['ms'] for r in results)
        result={'clients':n,'mode':mode,'round':round_no,
            'successes':sum(r['outcome']=='success' for r in results),
            'business_conflicts':sum(r['outcome']=='conflict' for r in results),
            'errors':[r for r in results if r['outcome']=='error'],
            'open_rentals':active,'elapsed_ms':elapsed*1000,
            'attempts_per_second':n/elapsed,'mean_latency_ms':statistics.mean(latency),
            'p95_latency_ms':latency[max(0,__import__('math').ceil(n*.95)-1)],'attempts':results}
        assert not result['errors'], result
        assert active==result['successes']
        if mode=='safe' and active!=1:
            save('concurrency_failure',result)
        if mode=='safe': assert active==1, result
        else: assert active==n
        print(f'{mode} clients={n} round={round_no} successes={active} conflicts={result["business_conflicts"]} mean={result["mean_latency_ms"]:.2f}ms',flush=True)
        return result
    finally:
        with Session.begin() as s:
            s.execute(delete(Rental).where(Rental.bicycle_id==bid))
            s.execute(delete(Card).where(Card.user_id==uid))
            s.execute(delete(Bicycle).where(Bicycle.id==bid))
            s.execute(delete(User).where(User.id==uid))
        local.dispose()


def main():
    version=require_oceanbase()
    results=[]
    for n in (1,10,100):
        for mode in ('unsafe','safe'):
            for round_no in range(1,4):
                results.append(trial(n,mode,round_no))
                save('concurrency',{'version':version,'trials':results,
                    'method':'Three rounds per 1/10/100 clients; explicit barrier forces unsafe check/write interleaving. Direct DB calls, no HTTP. Unsafe fixtures never exposed through API; all removed afterwards. Throughput counts attempts including business conflicts.'}, verbose=False)
if __name__=='__main__':main()
