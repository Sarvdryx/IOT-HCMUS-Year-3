# Migration 0004: thêm topic ntfy để gửi SOS về điện thoại.
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# Thêm cột sos_ntfy_topic.
def upgrade() -> None:
    op.add_column("monitor_settings", sa.Column("sos_ntfy_topic", sa.String(64), nullable=True))


# Bỏ cột sos_ntfy_topic.
def downgrade() -> None:
    op.drop_column("monitor_settings", "sos_ntfy_topic")
