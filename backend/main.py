from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder
from service import handle

app = FastAPI(title="StarBoxMarket Local")


@app.get("/health")
def health():
    from db import engine, query

    with engine.connect() as c:
        query(c, "SELECT 1 FROM products LIMIT 1")
    return {"status": "ok"}


@app.api_route("/api/{path}", methods=["GET", "POST"])
def api(path: str, request: Request, body: dict | None = None):
    result, status = handle(
        request.method, path, request.headers.get("authorization", ""), body or {}
    )
    return JSONResponse(
        jsonable_encoder(result),
        status_code=status,
        headers={"Cache-Control": "no-store"},
    )
