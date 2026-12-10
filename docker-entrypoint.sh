#!/bin/sh
# Konteyner ishga tushganda avval migratsiyalarni qo'llaydi, keyin API'ni ko'taradi.
set -e

echo "Alembic migratsiyalari qo'llanilmoqda..."
alembic upgrade head

# Render `PORT` beradi; lokal Docker'da esa standart 8000 ishlatiladi.
exec uvicorn app.main:app \
    --host 0.0.0.0 \
    --port "${PORT:-8000}" \
    --proxy-headers \
    --forwarded-allow-ips="*"
