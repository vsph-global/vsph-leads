"""Extend the owned-child stage domain without losing existing campaign state."""
from alembic import op
import sqlalchemy as sa

revision = '0014_campaign_browser'
down_revision = '0013_campaign_activation'
branch_labels = None
depends_on = None


def upgrade():
    # SQLite cannot alter a CHECK constraint in place. This leaf table has
    # no incoming foreign keys. Preserve all rows and rebuild its guards
    # within the same migration transaction; foreign keys stay enabled.
    op.create_table(
        'campaign_children_v2',
        sa.Column('campaign_run_id', sa.String(36), primary_key=True),
        sa.Column('company_id', sa.String(36), primary_key=True),
        sa.Column('stage', sa.String(20), primary_key=True),
        sa.Column('stage_id', sa.String(160), nullable=False),
        sa.Column('child_run_id', sa.String(36), sa.ForeignKey('runs.id'), nullable=False, unique=True),
        sa.Column('created_at', sa.String(40), nullable=False),
        sa.Column('reconciled_at', sa.String(40), nullable=True),
        sa.ForeignKeyConstraint(['campaign_run_id', 'company_id'],
                                ['campaign_candidates.campaign_run_id', 'campaign_candidates.company_id']),
        sa.ForeignKeyConstraint(['campaign_run_id', 'stage_id'],
                                ['campaign_reservations.campaign_run_id', 'campaign_reservations.stage_id']),
        sa.CheckConstraint("stage IN ('http','contact','adaptive','browser')", name='campaign_child_stage'),
        sa.UniqueConstraint('campaign_run_id', 'stage_id', name='campaign_child_stage_identity'),
    )
    op.execute("""
        INSERT INTO campaign_children_v2
            (campaign_run_id, company_id, stage, stage_id, child_run_id, created_at, reconciled_at)
        SELECT campaign_run_id, company_id, stage, stage_id, child_run_id, created_at, reconciled_at
        FROM campaign_children
    """)
    op.drop_table('campaign_children')
    op.rename_table('campaign_children_v2', 'campaign_children')
    op.execute("""
        CREATE TRIGGER campaign_child_company_owner BEFORE INSERT ON campaign_children
        WHEN NOT EXISTS (SELECT 1 FROM runs WHERE id = NEW.child_run_id AND company_id = NEW.company_id)
        BEGIN SELECT RAISE(ABORT, 'Campaign child must belong to its candidate'); END
    """)
    op.execute("""
        CREATE TRIGGER campaign_child_link_immutable
        BEFORE UPDATE OF campaign_run_id, company_id, stage, stage_id, child_run_id, created_at ON campaign_children
        BEGIN SELECT RAISE(ABORT, 'Campaign child ownership is immutable'); END
    """)
    op.execute("""
        CREATE UNIQUE INDEX uq_campaign_one_unreconciled_child ON campaign_children(campaign_run_id)
        WHERE reconciled_at IS NULL
    """)


def downgrade():
    raise RuntimeError('Destructive downgrade is not supported; restore a reviewed backup')
