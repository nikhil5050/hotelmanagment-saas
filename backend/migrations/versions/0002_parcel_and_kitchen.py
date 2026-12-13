"""parcel orders and kitchen status

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa


revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('orders', schema=None) as batch_op:
        batch_op.add_column(sa.Column('order_type', sa.String(length=20), nullable=False, server_default='dine_in'))
        batch_op.add_column(sa.Column('customer_name', sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column('customer_phone', sa.String(length=20), nullable=True))
        batch_op.alter_column('table_id', existing_type=sa.Uuid(), nullable=True)
    with op.batch_alter_table('order_items', schema=None) as batch_op:
        batch_op.add_column(sa.Column('kitchen_status', sa.String(length=20), nullable=False, server_default='pending'))
    # items that already exist were handled before this feature: keep them off the kitchen board
    op.execute("UPDATE order_items SET kitchen_status = 'served'")


def downgrade() -> None:
    with op.batch_alter_table('order_items', schema=None) as batch_op:
        batch_op.drop_column('kitchen_status')
    with op.batch_alter_table('orders', schema=None) as batch_op:
        batch_op.alter_column('table_id', existing_type=sa.Uuid(), nullable=False)
        batch_op.drop_column('customer_phone')
        batch_op.drop_column('customer_name')
        batch_op.drop_column('order_type')
