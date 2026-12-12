from alembic import op

revision = "006"
down_revision = "005"


def upgrade():
    op.execute("ALTER TABLE profiles ADD COLUMN bio TEXT NOT NULL DEFAULT ''")
    op.execute(
        """CREATE TABLE reposts(
      id TEXT PRIMARY KEY, author TEXT NOT NULL REFERENCES users,
      clip TEXT REFERENCES shorts, offer TEXT REFERENCES offers,
      created BIGINT NOT NULL, CHECK((clip IS NULL) <> (offer IS NULL)),
      UNIQUE(author,clip), UNIQUE(author,offer))"""
    )
    op.execute("CREATE INDEX repost_feed ON reposts(created DESC)")
    op.execute(
        "INSERT INTO categories(id,name) VALUES ('Другое','Другое') ON CONFLICT DO NOTHING"
    )


def downgrade():
    op.drop_table("reposts")
    op.drop_column("profiles", "bio")
