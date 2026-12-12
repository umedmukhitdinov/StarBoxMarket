from alembic import op

revision = "005"
down_revision = "004"


def upgrade():
    op.execute(
        """CREATE TABLE purchase_requests(
        id TEXT PRIMARY KEY, buyer TEXT NOT NULL REFERENCES users, product TEXT NOT NULL REFERENCES products,
        budget BIGINT NOT NULL CHECK(budget>0), ends BIGINT NOT NULL,
        reservation_id TEXT UNIQUE REFERENCES reservations)"""
    )
    op.execute(
        """CREATE TABLE quotes(
        request_id TEXT REFERENCES purchase_requests, seller TEXT NOT NULL REFERENCES users,
        offer_id TEXT NOT NULL, warehouse_id TEXT NOT NULL, amount BIGINT CHECK(amount>0),
        FOREIGN KEY(warehouse_id,offer_id) REFERENCES stock_levels(warehouse_id,offer_id),
        PRIMARY KEY(request_id,amount))"""
    )


def downgrade():
    op.drop_table("quotes")
    op.drop_table("purchase_requests")
