from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api import admin, auth, public, student, teacher
from app.core.config import settings
from app.core.errors import AccessDenied, BadRequest, Conflict, NotFound

# API docs expose the whole API surface: only enable them outside production.
_docs = None if settings.is_production else "/docs"
app = FastAPI(title="Campus AI Portal API", version="0.3.0", docs_url=_docs, redoc_url=None,
              openapi_url=None if settings.is_production else "/openapi.json")

for r in (auth.router, public.router, student.router, teacher.router, admin.router):
    app.include_router(r)


# Map service-layer errors to HTTP. Messages are deliberately generic.
def _handler(status_code: int, message: str | None = None):
    async def handle(_: Request, exc: Exception) -> JSONResponse:
        return JSONResponse({"detail": message or str(exc)}, status_code=status_code)
    return handle


app.add_exception_handler(AccessDenied, _handler(403, "Forbidden"))
app.add_exception_handler(NotFound, _handler(404, "Not found"))
app.add_exception_handler(BadRequest, _handler(400))
app.add_exception_handler(Conflict, _handler(409))


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
