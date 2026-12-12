from time import time
from uuid import uuid4
from db import query, rows, lock
from inventory import Problem, audit, visible


def listings(c, user):
    return rows(
        c,
        """SELECT r.id,r.product,r.budget,r.ends,r.buyer=:u AS mine,p.title,
        q.amount,q.seller=:u AS leading,s.name FROM purchase_requests r JOIN products p ON p.id=r.product
        LEFT JOIN quotes q ON q.request_id=r.id AND q.amount=(SELECT min(amount) FROM quotes WHERE request_id=r.id)
        LEFT JOIN offers o ON o.id=q.offer_id LEFT JOIN stores s ON s.id=o.store_id
        WHERE r.reservation_id IS NULL AND r.ends>:t ORDER BY r.ends DESC LIMIT 100""",
        u=user,
        t=int(time()),
    )


def process(c, user, action, body):
    amount = body.get("amount")
    if type(amount) != int or not 1 <= amount <= 10**12:
        raise Problem("Укажите положительную цену", 422)
    if action == "request":
        product = str(body.get("product", ""))
        if not query(
            c, "SELECT 1" + visible + " AND p.id=:p AND o.currency='TJS'", p=product
        ).first():
            raise Problem("Товар не найден")
        uid = str(uuid4())
        query(
            c,
            "INSERT INTO purchase_requests VALUES (:id,:u,:p,:a,:e,NULL)",
            id=uid,
            u=user,
            p=product,
            a=amount,
            e=int(time()) + 900,
        )
        audit(c, user, "request", uid)
        return
    uid = str(body.get("id", ""))
    r = query(c, lock("SELECT * FROM purchase_requests WHERE id=:id"), id=uid).first()
    if not r or r.ends <= time() or r.reservation_id:
        raise Problem("Запрос закрыт")
    best = query(
        c, "SELECT * FROM quotes WHERE request_id=:id ORDER BY amount LIMIT 1", id=uid
    ).first()
    if action == "quote":
        if user == r.buyer or (best and best.seller == user):
            raise Problem("Дождитесь другого предложения")
        if amount > r.budget or (best and amount >= best.amount):
            raise Problem("Предложите цену ниже текущей в пределах бюджета")
        offer = str(body.get("offer", ""))
        warehouse = str(body.get("warehouse", ""))
        owner = user
    else:
        if user != r.buyer or not best or amount != best.amount:
            raise Problem("Проверьте актуальную цену и покупателя")
        offer, warehouse, owner = best.offer_id, best.warehouse_id, best.seller
    available = query(
        c,
        lock(
            "SELECT l.on_hand-l.reserved"
            + visible
            + " AND o.id=:o AND p.id=:p AND l.warehouse_id=:w AND s.owner_id=:u AND o.currency='TJS'"
        ),
        o=offer,
        p=r.product,
        w=warehouse,
        u=owner,
    ).scalar()
    if not available:
        raise Problem("Предложение сейчас недоступно")
    if action == "quote":
        query(
            c,
            "INSERT INTO quotes VALUES (:id,:u,:o,:w,:a)",
            id=uid,
            u=user,
            o=offer,
            w=warehouse,
            a=amount,
        )
    else:
        key = str(uuid4())
        query(
            c,
            "UPDATE stock_levels SET reserved=reserved+1 WHERE warehouse_id=:w AND offer_id=:o",
            w=warehouse,
            o=offer,
        )
        query(
            c,
            "INSERT INTO reservations VALUES (:id,:u,:k,:w,:o,1,:a,'TJS','held',:t)",
            id=key,
            u=user,
            k=str(uuid4()),
            w=warehouse,
            o=offer,
            a=amount,
            t=int(time()) + 900,
        )
        query(
            c,
            "UPDATE purchase_requests SET reservation_id=:k WHERE id=:id",
            k=key,
            id=uid,
        )
    audit(c, user, action, uid)
