"""The web API. Run with: uvicorn --factory server.app:from_environment

Each role has its own cookie, so one visitor can be the member in one tab and staff in another.
"""
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from credassist.clean import MessageTooLong, tidy

from . import auth, demo, limits
from .chat import ChatService, TooMany
from .db import Db
from .live import Live

ROOT = Path(__file__).parents[1]
MAX_BODY = 16 * 1024  # a 1,000 character message is far smaller
Role = Literal["member", "staff"]
log = logging.getLogger("credassist")


class Text(BaseModel):
    text: str


class Login(BaseModel):
    email: str
    password: str


def _same_site(headers) -> bool:
    """A browser sends Origin on changes and sockets. It must be this site."""
    origin = headers.get("origin")
    return origin is None or urlsplit(origin).netloc == headers.get("host")


class SmallBodies:
    """Refuses a large request before the app reads it into memory."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        body, more = b"", True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body += message.get("body", b"")
            more = message.get("more_body", False)
            if len(body) > MAX_BODY:
                return await JSONResponse({"detail": "Too large"}, status_code=413)(scope, receive, send)
        replayed = False

        async def replay():
            nonlocal replayed
            if replayed:
                return await receive()
            replayed = True
            return {"type": "http.request", "body": body, "more_body": False}

        await self.app(scope, replay, send)


def create_app(db: Db, engine, *, secure_cookies: bool = True, web_dir: Path = ROOT / "web" / "dist",
               address_header: str | None = None) -> FastAPI:
    """`address_header` is a header only the host's proxy can set, such as cf-connecting-ip."""
    live = Live()
    chats = ChatService(db, engine, live.changed)

    @asynccontextmanager
    async def lifespan(app):
        db.delete_old_demos()
        yield

    app = FastAPI(title="CredAssist", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def guard(request: Request, call_next):
        if request.method not in ("GET", "HEAD", "OPTIONS") and not _same_site(request.headers):
            return JSONResponse({"detail": "Wrong origin"}, status_code=403)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    def signed_in(role: Role):
        def find(request: Request) -> dict:
            user = auth.user_for(db, request.cookies.get(role))
            if not user or user["role"] != role:
                raise HTTPException(401, "Please sign in")
            return user
        return find

    Member = Depends(signed_in("member"))
    Staff = Depends(signed_in("staff"))

    def set_cookie(response: Response, role: str, token: str) -> None:
        response.set_cookie(role, token, httponly=True, samesite="lax", secure=secure_cookies,
                            max_age=demo.HOURS * 3600, path="/")

    app.add_middleware(SmallBodies)

    def address(request: Request) -> str:
        trusted = address_header and request.headers.get(address_header)
        return trusted or (request.client.host if request.client else "unknown")

    def send(action) -> None:
        try:
            action()
        except MessageTooLong as error:
            raise HTTPException(422, str(error)) from None
        except TooMany as error:
            raise HTTPException(429, str(error)) from None

    def case_or_404(staff: dict, case_id: int) -> dict:
        case = db.case(staff["space_id"], case_id)
        if not case:
            raise HTTPException(404, "No such case")
        return case

    @app.get("/api/health")
    def health():
        return {"ok": True}

    @app.post("/api/demo")
    def start_demo(request: Request, response: Response):
        if not limits.may_start_demo(db, address(request)):
            raise HTTPException(429, "Too many demos from here. Try again in an hour.")
        member_token, staff_token = demo.create(db)
        set_cookie(response, "member", member_token)
        set_cookie(response, "staff", staff_token)
        return {"ok": True}

    @app.post("/api/login")
    def login(body: Login, request: Request, response: Response):
        email = tidy(body.email).lower()
        if not limits.may_sign_in(db, address(request), email):
            raise HTTPException(429, "Too many tries. Try again in an hour.")
        user = db.user_by_email(email)
        if not auth.check_password(body.password, user and user["password_hash"]):
            raise HTTPException(401, "Wrong email or password")
        set_cookie(response, user["role"], auth.start_session(db, user["id"], demo.HOURS))
        return {"role": user["role"]}

    @app.post("/api/logout/{role}")
    def logout(role: Role, request: Request, response: Response):
        auth.end_session(db, request.cookies.get(role))
        response.delete_cookie(role, path="/")
        return {"ok": True}

    @app.get("/api/me/{role}")
    def me(role: Role, request: Request):
        user = signed_in(role)(request)
        return {"name": user["name"], "role": user["role"], "demo": user["is_demo"]}

    @app.get("/api/chat")
    def chat(member: dict = Member):
        return chats.view(member)

    @app.post("/api/chat/messages")
    def member_message(body: Text, request: Request, member: dict = Member):
        if not tidy(body.text):
            raise HTTPException(422, "Type a question first.")
        send(lambda: chats.member_message(member, body.text, address(request)))
        return chats.view(member)

    @app.post("/api/chat/person")
    def ask_for_person(member: dict = Member):
        chats.ask_for_person(member)
        return chats.view(member)

    @app.get("/api/cases")
    def cases(staff: dict = Staff):
        return {"cases": db.cases(staff["space_id"])}

    @app.get("/api/cases/{case_id}")
    def one_case(case_id: int, staff: dict = Staff):
        case = case_or_404(staff, case_id)
        return {"case": case, "messages": db.messages(case["chat_id"])}

    @app.post("/api/cases/{case_id}/messages")
    def staff_message(case_id: int, body: Text, staff: dict = Staff):
        case = case_or_404(staff, case_id)
        if case["state"] == "closed":
            raise HTTPException(409, "This case is closed")
        if not tidy(body.text):
            raise HTTPException(422, "Type a reply first.")
        send(lambda: chats.staff_reply(staff, case, body.text))
        return one_case(case_id, staff)

    @app.post("/api/cases/{case_id}/close")
    def close(case_id: int, staff: dict = Staff):
        chats.close_case(staff, case_or_404(staff, case_id))
        return one_case(case_id, staff)

    @app.websocket("/api/ws/{role}")
    async def socket(websocket: WebSocket, role: Role):
        # off the event loop: a sleeping database must not stall every request
        user = await run_in_threadpool(auth.user_for, db, websocket.cookies.get(role))
        if not _same_site(websocket.headers) or not user or user["role"] != role:
            await websocket.close(code=1008)
            return
        await live.add(websocket, user)
        try:
            while True:
                await websocket.receive_text()  # pages only listen; this notices when they leave
        except WebSocketDisconnect:
            pass
        finally:
            live.remove(websocket)

    if web_dir.is_dir():
        @app.get("/chat")
        @app.get("/staff")
        def view():
            return FileResponse(web_dir / "index.html")

        app.mount("/", StaticFiles(directory=web_dir, html=True), name="web")
    return app


def from_environment() -> FastAPI:
    from credassist.ai import AdaptionClient, AiUnavailable
    from credassist.engine import Engine
    from credassist.search import load_index, minilm
    from credassist.settings import ENV_FILE, load_settings

    load_dotenv(ENV_FILE)  # for DATABASE_URL on a developer's PC; real variables win
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    settings = load_settings()
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("Set DATABASE_URL to a PostgreSQL address.")
    client = AdaptionClient(settings.api_key, settings.models)
    try:  # the old app broke silently when its model was switched off
        for model in client.missing_models():
            log.error("Adaption no longer offers the model %s. Change it in the settings.", model)
    except AiUnavailable as error:
        log.error("%s", error)
    engine = Engine(client, load_index(ROOT / "content", minilm()), settings.cutoff)
    return create_app(Db(url), engine, secure_cookies=os.environ.get("INSECURE_COOKIES") != "1",
                      address_header=os.environ.get("ADDRESS_HEADER"))
