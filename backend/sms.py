import base64, hashlib, json, os, re, secrets, time
from urllib.request import Request, urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError, URLError
from cryptography.fernet import Fernet, InvalidToken
from inventory import Problem
from threading import Lock

sent = {}
mutex = Lock()


def mode():
    return os.getenv("SMS_MODE", "demo")


def provider(endpoint, **fields):
    account = os.getenv("TWILIO_ACCOUNT_SID", "")
    secret = os.getenv("TWILIO_AUTH_TOKEN", "")
    service = os.getenv("TWILIO_VERIFY_SERVICE_SID", "")
    if not account or not secret or not re.fullmatch(r"VA[a-fA-F0-9]{32}", service):
        raise Problem("Заполните настройки Twilio Verify", 503)
    auth = base64.b64encode(f"{account}:{secret}".encode()).decode()
    request = Request(
        f"https://verify.twilio.com/v2/Services/{service}/{endpoint}",
        data=urlencode(fields).encode(),
        headers={"Authorization": "Basic " + auth},
    )
    try:
        with urlopen(request, timeout=10) as response:
            return json.load(response)["status"]
    except HTTPError as exc:
        if exc.code == 429:
            raise Problem("Повторите попытку позже", 429)
        if exc.code in (400, 404):
            raise Problem("Проверьте номер или запросите новый код", 422)
    except (URLError, TimeoutError, ValueError, KeyError):
        pass
    raise Problem("Сервис SMS временно недоступен", 503)


def cipher():
    digest = hashlib.sha256(("sms:" + os.environ["CONTACT_KEY"]).encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def seal(**payload):
    return cipher().encrypt(json.dumps(payload).encode()).decode()


def read(ticket, stage):
    try:
        payload = json.loads(cipher().decrypt(str(ticket).encode(), ttl=300))
    except InvalidToken:
        raise Problem("Запросите новый код", 422)
    if payload["stage"] != stage or payload["mode"] != mode():
        raise Problem("Подтвердите телефон", 422)
    return payload


def challenge(data):
    phone = re.sub(r"[ ()-]", "", str(data.get("contact", "")))
    if not re.fullmatch(r"\+[1-9][0-9]{7,14}", phone):
        raise Problem("Введите номер в международном формате с +", 422)
    result = {}
    code = None
    if mode() == "twilio":
        digest = hashlib.sha256(phone.encode()).digest()
        with mutex:
            if time.time() - sent.get(digest, 0) < 60:
                raise Problem("Повторная отправка через минуту", 429)
            sent[digest] = time.time()
        if provider("Verifications", To=phone, Channel="sms") != "pending":
            raise Problem("Не удалось отправить SMS", 503)
    elif mode() == "demo":
        code = str(secrets.randbelow(900000) + 100000)
        result["demoCode"] = code
    else:
        raise Problem("Проверьте SMS_MODE", 503)
    result["ticket"] = seal(phone=phone, mode=mode(), stage="code", code=code)
    return result


def verify(data):
    payload = read(data.get("ticket"), "code")
    code = str(data.get("code", ""))
    if not re.fullmatch("[0-9]{4,10}", code):
        raise Problem("Проверьте код", 422)
    valid = (
        provider("VerificationCheck", To=payload["phone"], Code=code) == "approved"
        if mode() == "twilio"
        else secrets.compare_digest(payload["code"], code)
    )
    if not valid:
        raise Problem("Неверный код", 422)
    return {"proof": seal(phone=payload["phone"], stage="verified", mode=mode())}
