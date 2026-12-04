# Task Management API — tizim dizayni

Bu hujjat kod yozishdan **oldin** qabul qilingan qarorlarni qayd etadi. Har bir qaror
intervyuda asoslab berilishi kerak — shuning uchun "nima" bilan birga **"nega"** ham yozilgan.

---

## 1. Umumiy tavsif

Foydalanuvchilar o'z vazifalarini (task) yaratadigan, tahrirlaydigan va kuzatadigan
REST API. Autentifikatsiya **JWT** orqali, ruxsatlar **rolga asoslangan** (RBAC).

| Qism | Tanlov | Nega |
|---|---|---|
| Framework | FastAPI | async, avtomatik OpenAPI, Pydantic validatsiyasi |
| DB | PostgreSQL 18 | CHECK/constraint, `timestamptz`, kelajakda to'liq matnli qidiruv |
| ORM | SQLAlchemy 2.0 (async) | tipizatsiya (`Mapped`), async session |
| Migratsiya | Alembic | sxema tarixi versiyalanadi |
| Validatsiya | Pydantic v2 | kiruvchi/chiquvchi sxemalarni ajratish |
| Parol | bcrypt | sekin hash + salt, GPU hujumiga chidamli |
| Token | PyJWT (HS256) | soddalik; keyinchalik RS256 ga o'tish mumkin |
| Test | pytest + httpx | async endpointlarni real HTTP kabi test qilish |

---

## 2. Rollar va imkoniyatlar

### Rollar

| Rol | Tavsif |
|---|---|
| `user` | Oddiy foydalanuvchi. Faqat **o'z** vazifalari bilan ishlaydi. |
| `admin` | Tizim administratori. Barcha foydalanuvchi va vazifalarni boshqaradi. |

Rol `users.role` ustunida saqlanadi. Ro'yxatdan o'tganda **har doim `user`** beriladi —
rolni faqat admin o'zgartiradi. Bu "o'zini admin qilib olish" zaifligini yopadi.

### Imkoniyatlar matritsasi

| Amal | Mehmon | `user` | `admin` |
|---|:---:|:---:|:---:|
| Ro'yxatdan o'tish / login / refresh | ✅ | ✅ | ✅ |
| O'z profilini ko'rish va tahrirlash | ❌ | ✅ | ✅ |
| O'z vazifalarini CRUD qilish | ❌ | ✅ | ✅ |
| Boshqaning vazifasini ko'rish | ❌ | ❌ | ✅ |
| Boshqaning vazifasini o'zgartirish/o'chirish | ❌ | ❌ | ✅ |
| Foydalanuvchilar ro'yxatini ko'rish | ❌ | ❌ | ✅ |
| Foydalanuvchi rolini o'zgartirish | ❌ | ❌ | ✅ |
| Foydalanuvchini faollashtirish/o'chirish | ❌ | ❌ | ✅ |
| Umumiy statistika | ❌ | ❌ | ✅ |

> **Muhim:** admin **o'z rolini o'zgartira olmaydi, o'zini bloklay olmaydi va
> o'chira olmaydi** (`400`) — aks holda tizim "adminsiz" yoki "egasiz" qolib ketadi.

---

## 3. Ma'lumotlar bazasi

### 3.1 `users`

| Ustun | Tip | Cheklov | Izoh |
|---|---|---|---|
| `id` | `SERIAL` | PK | |
| `username` | `VARCHAR(50)` | NOT NULL | ko'rsatiladigan ism |
| `email` | `VARCHAR(255)` | UNIQUE, NOT NULL | **lowercase** saqlanadi, login uchun |
| `password` | `VARCHAR(255)` | NOT NULL | **bcrypt hash** (60 belgi), ochiq parol emas |
| `role` | `VARCHAR(20)` | NOT NULL, DEFAULT `'user'` | `CHECK (role IN ('user','admin'))` |
| `is_active` | `BOOLEAN` | NOT NULL, DEFAULT `true` | `false` → login `403`, mavjud token `401` |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT `now()` | |

