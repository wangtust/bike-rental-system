"""Native OceanBase logical export/restore, row hashes and reversible ALTER demonstration."""
import hashlib
import json
from datetime import datetime
from decimal import Decimal
from sqlalchemy import create_engine, select, inspect
from course_common import engine, text, save, require_oceanbase, OUT
from app.db import Base, enforce_transaction_mode
from app.models import User,Card,Bicycle,Terminal,Rental,Recharge
MODELS=[User,Card,Bicycle,Terminal,Rental,Recharge]

def snapshot(connection):
    result={}
    for m in MODELS:
        rows=connection.execute(select(m.__table__).order_by(m.id)).fetchall()
        values=[{c.name:(str(r._mapping[c.name]) if r._mapping[c.name] is not None else None) for c in m.__table__.columns} for r in rows]
        raw=json.dumps(values,ensure_ascii=False,sort_keys=True).encode()
        result[m.__tablename__]={'count':len(values),'sha256':hashlib.sha256(raw).hexdigest(),'rows':values}
    return result

def main():
    version=require_oceanbase()
    with engine.connect() as c: original=snapshot(c)
    backup=OUT/'native_logical_backup.json'
    backup.write_text(json.dumps(original,ensure_ascii=False,indent=2),encoding='utf-8')
    backup.chmod(0o600)
    restore_name=engine.url.database+'_restore_'+datetime.now().strftime('%Y%m%d%H%M%S')
    with engine.begin() as c: c.execute(text(f'CREATE DATABASE `{restore_name}` DEFAULT CHARACTER SET utf8mb4'))
    target=create_engine(engine.url.set(database=restore_name),pool_pre_ping=True)
    enforce_transaction_mode(target)
    Base.metadata.create_all(target)
    with target.begin() as c:
        for m in MODELS:
            rows=[]
            for v in original[m.__tablename__]['rows']:
                row={}
                for col in m.__table__.columns:
                    raw=v[col.name]
                    if raw is None: row[col.name]=None
                    elif col.type.python_type is datetime: row[col.name]=datetime.fromisoformat(raw)
                    elif col.type.python_type is Decimal: row[col.name]=Decimal(raw)
                    elif col.type.python_type is int: row[col.name]=int(raw)
                    else: row[col.name]=raw
                rows.append(row)
            if rows:c.execute(m.__table__.insert(),rows)
    with target.connect() as c: restored=snapshot(c)
    summary={t:{'source_count':v['count'],'restored_count':restored[t]['count'],
                'source_sha256':v['sha256'],'restored_sha256':restored[t]['sha256']} for t,v in original.items()}
    assert all(x['source_sha256']==x['restored_sha256'] for x in summary.values())
    with engine.connect() as c:
        before=[dict(r._mapping) for r in c.execute(text('SHOW COLUMNS FROM bicycles'))]
    if any(x['Field']=='maintenance_note' for x in before):
        raise RuntimeError('maintenance_note already exists; inspect before rerunning ALTER experiment')
    with engine.begin() as c:c.execute(text('ALTER TABLE bicycles ADD COLUMN maintenance_note VARCHAR(255) NULL'))
    with engine.connect() as c:
        after=[dict(r._mapping) for r in c.execute(text('SHOW COLUMNS FROM bicycles'))]
        changed=snapshot(c)
        orphans=c.scalar(text('SELECT COUNT(*) FROM rental_records r LEFT JOIN bicycles b ON b.id=r.bicycle_id WHERE b.id IS NULL'))
    assert all(changed[t]['sha256']==original[t]['sha256'] for t in original)
    assert orphans==0
    with engine.begin() as c:c.execute(text('ALTER TABLE bicycles DROP COLUMN maintenance_note'))
    save('integrity',{'version':version,'backup':str(backup),'restore_database':restore_name,'tables':summary,
        'columns_before':before,'columns_after':after,'orphan_rentals':orphans,
        'original_columns_unchanged':True,'alter_rolled_back':True,
        'scope':'Small demonstration dataset, actual OceanBase-to-OceanBase restore to separate schema; all mapped field values hashed in ID order, not physical backup or PITR. ALTER adds nullable field then removes it.'})
    target.dispose()
if __name__=='__main__':main()
