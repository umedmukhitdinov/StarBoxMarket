import os, re, hmac, secrets, base64, hashlib
from time import time
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.exc import IntegrityError
from db import query
from inventory import Problem, audit


def key():
    return hashlib.sha256(os.environ["CONTACT_KEY"].encode()).digest()


def contact(data):
    value = str(data.get("contact", "")).strip().lower()
    if re.fullmatch(r"\+[1-9][0-9]{7,14}", value):
        return "phone", value
    if len(value) <= 254 and re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
        return "email", value
    raise Problem("Введите почту или номер с кодом страны, начиная с +", 422)


def challenge(data):
    kind, value = contact(data)
    code = str(secrets.randbelow(900000) + 100000)
    ticket = Fernet(base64.urlsafe_b64encode(key())).encrypt((code + value).encode())
    return {"ticket": ticket.decode(), "demoCode": code}


def register(c, data, hasher):
    kind, value = contact(data)
    cipher = Fernet(base64.urlsafe_b64encode(key()))
    try:
        proof = cipher.decrypt(str(data.get("ticket", "")).encode(), ttl=300)
    except InvalidToken:
        raise Problem("Запросите новый код", 422)
    if not hmac.compare_digest(proof, (str(data.get("code", "")) + value).encode()):
        raise Problem("Проверьте код и контакт", 422)
    name = str(data.get("username", "")).strip().lower()
    password = data.get("password")
    avatar = data.get("avatar")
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
            "INSERT INTO profiles VALUES (:u,:a,:p)",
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
