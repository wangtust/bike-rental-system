"""FastAPI JSON API for OceanBase-based public bicycle rental management."""
import os
import random
import time
from contextlib import asynccontextmanager
from datetime import timedelta
from decimal import Decimal
from typing import Literal

from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import select, func, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .db import get_db, SessionLocal, init_schema, IS_SQLITE, engine
from .models import User, Card, Bicycle, Rental, Terminal, Recharge, utc_now
from .security import admin_only, current_user, hash_password, verify_password, token_for
from .services import rent_bike, return_bike, recharge_card


def to_dict(row):
    return {column.name: (str(getattr(row, column.name)) if isinstance(getattr(row, column.name), Decimal)
           else getattr(row, column.name).isoformat(sep=' ', timespec='seconds') if hasattr(getattr(row, column.name), 'isoformat')
           else getattr(row, column.name)) for column in row.__table__.columns if column.name != 'password_hash'}


def seed_demo(db: Session):
    if db.scalar(select(func.count()).select_from(User)):
        return
    admin = User(username='admin', full_name='系统管理员', phone='10000000000',
                 password_hash=hash_password(os.getenv('ADMIN_PASSWORD', 'admin123')), role='admin')
    db.add(admin)
    for i in range(1, 13):
        db.add(User(username=f'user{i:02d}', full_name=f'体验用户{i:02d}', phone=f'1380000{i:04d}',
                    password_hash=hash_password('demo12345'), role='customer'))
    db.flush()
    users = list(db.scalars(select(User).where(User.role == 'customer').order_by(User.id)))
    for i, user in enumerate(users, 1):
        db.add(Card(card_no=f'RFID-2026-{i:05d}', user_id=user.id,
                    balance=Decimal(str(20 + i*5)), status='active' if i != 12 else 'blocked'))
    locations = ['兴庆校区东门', '图书馆北侧', '教学主楼', '体育馆', '学生服务中心', '实验楼', '南门停车区']
    for i in range(1, 25):
        db.add(Bicycle(bike_no=f'BIKE-{i:05d}', model=['城市通勤车','轻便骑行车','校园共享车'][i%3],
                       location=locations[i%len(locations)], status='maintenance' if i in (22,23) else 'available'))
    for i in range(1, 13):
        location = locations[(i-1) % len(locations)]
        db.add(Terminal(terminal_no=f'TERM-{i:04d}', name=f'{location}充值机', location=location))
    db.flush()
    cards = list(db.scalars(select(Card).order_by(Card.id)))
    bikes = list(db.scalars(select(Bicycle).order_by(Bicycle.id)))
    terms = list(db.scalars(select(Terminal).order_by(Terminal.id)))
    now = utc_now()
    for i in range(1, 31):
        start = now - timedelta(days=i%7, hours=i%12 + 1)
        amount = Decimal(str(i%4))
        db.add(Rental(card_id=cards[i%len(cards)].id, bicycle_id=bikes[i%20].id,
                      rented_at=start, returned_at=start+timedelta(minutes=30+i*4), amount=amount, status='finished'))
    for i in range(1, 20):
        db.add(Recharge(card_id=cards[i%len(cards)].id, terminal_id=terms[i%len(terms)].id,
                        amount=Decimal('20.00'), balance_before=Decimal('10.00'), balance_after=Decimal('30.00'),
                        created_at=now - timedelta(days=i%7)))
    db.commit()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_schema()
    with SessionLocal() as db:
        seed_demo(db)
    yield

app = FastAPI(title='Bike Rental API', version='1.0.0', lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=os.getenv('CORS_ORIGINS', 'http://localhost:3000,http://127.0.0.1:3000').split(','),
                   allow_credentials=True, allow_methods=['GET', 'POST', 'PUT', 'PATCH', 'DELETE'],
                   allow_headers=['Authorization', 'Content-Type'])

class LoginIn(BaseModel):
    username: str
    password: str

