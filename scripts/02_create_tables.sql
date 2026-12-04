-- ============================================================
--  pgAdmin Query Tool uchun skript
--
--  OLDIN: "task_manager" bazasi yaratilgan bo'lishi kerak
--         (Databases -> Create -> Database...)
--
--  Keyin: task_manager -> Tools -> Query Tool -> shu faylni
--         ochib, F5 bilan bajaring.
-- ============================================================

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

CREATE INDEX IF NOT EXISTS ix_tasks_user_id ON tasks (user_id);
CREATE INDEX IF NOT EXISTS ix_tasks_user_status ON tasks (user_id, status);

-- ------------------------------------------------------------
-- Natijani tekshirish: ikkala jadval va ustunlar ro'yxati
-- ------------------------------------------------------------
SELECT table_name,
       ordinal_position AS pos,
       column_name,
       data_type,
       is_nullable,
       column_default
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name IN ('users', 'tasks')
ORDER BY table_name, ordinal_position;
