from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.core.config import get_settings
from app.db.database import Base, SessionLocal, engine
from app.services.trading import seed_reference_data


settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Fulcrum — simplified stock trading order engine with price-time priority matching, Kafka events, and async workers.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.on_event("startup")
def startup() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_reference_data(db)
    finally:
        db.close()

