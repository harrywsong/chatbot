"""Main application entry point for Raspberry Pi."""
import os
import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
from api.health import router as health_router
from api.auth import router as auth_router
from api.conversations import router as conversations_router
from api.query import router as query_router
from api.documents import router as documents_router
from api.sync_ingest import router as sync_ingest_router

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=os.getenv('LOG_LEVEL', 'INFO'),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create FastAPI application
app = FastAPI(
    title="Raspberry Pi Chatbot - Chat Interface",
    description="Lightweight chatbot interface for user queries with multi-user and multi-conversation support",
    version="1.0.0"
)

# Add validation error handler to log details
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    logger.error(f"Validation error for {request.url}: {exc.errors()}")
    logger.error(f"Request body: {await request.body()}")
    return JSONResponse(
        status_code=422,
        content={"detail": exc.errors(), "body": exc.body},
    )

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health_router, tags=["health"])
app.include_router(auth_router, tags=["authentication"])
app.include_router(conversations_router, tags=["conversations"])
app.include_router(query_router, tags=["query"])
app.include_router(documents_router, tags=["documents"])
app.include_router(sync_ingest_router, tags=["sync"])

logger.info("Raspberry Pi Chat Interface started successfully with all endpoints")


if __name__ == "__main__":
    import uvicorn
    
    host = os.getenv('API_HOST', '0.0.0.0')
    port = int(os.getenv('API_PORT', '8001'))
    
    uvicorn.run(app, host=host, port=port)
