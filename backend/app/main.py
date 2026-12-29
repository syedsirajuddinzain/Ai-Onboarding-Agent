import os
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.db_init import init_database_sync
from app.api import (
    auth, employees, documents, chat, onboarding, tickets,
    analytics, knowledge_health, audit_logs, messages, health, hrms, brain
)

logging.basicConfig(level=logging.INFO)
settings = get_settings()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Bind port immediately, then initialize/seed database in background thread
    asyncio.create_task(asyncio.to_thread(init_database_sync))
    yield

app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)

# Allow all origins (localhost, Vercel, Render) with regex support
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://.*",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for router in (
    auth.router, employees.router, documents.router, chat.router, onboarding.router,
    tickets.router, analytics.router, knowledge_health.router, audit_logs.router,
    messages.router, health.router, hrms.router, brain.router
):
    app.include_router(router)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logging.getLogger("app.errors").exception("Unhandled error on %s %s", request.method, request.url.path)
    err_str = str(exc)
    if "operationalerror" in err_str.lower() or "connection to server" in err_str.lower() or "connection refused" in err_str.lower():
        return JSONResponse(
            status_code=503,
            content={"detail": "Database connection failed. If deployed on Render, please verify that your PostgreSQL DATABASE_URL is added to the Environment variables."}
        )
    return JSONResponse(status_code=500, content={"detail": f"Backend Error: {err_str}" if settings.ENV == "development" else "An unexpected error occurred. Please try again."})


# Production SPA static files (served if built in Docker)
static_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "static_frontend"))
if os.path.isdir(static_dir):
    assets_dir = os.path.join(static_dir, "assets")
    if os.path.isdir(assets_dir):
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(request: Request, full_path: str):
        if full_path.startswith("api") or full_path.startswith("docs") or full_path.startswith("openapi.json"):
            return JSONResponse(status_code=404, content={"detail": "Not Found"})
        file_path = os.path.join(static_dir, full_path)
        if full_path and os.path.isfile(file_path):
            return FileResponse(file_path)
        index_file = os.path.join(static_dir, "index.html")
        if os.path.isfile(index_file):
            return FileResponse(index_file)
        return {"name": settings.APP_NAME, "status": "running"}
else:
    @app.get("/")
    def root():
        return {"name": settings.APP_NAME, "status": "running"}
