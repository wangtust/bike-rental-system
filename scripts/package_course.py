"""Package course source, report and measured evidence, excluding local secrets/backups."""
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'results'/'course'
manifest={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(OUT.iterdir())
          if p.is_file() and p.name not in {'manifest.json','native_logical_backup.json'}}
(OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
meta=json.loads((ROOT/'report'/'student.json').read_text())
base=f"21-{meta['name']}-{meta['student_id']}-数据库-小作业-城市公共自行车租赁管理系统"
files=[]
for directory in ['backend/app','backend/tests','algorithms','database','docs','scripts','frontend/app','report']:
    for p in (ROOT/directory).rglob('*'):
        if not p.is_file() or any(x in {'__pycache__','.pytest_cache','build'} for x in p.parts):continue
        if p.suffix in {'.pyc','.log','.zip'} or p.name=='missfont.log':continue
        files.append(p)
for file in ['README.md','.gitignore','.env.example','compose.yml','compose.experiments.yml','start_local.sh','start_ob_local.sh','pytest.ini','backend/requirements.txt','backend/Dockerfile','frontend/package.json','frontend/package-lock.json','frontend/next.config.mjs','frontend/Dockerfile']:
    files.append(ROOT/file)
for p in OUT.iterdir():
    if p.is_file() and p.suffix in {'.json','.txt','.log'} and p.name!='native_logical_backup.json':files.append(p)
full_join=ROOT/'results'/'query_benchmark.json'
if full_join.exists():files.append(full_join)
path=ROOT/'report'/(base+'-资料.zip')
with ZipFile(path,'w',ZIP_DEFLATED) as z:
    for p in sorted(set(files)):z.write(p,p.relative_to(ROOT))
# Compare actual locally configured secret values; never print the values.
from dotenv import dotenv_values
from sqlalchemy.engine import make_url
secrets=[]
for env in ['.env.oceanbase']:
    values=dotenv_values(ROOT/env)
    if values.get('DATABASE_URL'):
        password=make_url(values['DATABASE_URL']).password
        if password:secrets.append(password.encode())
    if values.get('JWT_SECRET'):secrets.append(values['JWT_SECRET'].encode())
with ZipFile(path) as z:
    assert not z.testzip()
    for name in z.namelist():
        content=z.read(name)
        assert not any(secret in content for secret in secrets),f'Secret detected in {name}'
print('Package:',path)
print('Files:',len(set(files)),'Bytes:',path.stat().st_size)
