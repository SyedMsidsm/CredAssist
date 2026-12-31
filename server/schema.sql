CREATE TABLE IF NOT EXISTS spaces (
    id bigserial PRIMARY KEY,
    is_demo boolean NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS users (
    id bigserial PRIMARY KEY,
    space_id bigint NOT NULL REFERENCES spaces ON DELETE CASCADE,
    role text NOT NULL CHECK (role IN ('member', 'staff')),
    name text NOT NULL,
    email text UNIQUE,
    password_hash text
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash text PRIMARY KEY,
    user_id bigint NOT NULL REFERENCES users ON DELETE CASCADE,
    expires_at timestamptz NOT NULL
);

CREATE TABLE IF NOT EXISTS chats (
    id bigserial PRIMARY KEY,
    space_id bigint NOT NULL REFERENCES spaces ON DELETE CASCADE,
    member_id bigint NOT NULL UNIQUE REFERENCES users ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS messages (
    id bigserial PRIMARY KEY,
    chat_id bigint NOT NULL REFERENCES chats ON DELETE CASCADE,
    role text NOT NULL CHECK (role IN ('member', 'assistant', 'staff')),
    text text NOT NULL,
    next_step text NOT NULL DEFAULT '',
    quotes jsonb NOT NULL DEFAULT '[]',
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS messages_by_chat ON messages (chat_id, id);

CREATE TABLE IF NOT EXISTS cases (
    id bigserial PRIMARY KEY,
    space_id bigint NOT NULL REFERENCES spaces ON DELETE CASCADE,
    chat_id bigint NOT NULL REFERENCES chats ON DELETE CASCADE,
    reason text NOT NULL,
    summary text NOT NULL,
    state text NOT NULL DEFAULT 'waiting' CHECK (state IN ('waiting', 'with_staff', 'closed')),
    is_sample boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now()
);
-- a chat has at most one open case
CREATE UNIQUE INDEX IF NOT EXISTS one_open_case ON cases (chat_id) WHERE state <> 'closed';
CREATE INDEX IF NOT EXISTS cases_by_space ON cases (space_id);

CREATE TABLE IF NOT EXISTS usage (
    key text NOT NULL,
    period text NOT NULL,
    count integer NOT NULL,
    PRIMARY KEY (key, period)
);
