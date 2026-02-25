"""Database initialization script for Processing Server."""
import os
import sys
from dotenv import load_dotenv
from database.connection import initialize_database
import logging

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    """Initialize the database schema."""
    # Verify this is running on Processing Server
    if os.getenv('PROCESSING_SERVER', 'false').lower() != 'true':
        logger.error("CRITICAL: Processing Server must run ONLY on the personal computer with RTX 4080")
        logger.error("Set PROCESSING_SERVER=true in .env file")
        sys.exit(1)
    
    logger.info("Initializing Processing Server database...")
    
    try:
        initialize_database()
        logger.info("Database initialized successfully!")
        logger.info("Hardcoded users created: harry (ID 1), ryan (ID 2), mom (ID 3)")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
