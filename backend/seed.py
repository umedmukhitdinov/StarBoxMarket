import os
from argon2 import PasswordHasher
from db import engine, query

products = [
    ("audio", "Наушники Air Wave", "Bluetooth 5.3 · до 40 ч", "Техника", 649),
    ("watch", "Часы Orbit S", "AMOLED · 44 мм", "Техника", 890),
    ("bag", "Рюкзак Pamir", "Текстиль · 20 л", "Аксессуары", 365),
    ("lamp", "Лампа Luna", "LED · тёплый свет", "Дом", 280),
    ("speaker", "Колонка Pulse", "20 Вт · IP67", "Техника", 419),
    ("cup", "Термос Safar", "Сталь · 600 мл", "Дом", 149),
]


def seed(c):
    from shorts import seed_clips

    populate(c)
    seed_clips(c)


def populate(c):
    if query(c, "SELECT count(*) FROM users").scalar():
        return
    for name in ("buyer", "second", "seller", "vendor", "staff", "admin"):
        password = PasswordHasher().hash(os.environ["DEMO_" + name.upper()])
        query(
            c,
            "INSERT INTO users VALUES (:n,:n,:p,:m)",
            n=name,
            p=password,
            m=name in ("seller", "vendor"),
        )
        query(c, "INSERT INTO user_roles VALUES (:n,'buyer')", n=name)
        if name in ("seller", "vendor"):
            query(c, "INSERT INTO user_roles VALUES (:n,'seller')", n=name)
            query(
                c, "INSERT INTO seller_verifications VALUES (:n,'verified',:n)", n=name
            )
    query(c, "INSERT INTO user_roles VALUES ('admin','admin')")
    for store, owner, title in [
        ("a", "seller", "Pamir Store"),
        ("b", "seller", "Sado Home"),
        ("c", "vendor", "Atlas Tech"),
    ]:
        query(c, "INSERT INTO stores VALUES (:s,:o,:t)", s=store, o=owner, t=title)
        query(c, "INSERT INTO warehouses VALUES (:s,:s,'Душанбе')", s=store)
    query(c, "INSERT INTO store_members VALUES ('a','staff','manager')")
    for category in sorted({p[3] for p in products}):
        query(c, "INSERT INTO categories VALUES (:k,:k,NULL)", k=category)
    for i, (key, title, details, category, price) in enumerate(products):
        query(
            c,
            "INSERT INTO products VALUES (:k,:cat,:title,:details,NULL,:k)",
            k=key,
            cat=category,
            title=title,
            details=details,
        )
        for store in (["a", "c"] if i == 0 else ["b" if category == "Дом" else "a"]):
            offer = store + key
            query(
                c,
                "INSERT INTO offers VALUES (:id,:p,:s,:id,:price,'TJS',true)",
                id=offer,
                p=key,
                s=store,
                price=(price + 30 * (store == "c")) * 100,
            )
            quantity = 1 if offer == "aaudio" else i + 3
            query(
                c,
                "INSERT INTO stock_levels VALUES (:s,:s,:id,:qty,0)",
                s=store,
                id=offer,
                qty=quantity,
            )
            query(
                c,
                "INSERT INTO stock_movements(id,actor,warehouse_id,offer_id,delta) "
                "VALUES (:id,'admin',:s,:id,:q)",
                id=offer,
                s=store,
                q=quantity,
            )


if __name__ == "__main__":
    with engine.begin() as connection:
        seed(connection)
