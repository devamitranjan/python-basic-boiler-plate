import uvicorn
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="App Engine", description="Containerized Python workspace powered by uv", version="1.0.0")

class HealthStatus(BaseModel):
    status: str
    environment: str
    engine: str

@app.get("/health", response_model=HealthStatus)
async def health_check():
    return HealthStatus(
        status="healthy",
        environment="containerized",
        engine="uv-fastapi-runtime"
    )
