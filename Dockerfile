# syntax=docker/dockerfile:1.7

# Production uchun yengil image: faqat runtime bog'liqliklari.
FROM python:3.14-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Bog'liqliklar alohida qatlamda: kod o'zgarganda pip kesh qayta ishlatiladi.
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY alembic.ini docker-entrypoint.sh ./
COPY alembic ./alembic
COPY app ./app

# Konteyner root foydalanuvchi ostida ishlamaydi.
RUN useradd --create-home --uid 10001 appuser \
    && chmod +x docker-entrypoint.sh \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=5 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f\"http://127.0.0.1:{os.environ.get('PORT', '8000')}/health\", timeout=2)"

ENTRYPOINT ["./docker-entrypoint.sh"]
