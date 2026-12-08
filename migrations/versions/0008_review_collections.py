from alembic import op
import sqlalchemy as sa

revision = '0008_review_collections'
down_revision = '0007_qualification'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('opportunity_reviews',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('opportunity_id', sa.String(36), nullable=False),
        sa.Column('company_id', sa.String(36), sa.ForeignKey('companies.id'), nullable=False),
        sa.Column('disposition', sa.String(20), nullable=False),
        sa.Column('reason', sa.String(512), nullable=True),
        sa.Column('operator', sa.String(80), nullable=False),
        sa.Column('created_at', sa.String(40), nullable=False))
    op.create_index('ix_opportunity_reviews_company_time',
                    'opportunity_reviews', ['company_id', 'created_at'])
    op.create_index('ix_opportunity_reviews_opp',
                    'opportunity_reviews', ['company_id', 'opportunity_id', 'created_at'])


def downgrade():
    raise RuntimeError('Destructive downgrade is not supported; restore a reviewed backup')
