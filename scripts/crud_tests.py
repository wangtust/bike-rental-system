"""Course requirement: >=10 inserts per table, 1+ update/delete per table.
Runs on the connected course database; temporary records are removed.
"""
import sys
import uuid
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from sqlalchemy import select, func
from app.db import SessionLocal, init_schema
from app.models import User, Card, Bicycle, Terminal, Rental, Recharge, utc_now
from app.security import hash_password

def main():
    init_schema()
    tag=uuid.uuid4().hex[:7]
    with SessionLocal() as db:
        users=[User(username=f'crud{tag}{i}',full_name=f'测试用户{i}',phone=f'199{int(tag,16)%100000:05d}{i:03d}',password_hash=hash_password('testpass')) for i in range(10)]
        db.add_all(users);db.flush()
        cards=[Card(card_no=f'CRD-{tag}-{i}',user_id=users[i].id,balance=Decimal('100')) for i in range(10)]
        bikes=[Bicycle(bike_no=f'BCR-{tag}-{i}',model='测试车',location='测试站') for i in range(10)]
        terms=[Terminal(terminal_no=f'TCR-{tag}-{i}',name='测试终端',location='实验室') for i in range(10)]
        db.add_all(cards+bikes+terms);db.flush()
        now=utc_now()
        rentals=[Rental(card_id=cards[i].id,bicycle_id=bikes[i].id,rented_at=now-timedelta(hours=2),
            returned_at=now-timedelta(hours=1),status='finished',amount=Decimal('2')) for i in range(10)]
        recharges=[Recharge(card_id=cards[i].id,terminal_id=terms[i].id,amount=Decimal('20'),
            balance_before=Decimal('80'),balance_after=Decimal('100')) for i in range(10)]
        db.add_all(rentals+recharges);db.commit()
        groups = [(User, users), (Card, cards), (Bicycle, bikes), (Terminal, terms),
                  (Rental, rentals), (Recharge, recharges)]
        for model, records in groups:
            count = db.scalar(select(func.count()).select_from(model).where(model.id.in_([r.id for r in records])))
            assert count == 10
            print(f'INSERT {model.__tablename__}: expected=10 actual={count}')
        print('INSERT: 6 tables × 10 rows = 60 inserted records')
        users[0].full_name='更新后的用户';cards[0].status='blocked';bikes[0].location='新站点'
        terms[0].name='新终端';rentals[0].amount=Decimal('3');recharges[0].amount=Decimal('30')
        db.commit()
        db.expire_all()
        checks = [(users[0], 'full_name', '更新后的用户'), (cards[0], 'status', 'blocked'),
                  (bikes[0], 'location', '新站点'), (terms[0], 'name', '新终端'),
                  (rentals[0], 'amount', Decimal('3')), (recharges[0], 'amount', Decimal('30'))]
        for obj, field, expected in checks:
            actual = getattr(obj, field)
            assert actual == expected
            print(f'UPDATE {obj.__tablename__}: {field}={actual}, verified')
        print('UPDATE: 1 record in each of 6 tables')
        deleted_ids = [(model, records[0].id) for model, records in groups]
        # Deletion must respect foreign key order.
        for obj in (rentals[0],recharges[0]): db.delete(obj)
        db.commit()
        for obj in (cards[0],bikes[0],terms[0]): db.delete(obj)
        db.commit()
        db.delete(users[0]); db.commit()
        for model, deleted_id in deleted_ids:
            count = db.scalar(select(func.count()).select_from(model).where(model.id == deleted_id))
            assert count == 0
            print(f'DELETE {model.__tablename__}: id={deleted_id}, remaining={count}')
        print('DELETE: 1 record in each of 6 tables (dependent rows first)')
        # Clean remaining records in dependency-aware groups.
        for obj in (rentals[1:]+recharges[1:]): db.delete(obj)
        db.commit()
        for obj in (cards[1:]+bikes[1:]+terms[1:]): db.delete(obj)
        db.commit()
        for obj in users[1:]: db.delete(obj)
        db.commit()
        print('Cleanup complete. Please capture terminal output as report evidence.')

if __name__=='__main__': main()
