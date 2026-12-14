"""baseline: current schema

代表当前合并态 schema（引入 Alembic 之前所有手动迁移跑完后的状态）。
已存在的 DB（dev/prod）在首次启动时会被 `stamp` 到这里，不重跑 DDL。
新 DB 由 Base.metadata.create_all 建完表后，同样 stamp 到这里。
此后所有新字段/新表都通过 `alembic revision --autogenerate` 产生新 revision。

Revision ID: 70bd8532560f
Revises:
Create Date: 2026-12-14 11:25:06.109625

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '70bd8532560f'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
