from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from app.api.routes import auth, users, admin, learning, lessons, assessments, progress


from app.db.session import engine

app = FastAPI(
    title="CyberRange API",
    description="Backend API for the CyberRange cybersecurity learning platform.",
    version="1.0.0",
)
app.include_router(auth.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(admin.router, prefix="/api/v1")
app.include_router(learning.router, prefix="/api/v1")
app.include_router(lessons.router, prefix="/api/v1")
app.include_router(assessments.router, prefix="/api/v1")
app.include_router(progress.router, prefix="/api/v1")


@app.get("/")
def root():
    return {
        "message": "Welcome to CyberRange API",
        "status": "running",
    }


@app.get("/api/v1/health")
def health_check():
    return {
        "status": "healthy",
        "service": "CyberRange API",
    }


@app.get("/api/v1/health/database")
def database_health_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "connected",
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail={
                "status": "unhealthy",
                "database": "connection failed",
            },
        )
