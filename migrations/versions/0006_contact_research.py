from alembic import op
import sqlalchemy as sa

revision = '0006_contact_research'
down_revision = '0005_durable_run'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('contact_runs',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('company_id', sa.String(36), sa.ForeignKey('companies.id'), nullable=False),
        sa.Column('job_id', sa.String(36), nullable=False),
        sa.Column('scenario', sa.String(20), nullable=False),
        sa.Column('request_json', sa.Text(), nullable=False),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('pages_used', sa.Integer(), nullable=False),
        sa.Column('supported_count', sa.Integer(), nullable=False),
        sa.Column('unknown_count', sa.Integer(), nullable=False),
        sa.Column('captured_at', sa.String(40), nullable=False),
        sa.Column('limitations_json', sa.Text(), nullable=False),
        sa.Column('created_at', sa.String(40), nullable=False),
        sa.UniqueConstraint('job_id', name='contact_run_job_scope'))
    op.create_index('ix_contact_runs_company_time', 'contact_runs', ['company_id', 'created_at'])
    op.create_table('contacts',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('company_id', sa.String(36), sa.ForeignKey('companies.id'), nullable=False),
        sa.Column('run_id', sa.String(36), sa.ForeignKey('contact_runs.id'), nullable=False),
        sa.Column('kind', sa.String(12), nullable=False),
        sa.Column('value', sa.String(200), nullable=False),
        sa.Column('normalized_value', sa.String(200), nullable=False),
        sa.Column('role_rank', sa.Integer(), nullable=False),
        sa.Column('source_url', sa.String(512), nullable=False),
        sa.Column('attribution', sa.String(200), nullable=False),
        sa.Column('captured_at', sa.String(40), nullable=False),
        sa.Column('excerpt', sa.String(512), nullable=False),
        sa.Column('relevance_reason', sa.String(512), nullable=False),
        sa.Column('limitations_json', sa.Text(), nullable=False),
        sa.Column('first_observed_at', sa.String(40), nullable=False),
        sa.Column('last_observed_at', sa.String(40), nullable=False),
        sa.UniqueConstraint('company_id', 'kind', 'normalized_value', name='contact_identity'))
    op.create_index('ix_contacts_company_rank', 'contacts', ['company_id', 'role_rank', 'normalized_value'])
    op.create_index('ix_contacts_company_time', 'contacts', ['company_id', 'last_observed_at'])
    op.create_table('contact_unknowns',
        sa.Column('id', sa.String(80), primary_key=True),
        sa.Column('company_id', sa.String(36), sa.ForeignKey('companies.id'), nullable=False),
        sa.Column('run_id', sa.String(36), sa.ForeignKey('contact_runs.id'), nullable=False),
        sa.Column('source_url', sa.String(512), nullable=False),
        sa.Column('captured_at', sa.String(40), nullable=False),
        sa.Column('excerpt', sa.String(512), nullable=False),
        sa.Column('reason', sa.String(512), nullable=False),
        sa.Column('limitations_json', sa.Text(), nullable=False),
        sa.UniqueConstraint('run_id', 'source_url', name='contact_unknown_source'))
    op.create_index('ix_contact_unknowns_run', 'contact_unknowns', ['run_id', 'source_url'])


def downgrade():
    raise RuntimeError('Destructive downgrade is not supported; restore a reviewed backup')
