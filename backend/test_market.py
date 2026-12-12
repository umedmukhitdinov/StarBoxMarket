import os
import tempfile
from pathlib import Path
from threading import Barrier
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
import sqlite3

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.exc import IntegrityError

tmp = tempfile.TemporaryDirectory()
file = Path(tmp.name) / "test.db"
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "sqlite:///" + file.as_posix()
)
if not os.environ["DATABASE_URL"].endswith(("/market_test", "/test.db")):
    raise RuntimeError("Use isolated test database")
from db import engine, query, sqlite
from inventory import Problem, adjust, cancel, reserve, expire
from seed import seed
from service import handle


@pytest.fixture(scope="module", autouse=True)
def database():
    command.upgrade(Config("alembic.ini"), "head")
    for user in ["buyer", "second", "staff", "seller", "vendor", "admin"]:
        os.environ["DEMO_" + user.upper()] = str(uuid4())
    with engine.begin() as c:
        seed(c)
    yield
    engine.dispose()


def test_catalog():
    guest, status = handle("GET", "state", "", {})
    assert status == 200 and "stock" not in guest
    assert len({o["name"] for o in guest["offers"] if o["product_id"] == "audio"}) == 2
    assert handle("POST", "adjust", "", {})[1] == 401
    with engine.begin() as c:
        assert (
            query(c, "SELECT count(*) FROM stores WHERE owner_id='seller'").scalar()
            == 2
        )


def test_access():
    credentials = {"username": "staff", "password": os.environ["DEMO_STAFF"]}
    token = handle("POST", "login", "", credentials)[0]["token"]
    state = handle("GET", "state", token, {})[0]
    assert {s["warehouse"] for s in state["stock"]} == {"a"}
    assert "events" not in state
    for warehouse, offer, status in [("b", "blamp", 403), ("a", "abag", 200)]:
        assert (
            handle(
                "POST", "adjust", token, dict(warehouse=warehouse, offer=offer, delta=1)
            )[1]
            == status
        )
    handle("POST", "logout", token, {})
    assert handle("GET", "state", token, {})[0]["user"] is None


def test_cross_store_and_negative():
    for sql in [
        "INSERT INTO stock_levels VALUES ('a','a','blamp',1,0)",
        "UPDATE stock_levels SET reserved=on_hand+1",
        "UPDATE stock_levels SET on_hand=-1",
    ]:
        with pytest.raises(IntegrityError), engine.begin() as c:
            query(c, sql)


def test_last_item():
    barrier = Barrier(2)
    key = str(uuid4())

    def attempt(user):
        barrier.wait(timeout=10)
        try:
            with engine.begin() as c:
                return user, reserve(c, user, "aaudio", "a", 1, key, 64900)
        except Problem as exc:
            assert exc.status == 409
            return None

    with ThreadPoolExecutor(2) as pool:
        winners = list(filter(None, pool.map(attempt, ["buyer", "second"])))
    assert len(winners) == 1
    user, uid = winners[0]
    with engine.begin() as c:
        assert reserve(c, user, "aaudio", "a", 1, key, 64900) == uid
        assert (
            query(
                c, "SELECT reserved FROM stock_levels WHERE offer_id='aaudio'"
            ).scalar()
            == 1
        )
        with pytest.raises(Problem):
            reserve(c, user, "aaudio", "a", 2, key, 64900)
        with pytest.raises(Problem):
            cancel(c, "staff", uid)
        with pytest.raises(Problem):
            adjust(c, "seller", "aaudio", "a", -1)
        cancel(c, user, uid)
        cancel(c, user, uid)
        assert (
            query(
                c, "SELECT reserved FROM stock_levels WHERE offer_id='aaudio'"
            ).scalar()
            == 0
        )


def test_timeout():
    with engine.begin() as c:
        uid = reserve(c, "buyer", "aaudio", "a", 1, str(uuid4()), 64900)
        query(c, "UPDATE reservations SET expires=0 WHERE id=:id", id=uid)
        expire(c)
        assert (
            query(c, "SELECT status FROM reservations WHERE id=:id", id=uid).scalar()
            == "expired"
        )
        assert (
            query(
                c, "SELECT reserved FROM stock_levels WHERE offer_id='aaudio'"
            ).scalar()
            == 0
        )


@pytest.mark.skipif(not sqlite, reason="Use restore.ps1 for PostgreSQL")
def test_restore():
    with sqlite3.connect(file) as src, sqlite3.connect(
        file.with_name("copy.db")
    ) as dst:
        src.backup(dst)
        assert dst.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert dst.execute("PRAGMA foreign_key_check").fetchall() == []
        assert list(src.iterdump()) == list(dst.iterdump())


@pytest.mark.parametrize("refund", [True, False])
def test_order(refund):
    from orders import process

    with engine.begin() as c:
        uid = reserve(c, "buyer", "aaudio", "a", 1, str(uuid4()), 64900)
        data = {"id": uid}
        for _ in range(2):
            process(c, "buyer", "checkout", data)
        cancel(c, "buyer", uid)
        assert (
            query(
                c, "SELECT on_hand FROM stock_levels WHERE offer_id='aaudio'"
            ).scalar()
            == 0
        )
        with pytest.raises(Problem):
            process(c, "buyer", "review", data)
        with pytest.raises(Problem):
            process(c, "vendor", "ship", data)
        if refund:
            for _ in range(2):
                process(c, "buyer", "refund", data)
            assert (
                query(
                    c, "SELECT on_hand FROM stock_levels WHERE offer_id='aaudio'"
                ).scalar()
                == 1
            )
        else:
            process(c, "seller", "ship", data)
            process(c, "buyer", "receive", data)
            process(c, "buyer", "receive", data)
            assert (
                query(
                    c,
                    "SELECT amount FROM demo_payments WHERE order_id=:id AND kind='payout'",
                    id=uid,
                ).scalar()
                == 55165
            )
            data.update(
                product_rating=5, seller_rating=4, delivery_rating=3, comment="test"
            )
            process(c, "buyer", "review", data)
            with pytest.raises(Problem):
                process(c, "buyer", "review", data)
        assert (
            query(
                c, "SELECT count(*) FROM demo_payments WHERE order_id=:id", id=uid
            ).scalar()
            == 2
        )
