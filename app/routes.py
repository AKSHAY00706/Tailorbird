from typing import Literal
import openai
from fastapi import APIRouter, Depends, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel, Field
from . import auth, config, db, export, llm, parse, security

router = APIRouter(prefix="/api")

class Profile(BaseModel):
    resume: str = Field("", max_length=8000)
    extra: str = Field("", max_length=3000)
    contact: str = Field("", max_length=300)
    skills: str = Field("", max_length=800)

class Job(Profile):
    job: str = Field(min_length=50, max_length=5000)
    pages: int = Field(1, ge=1, le=3)
    tone: Literal["plain", "confident", "warm", "formal"] = "plain"
    focus: str = Field("", max_length=200)

class Doc(BaseModel):
    text: str = Field(min_length=1, max_length=12000)
    kind: Literal["resume", "letter"]
    fmt: Literal["pdf", "docx"]
    style: Literal["classic", "modern", "compact", "minimal", "executive"] = "classic"
    pages: int = Field(1, ge=1, le=3)

class Login(BaseModel):
    user: str = Field(max_length=50)
    password: str = Field(max_length=100)

@router.post("/login")
def login(body: Login, request: Request, response: Response):
    if not auth.enabled():
        raise HTTPException(404)
    auth.throttle("login" + security.client_ip(request), 5, 300)
    response.set_cookie("session", auth.login(body.user, body.password), httponly=True, samesite="strict", max_age=8 * 3600)
    return {"ok": True}

@router.post("/logout")
def logout(request: Request, response: Response):
    auth.SESSIONS.pop(request.cookies.get("session", ""), None)
    response.delete_cookie("session")
    return {"ok": True}

@router.get("/profile", dependencies=[Depends(auth.require)])
def get_profile():
    return db.load()

@router.post("/profile", dependencies=[Depends(auth.require)])
def save_profile(profile: Profile):
    db.save(profile.model_dump())
    return {"ok": True}

@router.post("/extract")
def extract(file: UploadFile):
    try:
        return {"text": parse.extract(file.file.read(config.MAX_BODY + 1))}
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception:
        raise HTTPException(400, "Could not read that file.")

@router.post("/generate")
def generate(body: Job, request: Request):
    auth.throttle("gen" + security.client_ip(request), 3, 60)
    extra = "\n".join(x for x in [("Contact: " + body.contact) if body.contact else "", ("Skills: " + body.skills) if body.skills else "", body.extra] if x).strip()
    try:
        return llm.generate(body.resume, extra, body.job, body.pages, body.tone, body.focus)
    except openai.RateLimitError:
        raise HTTPException(429, "AI limit reached. Try again in a minute.")
    except openai.APIError as e:
        print("AI error:", type(e).__name__, getattr(e, "status_code", ""), str(e)[:300], "| cause:", repr(getattr(e, "__cause__", None))[:300])
        raise HTTPException(502, "The AI service failed. Check your key and try again.")
    except (RuntimeError, ValueError):
        raise HTTPException(502, "No usable AI reply. Check your key and try again.")

@router.post("/export")
def download(body: Doc, request: Request):
    auth.throttle("pdf" + security.client_ip(request), 12, 60)
    letter = body.kind == "letter"
    if body.fmt == "pdf":
        try:
            data = export.pdf(body.text, body.style, body.pages, letter)
        except RuntimeError as e:
            raise HTTPException(500, str(e))
        return Response(data, media_type="application/pdf")
    data = export.docx(body.text, body.style, letter)
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
class Saved(BaseModel):
    label: str = Field(min_length=1, max_length=100)
    resume: str = Field("", max_length=12000)
    letter: str = Field("", max_length=12000)

@router.get("/history", dependencies=[Depends(auth.require)])
def history():
    return db.history()

@router.get("/history/{app_id}", dependencies=[Depends(auth.require)])
def history_item(app_id: int):
    item = db.get_app(app_id)
    if not item:
        raise HTTPException(404, "Not found.")
    return item

@router.post("/history", dependencies=[Depends(auth.require)])
def history_add(body: Saved):
    db.add_app(body.label, body.resume, body.letter)
    return {"ok": True}

@router.post("/history/{app_id}/delete", dependencies=[Depends(auth.require)])
def history_delete(app_id: int):
    db.del_app(app_id)
    return {"ok": True}

class Person(Profile):
    id: int | None = None

@router.get("/people", dependencies=[Depends(auth.require)])
def people():
    return db.people()

@router.get("/people/{pid}", dependencies=[Depends(auth.require)])
def person(pid: int):
    found = db.person(pid)
    if found is None:
        raise HTTPException(404, "Not found.")
    return found

@router.post("/people", dependencies=[Depends(auth.require)])
def person_save(body: Person):
    return db.save_person(body.id, body.model_dump(exclude={"id"}))

@router.post("/people/{pid}/delete", dependencies=[Depends(auth.require)])
def person_delete(pid: int):
    db.del_person(pid)
    return {"ok": True}