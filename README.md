# TaskFlow UZ — Task Management API

[![CI](https://github.com/Xurshidbe07/task_manager/actions/workflows/ci.yml/badge.svg)](https://github.com/Xurshidbe07/task_manager/actions/workflows/ci.yml)

**Jonli demo:** https://taskflow-xurshid.onrender.com

Vazifalar boshqaruvi uchun to'liq loyiha: **FastAPI REST API** va uning ustida
ishlaydigan **server-rendered web UI** (Jinja2 + Tailwind CSS).

- **JWT autentifikatsiya** — access + refresh token, `HttpOnly` cookie sessiyasi
- **RBAC** — `user` faqat o'z vazifalarini, `admin` barchasini boshqaradi
- **Vazifalar CRUD** — pagination, status filtri, qidiruv, saralash, statistika
- **Kanban taxtasi** — drag & drop bilan status o'zgartirish
- **Admin panel** — rol berish, bloklash, o'chirish (o'zini himoya qilish bilan)
- **Portfolio sahifasi** — `/portfolio`, ommaviy: loyiha, ko'nikmalar va aloqa
- **PostgreSQL + Alembic** — sxema migratsiyalar bilan versiyalanadi

> Tizim dizayni va qabul qilingan qarorlar: [`docs/DESIGN.md`](docs/DESIGN.md)

## Stack

`Python 3.14` · `FastAPI` · `SQLAlchemy 2.0 (async)` · `PostgreSQL 18` ·
`Alembic` · `Pydantic v2` · `PyJWT` · `bcrypt` · `Jinja2` · `Tailwind CSS` ·
`pytest`

Web qatlam alohida SPA emas: sahifalar Jinja2 bilan render qilinadi, brauzer
amallari esa `/web/api/*` proksi endpointlari orqali API'ga uzatiladi. Tokenlar
brauzer JavaScript'iga ko'rinmaydigan `HttpOnly` cookie'da saqlanadi.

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

# 4. Ma'lumotlar bazasi (Docker bo'lsa; lokal PostgreSQL ham bo'ladi)
docker compose up -d db

# 5. Migratsiyalar
alembic upgrade head

# 6. Serverni ishga tushirish
python run.py
```

- Web UI: http://127.0.0.1:8000
- Swagger: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/health

> **Windows:** `run.py` kerak — u psycopg uchun `SelectorEventLoop` tanlaydi
> (standart `ProactorEventLoop` async ulanishni qo'llamaydi).
> Linux/macOS'da `uvicorn app.main:app --reload` ham ishlaydi.

### UI uchun CSS

Tailwind standalone CLI ishlatiladi — Node.js shart emas. `app.css` repoda
commit qilingan, shuning uchun oddiy ishga tushirishda build kerak emas.
Uslublarni o'zgartirgach:

```powershell
.\scripts\build_css.ps1
```

Skript `.tools/tailwindcss.exe` ni birinchi marta yuklab oladi.

## API

Baza yo'li: `/api/v1`. Barcha javoblar JSON.

| Metod | Yo'l | Kim | Izoh |
|---|---|---|---|
| `POST` | `/auth/register` | mehmon | yangi hisob (`user` roli) |
| `POST` | `/auth/login` | mehmon | access + refresh token |
| `POST` | `/auth/refresh` | mehmon | yangi access token |
| `GET` | `/users/me` | auth | joriy profil |
| `GET` | `/users` | admin | `?search=&limit=&offset=` |
| `PATCH` | `/users/{id}/role` | admin | `{"role": "user"\|"admin"}` |
| `PATCH` | `/users/{id}/status` | admin | `{"is_active": bool}` |
| `DELETE` | `/users/{id}` | admin | vazifalari bilan cascade |
| `POST` | `/tasks` | auth | yangi vazifa |
| `GET` | `/tasks` | auth | `?status=&search=&sort=&limit=&offset=` |
| `GET` | `/tasks/stats` | auth | status bo'yicha sonlar |
| `GET` | `/tasks/{id}` | egasi / admin | |
| `PATCH` | `/tasks/{id}` | egasi / admin | qismiy yangilash |
| `DELETE` | `/tasks/{id}` | egasi / admin | `204` |

Ro'yxat javobi: `{ "items": [...], "total": 42, "limit": 20, "offset": 0 }`.

## Xavfsizlik qarorlari

- Parollar **bcrypt** bilan hash qilinadi; 72 baytdan uzun parol rad etiladi.
- Access token — 30 daqiqa, refresh — 7 kun; `type` claim tekshiriladi.
- **Rol tokenga yozilmaydi** — har so'rovda bazadan o'qiladi. Admin rolni
  pasaytirsa, eski token ham darhol yangi ruxsat bilan ishlaydi.
- Boshqa foydalanuvchining vazifasiga murojaat **404** qaytaradi (`403` emas) —
  resurs mavjudligini sanab chiqishning oldini oladi.
- Bloklangan hisob: login `403`, mavjud token bilan so'rov `401`.
- Admin o'z rolini/holatini o'zgartira olmaydi va o'zini o'chira olmaydi.
- Web sahifalar `HttpOnly`, `SameSite=Lax` cookie ishlatadi; form va JSON
  amallarda same-origin tekshiruvi bor. CSP, `X-Frame-Options`, `nosniff`
  sarlavhalari qo'shilgan.

## Buyruqlar

| Buyruq | Vazifasi |
|---|---|
| `ruff check . --fix` | lint + avtomatik tuzatish |
| `ruff format .` | formatlash |
| `pytest` | testlar |
| `pytest --cov=app --cov-report=term-missing` | testlar + coverage (≥85%) |
| `alembic revision --autogenerate -m "msg"` | yangi migratsiya |
| `alembic upgrade head` | migratsiyalarni qo'llash |
| `docker compose up -d db` | faqat PostgreSQL (lokal ishlash uchun) |
| `docker compose up --build` | API + UI + PostgreSQL konteynerda |
| `.\scripts\build_css.ps1` | Tailwind CSS build |

## Testlar

Testlar alohida `task_manager_test` bazasida ishlaydi — baza avtomatik
yaratiladi, PostgreSQL esa ishlab turishi kerak. Har bir test oldidan jadvallar
`TRUNCATE` qilinadi, shuning uchun testlar bir-biriga ta'sir qilmaydi.

Qamrov: auth oqimi, RBAC va egalik (boshqa odamning vazifasi — `404`), admin
himoyasi, filtr/qidiruv/pagination, web sahifalar, `/web/api` proksi va CSRF.
CI'da minimal qamrov chegarasi — **85%**.

```powershell
pytest
pytest --cov=app --cov-report=term-missing
```

Boshqa test bazasini ko'rsatish:

```powershell
$env:TEST_DATABASE_URL = "postgresql+psycopg://postgres:parol@localhost:5433/task_manager_test"
pytest
```

## Docker

Butun tizimni bitta buyruq bilan ko'tarish:

```powershell
Copy-Item .env.example .env   # SECRET_KEY ni almashtiring
docker compose up --build
```

- UI/API: http://127.0.0.1:8000
- `app` konteyneri ishga tushishda `alembic upgrade head` ni bajaradi.
- PostgreSQL hostda **5433**-portda ochiq (lokal `python run.py` uchun qulay).
- HTTPS orqasida ishlatilsa `ENV=production` qiling — cookie'lar `Secure` bo'ladi.
- Image root bo'lmagan `appuser` ostida ishlaydi va `/health` bo'yicha healthcheck'ga ega.

## CI

GitHub Actions (`.github/workflows/ci.yml`) har `push` va pull request'da
quyidagilarni tekshiradi:

1. `ruff check` va `ruff format --check`;
2. PostgreSQL 18 servisida `alembic upgrade head`;
3. to'liq testlar + 85% qamrov chegarasi;
4. `docker build` — image yig'ilishi.

## Render'ga deploy

Repo'da `render.yaml` (Blueprint) bor: u web servis va PostgreSQL bazasini
birgalikda yaratadi.

1. [dashboard.render.com](https://dashboard.render.com) → **New +** → **Blueprint**.
2. GitHub repo'ni ulang: `Xurshidbe07/task_manager`.
3. Render `render.yaml` ni o'qiydi → **Apply**.
4. Build tugagach havola ochiladi: `https://taskflow-xurshid.onrender.com`.

Nima avtomatik sozlanadi:

- `SECRET_KEY` — Render generatsiya qiladi;
- `DATABASE_URL` — bazadan olinadi va `postgresql+psycopg://` ga o'giriladi;
- `ENV=production` — cookie'lar `Secure` (HTTPS) bo'ladi;
- `alembic upgrade head` — konteyner ishga tushishda bajariladi;
- health check — `/health`.

Bepul reja cheklovlari: servis 15 daqiqa harakatsizlikdan keyin uxlaydi
(birinchi ochilish ~50 soniya), PostgreSQL 30 kundan keyin muddati tugaydi.

### Servis uxlab qolmasligi (keep-alive)

Render bepul servisini faqat **tashqaridan** kelgan so'rov uyg'otadi, shuning
uchun `/health` ga muntazam murojaat qiluvchi ikki variant bor:

**1. GitHub Actions (bulutdan, kompyuter o'chiq bo'lsa ham ishlaydi)**

`.github/workflows/keep-alive.yml` har 10 daqiqada `https://taskflow-xurshid.onrender.com/health`
ga so'rov yuboradi. Workflow default branch'da bo'lishi kerak; qo'lda sinash uchun
GitHub -> **Actions** -> **Keep-alive** -> **Run workflow**.

Cheklovlar: GitHub cron'i 5-15 daqiqagacha kechikishi mumkin, repo 60 kun
harakatsiz bo'lsa schedule o'chiriladi. Shuning uchun muhim bo'lsa, pastdagi
bepul monitoring xizmatlaridan biri ishonchliroq.

**2. Lokal skript (kompyuter yoniq bo'lganda)**

```powershell
.\.venv\Scripts\python.exe -m scripts.keep_alive
```

Skript `--interval` (standart 600 s), `--url`, `--timeout`, `--retries` va
`--count` parametrlarini oladi. Sinov uchun:

```powershell
.\.venv\Scripts\python.exe -m scripts.keep_alive --interval 15 --count 3
```

**3. Tashqi monitoring (eng ishonchli bepul variant)**

[cron-job.org](https://cron-job.org) yoki [UptimeRobot](https://uptimerobot.com)
da bepul hisob ochib, `https://taskflow-xurshid.onrender.com/health` manziliga
5-10 daqiqalik interval qo'ying.

### Admin hisobi

Ro'yxatdan o'tish har doim `user` beradi. Demo uchun admin kerak bo'lsa,
Render → **taskflow-db** → **External Database URL** ni oling va lokal
kompyuterdan bajaring:

```powershell
$env:DATABASE_URL = "postgresql://taskflow:...@.../task_manager"
.\.venv\Scripts\python.exe -m scripts.promote_admin siz@example.com
```

## Tuzilma

```
app/
├── main.py              # FastAPI, middleware, static, error pages
├── core/                # config, security, deps, eventloop
├── db/                  # Base, async engine/session
├── models/              # User, Task
├── schemas/             # Pydantic Create / Update / Read
├── api/v1/              # auth, users, tasks
└── web/                 # server-rendered UI
    ├── client.py        # cookie sessiya, refresh, safe redirect
    ├── router.py        # /login, /dashboard, /board, /admin, /portfolio
    ├── proxy.py         # /web/api/* JSON proksi
    ├── templates/       # Jinja2 sahifalar
    └── static/          # app.css, app.js, favicon

tests/                   # pytest: API, RBAC, web, proksi, yordamchilar
.github/workflows/       # CI (lint, migratsiya, testlar, docker build)
Dockerfile               # production image (root bo'lmagan foydalanuvchi)
docker-entrypoint.sh     # migratsiya + uvicorn
render.yaml              # Render Blueprint (web servis + PostgreSQL)
scripts/                 # build_css.ps1, promote_admin.py, keep_alive.py
```

## Holat

- [x] Tizim dizayni (`docs/DESIGN.md`)
- [x] Auth: register / login / refresh, `is_active` tekshiruvi
- [x] RBAC: `get_current_user`, `require_role`
- [x] Tasks CRUD: pagination, filtr, qidiruv, egalik tekshiruvi
- [x] Admin: foydalanuvchilar ro'yxati, rol, bloklash, o'chirish
- [x] Web UI: login/register, dashboard, Kanban, admin panel
- [x] Portfolio sahifasi: `/portfolio` (+ `robots.txt`, `sitemap.xml`)
- [x] Testlar: API, RBAC, web sahifalar, proksi, CSRF (93% qamrov)
- [x] GitHub Actions CI: lint, migratsiya, testlar, Docker build
- [x] Docker: PostgreSQL 18 + app service, healthcheck
- [x] Render Blueprint: web servis + PostgreSQL (`render.yaml`)
- [x] Keep-alive: GitHub Actions cron + `scripts/keep_alive.py`
- [ ] Refresh token rotation / revoke
- [ ] Rate limiting (`slowapi`)
- [ ] Domen ulash / monitoring
