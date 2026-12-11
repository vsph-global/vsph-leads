"""Durable schedule occurrence history and bounded worker progress heartbeat."""
from alembic import op
import sqlalchemy as sa

revision = '0017_operations_tracking'
down_revision = '0016_operations'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('worker_heartbeats',
        sa.Column('instance_id', sa.String(36), primary_key=True),
        sa.Column('state', sa.String(20), nullable=False),
        sa.Column('heartbeat_at', sa.String(40), nullable=False))
    op.create_index('ix_worker_heartbeat_at', 'worker_heartbeats', ['heartbeat_at'])
    op.create_table('schedule_occurrences',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('schedule_id', sa.String(36), sa.ForeignKey('campaign_schedules.id'), nullable=False),
        sa.Column('intended_at', sa.String(40), nullable=False),
        sa.Column('processed_at', sa.String(40), nullable=False),
        sa.Column('outcome', sa.String(40), nullable=False),
        sa.Column('reason', sa.String(80), nullable=False),
        sa.Column('campaign_run_id', sa.String(36), sa.ForeignKey('campaign_runs.id'), nullable=True),
        sa.Column('next_due', sa.String(40), nullable=True),
        sa.UniqueConstraint('schedule_id', 'intended_at', name='uq_schedule_occurrence'))
    op.create_index('ix_schedule_occurrence_history', 'schedule_occurrences', ['schedule_id', 'intended_at'])


def downgrade():
    raise RuntimeError('Destructive downgrade is not supported; restore a reviewed backup')
