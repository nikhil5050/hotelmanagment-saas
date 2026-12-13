"""parcel token and packing charge

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa


revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('orders', schema=None) as batch_op:
        batch_op.add_column(sa.Column('token_number', sa.Integer(), nullable=True))
    with op.batch_alter_table('restaurant_settings', schema=None) as batch_op:
        batch_op.add_column(sa.Column('parcel_packing_charge', sa.Numeric(precision=12, scale=2), nullable=False, server_default='0'))


def downgrade() -> None:
    with op.batch_alter_table('restaurant_settings', schema=None) as batch_op:
        batch_op.drop_column('parcel_packing_charge')
    with op.batch_alter_table('orders', schema=None) as batch_op:
        batch_op.drop_column('token_number')
