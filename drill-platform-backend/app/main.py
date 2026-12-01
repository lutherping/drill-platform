from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.v1 import api_router
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.ws_manager import ws_manager
from app.models import entities  # noqa: F401
from app.models import range_models  # noqa: F401
from app.services.range_seed import seed_range_scenarios
from app.services.seed_data import seed_initial_data

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    alter_stmts = [
        "ALTER TABLE range_scenarios ADD COLUMN cover_url VARCHAR(500) DEFAULT ''",
        "ALTER TABLE range_scenarios ADD COLUMN scenario_intro TEXT",
        "ALTER TABLE range_scenarios ADD COLUMN manual_filename VARCHAR(255) DEFAULT ''",
        "ALTER TABLE range_scenarios ADD COLUMN manual_path VARCHAR(500) DEFAULT ''",
        "ALTER TABLE range_scenarios ADD COLUMN toolkit_filename VARCHAR(255) DEFAULT ''",
        "ALTER TABLE range_scenarios ADD COLUMN toolkit_path VARCHAR(500) DEFAULT ''",
        "ALTER TABLE range_scenarios ADD COLUMN video_attack_filename VARCHAR(255) DEFAULT ''",
        "ALTER TABLE range_scenarios ADD COLUMN video_attack_path VARCHAR(500) DEFAULT ''",
        "ALTER TABLE range_scenarios ADD COLUMN video_detect_filename VARCHAR(255) DEFAULT ''",
        "ALTER TABLE range_scenarios ADD COLUMN video_detect_path VARCHAR(500) DEFAULT ''",
        "ALTER TABLE range_scenarios ADD COLUMN video_response_filename VARCHAR(255) DEFAULT ''",
        "ALTER TABLE range_scenarios ADD COLUMN video_response_path VARCHAR(500) DEFAULT ''",
    ]
    with engine.begin() as conn:
        for stmt in alter_stmts:
            try:
                conn.execute(text(stmt))
            except Exception:
                pass

    db = SessionLocal()
    try:
        seed_initial_data(db)
        seed_range_scenarios(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/health")
def health_check():
    return {"status": "ok", "app": settings.APP_NAME, "version": settings.APP_VERSION}


@app.websocket("/ws/events")
async def websocket_events_endpoint(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
