from time import time
from uuid import uuid4
from db import query, rows, lock
from inventory import Problem, audit, visible


def listings(c, user):
    lots = rows(
        c,
        """SELECT a.id,a.offer_id,a.warehouse_id,a.starting_price,a.ends,a.closed,
        p.title,s.name,a.reservation_id IS NOT NULL AS awarded,
        (SELECT count(*) FROM bids b WHERE b.auction=a.id) AS total,
        (SELECT max(amount) FROM bids b WHERE b.auction=a.id) AS highest,
        (SELECT max(amount) FROM bids b WHERE b.auction=a.id AND b.bidder=:u) AS mine
        FROM auctions a JOIN offers o ON a.offer_id=o.id JOIN products p ON p.id=o.product_id
        JOIN stores s ON s.id=o.store_id ORDER BY a.closed,a.ends DESC LIMIT 100""",
        u=user,
    )
    return lots


def start(c, user, offer, warehouse):
    product = query(
        c,
        lock(
            "SELECT o.price,o.currency,s.owner_id"
            + visible
            + " AND o.id=:o AND l.warehouse_id=:w"
        ),
        o=offer,
        w=warehouse,
    ).first()
    if not product or product.owner_id != user:
        raise Problem("Запуск доступен владельцу магазина", 403)
    if query(
        c,
        "SELECT id FROM auctions WHERE NOT closed AND offer_id=:o AND warehouse_id=:w",
        o=offer,
        w=warehouse,
    ).scalar():
        raise Problem("Торги уже идут")
    if (
        query(
            c,
            """UPDATE stock_levels SET reserved=reserved+1 WHERE warehouse_id=:w AND offer_id=:o
             AND reserved<on_hand""",
            o=offer,
            w=warehouse,
        ).rowcount
        != 1
    ):
        raise Problem("Свободного товара нет")
    uid = str(uuid4())
    query(
        c,
        """INSERT INTO auctions(id,warehouse_id,offer_id,starting_price,currency,ends)
              VALUES (:id,:w,:o,:p,:currency,:ends)""",
        id=uid,
        w=warehouse,
        o=offer,
        p=product.price,
        currency=product.currency,
        ends=int(time()) + 180,
    )
    audit(c, user, "auction_start", uid)
    return {"id": uid}


def top(c, uid):
    return query(
        c,
        "SELECT bidder,amount FROM bids WHERE auction=:id ORDER BY amount DESC LIMIT 1",
        id=uid,
    ).first()


def bid(c, user, uid, amount):
    lot = query(c, lock("SELECT * FROM auctions WHERE id=:id"), id=uid).first()
    if not lot or lot.closed or lot.ends <= time():
        raise Problem("Торги завершены")
    store = query(
        c, "SELECT s.id,s.owner_id" + visible + " AND o.id=:o", o=lot.offer_id
    ).first()
    if (
        not store
        or store.owner_id == user
        or query(
            c,
            "SELECT 1 FROM store_members WHERE store_id=:s AND user_id=:u",
            s=store.id,
            u=user,
        ).scalar()
    ):
        raise Problem("Магазин не может участвовать в своих торгах", 403)
    leader = top(c, uid)
    if leader and leader.bidder == user:
        raise Problem("Ваша ставка уже лидирует")
    minimum = leader.amount + 100 if leader else lot.starting_price
    if type(amount) != int or not minimum <= amount <= 10**12:
        raise Problem("Ставка изменилась. Минимум " + str(minimum / 100) + " TJS")
    query(
        c,
        "INSERT INTO bids(auction,bidder,amount) VALUES (:id,:u,:a)",
        id=uid,
        u=user,
        a=amount,
    )
    audit(c, user, "bid", uid)


def settle(c):
    for lot in rows(
        c,
        lock("SELECT * FROM auctions WHERE NOT closed AND ends<=:t ORDER BY id"),
        t=int(time()),
    ):
        leader = top(c, lot["id"])
        uid = None
        if leader and lot["ends"] + 900 > time():
            uid = str(uuid4())
            query(
                c,
                """INSERT INTO reservations VALUES (:id,:u,:key,:w,:o,1,:amount,:currency,'held',:expires)""",
                id=uid,
                u=leader.bidder,
                key="auction:" + lot["id"],
                w=lot["warehouse_id"],
                o=lot["offer_id"],
                amount=leader.amount,
                currency=lot["currency"],
                expires=lot["ends"] + 900,
            )
        else:
            query(
                c,
                "UPDATE stock_levels SET reserved=reserved-1 WHERE warehouse_id=:w AND offer_id=:o",
                w=lot["warehouse_id"],
                o=lot["offer_id"],
            )
        query(
            c,
            "UPDATE auctions SET closed=true,reservation_id=:r WHERE id=:id",
            r=uid,
            id=lot["id"],
        )
        audit(c, None, "auction_close", lot["id"])
