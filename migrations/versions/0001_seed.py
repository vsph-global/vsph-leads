from alembic import op
import sqlalchemy as sa

revision = '0001_seed'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'companies',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('business_name', sa.String(200)),
        sa.Column('website_url', sa.String(2048)),
        sa.Column('industry', sa.String(200)),
        sa.Column('city', sa.String(200)),
        sa.Column('region', sa.String(200)),
        sa.Column('country', sa.String(200)),
        sa.CheckConstraint('business_name IS NOT NULL OR website_url IS NOT NULL', name='company_identity_hint'),
    )
    op.create_table(
        'seed_evidence',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('company_id', sa.String(36), sa.ForeignKey('companies.id'), nullable=False, unique=True),
        sa.Column('source_url', sa.String(2048)),
        sa.Column('attribution', sa.String(200), nullable=False),
        sa.Column('observed_at', sa.String(40), nullable=False),
    )


def downgrade():
    raise RuntimeError('Destructive downgrade is not supported; restore a reviewed backup')
