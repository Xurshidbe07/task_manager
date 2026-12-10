#!/bin/sh
# Konteyner ishga tushganda avval migratsiyalarni qo'llaydi, keyin API'ni ko'taradi.
set -e

echo "Alembic migratsiyalari qo'llanilmoqda..."
alembic upgrade head

exec uvicorn app.main:app --host 0.0.0.0 --port 8000
