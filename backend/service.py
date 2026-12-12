import reverse, social, sms
import registration, shorts, auction
from orders import process, order_list
from hashlib import sha256
from time import time
from secrets import token_urlsafe
from threading import Lock
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from pydantic import BaseModel, Field, ValidationError
from db import engine, query, rows
from inventory import Problem, audit, adjust, reserve, cancel, expire, visible

hasher = PasswordHasher()
dummy = hasher.hash(token_urlsafe())
attempts = []
mutex = Lock()


class Login(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class Stock(BaseModel):
    warehouse: str
    offer: str


class Hold(Stock):
    quantity: int = Field(strict=True, ge=1, le=100)
    price: int = Field(strict=True, gt=0)
    key: str = Field(min_length=16, max_length=64)


class Adjustment(Stock):
    delta: int = Field(strict=True, ge=-10000, le=10000)


def digest(token):
    return sha256(token.encode()).hexdigest()


def login(c, data):
    with mutex:
        attempts[:] = [t for t in attempts if t > time() - 60]
        if len(attempts) >= 20:
            raise Problem("Попробуйте через минуту", 429)
        attempts.append(time())
    record = query(
        c,
        "SELECT id,password_hash FROM users WHERE username=:u",
        u=data.username.lower(),
    ).first()
    try:
        hasher.verify(record.password_hash if record else dummy, data.password)
    except VerifyMismatchError:
        raise Problem("Проверьте имя и пароль", 401)
    return session(c, record.id)


def session(c, user):
    token = token_urlsafe(32)
    query(
        c,
        "INSERT INTO sessions VALUES (:d,:u,:e)",
        d=digest(token),
        u=user,
        e=int(time()) + 28800,
    )
    audit(c, user, "login", user)
    return {"token": token}


def dashboard(c, user):
    auction.settle(c)
    expire(c)
    result = {
        "user": user,
        "people": social.people(c),
        "reposts": rows(c, "SELECT * FROM reposts ORDER BY created DESC"),
        "smsDemo": sms.mode() == "demo",
        "clock": int(time()),
        "auctions": auction.listings(c, user),
        "requests": reverse.listings(c, user),
        "clips": shorts.feed(c, user),
        "avatar": query(
            c, "SELECT avatar FROM profiles WHERE user_id=:u", u=user
        ).scalar(),
        "private": query(
            c, "SELECT private FROM profiles WHERE user_id=:u", u=user
        ).scalar(),
        "offers": rows(
            c,
            """SELECT p.title,p.details,p.category_id,p.illustration,
            s.name,s.owner_id AS owner,s.owner_id=:viewer AS owned,o.id AS offer,o.product_id,o.price,o.currency,l.warehouse_id AS warehouse,
            l.on_hand-l.reserved AS available"""
            + visible
            + " ORDER BY o.price",
            viewer=user,
        ),
    }
    result["reviews"] = rows(
        c,
        """SELECT o.product_id,d.store_name,v.comment,v.product_rating,v.seller_rating,v.delivery_rating
        FROM reviews v JOIN orders d ON v.order_id=d.id JOIN reservations r ON r.id=d.id
        JOIN offers o ON o.id=r.offer_id ORDER BY d.created_at DESC LIMIT 100""",
    )
    if user:
        result["orders"] = order_list(c, user)
        result["holds"] = rows(
            c,
            """SELECT r.*,p.title,s.name FROM reservations r
            JOIN offers o ON o.id=r.offer_id JOIN products p ON p.id=o.product_id
            JOIN stores s ON s.id=o.store_id WHERE buyer_id=:u AND NOT EXISTS (SELECT 1 FROM orders d WHERE d.id=r.id) ORDER BY expires DESC LIMIT 100""",
            u=user,
        )
        result["stock"] = rows(
            c,
            """SELECT s.name,p.title,l.offer_id AS offer,l.warehouse_id AS warehouse,
             l.on_hand,l.reserved,w.name AS location FROM stock_levels l JOIN stores s ON s.id=l.store_id
             JOIN warehouses w ON w.id=l.warehouse_id JOIN offers o ON o.id=l.offer_id
             JOIN products p ON p.id=o.product_id WHERE s.owner_id=:u OR EXISTS
             (SELECT 1 FROM store_members m WHERE m.user_id=:u AND m.store_id=s.id AND m.role='manager')
             ORDER BY s.name,p.title""",
            u=user,
        )
        if query(
            c, "SELECT 1 FROM user_roles WHERE user_id=:u AND role='admin'", u=user
        ).scalar():
            result["events"] = rows(
                c, "SELECT * FROM audit_events ORDER BY created_at DESC LIMIT 100"
            )
    return result


def dispatch(path, token, body):
    with engine.begin() as c:
        user = query(
            c,
            "SELECT user_id FROM sessions WHERE digest=:d AND expires>:t",
            d=digest(token),
            t=int(time()),
        ).scalar()
        if path == "state":
            return dashboard(c, user)
        if path == "login":
            return login(c, Login.model_validate(body))
        if path in ("challenge", "verify", "register"):
            with mutex:
                attempts[:] = [t for t in attempts if t > time() - 60]
                if len(attempts) >= 20:
                    raise Problem("Попробуйте через минуту", 429)
                attempts.append(time())
            if path == "challenge":
                return sms.challenge(body)
            if path == "verify":
                return sms.verify(body)
            return session(c, registration.register(c, body, hasher))
        if not user:
            raise Problem("Войдите в аккаунт", 401)
        if path == "profile":
            social.profile(c, user, body)
            return {}
        if path == "sell":
            return social.sell(c, user, body)
        if path == "repost":
            social.repost(c, user, body)
            return {}
        if path in ("request", "quote", "accept"):
            reverse.process(c, user, path, body)
            return {}
        if path == "publish":
            return shorts.publish(c, user, body)
        if path == "clip":
            shorts.interact(c, user, body)
            return {}
        if path == "auction":
            auction.settle(c)
            return auction.start(c, user, **Stock.model_validate(body).model_dump())
        if path == "bid":
            auction.bid(c, user, str(body.get("id", "")), body.get("amount"))
            return {}
        if path == "logout":
            query(c, "DELETE FROM sessions WHERE digest=:d", d=digest(token))
        elif path == "reserve":
            return {"id": reserve(c, user, **Hold.model_validate(body).model_dump())}
        elif path == "release":
            cancel(c, user, str(body.get("id", "")))
        elif path in ("checkout", "ship", "receive", "refund", "review"):
            process(c, user, path, body)
        elif path == "adjust":
            data = Adjustment.model_validate(body)
            if not data.delta:
                raise Problem("Укажите изменение количества")
            adjust(c, user, **data.model_dump())
        else:
            raise Problem("Нет такого действия", 404)
        return {}


def handle(method, path, authorization, body):
    if (path == "state") != (method == "GET"):
        return {"error": "Метод недоступен"}, 405
    try:
        return dispatch(path, authorization.removeprefix("Bearer "), body), 200
    except Problem as exc:
        return {"error": str(exc)}, exc.status
    except ValidationError:
        return {"error": "Проверьте введённые данные"}, 422
