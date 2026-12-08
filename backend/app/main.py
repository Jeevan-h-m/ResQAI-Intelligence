from contextlib import asynccontextmanager

import mysql.connector
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.agent_routes import router as agent_router
from backend.app.api.approval_routes import router as approval_router
from backend.app.api.digital_twin_routes import router as digital_twin_router
from backend.app.api.disaster_routes import router as disaster_router
from backend.app.api.earthquake_routes import router as earthquake_router
from backend.app.api.gis_routes import router as gis_router
from backend.app.api.hospital.hospital_routes import router as hospital_router
from backend.app.api.hospital.osm_routes import router as osm_hospital_router
from backend.app.api.landslide.disaster_assessment_routes import (
    router as landslide_assessment_router,
)
from backend.app.api.landslide.landslide_routes import router as landslide_router
from backend.app.rag.landslide.api.rag_routes import router as rag_router
from backend.app.config import get_settings
from backend.app.services.earthquake_scheduler import (
    start_earthquake_scheduler,
    stop_earthquake_scheduler,
)
from backend.app.services.earthquake_service import (
    mysql_setup_instructions,
)
from database.connection import get_connection

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    start_earthquake_scheduler()
    yield
    stop_earthquake_scheduler()


app = FastAPI(
    title="ResQAI Backend",
    description="Earthquake Disaster Response and Resource Intelligence",
    version="1.0.0",
    lifespan=lifespan,
)

# Allow configured local frontend development servers to call the API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(earthquake_router)
app.include_router(disaster_router)
app.include_router(gis_router)
app.include_router(digital_twin_router)
app.include_router(agent_router)
app.include_router(approval_router)
app.include_router(landslide_router)
app.include_router(landslide_assessment_router)
app.include_router(rag_router)
app.include_router(osm_hospital_router)
app.include_router(hospital_router)


@app.get("/api/v1/health")
def health_check():
    return {
        "status": "healthy",
        "project": "ResQAI",
        "module": "earthquake",
        "modules": ["earthquake", "landslide"],
    }


@app.get("/api/v1/system/status")
def system_status():
    """Report real runtime mode, database connectivity, and LLM configuration."""
    current = get_settings()
    mysql_connected = False
    mysql_error = None

    if current.app_mode != "offline_demo":
        conn = None
        try:
            conn = get_connection()
            mysql_connected = bool(conn and conn.is_connected())
        except mysql.connector.Error:
            mysql_error = "Database connection failed."
        finally:
            if conn is not None:
                conn.close()

    effective_mode = (
        "database"
        if mysql_connected and current.app_mode != "offline_demo"
        else "offline_demo"
    )

    return {
        "app_mode_configured": current.app_mode,
        "effective_mode": effective_mode,
        "database": {
            "backend_configured": current.db_backend,
            "mysql_connected": mysql_connected,
            "mysql_error": mysql_error,
            "setup_instructions": None if mysql_connected else mysql_setup_instructions(),
        },
        "agent": {
            "mode": current.agent_mode,
            "llm_configured": (
                True
                if current.agent_mode == "deterministic"
                else bool(
                    current.openai_api_key
                    if current.agent_mode == "openai"
                    else current.gemini_api_key
                )
            ),
        },
        "auth": {
            "mode": current.auth_mode,
            "default_operator": current.default_operator,
            "is_production_auth": False,
        },
    }
