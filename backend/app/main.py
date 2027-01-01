import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import openai

load_dotenv()  # must run before importing app modules that read env vars

from app.connector import mcp, mcp_asgi_app, router as connector_router  # noqa: E402
from app.database import init_db  # noqa: E402
from app.routers import auth_router, curriculum, dashboard, exam, freeplay, homework, lecture, profile  # noqa: E402
from app.services.llm import is_configured  # noqa: E402

# CORS_ORIGINS: comma-separated list, or "*". Only matters when the frontend is on another domain.
_origins = os.getenv("CORS_ORIGINS", "http://localhost:5173")
CORS_ORIGINS = [o.strip() for o in _origins.split(",") if o.strip()]


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    async with mcp.session_manager.run():  # the Claude connector's MCP server
        yield


app = FastAPI(title="Polycognia", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for module in (auth_router, curriculum, lecture, exam, freeplay, homework, dashboard, profile):
    app.include_router(module.router)
app.include_router(connector_router)
app.mount("/mcp", mcp_asgi_app)  # Claude connector, see connector.py


@app.exception_handler(openai.APIError)
def openai_error(request: Request, exc: openai.APIError):
    """Show OpenAI errors (bad key, rate limit, ...) in the UI instead of a bare 500."""
    return JSONResponse(status_code=502, content={"detail": f"OpenAI error: {exc.message}"})


@app.get("/api/health")
def health():
    return {"status": "ok", "llm_configured": is_configured()}
