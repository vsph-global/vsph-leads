"""Add local campaign drafts, frozen runs and candidate relationships."""
from alembic import op
import sqlalchemy as sa

revision = '0009_campaign_journey'
down_revision = '0008_review_collections'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'campaign_drafts',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('revision', sa.Integer(), nullable=False),
        sa.Column('request_json', sa.Text(), nullable=False),
        sa.Column('created_at', sa.String(40), nullable=False),
        sa.Column('updated_at', sa.String(40), nullable=False),
        sa.CheckConstraint('revision >= 1', name='campaign_draft_revision_positive'),
    )
    op.create_table(
        'campaign_runs',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('draft_id', sa.String(36), sa.ForeignKey('campaign_drafts.id'), nullable=False),
        sa.Column('draft_revision', sa.Integer(), nullable=False),
        sa.Column('request_id', sa.String(80), nullable=False),
        sa.Column('snapshot_json', sa.Text(), nullable=False),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('stop_reason', sa.String(80), nullable=True),
        sa.Column('created_at', sa.String(40), nullable=False),
        sa.Column('updated_at', sa.String(40), nullable=False),
        sa.Column('started_at', sa.String(40), nullable=True),
        sa.Column('completed_at', sa.String(40), nullable=True),
        sa.Column('deadline_at', sa.String(40), nullable=False),
        sa.Column('source_run_id', sa.String(36), sa.ForeignKey('source_runs.id'), nullable=True),
        sa.Column('lease_owner', sa.String(80), nullable=True),
        sa.Column('lease_expires_at', sa.String(40), nullable=True),
        sa.Column('fencing_token', sa.Integer(), nullable=False, server_default='0'),
        sa.UniqueConstraint('draft_id', 'request_id', name='uq_campaign_launch_request'),
        sa.CheckConstraint('draft_revision >= 1', name='campaign_run_revision_positive'),
        sa.CheckConstraint('fencing_token >= 0', name='campaign_fence_nonnegative'),
        sa.CheckConstraint(
            "status IN ('queued','running','cancelling','recoverable','completed','partial','cancelled','failed')",
            name='campaign_run_status'),
    )
    op.create_index('ix_campaign_runs_status_created', 'campaign_runs', ['status', 'created_at'])
    op.create_index('ix_campaign_runs_draft_created', 'campaign_runs', ['draft_id', 'created_at'])
    op.create_table(
        'campaign_candidates',
        sa.Column('campaign_run_id', sa.String(36), sa.ForeignKey('campaign_runs.id'), primary_key=True),
        sa.Column('company_id', sa.String(36), sa.ForeignKey('companies.id'), primary_key=True),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('reason', sa.String(80), nullable=True),
        sa.Column('assessment_id', sa.String(36), sa.ForeignKey('opportunity_assessments.id'), nullable=True),
        sa.Column('created_at', sa.String(40), nullable=False),
        sa.Column('updated_at', sa.String(40), nullable=False),
        sa.UniqueConstraint('campaign_run_id', 'position', name='uq_campaign_candidate_position'),
        sa.CheckConstraint('position >= 0', name='campaign_candidate_position_nonnegative'),
        sa.CheckConstraint(
            "status IN ('pending','running','qualified','rejected','inconclusive','skipped','cancelled','failed')",
            name='campaign_candidate_status'),
    )
    # Immutable launch config, even if a future writer bypasses the repository.
    op.execute("""
        CREATE TRIGGER campaign_snapshot_immutable
        BEFORE UPDATE OF draft_id, draft_revision, request_id, snapshot_json, created_at, deadline_at
        ON campaign_runs BEGIN
            SELECT RAISE(ABORT, 'Campaign launch snapshot is immutable');
        END
    """)
    op.execute("""
        CREATE TRIGGER campaign_terminal_immutable
        BEFORE UPDATE ON campaign_runs
        WHEN OLD.status IN ('completed','partial','cancelled','failed')
        BEGIN
            SELECT RAISE(ABORT, 'Terminal campaign run is immutable');
        END
    """)
    # Assessment FK alone does not establish that the assessment belongs to the candidate.
    for action in ('INSERT', 'UPDATE'):
        op.execute(f"""
            CREATE TRIGGER campaign_assessment_owner_{action.lower()}
            BEFORE {action} ON campaign_candidates
            WHEN NEW.assessment_id IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM opportunity_assessments
                WHERE id = NEW.assessment_id AND company_id = NEW.company_id
            ) BEGIN
                SELECT RAISE(ABORT, 'Campaign assessment must belong to its candidate');
            END
        """)


def downgrade():
    raise RuntimeError('Destructive downgrade is not supported; restore a reviewed backup')