class UserIn(BaseModel):
    username: str = Field(min_length=3, max_length=40)
    full_name: str = Field(min_length=1, max_length=60)
    phone: str = Field(min_length=5, max_length=24)
    password: str = Field(min_length=6, max_length=72)

class UserUpdate(BaseModel):
    full_name: str | None = None
    phone: str | None = None

class CardIn(BaseModel):
    card_no: str = Field(min_length=3, max_length=32)
    user_id: int
    balance: Decimal = Field(default=Decimal('0.00'), ge=0, max_digits=12, decimal_places=2)

class CardUpdate(BaseModel):
    status: Literal['active', 'blocked']

class BikeIn(BaseModel):
    bike_no: str = Field(min_length=3, max_length=32)
    model: str = '城市通勤车'
    location: str = '中心站'

class BikeUpdate(BaseModel):
    model: str | None = None
    location: str | None = None
    status: Literal['available', 'rented', 'maintenance'] | None = None

class TerminalIn(BaseModel):
    terminal_no: str = Field(min_length=3, max_length=32)
    name: str
    location: str

class TerminalUpdate(BaseModel):
    name: str | None = None
    location: str | None = None
    status: Literal['active', 'disabled'] | None = None

class RentIn(BaseModel):
    card_id: int
    bicycle_id: int

class RechargeIn(BaseModel):
    card_id: int
    terminal_id: int
    amount: Decimal = Field(gt=0, le=10000, decimal_places=2)


def save(db: Session, obj, message='编号重复或数据与关联记录冲突'):
    try:
        db.add(obj)
        db.commit()
        db.refresh(obj)
        return to_dict(obj)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=message)

@app.get('/api/health')
def health():
    return {'ok': True, 'database': 'SQLite preview' if IS_SQLITE else 'OceanBase MySQL'}

@app.post('/api/auth/login')
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == payload.username))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail='用户名或密码错误')
    return {'token': token_for(user), 'user': to_dict(user)}

@app.get('/api/auth/me')
def me(user: User = Depends(current_user)):
    return to_dict(user)

@app.post('/api/auth/register')
def register(payload: UserIn, db: Session = Depends(get_db)):
    user = User(username=payload.username, full_name=payload.full_name, phone=payload.phone,
                password_hash=hash_password(payload.password), role='customer')
    data = save(db, user)
    return {'token': token_for(user), 'user': data}

@app.get('/api/stats')
def stats(_: User = Depends(current_user), db: Session = Depends(get_db)):
    n = lambda model: db.scalar(select(func.count()).select_from(model)) or 0
    available = db.scalar(select(func.count()).select_from(Bicycle).where(Bicycle.status == 'available')) or 0
    ongoing = db.scalar(select(func.count()).select_from(Rental).where(Rental.status == 'renting')) or 0
    total = db.scalar(select(func.sum(Rental.amount)).where(Rental.status == 'finished')) or 0
    active_cards = db.scalar(select(func.count()).select_from(Card).where(Card.status == 'active')) or 0
    recent = list(db.scalars(select(Rental).order_by(Rental.id.desc()).limit(8)))
    days = []
    from datetime import timedelta
    today = utc_now().date()
    for i in range(6, -1, -1):
        date = today - timedelta(days=i)
        count = db.scalar(select(func.count()).select_from(Rental)
                          .where(Rental.rented_at >= str(date), Rental.rented_at < str(date + timedelta(days=1)))) or 0
        days.append({'day': date.strftime('%m-%d'), 'rentals': count})
    return {'users': n(User), 'cards': n(Card), 'active_cards': active_cards, 'bikes': n(Bicycle),
            'available_bikes': available, 'ongoing': ongoing, 'rentals': n(Rental),
            'revenue': str(total), 'trend': days, 'recent': [to_dict(x) for x in recent]}

@app.get('/api/users')
def users(_: User = Depends(current_user), db: Session = Depends(get_db), limit: int = Query(200, ge=1, le=1000)):
    return [to_dict(x) for x in db.scalars(select(User).order_by(User.id.desc()).limit(limit))]