> **Migratsiyalar:** `is_active` va `created_at` 2-migratsiya bilan qo'shildi
> (`457e5a3fa6df`). `tasks.created_at` hali yo'q — hozircha `id` bo'yicha saralash yetarli.
>
> Email **doim lowercase** saqlanadi va solishtiriladi — `Bob@mail.com` va `bob@mail.com`
> ikki xil hisob bo'lib qolmasligi uchun (bu ilova darajasida ta'minlanadi).

### 3.2 `tasks`

| Ustun | Tip | Cheklov | Izoh |
|---|---|---|---|
| `id` | `SERIAL` | PK | |
| `title` | `VARCHAR(200)` | NOT NULL | bo'sh bo'lmaydi |
| `description` | `TEXT` | NULL | |
| `status` | `VARCHAR(20)` | NOT NULL, DEFAULT `'todo'` | `CHECK (status IN ('todo','in_progress','done'))` |
| `user_id` | `INTEGER` | NOT NULL, FK → `users.id` `ON DELETE CASCADE` | egasi |

Indekslar:
- `ix_tasks_user_id (user_id)` — "mening vazifalarim" so'rovi uchun
- `ix_tasks_user_status (user_id, status)` — status bo'yicha filtr

> **Keyingi migratsiyalar:** `priority SMALLINT`, `due_date TIMESTAMPTZ`,
> `created_at`, `updated_at`.

> **Nega `status` uchun alohida `task_status` jadvali emas?** Statuslar soni qat'iy va
> kodda enum sifatida ishlatiladi; alohida jadval har so'rovga JOIN qo'shardi.
>
> **Nega native PG `ENUM` emas?** Alembic bilan enum qiymatini o'zgartirish og'riqli.
> `VARCHAR + CHECK` (SQLAlchemy `Enum(native_enum=False)`) — bir xil kafolat, oson migratsiya.

### 3.3 `refresh_tokens` — 2-bosqich (ixtiyoriy, lekin tavsiya etiladi)

| Ustun | Tip | Izoh |
|---|---|---|
| `id` | `BIGSERIAL` | PK |
| `user_id` | `BIGINT` FK → `users.id` | |
| `jti` | `UUID` UNIQUE | token identifikatori |
| `expires_at` | `TIMESTAMPTZ` | |
| `revoked_at` | `TIMESTAMPTZ` NULL | logout / rotation |

Bu jadval **refresh token rotation** va **logout**ni haqiqiy qiladi. Boshlanishida
faqat `jti` payloadda bo'ladi, keyin jadval qo'shiladi — bu loyihaning "chuqur nuqtasi".

### 3.4 Munosabatlar

```
users 1 ──── N tasks        (users.id = tasks.user_id)
users 1 ──── N refresh_tokens
```

---

## 4. Autentifikatsiya oqimi

```
register ──▶ parol hash ──▶ users jadvali
login    ──▶ email+parol tekshirish ──▶ access (30 daq) + refresh (7 kun)
so'rov   ──▶ Authorization: Bearer <access> ──▶ get_current_user
muddati  ──▶ 401 ──▶ POST /auth/refresh (refresh token) ──▶ yangi access
```

### Token payload

```json
{ "sub": "42", "type": "access", "jti": "...", "iat": 1730000000, "exp": 1730001800 }
```

