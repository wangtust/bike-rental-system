"""ACID rent, return and recharge services. OceanBase uses SELECT FOR UPDATE row locks."""
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from .models import Card, Bicycle, Rental, Terminal, Recharge, utc_now


def bad(message, status=400):
    raise HTTPException(status_code=status, detail=message)


def rent_bike(db: Session, card_id: int, bike_id: int) -> Rental:
    """Lock card then bike. All paths modifying these rows follow this lock order."""
    try:
        card = db.execute(select(Card).where(Card.id == card_id).with_for_update()).scalar_one_or_none()
        if not card: bad('射频卡不存在', 404)
        if card.status != 'active': bad('射频卡已停用')
        if card.balance <= 0: bad('余额不足，请先充值')
        bike = db.execute(select(Bicycle).where(Bicycle.id == bike_id).with_for_update()).scalar_one_or_none()
        if not bike: bad('自行车不存在', 404)
        if bike.status != 'available': bad('自行车当前不可租借', 409)
        active = db.scalar(select(Rental.id).where(Rental.card_id == card_id, Rental.status == 'renting').limit(1))
        if active: bad('该卡有尚未归还的自行车', 409)
        bike.status = 'rented'
        record = Rental(card_id=card_id, bicycle_id=bike_id, status='renting')
        db.add(record)
        db.commit()
        db.refresh(record)
        return record
    except Exception:
        db.rollback()
        raise


def price_for_minutes(minutes: int) -> Decimal:
    """Demo policy: first 30 minutes free; then ¥1 per started 30-minute block."""
    if minutes <= 30: return Decimal('0.00')
    return Decimal((minutes - 30 + 29) // 30).quantize(Decimal('0.01'))


def return_bike(db: Session, rental_id: int) -> Rental:
    try:
        # Identify card first; locking that card serializes rents, returns and balance changes.
        initial = db.get(Rental, rental_id)
        if not initial: bad('租赁记录不存在', 404)
        card = db.execute(select(Card).where(Card.id == initial.card_id).with_for_update()).scalar_one()
        rental = db.execute(select(Rental).where(Rental.id == rental_id).with_for_update()).scalar_one()
        if rental.status != 'renting': bad('该订单已经归还', 409)
        bike = db.execute(select(Bicycle).where(Bicycle.id == rental.bicycle_id).with_for_update()).scalar_one()
        now = utc_now()
        minutes = max(1, int(((now - rental.rented_at).total_seconds() + 59) // 60))
        fee = price_for_minutes(minutes)
        if card.balance < fee: bad(f'余额不足以结算 ¥{fee}，请充值后还车')
        card.balance -= fee
        bike.status = 'available'
        rental.returned_at = now
        rental.amount = fee
        rental.status = 'finished'
        db.commit()
        db.refresh(rental)
        return rental
    except Exception:
        db.rollback()
        raise


def recharge_card(db: Session, card_id: int, terminal_id: int, amount: Decimal) -> Recharge:
    try:
        if amount <= 0 or amount > Decimal('10000'): bad('充值金额必须在 0 到 10000 元之间')
        card = db.execute(select(Card).where(Card.id == card_id).with_for_update()).scalar_one_or_none()
        if not card: bad('射频卡不存在', 404)
        if card.status != 'active': bad('该卡已停用')
        terminal = db.get(Terminal, terminal_id)
        if not terminal or terminal.status != 'active': bad('充值终端不可用')
        before = card.balance
        after = before + amount
        card.balance = after
        rec = Recharge(card_id=card_id, terminal_id=terminal_id, amount=amount, balance_before=before, balance_after=after)
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return rec
    except Exception:
        db.rollback()
        raise
