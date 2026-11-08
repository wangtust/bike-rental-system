"""Shared course tools. Load an explicit environment BEFORE importing app.db."""
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
from dotenv import load_dotenv
load_dotenv(os.environ.get('COURSE_ENV', str(ROOT / '.env.oceanbase')), override=True)
from sqlalchemy import text
from app.db import engine, SessionLocal

OUT = ROOT / 'results' / 'course'
OUT.mkdir(parents=True, exist_ok=True)

def save(name, data, verbose=True):
    payload = {'timestamp_utc': datetime.now(timezone.utc).isoformat(), **data}
    (OUT / f'{name}.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding='utf-8')
    if verbose: print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
    return payload

def require_oceanbase():
    with engine.connect() as c:
        version = c.scalar(text('SELECT VERSION()'))
        if 'OceanBase' not in version:
            raise RuntimeError(f'Formal experiments require OceanBase Database, got {version}')
        database = c.scalar(text('SELECT DATABASE()'))
        if not database.endswith('_course'):
            raise RuntimeError('Use an isolated database whose name ends in _course')
    return version

def digest_rows(rows):
    normalized = sorted(json.dumps(list(row), ensure_ascii=False, default=str) for row in rows)
    return hashlib.sha256('\n'.join(normalized).encode()).hexdigest()
