from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.trustedhost import TrustedHostMiddleware
from . import auth, config, db, routes, security

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.middleware("http")(security.guard)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=config.HOSTS)
app.mount("/static", StaticFiles(directory=config.BASE / "app" / "static"), name="static")
app.include_router(routes.router)
templates = Jinja2Templates(directory=config.BASE / "app" / "templates")
db.init()

def render(request, name, studio):
    return templates.TemplateResponse(request, name, {"studio": studio})

@app.get("/")
def home(request: Request):
    return render(request, "index.html", False)

@app.get("/studio")
def studio(request: Request):
    if not auth.enabled():
        raise HTTPException(404)
    if not auth.signed_in(request):
        return RedirectResponse("/studio/login")
    return render(request, "index.html", True)

@app.get("/studio/login")
def login_page(request: Request):
    if not auth.enabled():
        raise HTTPException(404)
    return render(request, "login.html", True)

@app.get("/health")
def health():
    return {"ok": True}
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

@app.exception_handler(StarletteHTTPException)
async def not_found(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 404 and not request.url.path.startswith("/api"):
        return templates.TemplateResponse(request, "404.html", {}, status_code=404)
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=getattr(exc, "headers", None))