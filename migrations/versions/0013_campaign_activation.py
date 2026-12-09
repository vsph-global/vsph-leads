"""Explicit activation boundary for automatically driven campaigns."""
from alembic import op
import sqlalchemy as sa

revision = '0013_campaign_activation'
down_revision = '0012_contact_snapshots'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'campaign_activations',
        sa.Column('campaign_run_id', sa.String(36), sa.ForeignKey('campaign_runs.id'), primary_key=True),
        sa.Column('activated_at', sa.String(40), nullable=False),
    )
    for action in ('UPDATE', 'DELETE'):
        op.execute(f"""
            CREATE TRIGGER campaign_activation_no_{action.lower()}
            BEFORE {action} ON campaign_activations
            BEGIN SELECT RAISE(ABORT, 'Campaign activation is immutable'); END
        """)


def downgrade():
    raise RuntimeError('Destructive downgrade is not supported; restore a reviewed backup')
