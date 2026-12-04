-- ============================================================
--  Task Management API — boshlang'ich baza sxemasi
--  PostgreSQL 18
--
--  Ishga tushirish (psql):
--    psql -U postgres -p 5433 -f scripts/init_db.sql
--
--  pgAdmin: avval "task_manager" bazasini qo'lda yarating,
--           so'ng \connect qatoridan keyingi qismini Query Tool'da bajaring.
-- ============================================================

CREATE DATABASE task_manager
    WITH ENCODING 'UTF8'
         TEMPLATE template0;

\connect task_manager

-- ------------------------------------------------------------
-- users
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id        SERIAL PRIMARY KEY,
    username  VARCHAR(50)  NOT NULL,
    email     VARCHAR(255) NOT NULL UNIQUE,
    password  VARCHAR(255) NOT NULL,              -- bcrypt hash saqlanadi
    role      VARCHAR(20)  NOT NULL DEFAULT 'user'
              CHECK (role IN ('user', 'admin'))
);

-- email bo'yicha qidiruv (login) uchun indeks.
-- UNIQUE cheklovi o'zi indeks yaratadi, shuning uchun alohida indeks shart emas.

-- ------------------------------------------------------------
-- tasks
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tasks (
    id          SERIAL PRIMARY KEY,
    title       VARCHAR(200) NOT NULL,
    description TEXT,
    status      VARCHAR(20)  NOT NULL DEFAULT 'todo'
                CHECK (status IN ('todo', 'in_progress', 'done')),
    user_id     INTEGER      NOT NULL
                REFERENCES users (id) ON DELETE CASCADE
);

-- "mening vazifalarim" so'rovi uchun.
CREATE INDEX IF NOT EXISTS ix_tasks_user_id ON tasks (user_id);
CREATE INDEX IF NOT EXISTS ix_tasks_user_status ON tasks (user_id, status);

-- ------------------------------------------------------------
-- Tekshirish
-- ------------------------------------------------------------
\echo '--- tables ---'
\dt
