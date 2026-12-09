"""Link campaign stages to their owned durable child runs."""
from alembic import op
import sqlalchemy as sa

revision = '0011_campaign_children'
down_revision = '0010_campaign_discovery'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('campaign_candidates', sa.Column('started_at', sa.String(40), nullable=True))
    op.create_table(
        'campaign_children',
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
        sa.CheckConstraint("stage IN ('http','contact','adaptive')", name='campaign_child_stage'),
        sa.UniqueConstraint('campaign_run_id', 'stage_id', name='campaign_child_stage_identity'),
    )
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
