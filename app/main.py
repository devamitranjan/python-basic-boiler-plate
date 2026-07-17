from fastapi import FastAPI

from app.api.v1.uploads import router as upload_router

app = FastAPI(
    title="LocalStack S3 Upload Service",
    version="1.0.0",
)

app.include_router(upload_router)


@app.get("/")
def health() -> dict[str, str]:
    return {
        "status": "ok",
    }