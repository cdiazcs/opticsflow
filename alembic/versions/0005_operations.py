from alembic import op
from src.opticsflow.infrastructure.database.operations_schema import (
    revision as definitions,
)

revision = "0005"
down_revision = "0004"


def upgrade():
    for table in definitions():
        table.create(op.get_bind())


def downgrade():
    for table in reversed(definitions()):
        table.drop(op.get_bind())
