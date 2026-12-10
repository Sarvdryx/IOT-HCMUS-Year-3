#!/bin/sh
# Khởi động container backend: chờ database, chạy migration, tạo admin, chạy uvicorn.
set -e

echo "==> Waiting for database"
python -m app.scripts.wait_for_db

echo "==> Applying database migrations"
alembic upgrade head

echo "==> Bootstrapping initial data"
python -m app.scripts.bootstrap

echo "==> Starting API (workers: ${UVICORN_WORKERS:-1})"
exec uvicorn app.main:app \
    --host 0.0.0.0 --port 8000 \
    --workers "${UVICORN_WORKERS:-1}" \
    --proxy-headers --forwarded-allow-ips="*"
