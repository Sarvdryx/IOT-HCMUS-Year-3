# Migration 0005: phiên ngồi lấy theo Pomodoro, bỏ sitting_s và sit_max_min, thêm bảng focus_sessions.
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# Bỏ hai cột theo dõi ngồi lâu và tạo bảng phiên tập trung.
def upgrade() -> None:
    op.drop_column("posture_readings", "sitting_s")
    op.drop_column("monitor_settings", "sit_max_min")
    op.create_table(
        "focus_sessions",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("device_id", sa.Integer(), sa.ForeignKey("devices.id", ondelete="CASCADE"), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("planned_min", sa.Float(), nullable=False),
        sa.Column("actual_min", sa.Float(), nullable=False),
        sa.Column("completed", sa.Boolean(), nullable=False),
    )
    op.create_index("idx_focus_sessions_user_started", "focus_sessions", ["user_id", "started_at"])


# Xóa bảng phiên tập trung và thêm lại hai cột cũ với giá trị mặc định.
def downgrade() -> None:
    op.drop_index("idx_focus_sessions_user_started", table_name="focus_sessions")
    op.drop_table("focus_sessions")
    op.add_column("monitor_settings",
                  sa.Column("sit_max_min", sa.Float(), nullable=False, server_default=sa.text("45")))
    op.add_column("posture_readings",
                  sa.Column("sitting_s", sa.Float(), nullable=False, server_default=sa.text("0")))
