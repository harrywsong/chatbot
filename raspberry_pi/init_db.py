"""Database initialization script for Raspberry Pi."""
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
    logger.info("Initializing Raspberry Pi database...")
    
    try:
        initialize_database()
        logger.info("Database initialized successfully!")
        logger.info("Hardcoded users created: harry (ID 1), ryan (ID 2), mom (ID 3)")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
