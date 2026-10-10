
from fastapi import FastAPI

from backend.app.api.earthquake_routes import router as earthquake_router
from backend.app.api.disaster_routes import router as disaster_router
app = FastAPI(
    title="ResQAI Backend",
    description="Earthquake Disaster Response and Resource Intelligence",
    version="1.0.0",
)

app.include_router(earthquake_router)
app.include_router(disaster_router)

@app.get("/api/v1/health")
def health_check():
    return {
        "status": "healthy",
        "project": "ResQAI",
        "module": "earthquake",
    }
