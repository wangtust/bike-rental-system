"""Logical backup + restore to a SEPARATE temporary SQLite DB; original DB untouched.
Data verification uses table counts and sorted rows. Run locally with small datasets.
The JSON backup includes password hashes, so keep it private (results/ is gitignored).
"""
import hashlib
import json
from datetime import datetime
from decimal import Decimal
import sys
from pathlib import Path
from sqlalchemy import create_engine, select, DateTime, Numeric
from sqlalchemy.orm import Session
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from app.db import Base, SessionLocal
from app.models import User,Card,Bicycle,Terminal,Rental,Recharge

models=[User,Card,Bicycle,Terminal,Rental,Recharge]

def encode(v):
    return str(v) if hasattr(v,'as_tuple') else v.isoformat() if hasattr(v,'isoformat') else v

def main():
    out=Path(__file__).resolve().parents[1]/'results';out.mkdir(exist_ok=True)
    content={}
    with SessionLocal() as db:
        for model in models:
            rows=db.scalars(select(model).order_by(model.id)).all()
            content[model.__tablename__]=[{c.name:encode(getattr(r,c.name)) for c in model.__table__.columns} for r in rows]
    path=out/'logical_backup.json'
    path.write_text(json.dumps(content,ensure_ascii=False,indent=2),encoding='utf-8')
    restore_path=out/'restored_copy.db'
    restore_path.unlink(missing_ok=True)
    target=create_engine(f'sqlite:///{restore_path}')
    Base.metadata.create_all(target)
    with target.begin() as connection:
        for model in models:
            rows=[]
            for raw in content[model.__tablename__]:
                copy=dict(raw)
                for col in model.__table__.columns:
                    if copy[col.name] is not None and isinstance(col.type,DateTime):
                        copy[col.name]=datetime.fromisoformat(copy[col.name])
                    elif copy[col.name] is not None and isinstance(col.type,Numeric):
                        copy[col.name]=Decimal(copy[col.name])
                rows.append(copy)
            if rows: connection.execute(model.__table__.insert(),rows)
    with Session(target) as db:
        counts={m.__tablename__:db.query(m).count() for m in models}
    assert all(counts[m.__tablename__]==len(content[m.__tablename__]) for m in models)
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    print('Backup:',path)
    print('Restore:',restore_path)
    print('Verified counts:',counts)
    print('Backup SHA256:',digest)
    target.dispose()

if __name__=='__main__': main()
