"""Store immutable contact observations at the run boundary, without historical fabrication."""
from alembic import op
import sqlalchemy as sa

revision = '0012_contact_snapshots'
down_revision = '0011_campaign_children'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'contact_run_snapshots',
        sa.Column('run_id', sa.String(36), sa.ForeignKey('contact_runs.id'), primary_key=True),
        sa.Column('snapshot_json', sa.Text(), nullable=False),
    )
    # Old runs only retained a mutable current contact view. Do not pretend
    # that its present contents reconstruct historical run-scoped evidence.
    for action in ('UPDATE', 'DELETE'):
        op.execute(f"""
            CREATE TRIGGER contact_snapshot_no_{action.lower()}
            BEFORE {action} ON contact_run_snapshots
            BEGIN SELECT RAISE(ABORT, 'Contact run snapshot is immutable'); END
        """)


def downgrade():
    raise RuntimeError('Destructive downgrade is not supported; restore a reviewed backup')
