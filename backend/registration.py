import os, re, hmac, base64, hashlib

from cryptography.fernet import Fernet
from sqlalchemy.exc import IntegrityError
from db import query
from inventory import Problem, audit


def key():
    return hashlib.sha256(os.environ["CONTACT_KEY"].encode()).digest()


def register(c, data, hasher):
    import sms

    value = sms.read(data.get("proof"), "verified")["phone"]
    kind = "phone"
    cipher = Fernet(base64.urlsafe_b64encode(key()))
    name = str(data.get("username", "")).strip().lower()
    password = data.get("password")
    avatar = data.get("avatar", "⭐")
    if (
        not re.fullmatch(r"[a-z0-9_]{3,30}", name)
        or not isinstance(password, str)
        or not 8 <= len(password) <= 128
    ):
        raise Problem(
            "Имя — 3–30 латинских букв, цифр или _. Пароль — 8–128 символов", 422
        )
    if avatar not in ["⭐", "🪐", "🌙", "🌿", "🦊", "🐼"]:
        raise Problem("Выберите аватар", 422)
    try:
        query(
            c,
            "INSERT INTO users(id,username,password_hash) VALUES (:n,:n,:p)",
            n=name,
            p=hasher.hash(password),
        )
        query(c, "INSERT INTO user_roles VALUES (:u,'buyer')", u=name)
        query(
            c,
            "INSERT INTO profiles(user_id,avatar,private) VALUES (:u,:a,:p)",
            u=name,
            a=avatar,
            p=data.get("private") is True,
        )
        query(
            c,
            "INSERT INTO user_contacts VALUES (:u,:k,:v,:h,CURRENT_TIMESTAMP)",
            u=name,
            k=kind,
            v=cipher.encrypt(value.encode()),
            h=hmac.new(key(), value.encode(), "sha256").hexdigest(),
        )
    except IntegrityError:
        raise Problem("Имя или контакт уже зарегистрированы")
    audit(c, name, "register", name)
    return name
