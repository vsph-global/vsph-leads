from alembic import op
import sqlalchemy as sa

revision = '0007_qualification'
down_revision = '0006_contact_research'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('opportunity_assessments',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('opportunity_id', sa.String(36), nullable=False),
        sa.Column('company_id', sa.String(36), sa.ForeignKey('companies.id'), nullable=False),
        sa.Column('evaluated_at', sa.String(40), nullable=False),
        sa.Column('lower_bp', sa.Integer(), nullable=False),
        sa.Column('confidence_order', sa.Integer(), nullable=False),
        sa.Column('evidence_recency', sa.String(40), nullable=True),
        sa.Column('outcome', sa.String(20), nullable=False),
        sa.Column('snapshot_json', sa.Text(), nullable=False),
        sa.CheckConstraint('lower_bp BETWEEN 0 AND 10000', name='opportunity_lower_bound'),
        sa.CheckConstraint('confidence_order BETWEEN 0 AND 3', name='opportunity_confidence_order'),
        sa.CheckConstraint("outcome IN ('qualified','inconclusive','rejected')", name='opportunity_outcome'))
    op.create_index('ix_opportunity_assessment_history', 'opportunity_assessments',
                    ['opportunity_id', 'evaluated_at', 'id'])
    op.create_index('ix_opportunity_assessment_company', 'opportunity_assessments', ['company_id'])


def downgrade():
    raise RuntimeError('Destructive downgrade is not supported; restore a reviewed backup')
