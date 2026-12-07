from fastapi import FastAPI

from app.api import admin, auth
from app.core.config import settings

# API docs expose the whole API surface: only enable them outside production.
_docs = None if settings.is_production else "/docs"
app = FastAPI(title="Campus AI Portal API", version="0.2.0",
              docs_url=_docs, redoc_url=None, openapi_url=None if settings.is_production else "/openapi.json")

app.include_router(auth.router)
app.include_router(admin.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
