-- =====================================================================
-- Smart Posture & Health Monitoring System — schema REFERENCE (rev 0003)
-- =====================================================================
-- Documentation only. The source of truth is backend/alembic/versions/,
-- applied automatically by the backend on start (`alembic upgrade head`).
-- Do NOT run this file against a database that the backend manages,
-- or Alembic's version table will be out of sync.
-- To regenerate from migrations:  docker compose exec backend alembic upgrade head --sql

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE TYPE user_role AS ENUM ('user', 'admin');

-- 0001 ---------------------------------------------------------------
CREATE TABLE users (
    id                  SERIAL PRIMARY KEY,
    uuid                UUID NOT NULL DEFAULT uuid_generate_v4() UNIQUE,
    email               VARCHAR(255) NOT NULL UNIQUE,
    username            VARCHAR(100) NOT NULL UNIQUE,
    hashed_password     VARCHAR(255) NOT NULL,
    full_name           VARCHAR(255),
    role                user_role NOT NULL DEFAULT 'user',
    is_active           BOOLEAN NOT NULL DEFAULT TRUE,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- 0002
    token_version       INTEGER NOT NULL DEFAULT 0,   -- bumped on password change/reset => revokes all JWTs
    password_changed_at TIMESTAMPTZ
);
CREATE INDEX idx_users_email    ON users(email);
CREATE INDEX idx_users_username ON users(username);

-- 0002 ---------------------------------------------------------------
CREATE TABLE password_reset_tokens (
    id           SERIAL PRIMARY KEY,
    user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash   VARCHAR(64) NOT NULL UNIQUE,  -- sha256 of the token in the e-mail link
    expires_at   TIMESTAMPTZ NOT NULL,
    used_at      TIMESTAMPTZ,                  -- set when used OR superseded by a newer request
    requested_ip VARCHAR(45),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_password_reset_tokens_user_id ON password_reset_tokens(user_id);

-- 0003 ---------------------------------------------------------------
CREATE TABLE devices (                          -- one ESP32-CAM board + its edge AI worker
    id           SERIAL PRIMARY KEY,
    uuid         UUID NOT NULL DEFAULT uuid_generate_v4() UNIQUE,
    edge_key     VARCHAR(64) NOT NULL UNIQUE,   -- id the edge worker reports with
    name         VARCHAR(100) NOT NULL,
    owner_id     INTEGER REFERENCES users(id) ON DELETE SET NULL,   -- NULL = not claimed yet
    last_seen_at TIMESTAMPTZ,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE monitor_settings (                 -- per-user thresholds, report table tab:nguong
    user_id              INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    neck_max_deg         DOUBLE PRECISION NOT NULL DEFAULT 30,
    neck_delta_deg       DOUBLE PRECISION NOT NULL DEFAULT 15,
    nose_rel_max         DOUBLE PRECISION NOT NULL DEFAULT -0.18,
    nose_delta           DOUBLE PRECISION NOT NULL DEFAULT 0.175,
    bad_hold_s           DOUBLE PRECISION NOT NULL DEFAULT 10,
    too_close_cm         DOUBLE PRECISION NOT NULL DEFAULT 50,
    sit_max_min          DOUBLE PRECISION NOT NULL DEFAULT 45,
    buzzer_after_s       DOUBLE PRECISION NOT NULL DEFAULT 15,
    slump_sos_s          DOUBLE PRECISION NOT NULL DEFAULT 30,
    dark_brightness      DOUBLE PRECISION NOT NULL DEFAULT 40,
    buzzer_enabled       BOOLEAN NOT NULL DEFAULT TRUE,
    demo_mode            BOOLEAN NOT NULL DEFAULT FALSE,
    baseline_neck_deg    DOUBLE PRECISION,      -- set by calibration
    baseline_nose_rel    DOUBLE PRECISION,
    calibrated_at        TIMESTAMPTZ,
    sos_email            VARCHAR(255),
    sos_telegram_chat_id VARCHAR(64),
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE posture_readings (                 -- time series, one row every few seconds
    id                BIGSERIAL PRIMARY KEY,
    device_id         INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
    user_id           INTEGER REFERENCES users(id) ON DELETE CASCADE,
    ts                TIMESTAMPTZ NOT NULL DEFAULT now(),
    status            VARCHAR(16) NOT NULL,     -- good | bad | slumped | no_person | unknown
    neck_angle_deg    DOUBLE PRECISION,
    nose_rel          DOUBLE PRECISION,
    shoulder_tilt_deg DOUBLE PRECISION,
    brightness        DOUBLE PRECISION,
    confidence        DOUBLE PRECISION,
    distance_cm       DOUBLE PRECISION,
    led               VARCHAR(8) NOT NULL,      -- off | green | yellow | red
    sitting_s         DOUBLE PRECISION NOT NULL DEFAULT 0
);
CREATE INDEX idx_posture_readings_user_ts ON posture_readings(user_id, ts);

CREATE TABLE alerts (
    id           BIGSERIAL PRIMARY KEY,
    uuid         UUID NOT NULL DEFAULT uuid_generate_v4() UNIQUE,
    device_id    INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
    user_id      INTEGER REFERENCES users(id) ON DELETE CASCADE,
    type         VARCHAR(32) NOT NULL,          -- bad_posture | too_close | long_sitting | poor_environment | slumped | drowsy
    started_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    ended_at     TIMESTAMPTZ,
    acknowledged BOOLEAN NOT NULL DEFAULT FALSE,
    sos_sent     BOOLEAN NOT NULL DEFAULT FALSE,
    duration_s   INTEGER
);
CREATE INDEX idx_alerts_user_started ON alerts(user_id, started_at);
