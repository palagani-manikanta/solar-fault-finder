"""add heat loss and the time of day with low power"""

import sqlalchemy as sa
from alembic import op

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('analyses', sa.Column('heat_loss_percent', sa.Float(), server_default='0.4', nullable=False))
    op.add_column('day_results', sa.Column('low_from', sa.Time(), nullable=True))
    op.add_column('day_results', sa.Column('low_to', sa.Time(), nullable=True))


def downgrade() -> None:
    op.drop_column('day_results', 'low_to')
    op.drop_column('day_results', 'low_from')
    op.drop_column('analyses', 'heat_loss_percent')
