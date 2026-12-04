# Task Management API

Vazifalar boshqaruvi uchun REST API: **JWT autentifikatsiya**, **rolga asoslangan
ruxsatlar** (user/admin), PostgreSQL, SQLAlchemy 2.0 (async), Alembic va pytest.

> To'liq tizim dizayni: [`docs/DESIGN.md`](docs/DESIGN.md)

## Stack

`Python 3.14` · `FastAPI` · `SQLAlchemy 2.0` · `PostgreSQL 16` · `Alembic` ·
`Pydantic v2` · `PyJWT` · `bcrypt` · `pytest`

## Tez boshlash

```powershell
# 1. Virtual muhit
py -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Bog'liqliklar
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt

# 3. Konfiguratsiya
Copy-Item .env.example .env
# .env ichida SECRET_KEY ni almashtiring:
# python -c "import secrets; print(secrets.token_urlsafe(48))"

# 4. Ma'lumotlar bazasi (Docker bo'lsa)
docker compose up -d

# 5. Serverni ishga tushirish
python run.py
```

> **Windows:** `run.py` kerak — u psycopg uchun `SelectorEventLoop` tanlaydi
> (standart `ProactorEventLoop` async ulanishni qo'llamaydi).
> Linux/macOS'da `uvicorn app.main:app --reload` ham ishlaydi.

- Swagger: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/health

## Buyruqlar

| Buyruq | Vazifasi |
|---|---|
| `ruff check . --fix` | lint + avtomatik tuzatish |
| `ruff format .` | formatlash |
| `pytest` | testlar |
| `pytest --cov=app --cov-report=term-missing` | coverage |
| `alembic revision --autogenerate -m "msg"` | yangi migratsiya |
| `alembic upgrade head` | migratsiyalarni qo'llash |

## Tuzilma

```
app/
├── main.py          # FastAPI instance
├── core/config.py   # Settings (.env)
├── db/              # engine, session, Base
├── models/          # SQLAlchemy
├── schemas/         # Pydantic
└── api/             # health + v1 endpoints
```

## Holat

- [x] Tizim dizayni (`docs/DESIGN.md`)
- [x] Skelet: config, DB session, `/health`, `/ready`, Swagger
- [x] Modellar: `User`, `Task`
- [x] Alembic migratsiyalar (baza `task_manager`)
- [x] Auth: register / login / refresh
- [x] RBAC: `get_current_user`, `require_role`
- [x] Tasks CRUD (pagination, filtr, egalik tekshiruvi)
- [x] Admin: foydalanuvchilar CRUD, bloklash, rol o'zgartirish
- [ ] Pytest infratuzilmasi (test baza + conftest)
- [ ] Docker + CI + deploy
- [ ] Testlar (coverage 80%+)
- [ ] Docker + CI + deploy
