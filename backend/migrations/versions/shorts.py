from alembic import op

revision = "003"
down_revision = "002"


def upgrade():
    op.execute(
        """CREATE TABLE shorts(
        id TEXT PRIMARY KEY, author TEXT NOT NULL REFERENCES users,
        offer_id TEXT NOT NULL REFERENCES offers, caption TEXT NOT NULL,
        ad BOOLEAN NOT NULL, mime TEXT NOT NULL, video BYTEA NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP)"""
    )
    op.execute(
        """CREATE TABLE short_marks(
        user_id TEXT REFERENCES users, clip TEXT REFERENCES shorts,
        kind TEXT CHECK(kind IN ('like','save')), PRIMARY KEY(user_id,clip,kind))"""
    )
    op.execute("CREATE INDEX short_counts ON short_marks(clip,kind)")
    op.execute(
        """CREATE TABLE follows(
        user_id TEXT REFERENCES users, author TEXT REFERENCES users,
        PRIMARY KEY(user_id,author), CHECK(user_id<>author))"""
    )
    op.execute(
        """CREATE TABLE short_comments(
        id TEXT PRIMARY KEY, clip TEXT NOT NULL REFERENCES shorts,
        author TEXT NOT NULL REFERENCES users, content TEXT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP)"""
    )
    op.execute("CREATE INDEX comments_by_clip ON short_comments(clip,created_at)")


def downgrade():
    for table in ("short_comments", "follows", "short_marks", "shorts"):
        op.drop_table(table)
