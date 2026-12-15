"""kitchen on/off switch per restaurant

Split payments need no schema change: the payments table already holds one row per method.

Revision ID: 0005
Revises: 0004
"""
from alembic import op
import sqlalchemy as sa


revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('restaurant_settings', schema=None) as batch_op:
        batch_op.add_column(sa.Column('kitchen_enabled', sa.Boolean(), nullable=False, server_default=sa.true()))


def downgrade() -> None:
    with op.batch_alter_table('restaurant_settings', schema=None) as batch_op:
        batch_op.drop_column('kitchen_enabled')
