"""Main FastAPI application"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from core.database import _db
from routes import health
from routes import repositories
from routes import parsed_metadata
from routes.analysis import router as analysis_router
from routes.test_stream import router as test_stream_router
from utils.logger import logger


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan context manager"""
    # Startup
    logger.info("Starting GitViz Backend API")
    yield
    # Shutdown
    logger.info("Shutting down GitViz Backend API")
    db = _db
    db.client.close()


# Create FastAPI app
app = FastAPI(
    title="GitViz Backend API",
    description="GitHub repository visualization and analysis API",
    version="1.0.0",
    lifespan=lifespan
)


# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure as needed
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Register routes
app.include_router(health.router)
app.include_router(repositories.router)
app.include_router(parsed_metadata.router)
app.include_router(analysis_router)
app.include_router(test_stream_router)


# Root endpoint
@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Welcome to GitViz Backend API",
        "documentation": "/docs",
        "openapi_schema": "/openapi.json"
    }


@app.on_event("startup")
async def startup_event():
    """Startup event for initializing resources"""
    # No need to call _db.connect() as motor handles it automatically
    pass


@app.on_event("shutdown")
async def shutdown_event():
    """Shutdown event for cleaning up resources"""
    # Close the MongoDB client
    db = _db
    db.client.close()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
