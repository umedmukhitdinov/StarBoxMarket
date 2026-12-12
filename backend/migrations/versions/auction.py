from alembic import op

revision = "004"
down_revision = "003"


def upgrade():
    op.execute(
        """CREATE TABLE profiles(
        user_id TEXT PRIMARY KEY REFERENCES users, avatar TEXT NOT NULL, private BOOLEAN NOT NULL)"""
    )
    op.execute(
        """CREATE TABLE auctions(
        id TEXT PRIMARY KEY, warehouse_id TEXT NOT NULL, offer_id TEXT NOT NULL,
        starting_price BIGINT NOT NULL CHECK(starting_price>0), currency CHAR(3) NOT NULL,
        ends BIGINT NOT NULL, closed BOOLEAN NOT NULL DEFAULT FALSE,
        reservation_id TEXT UNIQUE REFERENCES reservations,
        FOREIGN KEY(warehouse_id,offer_id) REFERENCES stock_levels(warehouse_id,offer_id))"""
    )
    op.execute(
        "CREATE UNIQUE INDEX one_live_lot ON auctions(warehouse_id,offer_id) WHERE NOT closed"
    )
    op.execute(
        """CREATE TABLE bids(
        auction TEXT REFERENCES auctions, bidder TEXT NOT NULL REFERENCES users,
        amount BIGINT CHECK(amount>0), created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(auction,amount))"""
    )


def downgrade():
    for table in ("bids", "auctions", "profiles"):
        op.drop_table(table)
