"""FastAPI entrypoint with local UI, session authorization and export endpoints."""
from contextlib import asynccontextmanager
import json
import hashlib
import logging
from pathlib import Path
import secrets
from fastapi import FastAPI, HTTPException, Header, Request
from fastapi.responses import HTMLResponse, Response, FileResponse
from pydantic import BaseModel, Field
from .config import Settings
from .orchestration.service import Assistant
from .security.sessions import Sessions
from .generation.exports import excel,pdf

logging.basicConfig(level=logging.INFO,format="%(asctime)s %(levelname)s %(name)s: %(message)s")

def create_app(settings=None):
    s=settings or Settings.load()
    sessions=Sessions(s)
    @asynccontextmanager
    async def lifespan(app):
        app.state.assistant=Assistant(s)
        yield
    app=FastAPI(title="Enterprise AI Assistant", version="1.0.0",lifespan=lifespan)

    class Login(BaseModel):
        username: str=Field(max_length=30)
        password: str=Field(max_length=200)
    class Chat(BaseModel):
        question: str=Field(min_length=2,max_length=1500)

    def authorized(authorization):
        token=authorization[7:] if authorization and authorization.startswith("Bearer ") else ""
        session=sessions.get(token)
        if not session: raise HTTPException(401,"Please sign in again.")
        return token,session

    @app.get("/",response_class=HTMLResponse)
    def home():
        return HTMLResponse((Path(__file__).parent/"web"/"index.html").read_text(encoding="utf-8"),
                            headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})
    @app.get("/health")
    def health(request: Request):
        engine=request.app.state.assistant
        # Do not leak document existence, content or credentials.
        return {"status":"ready","mode":s.mode,"database":s.db_backend}
    @app.post("/api/login")
    def login(body:Login):
        token=sessions.login(body.username,body.password)
        if not token: raise HTTPException(401,"Invalid credentials.")
        return {"token":token,"role":body.username}
    @app.post("/api/logout")
    def logout(authorization:str|None=Header(default=None)):
        token,_=authorized(authorization); sessions.logout(token); return {"ok":True}
    @app.post("/api/chat")
    def chat(body:Chat,request:Request,authorization:str|None=Header(default=None)):
        _,session=authorized(authorization)
        if not body.question.strip(): raise HTTPException(422,"Question is empty")
        with session.lock:
            result,plan=request.app.state.assistant.ask(body.question.strip(),session.role,session.previous)
            session.previous=plan
            rid=secrets.token_urlsafe(12)
            session.results[rid]=result
            while len(session.results)>20: session.results.pop(next(iter(session.results)))
        return {**result,"result_id":rid}
    @app.post("/api/reset")
    def reset(authorization:str|None=Header(default=None)):
        _,session=authorized(authorization)
        with session.lock: session.previous=None; session.results.clear()
        return {"ok":True}
    @app.get("/api/export/{rid}/{kind}")
    def export(rid:str,kind:str,request:Request,authorization:str|None=Header(default=None)):
        _,session=authorized(authorization)
        with session.lock: result=session.results.get(rid)
        if result is None: raise HTTPException(404,"Result not found")
        if hashlib.sha256((s.documents/"manifest.json").read_bytes()).hexdigest()!=request.app.state.assistant.manifest_sha:
            raise HTTPException(409,"Permissions may have changed. Reingest and restart the service.")
        if kind=="xlsx": content=excel(result); media="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        elif kind=="pdf": content=pdf(result); media="application/pdf"
        else: raise HTTPException(400,"Unsupported export format")
        return Response(content,media_type=media,headers={"Content-Disposition":f'attachment; filename="assistant_result.{kind}"',"Cache-Control":"no-store"})
    @app.get("/api/document/{name}")
    def document(name:str,authorization:str|None=Header(default=None)):
        _,session=authorized(authorization)
        manifest=json.loads((s.documents/"manifest.json").read_text(encoding="utf-8"))
        entry=next((m for m in manifest if m["file"]==name and (m["access"]=="public" or session.role=="staff")),None)
        path=(s.documents/name).resolve()
        if not entry or not path.is_relative_to(s.documents.resolve()) or not path.is_file(): raise HTTPException(404,"Not found")
        return FileResponse(path,media_type="application/pdf",filename=name,headers={"Cache-Control":"no-store"})
    return app

app=create_app()
