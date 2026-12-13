-- Bản tham khảo cấu trúc database (rev 0004). Nguồn chuẩn là backend/alembic/versions, không chạy file này lên database do backend quản lý.

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE TYPE user_role AS ENUM ('user', 'admin');

-- Tài khoản người dùng.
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
    token_version       INTEGER NOT NULL DEFAULT 0,
    password_changed_at TIMESTAMPTZ
);
CREATE INDEX idx_users_email    ON users(email);
CREATE INDEX idx_users_username ON users(username);

-- Token đặt lại mật khẩu, chỉ lưu bản băm.
CREATE TABLE password_reset_tokens (
    id           SERIAL PRIMARY KEY,
    user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash   VARCHAR(64) NOT NULL UNIQUE,
    expires_at   TIMESTAMPTZ NOT NULL,
    used_at      TIMESTAMPTZ,
    requested_ip VARCHAR(45),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_password_reset_tokens_user_id ON password_reset_tokens(user_id);

-- Thiết bị ESP32-CAM kèm edge worker, owner_id rỗng là chưa có chủ.
CREATE TABLE devices (
    id           SERIAL PRIMARY KEY,
    uuid         UUID NOT NULL DEFAULT uuid_generate_v4() UNIQUE,
    edge_key     VARCHAR(64) NOT NULL UNIQUE,
    name         VARCHAR(100) NOT NULL,
    owner_id     INTEGER REFERENCES users(id) ON DELETE SET NULL,
    last_seen_at TIMESTAMPTZ,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Ngưỡng, hiệu chỉnh và kênh SOS riêng của từng người dùng.
CREATE TABLE monitor_settings (
    user_id              INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    neck_max_deg         DOUBLE PRECISION NOT NULL DEFAULT 30,
    neck_delta_deg       DOUBLE PRECISION NOT NULL DEFAULT 15,
    nose_rel_max         DOUBLE PRECISION NOT NULL DEFAULT -0.18,
    nose_delta           DOUBLE PRECISION NOT NULL DEFAULT 0.175,
    bad_hold_s           DOUBLE PRECISION NOT NULL DEFAULT 3,
    too_close_cm         DOUBLE PRECISION NOT NULL DEFAULT 50,
    buzzer_after_s       DOUBLE PRECISION NOT NULL DEFAULT 15,
    slump_sos_s          DOUBLE PRECISION NOT NULL DEFAULT 30,
    dark_brightness      DOUBLE PRECISION NOT NULL DEFAULT 40,
    buzzer_enabled       BOOLEAN NOT NULL DEFAULT TRUE,
    demo_mode            BOOLEAN NOT NULL DEFAULT FALSE,
    baseline_neck_deg    DOUBLE PRECISION,
    baseline_nose_rel    DOUBLE PRECISION,
    calibrated_at        TIMESTAMPTZ,
    sos_email            VARCHAR(255),
    sos_telegram_chat_id VARCHAR(64),
    sos_ntfy_topic       VARCHAR(64),
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Bản ghi tư thế mỗi 5 giây của thiết bị.
CREATE TABLE posture_readings (
    id                BIGSERIAL PRIMARY KEY,
    device_id         INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
    user_id           INTEGER REFERENCES users(id) ON DELETE CASCADE,
    ts                TIMESTAMPTZ NOT NULL DEFAULT now(),
    status            VARCHAR(16) NOT NULL,
    neck_angle_deg    DOUBLE PRECISION,
    nose_rel          DOUBLE PRECISION,
    shoulder_tilt_deg DOUBLE PRECISION,
    brightness        DOUBLE PRECISION,
    confidence        DOUBLE PRECISION,
    distance_cm       DOUBLE PRECISION,
    led               VARCHAR(8) NOT NULL
);
CREATE INDEX idx_posture_readings_user_ts ON posture_readings(user_id, ts);

-- Cảnh báo, lưu lúc bắt đầu và cập nhật lúc kết thúc.
CREATE TABLE alerts (
    id           BIGSERIAL PRIMARY KEY,
    uuid         UUID NOT NULL DEFAULT uuid_generate_v4() UNIQUE,
    device_id    INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
    user_id      INTEGER REFERENCES users(id) ON DELETE CASCADE,
    type         VARCHAR(32) NOT NULL,
    started_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    ended_at     TIMESTAMPTZ,
    acknowledged BOOLEAN NOT NULL DEFAULT FALSE,
    sos_sent     BOOLEAN NOT NULL DEFAULT FALSE,
    duration_s   INTEGER
);
CREATE INDEX idx_alerts_user_started ON alerts(user_id, started_at);

-- Phiên tập trung Pomodoro, trang web ghi khi phiên kết thúc hoặc bị đặt lại.
CREATE TABLE focus_sessions (
    id          BIGSERIAL PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    device_id   INTEGER REFERENCES devices(id) ON DELETE CASCADE,
    started_at  TIMESTAMPTZ NOT NULL,
    ended_at    TIMESTAMPTZ NOT NULL,
    planned_min DOUBLE PRECISION NOT NULL,
    actual_min  DOUBLE PRECISION NOT NULL,
    completed   BOOLEAN NOT NULL
);
CREATE INDEX idx_focus_sessions_user_started ON focus_sessions(user_id, started_at);
