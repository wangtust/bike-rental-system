"""Load large synthetic data in batches for OceanBase JOIN/index benchmarks.

Usage from project root:
  DATABASE_URL='mysql+pymysql://root%40test:...@127.0.0.1:2881/bike_rental' \
      python scripts/generate_data.py --rows 100000
Creates 100000 NEW rows in EACH of the six related tables (600k rows total).
No login/HTTP required; username prefix prevents accidental repeated generation.
Only run in disposable course/demo database.
"""
import argparse
import sys
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from sqlalchemy import insert, select, func
from app.db import init_schema, SessionLocal
from app.models import User, Card, Bicycle, Rental, Terminal, Recharge, utc_now
from app.security import hash_password


def chunks(values, size=1000):
    for start in range(0,len(values),size): yield values[start:start+size]


def insert_all(db, model, rows):
    for chunk in chunks(rows):
        db.execute(insert(model),chunk)
        db.commit()
    print(f'  {model.__tablename__}: inserted {len(rows):,} records')


def generate(n):
    if n < 1: raise ValueError('rows must be >= 1')
    init_schema()
    with SessionLocal() as db:
        existing=db.scalar(select(func.count()).select_from(User).where(User.username.like('perfuser%')))
        if existing: raise SystemExit('Existing perfuser* data found; use a fresh demo database to avoid duplicates.')
        pw=hash_password('benchmark-only')
        insert_all(db, User, [{'username':f'perfuser{i:07d}','full_name':f'压测用户{i}',
                 'phone':f'139{i:09d}','password_hash':pw,'role':'customer','created_at':utc_now()} for i in range(n)])
        user_ids=list(db.scalars(select(User.id).where(User.username.like('perfuser%')).order_by(User.id)))
        insert_all(db, Card, [{'card_no':f'RFID-PERF-{i:07d}','user_id':uid,'balance':Decimal('100.00'),
                              'status':'active','created_at':utc_now()} for i,uid in enumerate(user_ids)])
        card_ids=list(db.scalars(select(Card.id).where(Card.card_no.like('RFID-PERF-%')).order_by(Card.id)))
        insert_all(db, Bicycle, [{'bike_no':f'BIKE-PERF-{i:07d}','model':'批量测试车',
                                  'location':f'站点{i%50:02d}','status':'available','created_at':utc_now()} for i in range(n)])
        bike_ids=list(db.scalars(select(Bicycle.id).where(Bicycle.bike_no.like('BIKE-PERF-%')).order_by(Bicycle.id)))
        insert_all(db, Terminal, [{'terminal_no':f'TERM-PERF-{i:07d}','name':f'自动终端{i}',
                                   'location':f'站点{i%50:02d}','status':'active'} for i in range(n)])
        terminal_ids=list(db.scalars(select(Terminal.id).where(Terminal.terminal_no.like('TERM-PERF-%')).order_by(Terminal.id)))
        now=utc_now()
        # Ensure each rental points to a real card/bike with a valid completed interval.
        insert_all(db, Rental,[{'card_id':card_ids[i], 'bicycle_id':bike_ids[(i*73)%n],
                                 'rented_at':now-timedelta(days=i%60,hours=i%12+1),
                                 'returned_at':now-timedelta(days=i%60,hours=i%12),
                                 'amount':Decimal('2.00'),'status':'finished'} for i in range(n)])
        insert_all(db, Recharge,[{'card_id':card_ids[i], 'terminal_id':terminal_ids[i],
                                   'amount':Decimal('20.00'), 'balance_before':Decimal('80.00'),
                                   'balance_after':Decimal('100.00'),
                                   'created_at':now-timedelta(days=i%60)} for i in range(n)])
    print(f'Done: 6 × {n:,} new rows. These are synthetic benchmark data, not real money transactions.')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--rows',type=int,default=100000)
    generate(parser.parse_args().rows)
