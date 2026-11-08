#!/usr/bin/env bash
# Run AFTER OceanBase is ready. Requires OceanBase Database.
set -euo pipefail
cd "$(dirname "$0")/.."
set -a
source .env.oceanbase
set +a
PY=backend/.venv/bin/python
mkdir -p results/course
"$PY" -u scripts/course_setup.py 2>&1 | tee results/course/setup.log
"$PY" -u scripts/course_transaction.py 2>&1 | tee results/course/transaction.log
"$PY" -u scripts/crud_tests.py 2>&1 | tee results/course/crud.log
"$PY" -u scripts/course_integrity.py 2>&1 | tee results/course/integrity.log
"$PY" -u scripts/course_business.py 2>&1 | tee results/course/business.log
"$PY" -u scripts/course_load.py 2>&1 | tee results/course/load.log
"$PY" -u scripts/course_validate.py 2>&1 | tee results/course/validation.log
"$PY" -u scripts/run_benchmarks.py 2>&1 | tee results/course/full_join.log
"$PY" -u scripts/course_queries.py 2>&1 | tee results/course/queries.log
"$PY" -u scripts/course_concurrency.py 2>&1 | tee results/course/concurrency.log
"$PY" -u scripts/hash_benchmark.py 2>&1 | tee results/course/hash.log
"$PY" -m pytest algorithms backend/tests -v 2>&1 | tee results/course/tests.log
"$PY" -u scripts/course_algorithms.py 2>&1 | tee results/course/algorithms.log
