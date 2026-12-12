import os
from sqlalchemy import create_engine, event, text

engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)
sqlite = engine.dialect.name == "sqlite"

if sqlite:

    @event.listens_for(engine, "connect")
    def configure(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=10000")
        connection.isolation_level = None

    @event.listens_for(engine, "begin")
    def begin(connection):
        connection.exec_driver_sql("BEGIN IMMEDIATE")


def query(connection, sql, **params):
    return connection.execute(text(sql), params)


def rows(connection, sql, **params):
    return [dict(row) for row in query(connection, sql, **params).mappings()]


def lock(sql):
    return sql if sqlite else sql + " FOR UPDATE"
