# Migration 0006: xóa các cảnh báo ngồi quá lâu cũ vì hệ thống không còn loại cảnh báo này.
from collections.abc import Sequence

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# Xóa mọi cảnh báo long_sitting.
def upgrade() -> None:
    op.execute("DELETE FROM alerts WHERE type = 'long_sitting'")


# Không khôi phục được cảnh báo đã xóa.
def downgrade() -> None:
    pass
