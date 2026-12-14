"""add agent_session_log tracking columns

给 agent_session_log 表补齐 iterations 和 tools_used 两列
（ORM 已声明但历史 DB 缺失）。

Revision ID: 137689ee488c
Revises: 70bd8532560f
Create Date: 2026-12-14 11:26:32.146448

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '137689ee488c'
down_revision: Union[str, Sequence[str], None] = '70bd8532560f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_cols(table: str) -> set:
    """返回表当前实际的列名集合，用于幂等 add_column。"""
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if table not in insp.get_table_names():
        return set()
    return {c['name'] for c in insp.get_columns(table)}


def upgrade() -> None:
    """Upgrade schema（幂等：列已存在则跳过）。"""
    existing = _existing_cols('agent_session_log')
    with op.batch_alter_table('agent_session_log', schema=None) as batch_op:
        if 'iterations' not in existing:
            batch_op.add_column(sa.Column('iterations', sa.Integer(), nullable=True, comment='总迭代次数'))
        if 'tools_used' not in existing:
            batch_op.add_column(sa.Column('tools_used', sa.Integer(), nullable=True, comment='工具调用次数'))


def downgrade() -> None:
    """Downgrade schema。"""
    existing = _existing_cols('agent_session_log')
    with op.batch_alter_table('agent_session_log', schema=None) as batch_op:
        if 'tools_used' in existing:
            batch_op.drop_column('tools_used')
        if 'iterations' in existing:
            batch_op.drop_column('iterations')
