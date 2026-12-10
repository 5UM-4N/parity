from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse

from .db import pool
from .errors import ExpressJSON, HttpError, Unauthorized
from .routes import articles, comments, favorites, profiles, tags, users


@asynccontextmanager
async def lifespan(_: FastAPI):
    pool.open()
    yield
    pool.close()


app = FastAPI(default_response_class=ExpressJSON, lifespan=lifespan, docs_url=None,
              redoc_url=None, openapi_url=None)

for r in (articles.router, comments.router, favorites.router, profiles.router, tags.router,
          users.router):
    app.include_router(r, prefix="/api")


@app.exception_handler(HttpError)
def http_error(_: Request, e: HttpError):
    return ExpressJSON(e.body, status_code=e.status)


@app.exception_handler(Unauthorized)
def unauthorized(_: Request, __: Unauthorized):
    return ExpressJSON({"status": "error", "message": "missing authorization credentials"},
                       status_code=401)


@app.exception_handler(404)
@app.exception_handler(405)
def not_found(request: Request, _):
    # express default 404 page
    return HTMLResponse(
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<title>Error</title>\n'
        f"</head>\n<body>\n<pre>Cannot {request.method} {request.url.path}</pre>\n"
        "</body>\n</html>\n",
        status_code=404,
    )


@app.get("/")
def root():
    return {"status": "API is running on /api"}
