# Migration 0007: đổi mặc định thời gian chờ LED đỏ khi ngồi sai từ 10 xuống 3 giây, cập nhật tài khoản còn để mặc định cũ.
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# Đổi mặc định cột và các dòng đang để 10 giây.
def upgrade() -> None:
    op.alter_column("monitor_settings", "bad_hold_s", server_default=sa.text("3"))
    op.execute("UPDATE monitor_settings SET bad_hold_s = 3 WHERE bad_hold_s = 10")


# Trả mặc định cột về 10 giây.
def downgrade() -> None:
    op.alter_column("monitor_settings", "bad_hold_s", server_default=sa.text("10"))
