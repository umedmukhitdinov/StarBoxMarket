from pathlib import Path
from alembic import op

revision = "001"
down_revision = None


def upgrade():
    schema = Path(__file__).resolve().parents[2] / "001.sql"
    for statement in schema.read_text(encoding="utf-8").split(";"):
        if statement.strip():
            op.execute(statement)
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            "CREATE INDEX product_search ON products USING gin "
            "(to_tsvector('simple', title || ' ' || details))"
        )


def downgrade():
    for table in (
        "audit_events stock_movements reservations stock_levels warehouses "
        "offers products categories store_members stores sessions "
        "seller_verifications user_roles user_contacts users"
    ).split():
        op.drop_table(table)
