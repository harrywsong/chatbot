"""Main application entry point for Processing Server."""
import os
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from dotenv import load_dotenv
from api.health import router as health_router
from api.upload import router as upload_router
from api.batch_process import router as batch_process_router
from api.sync import router as sync_router
from api.delete import router as delete_router

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=os.getenv('LOG_LEVEL', 'INFO'),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Verify this is running on Processing Server
if os.getenv('PROCESSING_SERVER', 'false').lower() != 'true':
    logger.error("CRITICAL: Processing Server must run ONLY on the personal computer with RTX 4080")
    logger.error("Set PROCESSING_SERVER=true in environment variables")
    raise RuntimeError("Processing Server environment check failed")

# Create FastAPI application
app = FastAPI(
    title="Raspberry Pi Chatbot - Processing Server",
    description="Document processing and embedding generation server (RTX 4080 PC ONLY)",
    version="1.0.0"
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
app.include_router(upload_router, tags=["upload"])
app.include_router(batch_process_router, tags=["batch-processing"])
app.include_router(sync_router, tags=["sync"])
app.include_router(delete_router, tags=["delete"])

# Serve admin UI
@app.get("/", response_class=FileResponse, include_in_schema=False)
async def admin_ui():
    return FileResponse("static/admin.html")

app.mount("/static", StaticFiles(directory="static"), name="static")

logger.info("Processing Server started successfully")


if __name__ == "__main__":
    import uvicorn
    
    host = os.getenv('API_HOST', '0.0.0.0')
    port = int(os.getenv('API_PORT', '8000'))
    
    uvicorn.run(app, host=host, port=port)
