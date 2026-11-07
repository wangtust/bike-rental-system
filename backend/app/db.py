"""Database connection for SQLite quick preview or OceanBase MySQL tenant."""
import os
import time
from pathlib import Path
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DEFAULT_SQLITE_PATH = Path(__file__).resolve().parents[1] / 'bike_rental.db'
DATABASE_URL = os.getenv('DATABASE_URL', f'sqlite:///{DEFAULT_SQLITE_PATH}')
IS_SQLITE = DATABASE_URL.startswith('sqlite')

class Base(DeclarativeBase):
    pass


def initialize_server_database():
    """Create application schema in OceanBase's pre-existing test tenant."""
    if IS_SQLITE:
        return
    import pymysql
    url = make_url(DATABASE_URL)
    schema = url.database
    if not schema or not schema.replace('_', '').isalnum():
        raise ValueError('Invalid database name')
    last = None
    for _ in range(80):
        try:
            connection = pymysql.connect(host=url.host or 'localhost', port=url.port or 2881,
                user=url.username, password=url.password or '', connect_timeout=4,
                autocommit=True, charset='utf8mb4')
            with connection.cursor() as cursor:
                cursor.execute(f'CREATE DATABASE IF NOT EXISTS `{schema}` DEFAULT CHARACTER SET utf8mb4')
            connection.close()
            return
        except Exception as exc:
            last = exc
            time.sleep(3)
    raise RuntimeError(f'Database not ready: {last}')


engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_recycle=1200,
    connect_args={'check_same_thread': False} if IS_SQLITE else {},
    echo=os.getenv('SQL_ECHO', '0') == '1')

if IS_SQLITE:
    @event.listens_for(engine, 'connect')
    def enable_foreign_keys(connection, _):
        cursor = connection.cursor()
        cursor.execute('PRAGMA foreign_keys=ON')
        cursor.close()

SessionLocal = sessionmaker(bind=engine, expire_on_commit=False, autoflush=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_schema():
    initialize_server_database()
    Base.metadata.create_all(bind=engine)
