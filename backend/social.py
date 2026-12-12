import base64, io, time
from uuid import uuid4
from PIL import Image, ImageOps
from db import query, rows, lock
from inventory import Problem, audit
from shorts import field


def picture(value, side):
    if (
        not isinstance(value, str)
        or not value.startswith("data:image/")
        or len(value) > 1800000
    ):
        raise Problem("Выберите изображение JPEG, PNG или WebP", 422)
    try:
        raw = base64.b64decode(value.partition(",")[2], validate=True)
        with Image.open(io.BytesIO(raw), formats=("JPEG", "PNG", "WEBP")) as img:
            if img.width * img.height > 12000000:
                raise ValueError()
            photo = ImageOps.fit(
                ImageOps.exif_transpose(img).convert("RGB"), (side, side)
            )
            output = io.BytesIO()
            photo.save(output, "JPEG", quality=84)
            return (
                "data:image/jpeg;base64," + base64.b64encode(output.getvalue()).decode()
            )
    except (ValueError, OSError, Image.DecompressionBombError):
        raise Problem("Не удалось обработать фото", 422)


def profile(c, user, data):
    avatar = data.get("avatar")
    if avatar not in ["⭐", "🪐", "🌙", "🌿", "🦊", "🐼"]:
        avatar = picture(avatar, 112)
    bio = str(data.get("bio", "")).strip()
    if len(bio) > 200:
        raise Problem("До 200 символов", 422)
    query(
        c,
        """INSERT INTO profiles(user_id,avatar,private,bio) VALUES (:u,:a,:p,:b)
       ON CONFLICT(user_id) DO UPDATE SET avatar=excluded.avatar,private=excluded.private,bio=excluded.bio""",
        u=user,
        a=avatar,
        p=data.get("private") is True,
        b=bio,
    )


def people(c):
    return rows(
        c,
        """SELECT u.username,coalesce(p.bio,'') AS bio,
        CASE WHEN NOT p.private THEN p.avatar END AS avatar,
        EXISTS(SELECT 1 FROM stores s WHERE s.owner_id=u.id) AS seller
        FROM users u LEFT JOIN profiles p ON p.user_id=u.id ORDER BY u.username""",
    )


def sell(c, user, data):
    title = field(data, "title", 90)
    details = field(data, "details", 500)
    category = field(data, "category", 80)
    if not query(c, "SELECT 1 FROM categories WHERE id=:k", k=category).scalar():
        raise Problem("Выберите категорию", 422)
    price, qty = data.get("price"), data.get("quantity")
    if (
        type(price) != int
        or not 1 <= price <= 10**12
        or type(qty) != int
        or not 1 <= qty <= 100000
    ):
        raise Problem("Проверьте цену и количество", 422)
    image = picture(data.get("image"), 480)
    query(c, lock("SELECT id FROM users WHERE id=:u"), u=user)
    store = query(
        c, "SELECT id FROM stores WHERE owner_id=:u ORDER BY id LIMIT 1", u=user
    ).scalar()
    if not store:
        store = str(uuid4())
        query(
            c,
            "INSERT INTO stores VALUES (:s,:u,:name)",
            s=store,
            u=user,
            name="@" + user,
        )
        query(c, "INSERT INTO warehouses VALUES (:s,:s,'Душанбе')", s=store)
    query(
        c, "INSERT INTO user_roles VALUES (:u,'seller') ON CONFLICT DO NOTHING", u=user
    )
    warehouse = query(
        c, "SELECT id FROM warehouses WHERE store_id=:s ORDER BY id LIMIT 1", s=store
    ).scalar()
    uid = str(uuid4())
    query(
        c,
        "INSERT INTO products VALUES (:id,:cat,:title,:details,NULL,:pic)",
        id=uid,
        cat=category,
        title=title,
        details=details,
        pic=image,
    )
    query(
        c,
        "INSERT INTO offers VALUES (:id,:id,:s,:id,:p,'TJS',true)",
        id=uid,
        s=store,
        p=price,
    )
    query(
        c,
        "INSERT INTO stock_levels VALUES (:s,:w,:id,:q,0)",
        s=store,
        w=warehouse,
        id=uid,
        q=qty,
    )
    query(
        c,
        "INSERT INTO stock_movements(id,actor,warehouse_id,offer_id,delta) VALUES (:id,:u,:w,:id,:q)",
        id=uid,
        u=user,
        w=warehouse,
        q=qty,
    )
    audit(c, user, "listed", uid)
    return {"id": uid}


def repost(c, user, data):
    uid = field(data, "id", 64)
    kind = data.get("kind")
    if kind == "clip":
        owner = query(c, "SELECT author FROM shorts WHERE id=:i", i=uid).scalar()
    elif kind == "offer":
        owner = query(
            c,
            "SELECT s.owner_id FROM offers o JOIN stores s ON s.id=o.store_id WHERE o.id=:i AND o.active",
            i=uid,
        ).scalar()
    else:
        raise Problem("Выберите публикацию", 422)
    if owner != user:
        raise Problem("Можно делиться только своими публикациями", 403)
    query(
        c,
        f"""INSERT INTO reposts(id,author,{kind},created) VALUES (:id,:u,:i,:t)
        ON CONFLICT(author,{kind}) DO UPDATE SET created=excluded.created""",
        id=str(uuid4()),
        u=user,
        i=uid,
        t=time.time_ns() // 1000000,
    )
