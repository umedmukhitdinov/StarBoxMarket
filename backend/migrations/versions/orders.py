from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    op.execute(
        """CREATE TABLE orders (
        id TEXT PRIMARY KEY REFERENCES reservations, title TEXT NOT NULL, store_name TEXT NOT NULL,
        status TEXT NOT NULL CHECK(status IN ('paid','sent','received','refunded')),
        amount BIGINT NOT NULL CHECK(amount>0), commission BIGINT NOT NULL CHECK(commission BETWEEN 0 AND amount),
        plan TEXT NOT NULL, rate INTEGER NOT NULL CHECK(rate BETWEEN 0 AND 100),
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP)"""
    )
    op.execute(
        """CREATE TABLE demo_payments (
        order_id TEXT REFERENCES orders, kind TEXT CHECK(kind IN ('charge','refund','payout')),
        amount BIGINT NOT NULL CHECK(amount>=0), created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(order_id,kind))"""
    )
    op.execute(
        """CREATE TABLE reviews (
        order_id TEXT PRIMARY KEY REFERENCES orders, product_rating INTEGER NOT NULL CHECK(product_rating BETWEEN 1 AND 5),
        seller_rating INTEGER NOT NULL CHECK(seller_rating BETWEEN 1 AND 5),
        delivery_rating INTEGER NOT NULL CHECK(delivery_rating BETWEEN 1 AND 5), comment TEXT NOT NULL)"""
    )


def downgrade():
    for table in ("reviews", "demo_payments", "orders"):
        op.drop_table(table)
