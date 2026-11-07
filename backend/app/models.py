"""Relational model for the six entities required by assignment scenario 1."""
from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy import String, Integer, ForeignKey, DateTime, Numeric, Index, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .db import Base


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)

class User(Base):
    __tablename__ = 'users'
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(60), nullable=False)
    phone: Mapped[str] = mapped_column(String(24), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(180), nullable=False)
    role: Mapped[str] = mapped_column(String(16), default='customer', nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    cards: Mapped[list['Card']] = relationship(back_populates='user')

class Card(Base):
    __tablename__ = 'rfid_cards'
    __table_args__ = (CheckConstraint('balance >= 0', name='ck_card_nonnegative'),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    card_no: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='RESTRICT'), nullable=False, index=True)
    balance: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal('0.00'), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default='active', nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    user: Mapped[User] = relationship(back_populates='cards')

class Bicycle(Base):
    __tablename__ = 'bicycles'
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bike_no: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    model: Mapped[str] = mapped_column(String(80), default='城市通勤车', nullable=False)
    location: Mapped[str] = mapped_column(String(120), default='中心站', nullable=False)
    status: Mapped[str] = mapped_column(String(16), default='available', nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

class Rental(Base):
    __tablename__ = 'rental_records'
    __table_args__ = (Index('ix_rental_card_started', 'card_id', 'rented_at'), Index('ix_rental_bike_status', 'bicycle_id', 'status'))
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    card_id: Mapped[int] = mapped_column(ForeignKey('rfid_cards.id', ondelete='RESTRICT'), nullable=False)
    bicycle_id: Mapped[int] = mapped_column(ForeignKey('bicycles.id', ondelete='RESTRICT'), nullable=False)
    rented_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    returned_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal('0.00'), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default='renting', nullable=False)

class Terminal(Base):
    __tablename__ = 'recharge_terminals'
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    terminal_no: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    location: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default='active', nullable=False)

class Recharge(Base):
    __tablename__ = 'recharge_records'
    __table_args__ = (Index('ix_recharge_card_created', 'card_id', 'created_at'),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    card_id: Mapped[int] = mapped_column(ForeignKey('rfid_cards.id', ondelete='RESTRICT'), nullable=False)
    terminal_id: Mapped[int] = mapped_column(ForeignKey('recharge_terminals.id', ondelete='RESTRICT'), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    balance_before: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    balance_after: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
