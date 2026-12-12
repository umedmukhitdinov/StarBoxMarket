from pathlib import Path
import os
from flask import Flask, request, send_from_directory
from alembic import command
from alembic.config import Config

root = Path(__file__).resolve().parents[1]
os.chdir(root / "backend")
for line in (root / ".env").read_text(encoding="utf-8-sig").splitlines():
    if not line.strip() or line.startswith("#"):
        continue
    key, value = line.split("=", 1)
    os.environ[key] = value
os.environ["DATABASE_URL"] = "sqlite:///" + (root / ".local/market.db").as_posix()
from db import engine
from seed import seed
from service import handle

command.upgrade(Config("alembic.ini"), "head")
with engine.begin() as c:
    seed(c)

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 12 * 1024 * 1024


@app.get("/api/video/<uid>")
def video(uid):
    import io, shorts
    from flask import send_file, abort

    clip = shorts.media(uid)
    if not clip:
        abort(404)
    response = send_file(io.BytesIO(clip.video), mimetype=clip.mime, conditional=True)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = "default-src 'none'"
    return response


@app.route("/api/<path>", methods=["GET", "POST"])
def api(path):
    body = request.get_json(silent=True) or {}
    if not isinstance(body, dict):
        return {"error": "Ожидается объект"}, 422
    result, status = handle(
        request.method, path, request.headers.get("Authorization", ""), body
    )
    return result, status, {"Cache-Control": "no-store"}


@app.get("/@<username>")
@app.get("/")
def index(username=None):
    return '<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>StarBoxMarket</title><link rel="stylesheet" href="/style.css"><div id="root"></div><script type="module" src="/app.js"></script></html>'


@app.get("/app.js")
def bundle():
    return send_from_directory(root / ".local", "app.js")


@app.get("/style.css")
def styles():
    return send_from_directory(root / "frontend/app", "style.css")


if __name__ == "__main__":
    app.run("127.0.0.1", 8077, debug=False)