- `sub` — user id (string, JWT spetsifikatsiyasi bo'yicha)
- `type` — `access` yoki `refresh`. **Refresh token bilan oddiy endpointga kirib
  bo'lmaydi** va aksincha — bu eng ko'p uchraydigan xatoning oldini oladi.
- `jti` — tokenni individual bekor qilish uchun (rotation/blacklist)

> **Rol tokenga yozilmaydi.** Rol har so'rovda bazadan o'qiladi. Aks holda admin
> foydalanuvchini `user`ga tushirsa ham, uning eski tokeni 30 daqiqa davomida
> eski ruxsat bilan ishlayverardi.

### Qoidalar

1. Parol kamida **8 belgi**; javobda hech qachon `hashed_password` qaytmaydi.
2. Login xatosida **bir xil** `401 "Email yoki parol noto'g'ri"` — email mavjudligini oshkor qilmaslik uchun.
3. `is_active = false` → login `403 "Hisob bloklangan"`.
4. `SECRET_KEY` faqat `.env`dan; kodda default qiymat **yo'q** (bo'lmasa ilova ishga tushmaydi).
5. Parol hash — bcrypt; solishtirish `hmac.compare_digest` darajasidagi doimiy vaqtli funksiya orqali.

---

## 5. API endpointlar

Baza yo'li: `/api/v1`. Barcha javoblar JSON.

### 5.1 Auth

| Metod | Yo'l | Kirish | Javob |
|---|---|---|---|
| `POST` | `/auth/register` | mehmon | `201` + `UserRead` |
| `POST` | `/auth/login` | mehmon | `200` + `{access_token, refresh_token, token_type}` |
| `POST` | `/auth/refresh` | mehmon (body: refresh) | `200` + yangi access |
| `POST` | `/auth/logout` | auth | `204` (2-bosqich: refresh revoke) |

### 5.2 Foydalanuvchilar

| Metod | Yo'l | Kim | Izoh |
|---|---|---|---|
| `GET` | `/users/me` | auth | o'z profili |
| `PATCH` | `/users/me` | auth | `full_name`, `password` |
| `GET` | `/users` | admin | `?search=&limit=&offset=` |
| `GET` | `/users/{id}` | admin | |
| `PATCH` | `/users/{id}/role` | admin | `{"role": "admin"\|"user"}` |
| `PATCH` | `/users/{id}/status` | admin | `{"is_active": bool}` |
| `DELETE` | `/users/{id}` | admin | `204`; o'zini o'chira olmaydi |

### 5.3 Vazifalar

| Metod | Yo'l | Kim | Izoh |
|---|---|---|---|
| `POST` | `/tasks` | auth | `owner_id` = joriy user |
| `GET` | `/tasks` | auth | `?status=&priority=&search=&sort=&limit=&offset=` |
| `GET` | `/tasks/{id}` | egasi / admin | |
| `PATCH` | `/tasks/{id}` | egasi / admin | qismiy yangilash |
| `DELETE` | `/tasks/{id}` | egasi / admin | `204` |
| `GET` | `/tasks/stats` | auth | status bo'yicha sonlar |

Admin `GET /tasks?owner_id=7` bilan boshqaning vazifalarini ko'ra oladi.

### 5.4 Tizim

| Metod | Yo'l | Izoh |
|---|---|---|
| `GET` | `/health` | liveness: `{"status": "ok"}` |
| `GET` | `/ready` | DB ulanishini tekshiradi |

### 5.5 Ro'yxat javobi formati

```json
{ "items": [ ... ], "total": 42, "limit": 20, "offset": 0 }
```

`total` — filtrdan keyingi umumiy son (`COUNT(*)`), `items` — sahifa.

---

## 6. Status kodlari siyosati

