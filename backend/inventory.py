from time import time
from uuid import uuid4
from db import query, rows, lock


class Problem(Exception):
    def __init__(self, message, status=409):
        self.status = status
        super().__init__(message)


def audit(c, user, action, subject):
    query(
        c,
        "INSERT INTO audit_events(id,actor,action,subject) VALUES (:id,:u,:a,:s)",
        id=str(uuid4()),
        u=user,
        a=action,
        s=subject,
    )


def release(c, item, status):
    query(
        c,
        """UPDATE stock_levels SET reserved=reserved-:quantity
          WHERE warehouse_id=:warehouse_id AND offer_id=:offer_id""",
        **item
    )
    query(c, "UPDATE reservations SET status=:s WHERE id=:id", s=status, id=item["id"])
    audit(c, item["buyer_id"] if status == "released" else None, status, item["id"])


def expire(c):
    for item in rows(
        c,
        lock(
            """SELECT * FROM reservations WHERE status='held' AND expires<=:now AND NOT EXISTS (SELECT 1 FROM orders d WHERE d.id=reservations.id)
                                 ORDER BY warehouse_id,offer_id,id"""
        ),
        now=int(time()),
    ):
        if not query(c, "SELECT 1 FROM orders WHERE id=:id", id=item["id"]).scalar():
            release(c, item, "expired")


def cancel(c, user, reservation):
    item = (
        query(
            c,
            lock("SELECT * FROM reservations WHERE buyer_id=:u AND id=:id"),
            u=user,
            id=reservation,
        )
        .mappings()
        .first()
    )
    if not item:
        raise Problem("Бронь не найдена", 404)
    if (
        item["status"] == "held"
        and not query(c, "SELECT 1 FROM orders WHERE id=:id", id=reservation).scalar()
    ):
        release(c, item, "released")


visible = """ FROM offers o JOIN products p ON p.id=o.product_id
 JOIN stores s ON s.id=o.store_id JOIN stock_levels l ON l.offer_id=o.id
 JOIN users u ON u.id=s.owner_id JOIN seller_verifications v ON v.user_id=u.id
 WHERE v.status='verified' AND u.mfa_enabled AND o.active
 AND EXISTS (SELECT 1 FROM user_roles r WHERE r.user_id=u.id AND r.role='seller')"""


def reserve(c, user, offer, warehouse, quantity, key, price):
    from auction import settle

    settle(c)
    expire(c)
    if key.startswith("auction:"):
        raise Problem("Недопустимый ключ", 422)
    query(c, lock("SELECT id FROM users WHERE id=:u"), u=user)
    previous = (
        query(
            c,
            "SELECT * FROM reservations WHERE buyer_id=:u AND request_key=:k",
            u=user,
            k=key,
        )
        .mappings()
        .first()
    )
    if previous:
        if (
            previous["offer_id"],
            previous["warehouse_id"],
            previous["quantity"],
            previous["unit_price"],
        ) != (offer, warehouse, quantity, price):
            raise Problem("Ключ уже использован для другой операции")
        return previous["id"]
    current = query(
        c,
        lock(
            "SELECT o.price,o.currency,s.owner_id"
            + visible
            + " AND o.id=:o AND l.warehouse_id=:w"
        ),
        o=offer,
        w=warehouse,
    ).first()
    if not current or current.price != price:
        raise Problem("Предложение изменилось. Обновите каталог")
    if current.owner_id == user:
        raise Problem("Нельзя забронировать свой товар", 403)
    result = query(
        c,
        """UPDATE stock_levels SET reserved=reserved+:q WHERE offer_id=:o
                    AND warehouse_id=:w AND on_hand-reserved>=:q""",
        q=quantity,
        o=offer,
        w=warehouse,
    )
    if result.rowcount != 1:
        raise Problem("Недостаточно товара")
    uid = str(uuid4())
    query(
        c,
        """INSERT INTO reservations VALUES (:id,:user,:key,:w,:o,:q,:price,:currency,'held',:expires)""",
        id=uid,
        user=user,
        key=key,
        w=warehouse,
        o=offer,
        q=quantity,
        price=price,
        currency=current.currency,
        expires=int(time()) + 900,
    )
    audit(c, user, "held", uid)
    return uid


def adjust(c, user, offer, warehouse, delta):
    result = query(
        c,
        """UPDATE stock_levels SET on_hand=on_hand+:d
        WHERE warehouse_id=:w AND offer_id=:o AND on_hand+:d>=reserved
        AND store_id IN (SELECT id FROM stores WHERE owner_id=:u
            UNION SELECT store_id FROM store_members WHERE user_id=:u AND role='manager')""",
        w=warehouse,
        o=offer,
        u=user,
        d=delta,
    )
    if result.rowcount != 1:
        raise Problem("Проверьте права и свободный остаток", 403)
    uid = str(uuid4())
    query(
        c,
        "INSERT INTO stock_movements(id,actor,warehouse_id,offer_id,delta) VALUES (:id,:u,:w,:o,:d)",
        id=uid,
        u=user,
        w=warehouse,
        o=offer,
        d=delta,
    )
    audit(c, user, "adjust", uid)
