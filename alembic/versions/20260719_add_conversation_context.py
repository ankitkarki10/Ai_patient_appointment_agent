"""Store pending AI actions with the conversation that requested confirmation."""

from alembic import op
import sqlalchemy as sa


revision = "20260719_add_conversation_context"
down_revision = "20260714_create_appointment_domain"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("conversations", sa.Column("context_data", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("conversations", "context_data")
