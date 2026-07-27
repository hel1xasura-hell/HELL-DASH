-- schema.sql
-- ==========
-- Full database schema for the Guild Glory Bot.
-- Idempotent: every statement uses IF NOT EXISTS so this file can be
-- re-run safely on every bot startup.

-- ---------------------------------------------------------------------
-- ADMINS
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS admins (
    id              SERIAL PRIMARY KEY,
    telegram_id     BIGINT UNIQUE NOT NULL,
    username        VARCHAR(255),
    role            VARCHAR(20) NOT NULL DEFAULT 'admin'
                        CHECK (role IN ('owner', 'admin', 'moderator')),
    added_by        BIGINT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------------
-- MEMBERS
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS members (
    id              SERIAL PRIMARY KEY,
    uid             VARCHAR(50) UNIQUE NOT NULL,      -- Free Fire game UID
    ign             VARCHAR(100) NOT NULL,            -- in-game name
    real_name       VARCHAR(150),
    phone_number    VARCHAR(30),
    instagram       VARCHAR(100),
    discord         VARCHAR(100),
    country         VARCHAR(80),
    rank            VARCHAR(50),
    role            VARCHAR(50) NOT NULL DEFAULT 'member',
    join_date       DATE NOT NULL DEFAULT CURRENT_DATE,
    status          VARCHAR(20) NOT NULL DEFAULT 'active'
                        CHECK (status IN ('active', 'inactive', 'kicked', 'left')),
    notes           TEXT,
    total_glory     INTEGER NOT NULL DEFAULT 0,
    weekly_glory    INTEGER NOT NULL DEFAULT 0,
    monthly_glory   INTEGER NOT NULL DEFAULT 0,
    added_by        BIGINT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_members_status ON members (status);
CREATE INDEX IF NOT EXISTS idx_members_ign ON members (LOWER(ign));
CREATE INDEX IF NOT EXISTS idx_members_uid ON members (uid);

-- ---------------------------------------------------------------------
-- GLORY LOGS
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS glory_logs (
    id              SERIAL PRIMARY KEY,
    member_id       INTEGER NOT NULL REFERENCES members (id) ON DELETE CASCADE,
    amount          INTEGER NOT NULL,           -- can be negative (deduction)
    reason          TEXT,
    awarded_by      BIGINT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_glory_logs_member ON glory_logs (member_id);
CREATE INDEX IF NOT EXISTS idx_glory_logs_created ON glory_logs (created_at);

-- ---------------------------------------------------------------------
-- ATTENDANCE
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS attendance (
    id              SERIAL PRIMARY KEY,
    member_id       INTEGER NOT NULL REFERENCES members (id) ON DELETE CASCADE,
    status          VARCHAR(20) NOT NULL
                        CHECK (status IN ('present', 'absent', 'late', 'excused')),
    event_date      DATE NOT NULL DEFAULT CURRENT_DATE,
    marked_by       BIGINT NOT NULL,
    notes           TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (member_id, event_date)
);

CREATE INDEX IF NOT EXISTS idx_attendance_member ON attendance (member_id);
CREATE INDEX IF NOT EXISTS idx_attendance_date ON attendance (event_date);

-- ---------------------------------------------------------------------
-- CUSTOM MATCHES
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS custom_matches (
    id              SERIAL PRIMARY KEY,
    room_id         VARCHAR(50),
    room_password   VARCHAR(50),
    host_id         INTEGER REFERENCES members (id) ON DELETE SET NULL,
    map             VARCHAR(80),
    mode            VARCHAR(80),
    winner_id       INTEGER REFERENCES members (id) ON DELETE SET NULL,
    runner_up_id    INTEGER REFERENCES members (id) ON DELETE SET NULL,
    mvp_id          INTEGER REFERENCES members (id) ON DELETE SET NULL,
    mvp_kills       INTEGER,
    notes           TEXT,
    created_by      BIGINT NOT NULL,
    match_date      DATE NOT NULL DEFAULT CURRENT_DATE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_custom_matches_date ON custom_matches (match_date);

-- ---------------------------------------------------------------------
-- JOIN / LEAVE LOGS
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS join_leave_logs (
    id              SERIAL PRIMARY KEY,
    member_id       INTEGER REFERENCES members (id) ON DELETE SET NULL,
    ign_snapshot    VARCHAR(100) NOT NULL,
    action          VARCHAR(10) NOT NULL CHECK (action IN ('join', 'leave')),
    reason          TEXT,
    recorded_by     BIGINT NOT NULL,
    event_date      DATE NOT NULL DEFAULT CURRENT_DATE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_join_leave_member ON join_leave_logs (member_id);
CREATE INDEX IF NOT EXISTS idx_join_leave_action ON join_leave_logs (action);

-- ---------------------------------------------------------------------
-- SETTINGS (single-row-per-key key/value store, scoped per guild install)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS settings (
    key             VARCHAR(100) PRIMARY KEY,
    value           TEXT NOT NULL,
    updated_by      BIGINT,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------------
-- REPORTS (cached/generated report snapshots, useful for history/export)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS reports (
    id              SERIAL PRIMARY KEY,
    report_type     VARCHAR(30) NOT NULL
                        CHECK (report_type IN ('daily', 'weekly', 'monthly', 'guild',
                                                'member', 'attendance', 'glory')),
    period_start    DATE,
    period_end      DATE,
    content         TEXT NOT NULL,       -- rendered report text (Markdown)
    generated_by    BIGINT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_reports_type ON reports (report_type);
