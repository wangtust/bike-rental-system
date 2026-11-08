import os
import platform
import subprocess
from course_common import engine, text, save, require_oceanbase
from app.db import init_schema, SessionLocal
from app.main import seed_demo
init_schema()
version=require_oceanbase()
with SessionLocal() as s: seed_demo(s)
with engine.connect() as c:
    tables=[r[0] for r in c.execute(text('SHOW TABLES'))]
    schema={t:{'create':c.execute(text(f'SHOW CREATE TABLE `{t}`')).first()[1],
        'columns':[dict(r._mapping) for r in c.execute(text(f'SHOW COLUMNS FROM `{t}`'))],
        'indexes':[dict(r._mapping) for r in c.execute(text(f'SHOW INDEX FROM `{t}`'))]} for t in tables}
    isolation=c.scalar(text('SELECT @@transaction_isolation'))
    autocommit=c.scalar(text('SELECT @@autocommit'))
    assert autocommit == 0
save('environment',{'version':version,'database':engine.url.database,'host':'127.0.0.1','port':engine.url.port,
 'system':platform.platform(),'python':platform.python_version(),'cpu_count':os.cpu_count(),
 'cpu':subprocess.check_output(['lscpu'],text=True),'memory':subprocess.check_output(['free','-h'],text=True),
 'autocommit':autocommit,'isolation':isolation,'deployment':'One OceanBase CE container, MODE=mini, memory_limit=6G; not a multi-node cluster',
 'schema':schema})
