# Migration 0003: thêm các bảng giám sát devices, monitor_settings, posture_readings, alerts.
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NOW = sa.func.now()


# Tạo bốn bảng giám sát tư thế.
def upgrade() -> None:
    op.create_table(
        "devices",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("uuid", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("edge_key", sa.String(64), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("owner_id", sa.Integer(), nullable=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.PrimaryKeyConstraint("id", name="pk_devices"),
        sa.UniqueConstraint("uuid", name="uq_devices_uuid"),
        sa.UniqueConstraint("edge_key", name="uq_devices_edge_key"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], name="fk_devices_owner_id_users", ondelete="SET NULL"),
    )

    op.create_table(
        "monitor_settings",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("neck_max_deg", sa.Float(), nullable=False, server_default=sa.text("30")),
        sa.Column("neck_delta_deg", sa.Float(), nullable=False, server_default=sa.text("15")),
        sa.Column("nose_rel_max", sa.Float(), nullable=False, server_default=sa.text("-0.18")),
        sa.Column("nose_delta", sa.Float(), nullable=False, server_default=sa.text("0.175")),
        sa.Column("bad_hold_s", sa.Float(), nullable=False, server_default=sa.text("10")),
        sa.Column("too_close_cm", sa.Float(), nullable=False, server_default=sa.text("50")),
        sa.Column("sit_max_min", sa.Float(), nullable=False, server_default=sa.text("45")),
        sa.Column("buzzer_after_s", sa.Float(), nullable=False, server_default=sa.text("15")),
        sa.Column("slump_sos_s", sa.Float(), nullable=False, server_default=sa.text("30")),
        sa.Column("dark_brightness", sa.Float(), nullable=False, server_default=sa.text("40")),
        sa.Column("buzzer_enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("demo_mode", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("baseline_neck_deg", sa.Float(), nullable=True),
        sa.Column("baseline_nose_rel", sa.Float(), nullable=True),
        sa.Column("calibrated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sos_email", sa.String(255), nullable=True),
        sa.Column("sos_telegram_chat_id", sa.String(64), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.PrimaryKeyConstraint("user_id", name="pk_monitor_settings"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_monitor_settings_user_id_users", ondelete="CASCADE"),
    )

    op.create_table(
        "posture_readings",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("device_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("ts", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("neck_angle_deg", sa.Float(), nullable=True),
        sa.Column("nose_rel", sa.Float(), nullable=True),
        sa.Column("shoulder_tilt_deg", sa.Float(), nullable=True),
        sa.Column("brightness", sa.Float(), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("distance_cm", sa.Float(), nullable=True),
        sa.Column("led", sa.String(8), nullable=False),
        sa.Column("sitting_s", sa.Float(), nullable=False, server_default=sa.text("0")),
        sa.PrimaryKeyConstraint("id", name="pk_posture_readings"),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"], name="fk_posture_readings_device_id_devices", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_posture_readings_user_id_users", ondelete="CASCADE"),
    )
    op.create_index("idx_posture_readings_user_ts", "posture_readings", ["user_id", "ts"])

    op.create_table(
        "alerts",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("uuid", postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("device_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("type", sa.String(32), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("acknowledged", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("sos_sent", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("duration_s", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_alerts"),
        sa.UniqueConstraint("uuid", name="uq_alerts_uuid"),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"], name="fk_alerts_device_id_devices", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_alerts_user_id_users", ondelete="CASCADE"),
    )
    op.create_index("idx_alerts_user_started", "alerts", ["user_id", "started_at"])


# Xóa bốn bảng giám sát tư thế.
def downgrade() -> None:
    op.drop_index("idx_alerts_user_started", table_name="alerts")
    op.drop_table("alerts")
    op.drop_index("idx_posture_readings_user_ts", table_name="posture_readings")
    op.drop_table("posture_readings")
    op.drop_table("monitor_settings")
    op.drop_table("devices")
