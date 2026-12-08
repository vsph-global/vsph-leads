from alembic import op
import sqlalchemy as sa

revision = '0002_source_discovery'
down_revision = '0001_seed'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'source_records',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('source_id', sa.String(200), nullable=False),
        sa.Column('external_id', sa.String(200), nullable=False),
        sa.Column('company_id', sa.String(36), sa.ForeignKey('companies.id'), nullable=False),
        sa.UniqueConstraint('source_id', 'external_id', name='unique_source_record'),
    )
    op.create_index('ix_source_records_company', 'source_records', ['company_id'])
    op.create_table(
        'source_runs',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('result_json', sa.Text(), nullable=False),
    )
    op.create_table(
        'source_observations',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('record_id', sa.String(36), sa.ForeignKey('source_records.id'), nullable=False),
        sa.Column('run_id', sa.String(36), sa.ForeignKey('source_runs.id'), nullable=False),
        sa.Column('payload_json', sa.Text(), nullable=False),
        sa.Column('observed_at', sa.String(40), nullable=False),
        sa.Column('resolution_note', sa.String(200), nullable=False),
    )
    op.create_index('ix_source_observations_record', 'source_observations', ['record_id'])


def downgrade():
    raise RuntimeError('Destructive downgrade is not supported; restore a reviewed backup')
