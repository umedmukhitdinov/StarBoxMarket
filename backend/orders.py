from uuid import uuid4
from time import time
from pydantic import BaseModel, Field
from db import query, rows, lock
from inventory import Problem, audit, visible


class Review(BaseModel):
    product_rating: int = Field(strict=True, ge=1, le=5)
    seller_rating: int = Field(strict=True, ge=1, le=5)
    delivery_rating: int = Field(strict=True, ge=1, le=5)
    comment: str = Field(min_length=1, max_length=1500, pattern=r"\S")


def order_list(c, user):
    return rows(
        c,
        """SELECT d.*,r.quantity,r.currency,r.buyer_id=:u AS mine,
              EXISTS(SELECT 1 FROM reviews v WHERE v.order_id=d.id) AS reviewed
              FROM orders d JOIN reservations r ON r.id=d.id JOIN offers o ON o.id=r.offer_id
              JOIN stores s ON s.id=o.store_id WHERE r.buyer_id=:u OR s.owner_id=:u
              ORDER BY d.created_at DESC LIMIT 100""",
        u=user,
    )


def movement(c, r, user, quantity):
    query(
        c,
        "INSERT INTO stock_movements(id,actor,warehouse_id,offer_id,delta) VALUES (:id,:u,:w,:o,:q)",
        id=str(uuid4()),
        u=user,
        w=r.warehouse_id,
        o=r.offer_id,
        q=quantity,
    )


def process(c, user, action, body):
    uid = str(body.get("id", ""))
    r = query(c, lock("SELECT * FROM reservations WHERE id=:id"), id=uid).first()
    if not r:
        raise Problem("Бронь не найдена", 404)
    owner = query(
        c,
        "SELECT owner_id FROM stores s JOIN offers o ON o.store_id=s.id WHERE o.id=:o",
        o=r.offer_id,
    ).scalar()
    if user != (owner if action == "ship" else r.buyer_id):
        raise Problem("Нет доступа", 403)
    order = query(c, "SELECT * FROM orders WHERE id=:id", id=uid).first()
    if action == "checkout":
        if order:
            return
        product = query(
            c,
            lock(
                "SELECT p.title,s.name" + visible + " AND o.id=:o AND l.warehouse_id=:w"
            ),
            o=r.offer_id,
            w=r.warehouse_id,
        ).first()
        if not product or r.status != "held" or r.expires <= int(time()):
            raise Problem("Срок брони истёк или товар недоступен")
        amount = r.quantity * r.unit_price
        query(
            c,
            """INSERT INTO orders(id,title,store_name,status,amount,commission,plan,rate)
              VALUES (:id,:t,:s,'paid',:a,:fee,'Free',15)""",
            id=uid,
            t=product.title,
            s=product.name,
            a=amount,
            fee=(amount * 15 + 50) // 100,
        )
        query(
            c,
            """UPDATE stock_levels SET reserved=reserved-:q,on_hand=on_hand-:q
              WHERE warehouse_id=:w AND offer_id=:o""",
            q=r.quantity,
            w=r.warehouse_id,
            o=r.offer_id,
        )
        movement(c, r, user, -r.quantity)
        kind = "charge"
    elif not order:
        raise Problem("Заказ не найден", 404)
    elif action == "review":
        if order.status != "received":
            raise Problem("Сначала подтвердите получение")
        review = Review.model_validate(body)
        if query(c, "SELECT 1 FROM reviews WHERE order_id=:id", id=uid).scalar():
            raise Problem("Отзыв уже опубликован")
        query(
            c,
            "INSERT INTO reviews VALUES (:id,:product_rating,:seller_rating,:delivery_rating,:comment)",
            id=uid,
            **review.model_dump()
        )
        audit(c, user, action, uid)
        return
    else:
        source, target, kind = {
            "ship": ("paid", "sent", None),
            "receive": ("sent", "received", "payout"),
            "refund": ("paid", "refunded", "refund"),
        }[action]
        if order.status == target:
            return
        if order.status != source:
            raise Problem("Статус заказа изменился")
        query(c, "UPDATE orders SET status=:s WHERE id=:id", s=target, id=uid)
        amount = order.amount
        if kind == "refund":
            query(
                c,
                "UPDATE stock_levels SET on_hand=on_hand+:q WHERE warehouse_id=:w AND offer_id=:o",
                q=r.quantity,
                w=r.warehouse_id,
                o=r.offer_id,
            )
            movement(c, r, user, r.quantity)
        if kind == "payout":
            amount -= order.commission
    if kind:
        query(
            c,
            "INSERT INTO demo_payments(order_id,kind,amount) VALUES (:id,:k,:a)",
            id=uid,
            k=kind,
            a=amount,
        )
    audit(c, user, action, uid)
