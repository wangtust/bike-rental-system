"""Regression proof: session autocommit and real rollback on OceanBase."""
import uuid
from sqlalchemy import create_engine,select,func
from course_common import engine,text,SessionLocal,save,require_oceanbase
from app.models import Bicycle
version=require_oceanbase()
raw=create_engine(engine.url)
with raw.connect() as c:
    requested=c.connection.driver_connection.autocommit_mode
    observed=c.scalar(text('SELECT @@autocommit'))
raw.dispose()
with engine.connect() as c:
    corrected=c.scalar(text('SELECT @@autocommit'))
assert corrected==0
number='ROLLBACK-'+uuid.uuid4().hex[:12]
with SessionLocal() as s:
    bike=Bicycle(bike_no=number,location='回滚验证')
    s.add(bike);s.flush()
    assert bike.id is not None
    s.rollback()
with SessionLocal() as s:
    count=s.scalar(select(func.count()).select_from(Bicycle).where(Bicycle.bike_no==number))
assert count==0
save('transaction',{'version':version,'driver_requested_autocommit':requested,
    'unprotected_server_autocommit':observed,'guarded_server_autocommit':corrected,
    'rows_after_explicit_rollback':count,'method':'Unprotected engine for read-only diagnostic only; guarded engine inserts disposable bike, flushes and rolls back; fresh session verifies absence.'})
