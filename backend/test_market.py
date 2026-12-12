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


def test_auction():
    import auction

    with engine.begin() as c:
        uid = auction.start(c, "seller", "abag", "a")["id"]
        for user in ("staff", "seller"):
            with pytest.raises(Problem):
                auction.bid(c, user, uid, 36500)
        auction.bid(c, "buyer", uid, 36500)
        with pytest.raises(Problem):
            auction.bid(c, "second", uid, 36500)
        auction.bid(c, "second", uid, 36900)
        query(
            c,
            "UPDATE auctions SET ends=0+ :t WHERE id=:id",
            t=int(__import__("time").time()) - 1,
            id=uid,
        )
        auction.settle(c)
        auction.settle(c)
        winner = query(
            c,
            "SELECT r.* FROM reservations r JOIN auctions a ON a.reservation_id=r.id WHERE a.id=:id",
            id=uid,
        ).one()
        assert winner.buyer_id == "second" and winner.unit_price == 36900
        assert (
            query(c, "SELECT reserved FROM stock_levels WHERE offer_id='abag'").scalar()
            == 1
        )
        cancel(c, "second", winner.id)
        auction.start(c, "seller", "abag", "a")
        query(c, "UPDATE auctions SET ends=0 WHERE NOT closed")
        auction.settle(c)
        assert (
            query(c, "SELECT reserved FROM stock_levels WHERE offer_id='abag'").scalar()
            == 0
        )


def test_reverse():
    import reverse

    with engine.begin() as c:
        adjust(c, "seller", "aaudio", "a", 1)
        reverse.process(c, "buyer", "request", dict(product="audio", amount=69000))
        uid = reverse.listings(c, "buyer")[0]["id"]
        reverse.process(
            c,
            "seller",
            "quote",
            dict(id=uid, offer="aaudio", warehouse="a", amount=64000),
        )
        reverse.process(
            c,
            "vendor",
            "quote",
            dict(id=uid, offer="caudio", warehouse="c", amount=62000),
        )
        with pytest.raises(Problem):
            reverse.process(c, "buyer", "accept", dict(id=uid, amount=64000))
        reverse.process(c, "buyer", "accept", dict(id=uid, amount=62000))
        with pytest.raises(Problem):
            reverse.process(c, "buyer", "accept", dict(id=uid, amount=62000))
        assert (
            query(
                c, "SELECT reserved FROM stock_levels WHERE offer_id='caudio'"
            ).scalar()
            == 1
        )


def test_signup(monkeypatch):
    monkeypatch.setenv("SMS_MODE", "demo")
    monkeypatch.setenv("CONTACT_KEY", str(uuid4()))
    body = dict(
        contact="+12025550103",
        username="test_user",
        password=str(uuid4()),
        avatar="⭐",
        private=True,
    )
    challenge, status = handle("POST", "challenge", "", body)
    body.update(ticket=challenge["ticket"], code="000000")
    assert handle("POST", "register", "", body)[1] == 422
    body["code"] = challenge["demoCode"]
    proof, status = handle("POST", "verify", "", body)
    assert status == 200
    body.update(proof)
    result, status = handle("POST", "register", "", body)
    assert status == 200
    assert handle("POST", "register", "", body)[1] == 409
    token = result["token"]
    assert handle("GET", "state", token, {})[0]["user"] == "test_user"
    for _ in range(2):
        assert (
            handle(
                "POST", "clip", token, dict(action="like", id="audio", enabled=True)
            )[1]
            == 200
        )
    clip = next(
        x for x in handle("GET", "state", token, {})[0]["clips"] if x["id"] == "audio"
    )
    assert clip["likes"] == 1
    assert (
        handle(
            "POST", "publish", token, dict(offer="aaudio", caption="test", video="abcd")
        )[1]
        == 422
    )


def test_sms_mode(monkeypatch):
    import sms
    from io import BytesIO
    from urllib.parse import parse_qs

    calls = []

    def mock(request, timeout):
        calls.append((request.full_url, parse_qs(request.data.decode())))
        return BytesIO(
            b'{"status":"pending"}' if len(calls) == 1 else b'{"status":"approved"}'
        )

    monkeypatch.setenv("CONTACT_KEY", str(uuid4()))
    monkeypatch.setenv("SMS_MODE", "twilio")
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "AC" + 32 * "a")
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", str(uuid4()))
    monkeypatch.setenv("TWILIO_VERIFY_SERVICE_SID", "VA" + 32 * "b")
    monkeypatch.setattr(sms, "urlopen", mock)
    monkeypatch.setattr(sms, "sent", {})
    with pytest.raises(Problem):
        sms.challenge({"contact": "demo@example.test"})
    result = sms.challenge({"contact": "+1 202 555 0104"})
    assert "demoCode" not in result
    with pytest.raises(Problem):
        sms.read(result["ticket"], "verified")
    proof = sms.verify({"ticket": result["ticket"], "code": "123456"})
    assert sms.read(proof["proof"], "verified")["phone"] == "+12025550104"
    assert calls[0][0].endswith("/Verifications") and calls[0][1]["Channel"] == ["sms"]
    assert calls[1][0].endswith("/VerificationCheck") and calls[1][1]["To"] == [
        "+12025550104"
    ]


def test_open_selling_and_privacy():
    import base64, io, social
    from PIL import Image

    image = io.BytesIO()
    Image.new("RGB", (64, 64), "blue").save(image, "PNG")
    pic = "data:image/png;base64," + base64.b64encode(image.getvalue()).decode()
    with engine.begin() as c:
        social.profile(c, "second", dict(avatar=pic, bio="Studio", private=True))
        item = social.sell(
            c,
            "second",
            dict(
                title="Vase",
                details="Clay",
                price=500,
                quantity=1,
                category="Другое",
                image=pic,
            ),
        )
        person = next(x for x in social.people(c) if x["username"] == "second")
        assert person["seller"] and person["bio"] == "Studio" and not person["avatar"]
        post = dict(kind="offer", id=item["id"])
        with pytest.raises(Problem):
            social.repost(c, "buyer", post)
        with pytest.raises(Problem):
            social.repost(c, "second", dict(kind="clip", id="audio"))
        social.repost(c, "second", post)
        social.repost(c, "second", post)
        assert (
            query(c, "SELECT count(*) FROM reposts WHERE author='second'").scalar() == 1
        )
    state, status = handle("GET", "state", "", {})
    assert status == 200
    offer = next(o for o in state["offers"] if o["offer"] == item["id"])
    assert offer["owner"] == "second" and offer["available"] == 1