| Kod | Qachon |
|---|---|
| `200` | muvaffaqiyatli o'qish/yangilash |
| `201` | yangi resurs yaratildi |
| `204` | o'chirildi (body yo'q) |
| `400` | biznes-qoida buzildi (masalan, due_date o'tmishda) |
| `401` | token yo'q / yaroqsiz / muddati o'tgan |
| `403` | autentifikatsiya bor, lekin ruxsat yo'q (masalan, user → admin endpoint) |
| `404` | resurs topilmadi |
| `409` | konflikt (email allaqachon mavjud) |
| `422` | validatsiya xatosi (Pydantic) |

> **Qaror: boshqaning taskiga murojaat — `403` emas, `404`.**
> Agar `403` qaytarilsa, hujumchi ID'larni sanab "bu task bor" degan ma'lumot oladi
> (resource enumeration). `404` esa mavjudlikni oshkor qilmaydi.
> Rol bo'yicha cheklovda (user → `/users`) esa `403` mantiqiy, chunki endpoint borligi
> yashirin emas. Intervyuda shu farqni tushuntirish — kuchli signal.

---

## 7. Loyiha tuzilishi

```
app/
├── main.py            # FastAPI instance, middleware, router
├── core/
│   ├── config.py      # Settings (.env)
│   ├── security.py    # hash + JWT
│   └── deps.py        # get_db, get_current_user, require_role
├── db/
│   ├── base.py        # DeclarativeBase
│   └── session.py     # async engine + sessionmaker
├── models/            # SQLAlchemy
├── schemas/           # Pydantic (Create / Update / Read)
├── api/v1/            # endpointlar (auth, users, tasks)
└── web/               # Jinja2 sahifalar + BFF proksi
```

Qatlamlar yo'nalishi: `api → schemas → models`. Endpoint ichida SQL yozilmaydi,
model ichida HTTP tushunchasi (`HTTPException`) ishlatilmaydi.

---

## 8. Xavfsizlik checklist

- [x] Parol bcrypt bilan hash, `min_length=8`
- [x] JWT `type` tekshiruvi
- [x] `is_active` tekshiruvi har so'rovda
- [x] Rol faqat admin tomonidan beriladi
- [x] `.env` git'ga tushmaydi, `SECRET_KEY` kodda yo'q
- [x] SQL — ORM parametrlangan so'rovlar (SQL injection yo'q)
- [ ] Login/register'da rate limit (2-bosqich: `slowapi`)
- [ ] HTTPS — deploy bosqichida (reverse proxy)
- [ ] Refresh token rotation + revoke (2-bosqich)

---

## 9. Web qatlam (BFF)

UI alohida SPA emas — **server-rendered Jinja2** sahifalar + kichik BFF (backend
for frontend) qatlami. Sabab: portfolio uchun bitta deploy, alohida frontend
build va CORS muammolarisiz ishlaydi.

```
brauzer ──▶ /dashboard, /board (Jinja2)
             │  httpx.AsyncClient + ASGITransport
             ▼
          /api/v1/*  (mavjud JSON API)

brauzer ──▶ /web/api/tasks (proksi, faqat whitelist maydonlar)
             │
             ▼
          /api/v1/tasks  (Bearer access token)
```

- Tokenlar **HttpOnly, SameSite=Lax** cookie'da; JavaScript ularni o'qiy olmaydi.
- Access token muddati tugasa, `client.py` refresh token bilan yangilab, cookie'ni
  qayta o'rnatadi.
- Form va JSON amallarda **same-origin** tekshiriladi (CSRF himoyasi).
- `next` parametri faqat ichki yo'llarga ruxsat beradi (open redirect yo'q).
- Proksi faqat kerakli maydonlarni uzatadi; brauzer ixtiyoriy `user_id` yoki
  `role` yubora olmaydi.
- Tailwind CSS standalone CLI bilan build qilinadi (`scripts/build_css.ps1`),
  Node.js talab qilinmaydi.

## 10. Keyingi qadamlar

1. **Kun 1** — skelet: `main.py`, `config.py`, `/health` ✅
2. **Kun 2** — Postgres + `Base` + `users`/`tasks` modellari
3. **Kun 3** — Alembic birinchi migratsiya
4. **Kun 4** — sxemalar + `security.py`
5. **Kun 5** — auth endpointlari
6. **Kun 6** — `get_current_user` + `require_role`
7. **Kun 7** — tasks CRUD + pagination/filter
8. **Kun 8–10** — pytest + coverage 80%
9. **Kun 11** — Docker + CI + README + deploy
