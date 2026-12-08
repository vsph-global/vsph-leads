from alembic import op
import sqlalchemy as sa

revision='0004_browser_audit'
down_revision='0003_http_audit'
branch_labels=None
depends_on=None


def upgrade():
    op.create_table('browser_audits',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('company_id',sa.String(36),sa.ForeignKey('companies.id'),nullable=False),
        sa.Column('http_audit_id',sa.String(36),nullable=False),
        sa.Column('request_json',sa.Text(),nullable=False),
        sa.Column('result_json',sa.Text(),nullable=False),
        sa.Column('completed_at',sa.String(40),nullable=False),
        sa.UniqueConstraint('id','company_id',name='browser_audit_company_scope'),
        sa.ForeignKeyConstraint(['http_audit_id','company_id'],['http_audits.id','http_audits.company_id']))
    op.create_index('ix_browser_audits_company_time','browser_audits',['company_id','completed_at'])
    op.create_table('browser_artifacts',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('audit_id',sa.String(36),nullable=False),
        sa.Column('company_id',sa.String(36),nullable=False),
        sa.Column('ordinal',sa.Integer(),nullable=False),
        sa.Column('capture_json',sa.Text(),nullable=False),
        sa.UniqueConstraint('audit_id','ordinal',name='browser_artifact_order'),
        sa.ForeignKeyConstraint(['audit_id','company_id'],['browser_audits.id','browser_audits.company_id']))
    op.create_index('ix_browser_artifacts_scope','browser_artifacts',['company_id','audit_id'])


def downgrade():
    raise RuntimeError('Destructive downgrade is not supported; restore a reviewed backup')
