from contextlib import asynccontextmanager
import threading

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.db.session import Base, engine
import app.models  # noqa: F401
from app.services.event_subscriber import start_camp_event_subscriber

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.APP_ENV != "production":
        Base.metadata.create_all(bind=engine)
    stop_evt = threading.Event()
    start_camp_event_subscriber(stop_evt)
    try:
        yield
    finally:
        stop_evt.set()


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.API_V1_PREFIX)
register_exception_handlers(app)


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok", "app": settings.APP_NAME}
