"""table QR tokens and order source

Revision ID: 0004
Revises: 0003
"""
import secrets

from alembic import op
import sqlalchemy as sa


revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('restaurant_tables', schema=None) as batch_op:
        batch_op.add_column(sa.Column('qr_token', sa.String(length=64), nullable=True))
    # every existing table gets its own unguessable token
    conn = op.get_bind()
    for (tid,) in conn.execute(sa.text("SELECT id FROM restaurant_tables")).fetchall():
        conn.execute(sa.text("UPDATE restaurant_tables SET qr_token = :t WHERE id = :i"), {"t": secrets.token_urlsafe(16), "i": tid})
    with op.batch_alter_table('restaurant_tables', schema=None) as batch_op:
        batch_op.alter_column('qr_token', existing_type=sa.String(length=64), nullable=False)
        batch_op.create_index(batch_op.f('ix_restaurant_tables_qr_token'), ['qr_token'], unique=True)
    with op.batch_alter_table('orders', schema=None) as batch_op:
        batch_op.add_column(sa.Column('source', sa.String(length=10), nullable=False, server_default='staff'))


def downgrade() -> None:
    with op.batch_alter_table('orders', schema=None) as batch_op:
        batch_op.drop_column('source')
    with op.batch_alter_table('restaurant_tables', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_restaurant_tables_qr_token'))
        batch_op.drop_column('qr_token')
