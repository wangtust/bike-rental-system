"""Concurrent attempts to rent exactly one bike; verifies at most one succeeds.
Only run with OceanBase (SQLite preview does NOT implement SELECT FOR UPDATE).
"""
import argparse
import concurrent.futures
import os
import sys
import time
import uuid
from decimal import Decimal
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from sqlalchemy import select, func
from sqlalchemy.exc import OperationalError
from app.db import SessionLocal, IS_SQLITE
from app.models import User, Card, Bicycle, Rental
from app.security import hash_password
from app.services import rent_bike


def run(n):
    if IS_SQLITE:
        raise SystemExit('SQLite lacks SELECT FOR UPDATE row locks; switch DATABASE_URL to OceanBase for valid concurrency results.')
    suffix=uuid.uuid4().hex[:8]
    with SessionLocal() as db:
        user=User(username=f'load{suffix}',full_name='并发测试',phone=f'139{int(suffix,16)%1000000000:09d}',password_hash=hash_password('test-only'),role='customer')
        db.add(user)
        db.flush()
        bike=Bicycle(bike_no='LOAD-'+suffix,location='实验站')
        db.add(bike)
        db.flush()
        cards=[Card(card_no=f'LC-{suffix}-{i}',user_id=user.id,balance=Decimal('50.00')) for i in range(n)]
        db.add_all(cards)
        db.commit()
        bike_id=bike.id
        card_ids=[c.id for c in cards]
    def attempt(card_id):
        with SessionLocal() as db:
            begin=time.perf_counter()
            try:
                record=rent_bike(db,card_id,bike_id)
                return {'ok':True,'id':record.id,'latency_ms':(time.perf_counter()-begin)*1000}
            except Exception as exc:
                return {'ok':False,'error':str(exc),'latency_ms':(time.perf_counter()-begin)*1000}
    with concurrent.futures.ThreadPoolExecutor(max_workers=n) as executor:
        results=list(executor.map(attempt,card_ids))
    successes=sum(r['ok'] for r in results)
    with SessionLocal() as db:
        renting=db.scalar(select(func.count()).select_from(Rental).where(Rental.bicycle_id==bike_id,Rental.status=='renting'))
    print({'client_count':n,'successes':successes,'conflicts':n-successes,
           'open_rentals_for_one_bike':renting,'mean_latency_ms':round(sum(r['latency_ms'] for r in results)/n,2)})
    assert successes==renting==1, 'Transaction safety violation'

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--clients',type=int,default=10)
    n=p.parse_args().clients
    if not 2<=n<=100: raise SystemExit('2 <= clients <= 100')
    run(n)
