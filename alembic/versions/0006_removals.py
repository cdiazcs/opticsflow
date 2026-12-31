from alembic import op
from src.opticsflow.infrastructure.database.removal_schema import (
    revision as definitions,
)

revision = "0006"
down_revision = "0005"


def upgrade():
    for table in definitions():
        table.create(op.get_bind())


def downgrade():
    for table in reversed(definitions()):
        table.drop(op.get_bind())
