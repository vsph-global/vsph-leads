from alembic import op
import sqlalchemy as sa

revision = '0005_durable_run'
down_revision = '0004_browser_audit'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('run_drafts',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('company_id', sa.String(36), sa.ForeignKey('companies.id'), nullable=False),
        sa.Column('skill_id', sa.String(80), nullable=False),
        sa.Column('skill_version', sa.Integer(), nullable=False),
        sa.Column('schema_version', sa.Integer(), nullable=False),
        sa.Column('config_json', sa.Text(), nullable=False),
        sa.Column('created_at', sa.String(40), nullable=False))
    op.create_index('ix_run_drafts_company', 'run_drafts', ['company_id', 'created_at'])
    op.create_table('runs',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('draft_id', sa.String(36), sa.ForeignKey('run_drafts.id'), nullable=False),
        sa.Column('company_id', sa.String(36), sa.ForeignKey('companies.id'), nullable=False),
        sa.Column('config_json', sa.Text(), nullable=False),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('stop_reason', sa.String(80), nullable=True),
        sa.Column('budget_json', sa.Text(), nullable=False),
        sa.Column('event_sequence', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.String(40), nullable=False),
        sa.Column('started_at', sa.String(40), nullable=True),
        sa.Column('completed_at', sa.String(40), nullable=True),
        sa.Column('updated_at', sa.String(40), nullable=False))
    op.create_index('ix_runs_company_time', 'runs', ['company_id', 'created_at'])
    op.create_index('ix_runs_status', 'runs', ['status'])
    op.create_table('jobs',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('run_id', sa.String(36), sa.ForeignKey('runs.id'), nullable=False),
        sa.Column('company_id', sa.String(36), sa.ForeignKey('companies.id'), nullable=False),
        sa.Column('state', sa.String(20), nullable=False),
        sa.Column('attempt', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('lease_owner', sa.String(80), nullable=True),
        sa.Column('lease_expires_at', sa.String(40), nullable=True),
        sa.Column('fencing_token', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('checkpoint_json', sa.Text(), nullable=True),
        sa.Column('result_json', sa.Text(), nullable=True),
        sa.Column('stop_reason', sa.String(80), nullable=True),
        sa.Column('created_at', sa.String(40), nullable=False),
        sa.Column('updated_at', sa.String(40), nullable=False),
        sa.UniqueConstraint('run_id', name='job_run_scope'))
    op.create_index('ix_jobs_state_time', 'jobs', ['state', 'created_at'])
    op.create_table('run_events',
        sa.Column('id', sa.String(80), primary_key=True),
        sa.Column('run_id', sa.String(36), sa.ForeignKey('runs.id'), nullable=False),
        sa.Column('sequence', sa.Integer(), nullable=False),
        sa.Column('event_type', sa.String(40), nullable=False),
        sa.Column('job_id', sa.String(36), nullable=True),
        sa.Column('attempt', sa.Integer(), nullable=True),
        sa.Column('payload_json', sa.Text(), nullable=False),
        sa.Column('created_at', sa.String(40), nullable=False),
        sa.UniqueConstraint('run_id', 'sequence', name='run_event_order'))
    op.create_index('ix_run_events_sequence', 'run_events', ['run_id', 'sequence'])


def downgrade():
    raise RuntimeError('Destructive downgrade is not supported; restore a reviewed backup')
