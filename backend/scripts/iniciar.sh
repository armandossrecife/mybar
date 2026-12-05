#!/bin/sh
# Inicialização do contêiner: migra o banco, faz a carga inicial e sobe a API.
set -e
echo "[mybar] aplicando migrações..."
alembic upgrade head
echo "[mybar] carga inicial..."
python -m scripts.seed
echo "[mybar] iniciando API com ${MYBAR_WORKERS:-3} workers"
exec gunicorn app.main:app -k uvicorn.workers.UvicornWorker -w "${MYBAR_WORKERS:-3}" -b 0.0.0.0:8000 \
     --forwarded-allow-ips="*" --access-logfile - --timeout 60