@app.post('/api/users')
def create_user(payload: UserIn, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    return save(db, User(username=payload.username, full_name=payload.full_name, phone=payload.phone,
                         password_hash=hash_password(payload.password)))

@app.put('/api/users/{item_id}')
def update_user(item_id: int, payload: UserUpdate, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    obj = db.get(User, item_id)
    if not obj: raise HTTPException(404, '用户不存在')
    for k, v in payload.model_dump(exclude_none=True).items(): setattr(obj, k, v)
    return save(db, obj)

@app.delete('/api/users/{item_id}')
def delete_user(item_id: int, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    obj = db.get(User, item_id)
    if not obj: raise HTTPException(404, '用户不存在')
    if obj.role == 'admin': raise HTTPException(400, '不能删除管理员')
    if db.scalar(select(Card.id).where(Card.user_id == item_id).limit(1)):
        raise HTTPException(409, '请先处理此用户关联的射频卡')
    db.delete(obj)
    db.commit()
    return {'ok': True}

@app.get('/api/cards')
def cards(_: User = Depends(current_user), db: Session = Depends(get_db), limit: int = Query(200, ge=1, le=1000)):
    return [to_dict(x) for x in db.scalars(select(Card).order_by(Card.id.desc()).limit(limit))]

@app.post('/api/cards')
def create_card(payload: CardIn, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    if not db.get(User, payload.user_id): raise HTTPException(404, '用户不存在')
    return save(db, Card(**payload.model_dump()))

@app.put('/api/cards/{item_id}')
def update_card(item_id: int, payload: CardUpdate, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    obj = db.get(Card, item_id)
    if not obj: raise HTTPException(404, '射频卡不存在')
    obj.status = payload.status
    return save(db, obj)

@app.delete('/api/cards/{item_id}')
def delete_card(item_id: int, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    obj = db.get(Card, item_id)
    if not obj: raise HTTPException(404, '射频卡不存在')
    if db.scalar(select(Rental.id).where(Rental.card_id == item_id).limit(1)) or db.scalar(select(Recharge.id).where(Recharge.card_id == item_id).limit(1)):
        raise HTTPException(409, '该卡已有历史交易记录，禁止物理删除；可挂失停用')
    db.delete(obj)
    db.commit()
    return {'ok': True}

@app.get('/api/bicycles')
def bikes(_: User = Depends(current_user), db: Session = Depends(get_db), limit: int = Query(300, ge=1, le=1000)):
    return [to_dict(x) for x in db.scalars(select(Bicycle).order_by(Bicycle.id.desc()).limit(limit))]

@app.post('/api/bicycles')
def create_bike(payload: BikeIn, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    return save(db, Bicycle(**payload.model_dump()))

@app.put('/api/bicycles/{item_id}')
def update_bike(item_id: int, payload: BikeUpdate, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    obj = db.get(Bicycle, item_id)
    if not obj: raise HTTPException(404, '自行车不存在')
    if payload.status and payload.status != obj.status and obj.status == 'rented':
        raise HTTPException(409, '出租中的车辆不可直接修改状态，请先归还')
    if payload.status == 'rented' and obj.status != 'rented':
        raise HTTPException(400, '出租状态只能通过租车操作产生')
    for k, v in payload.model_dump(exclude_none=True).items(): setattr(obj, k, v)
    return save(db, obj)

@app.delete('/api/bicycles/{item_id}')
def delete_bike(item_id: int, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    obj = db.get(Bicycle, item_id)
    if not obj: raise HTTPException(404, '自行车不存在')
    if db.scalar(select(Rental.id).where(Rental.bicycle_id == item_id).limit(1)):
        raise HTTPException(409, '该车辆已有历史租赁记录，禁止删除')
    db.delete(obj)
    db.commit()
    return {'ok': True}

@app.get('/api/terminals')
def terminals(_: User = Depends(current_user), db: Session = Depends(get_db)):
    return [to_dict(x) for x in db.scalars(select(Terminal).order_by(Terminal.id.desc()))]

@app.post('/api/terminals')
def create_terminal(payload: TerminalIn, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    return save(db, Terminal(**payload.model_dump()))

@app.put('/api/terminals/{item_id}')
def update_terminal(item_id: int, payload: TerminalUpdate, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    obj = db.get(Terminal, item_id)
    if not obj: raise HTTPException(404, '充值终端不存在')
    for k, v in payload.model_dump(exclude_none=True).items(): setattr(obj, k, v)
    return save(db, obj)

@app.delete('/api/terminals/{item_id}')
def delete_terminal(item_id: int, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    obj = db.get(Terminal, item_id)
    if not obj: raise HTTPException(404, '充值终端不存在')
    if db.scalar(select(Recharge.id).where(Recharge.terminal_id == item_id).limit(1)):
        raise HTTPException(409, '该终端有充值记录，建议停用而非删除')
    db.delete(obj)
    db.commit()
    return {'ok': True}

@app.get('/api/rentals')
def rentals(_: User = Depends(current_user), db: Session = Depends(get_db), limit: int = Query(200, ge=1, le=1000)):
    return [to_dict(x) for x in db.scalars(select(Rental).order_by(Rental.id.desc()).limit(limit))]

@app.post('/api/rentals/rent')
def rent(payload: RentIn, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    return to_dict(rent_bike(db, payload.card_id, payload.bicycle_id))

@app.post('/api/rentals/{item_id}/return')
def return_rental(item_id: int, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    return to_dict(return_bike(db, item_id))

@app.get('/api/recharges')
def recharges(_: User = Depends(current_user), db: Session = Depends(get_db), limit: int = Query(200, ge=1, le=1000)):
    return [to_dict(x) for x in db.scalars(select(Recharge).order_by(Recharge.id.desc()).limit(limit))]

@app.post('/api/recharges')
def create_recharge(payload: RechargeIn, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    return to_dict(recharge_card(db, payload.card_id, payload.terminal_id, payload.amount))

@app.post('/api/experiments/index')
def index_experiment(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    """Compare full scan to indexed lookup without dropping production indexes."""
    card_id = db.scalar(select(Card.id).order_by(Card.id).limit(1))
    if card_id is None: raise HTTPException(400, '请先创建射频卡')
    # Both variants query the SAME rows and differ only by optimizer index choice.
    if IS_SQLITE:
        scans = [
            ('全表扫描', 'SELECT COUNT(*) FROM rental_records NOT INDEXED WHERE card_id = :card'),
            ('强制索引', 'SELECT COUNT(*) FROM rental_records INDEXED BY ix_rental_card_started WHERE card_id = :card')]
    else:
        scans = [
            ('忽略索引', 'SELECT COUNT(*) FROM rental_records IGNORE INDEX (ix_rental_card_started) WHERE card_id = :card'),
            ('使用索引', 'SELECT COUNT(*) FROM rental_records FORCE INDEX (ix_rental_card_started) WHERE card_id = :card')]
    results = []
    for label, query in scans:
        db.execute(text(query), {'card': card_id}).scalar()
        samples = []
        for _i in range(30):
            start = time.perf_counter_ns()
            count = db.execute(text(query), {'card': card_id}).scalar()
            samples.append((time.perf_counter_ns() - start) / 1_000_000)
        plan_prefix = 'EXPLAIN QUERY PLAN ' if IS_SQLITE else 'EXPLAIN '
        plan = db.execute(text(plan_prefix + query), {'card': card_id}).fetchall()
        results.append({'label': label, 'milliseconds': round(sorted(samples)[15], 4),
                        'count': count, 'plan': [str(tuple(row)) for row in plan[:5]]})
    return {'database': 'SQLite' if IS_SQLITE else 'OceanBase', 'records': db.scalar(select(func.count()).select_from(Rental)),
            'results': results, 'note': '30 次查询取中位数；小数据时差异可能不显著。正式报告请先生成 10 万级数据。'}
