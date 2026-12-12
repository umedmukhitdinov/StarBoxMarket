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


@app.get("/api/video/{uid}")
def video(uid: str, request: Request):
    from fastapi import Response, HTTPException
    import shorts, re

    clip = shorts.media(uid)
    if not clip:
        raise HTTPException(404)
    size = len(clip.video)
    headers = {
        "Accept-Ranges": "bytes",
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'none'",
    }
    part = re.fullmatch(
        r"bytes=([0-9]{1,15})-([0-9]{0,15})", request.headers.get("range", "")
    )
    if part:
        start = int(part[1])
        end = min(int(part[2] or size - 1), size - 1)
        if start > end:
            return Response(
                status_code=416, headers={"Content-Range": f"bytes */{size}"}
            )
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
        return Response(clip.video[start : end + 1], 206, headers, clip.mime)
    return Response(clip.video, media_type=clip.mime, headers=headers)
