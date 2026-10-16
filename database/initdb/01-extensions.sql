-- Runs once, on the very first start of an empty data volume.
-- The application's Alembic migrations also run CREATE EXTENSION IF NOT EXISTS, but doing it
-- here as superuser means migrations work even if the app later uses a non-superuser role.
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
