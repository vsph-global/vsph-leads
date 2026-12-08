from alembic import op
import sqlalchemy as sa

revision = '0003_http_audit'
down_revision = '0002_source_discovery'
branch_labels = None
depends_on = None

def upgrade():
    op.create_table('http_audits',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('company_id',sa.String(36),sa.ForeignKey('companies.id'),nullable=False),
        sa.Column('request_json',sa.Text(),nullable=False),
        sa.Column('result_json',sa.Text(),nullable=False),
        sa.Column('completed_at',sa.String(40),nullable=False),
        sa.UniqueConstraint('id','company_id',name='audit_company_scope'))
    op.create_index('ix_http_audits_company_time','http_audits',['company_id','completed_at'])
    op.create_table('http_audit_evidence',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('audit_id',sa.String(36),nullable=False),
        sa.Column('company_id',sa.String(36),nullable=False),
        sa.Column('ordinal',sa.Integer(),nullable=False),
        sa.Column('observation_json',sa.Text(),nullable=False),
        sa.UniqueConstraint('audit_id','ordinal',name='audit_evidence_order'),
        sa.ForeignKeyConstraint(['audit_id','company_id'],['http_audits.id','http_audits.company_id']))
    op.create_index('ix_http_audit_evidence_scope','http_audit_evidence',['company_id','audit_id'])

def downgrade():
    raise RuntimeError('Destructive downgrade is not supported; restore a reviewed backup')
