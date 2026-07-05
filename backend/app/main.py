import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

load_dotenv()

from app.database import init_db
from app.routers import auth_router, curriculum, lecture, quiz, dashboard

_default_origins = ["http://localhost:5173", "http://localhost:3000"]
_env_origins = os.getenv("CORS_ORIGINS", "")
CORS_ORIGINS = ["*"] if _env_origins.strip() == "*" else (
    [o.strip() for o in _env_origins.split(",") if o.strip()] if _env_origins else _default_origins
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="MindMapper", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router.router)
app.include_router(curriculum.router)
app.include_router(lecture.router)
app.include_router(quiz.router)
app.include_router(dashboard.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
