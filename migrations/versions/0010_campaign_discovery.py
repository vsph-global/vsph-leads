"""Persist campaign event sequence and resource reservations."""
from alembic import op
import sqlalchemy as sa

revision = '0010_campaign_discovery'
down_revision = '0009_campaign_journey'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'campaign_events',
        sa.Column('campaign_run_id', sa.String(36), sa.ForeignKey('campaign_runs.id'), primary_key=True),
        sa.Column('sequence', sa.Integer(), primary_key=True),
        sa.Column('event_type', sa.String(40), nullable=False),
        sa.Column('created_at', sa.String(40), nullable=False),
        sa.Column('payload_json', sa.Text(), nullable=False),
        sa.CheckConstraint('sequence >= 1', name='campaign_event_sequence_positive'),
    )
    op.create_table(
        'campaign_reservations',
        sa.Column('campaign_run_id', sa.String(36), sa.ForeignKey('campaign_runs.id'), primary_key=True),
        sa.Column('stage_id', sa.String(160), primary_key=True),
        sa.Column('reservation_json', sa.Text(), nullable=False),
    )
    # Existing snapshots really were queued at their creation time.
    op.execute("""
        INSERT INTO campaign_events (campaign_run_id, sequence, event_type, created_at, payload_json)
        SELECT id, 1, 'CAMPAIGN_QUEUED', created_at, '{}' FROM campaign_runs
    """)
    for action in ('UPDATE', 'DELETE'):
        op.execute(f"""
            CREATE TRIGGER campaign_event_no_{action.lower()} BEFORE {action} ON campaign_events
            BEGIN SELECT RAISE(ABORT, 'Campaign events are append-only'); END
        """)
    for action in ('INSERT', 'UPDATE', 'DELETE'):
        ref = 'OLD' if action == 'DELETE' else 'NEW'
        op.execute(f"""
            CREATE TRIGGER campaign_candidate_terminal_{action.lower()}
            BEFORE {action} ON campaign_candidates
            WHEN EXISTS (SELECT 1 FROM campaign_runs
                WHERE id = {ref}.campaign_run_id AND status IN ('completed','partial','cancelled','failed'))
            BEGIN SELECT RAISE(ABORT, 'Terminal campaign candidates are immutable'); END
        """)


def downgrade():
    raise RuntimeError('Destructive downgrade is not supported; restore a reviewed backup')
