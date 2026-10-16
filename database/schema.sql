-- =====================================================================
-- Smart Posture & Health Monitoring System — schema REFERENCE (rev 0002)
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

-- Planned (not created yet) — see frontend/src/types/iot.ts for the data shapes:
--   devices            (ESP32-CAM unit: owner, name, firmware, last_seen, pan/tilt, led/buzzer config)
--   posture_readings   (time series: device_id, ts, status, neck/shoulder angles, distance_cm)
--   alerts             (bad_posture | long_sitting | too_close | poor_environment | device_offline)
--   alert_thresholds   (admin-tunable defaults + per-user overrides)
--   ai_inference_logs  (model version, latency, confidence)
