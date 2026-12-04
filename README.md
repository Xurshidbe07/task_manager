# TaskFlow — Task Management API

Vazifalar boshqaruvi uchun to'liq loyiha: **FastAPI REST API** va uning ustida
ishlaydigan **server-rendered web UI** (Jinja2 + Tailwind CSS).

- **JWT autentifikatsiya** — access + refresh token, `HttpOnly` cookie sessiyasi
- **RBAC** — `user` faqat o'z vazifalarini, `admin` barchasini boshqaradi
- **Vazifalar CRUD** — pagination, status filtri, qidiruv, saralash, statistika
- **Kanban taxtasi** — drag & drop bilan status o'zgartirish
- **Admin panel** — rol berish, bloklash, o'chirish (o'zini himoya qilish bilan)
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
docker compose up -d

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
| `pytest --cov=app --cov-report=term-missing` | coverage |
| `alembic revision --autogenerate -m "msg"` | yangi migratsiya |
| `alembic upgrade head` | migratsiyalarni qo'llash |
| `.\scripts\build_css.ps1` | Tailwind CSS build |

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
    ├── router.py        # /login, /dashboard, /board, /admin
    ├── proxy.py         # /web/api/* JSON proksi
    ├── templates/       # Jinja2 sahifalar
    └── static/          # app.css, app.js, favicon
```

## Holat

- [x] Tizim dizayni (`docs/DESIGN.md`)
- [x] Auth: register / login / refresh, `is_active` tekshiruvi
- [x] RBAC: `get_current_user`, `require_role`
- [x] Tasks CRUD: pagination, filtr, qidiruv, egalik tekshiruvi
- [x] Admin: foydalanuvchilar ro'yxati, rol, bloklash, o'chirish
- [x] Web UI: login/register, dashboard, Kanban, admin panel
- [x] Testlar: security, JWT, web sahifalari va yordamchilar
- [ ] Refresh token rotation / revoke
- [ ] Rate limiting (`slowapi`)
- [ ] Docker image + CI/CD + deploy
