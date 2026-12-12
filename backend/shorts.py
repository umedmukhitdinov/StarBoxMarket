from base64 import b64decode
from pathlib import Path
from uuid import uuid4
from db import engine, query, rows
from inventory import Problem, audit, visible

LIMIT = 8 * 1024 * 1024


def seed_clips(c):
    for index, (key, author, offer, caption) in enumerate(
        [
            ("audio", "seller", "aaudio", "Air Wave • Музыка на весь день"),
            ("watch", "buyer", "awatch", "Мой выбор для тренировок — Orbit S"),
            ("bag", "seller", "abag", "Pamir • Что взять на прогулку?"),
        ]
    ):
        if not query(c, "SELECT 1 FROM offers WHERE id=:o", o=offer).scalar():
            continue
        if query(c, "SELECT 1 FROM shorts WHERE id=:k", k=key).scalar():
            continue
        video = (Path(__file__).parent / "clips" / (key + ".webm")).read_bytes()
        query(
            c,
            """INSERT INTO shorts(id,author,offer_id,caption,ad,mime,video)
            VALUES (:k,:u,:o,:t,:a,'video/webm',:v) ON CONFLICT(id) DO NOTHING""",
            k=key,
            u=author,
            o=offer,
            t=caption,
            a=author == "seller",
            v=video,
        )


def feed(c, user):
    items = rows(
        c,
        """SELECT h.id,h.author,(SELECT avatar FROM profiles WHERE user_id=h.author AND NOT private) AS avatar,h.offer_id,h.caption,h.ad,h.created_at,
         (SELECT count(*) FROM short_marks WHERE clip=h.id AND kind='like') AS likes,
         EXISTS(SELECT 1 FROM short_marks WHERE clip=h.id AND kind='like' AND user_id=:u) AS liked,
         EXISTS(SELECT 1 FROM short_marks WHERE clip=h.id AND kind='save' AND user_id=:u) AS saved,
         EXISTS(SELECT 1 FROM follows WHERE author=h.author AND user_id=:u) AS following
         FROM shorts h ORDER BY h.created_at DESC,CASE h.id WHEN 'audio' THEN 1 WHEN 'watch' THEN 2 ELSE 3 END,h.id""",
        u=user,
    )
    by_id = {item["id"]: item for item in items}
    for item in items:
        item["comments"] = []
    for comment in rows(
        c, "SELECT clip,author,content FROM short_comments ORDER BY created_at,id"
    ):
        if comment["clip"] in by_id:
            by_id[comment["clip"]]["comments"].append(comment)
    return items


def media(uid):
    with engine.connect() as c:
        return query(c, "SELECT mime,video FROM shorts WHERE id=:id", id=uid).first()


def field(data, key, limit):
    value = data.get(key)
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= limit:
        raise Problem("Проверьте поле " + key, 422)
    return value.strip()


def publish(c, user, data):
    caption = field(data, "caption", 300)
    offer = field(data, "offer", 100)
    owner = query(c, "SELECT s.owner_id" + visible + " AND o.id=:o", o=offer).scalar()
    if not owner:
        raise Problem("Предложение недоступно", 404)
    encoded = field(data, "video", 4 * ((LIMIT + 2) // 3))
    try:
        video = b64decode(encoded, validate=True)
    except ValueError:
        raise Problem("Ошибка чтения файла", 422)
    if len(video) > LIMIT or len(video) < 128:
        raise Problem("Допустимое видео до 8 МБ", 422)
    if video.startswith(bytes.fromhex("1a45dfa3")) and b"webm" in video[:128]:
        mime = "video/webm"
    elif video[4:8] == b"ftyp" and video[8:12] in (
        b"isom",
        b"iso2",
        b"mp41",
        b"mp42",
        b"avc1",
    ):
        mime = "video/mp4"
    else:
        raise Problem("Поддерживаются MP4 и WebM", 422)
    uid = str(uuid4())
    query(
        c,
        """INSERT INTO shorts(id,author,offer_id,caption,ad,mime,video)
        VALUES (:id,:u,:o,:t,:a,:m,:v)""",
        id=uid,
        u=user,
        o=offer,
        t=caption,
        a=owner == user or data.get("ad") is True,
        m=mime,
        v=video,
    )
    audit(c, user, "publish_short", uid)
    return {"id": uid}


def interact(c, user, data):
    uid = field(data, "id", 64)
    author = query(c, "SELECT author FROM shorts WHERE id=:id", id=uid).scalar()
    if not author:
        raise Problem("Видео недоступно", 404)
    action = data.get("action")
    if action == "comment":
        query(
            c,
            "INSERT INTO short_comments(id,clip,author,content) VALUES (:id,:k,:u,:t)",
            id=str(uuid4()),
            k=uid,
            u=user,
            t=field(data, "text", 500),
        )
        return
    enabled = data.get("enabled")
    if not isinstance(enabled, bool):
        raise Problem("Укажите действие", 422)
    if action == "follow" and author != user:
        sql = (
            "INSERT INTO follows VALUES (:u,:a) ON CONFLICT DO NOTHING"
            if enabled
            else "DELETE FROM follows WHERE user_id=:u AND author=:a"
        )
        query(c, sql, u=user, a=author)
    elif action in ("like", "save"):
        sql = (
            "INSERT INTO short_marks VALUES (:u,:id,:k) ON CONFLICT DO NOTHING"
            if enabled
            else "DELETE FROM short_marks WHERE user_id=:u AND clip=:id AND kind=:k"
        )
        query(c, sql, u=user, id=uid, k=action)
    else:
        raise Problem("Действие недоступно", 422)
