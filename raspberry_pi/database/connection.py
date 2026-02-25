"""Database connection utilities for Raspberry Pi."""
import os
import psycopg2
from psycopg2.extras import RealDictCursor
from typing import Optional
import logging

logger = logging.getLogger(__name__)


class DatabaseConnection:
    """Manages PostgreSQL database connections."""
    
    def __init__(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        database: Optional[str] = None,
        user: Optional[str] = None,
        password: Optional[str] = None
    ):
        """Initialize database connection parameters.
        
        Args:
            host: Database host (defaults to env var DB_HOST)
            port: Database port (defaults to env var DB_PORT)
            database: Database name (defaults to env var DB_NAME)
            user: Database user (defaults to env var DB_USER)
            password: Database password (defaults to env var DB_PASSWORD)
        """
        self.host = host or os.getenv('DB_HOST', 'localhost')
        self.port = port or int(os.getenv('DB_PORT', '5432'))
        self.database = database or os.getenv('DB_NAME', 'chatbot_raspberry_pi')
        self.user = user or os.getenv('DB_USER', 'postgres')
        self.password = password or os.getenv('DB_PASSWORD', '')
        self._connection = None
    
    def connect(self):
        """Establish database connection."""
        try:
            self._connection = psycopg2.connect(
                host=self.host,
                port=self.port,
                database=self.database,
                user=self.user,
                password=self.password,
                cursor_factory=RealDictCursor
            )
            logger.info(f"Connected to database {self.database} at {self.host}:{self.port}")
            return self._connection
        except psycopg2.Error as e:
            logger.error(f"Failed to connect to database: {e}")
            raise
    
    def get_connection(self):
        """Get current connection or create new one."""
        if self._connection is None or self._connection.closed:
            return self.connect()
        return self._connection
    
    def close(self):
        """Close database connection."""
        if self._connection and not self._connection.closed:
            self._connection.close()
            logger.info("Database connection closed")
    
    def execute_query(self, query: str, params: Optional[tuple] = None):
        """Execute a query and return results.
        
        Args:
            query: SQL query to execute
            params: Query parameters
            
        Returns:
            Query results as list of dictionaries
        """
        conn = self.get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(query, params)
                if cursor.description:
                    return cursor.fetchall()
                conn.commit()
                return None
        except psycopg2.Error as e:
            conn.rollback()
            logger.error(f"Query execution failed: {e}")
            raise
    
    def execute_many(self, query: str, params_list: list):
        """Execute a query with multiple parameter sets.
        
        Args:
            query: SQL query to execute
            params_list: List of parameter tuples
        """
        conn = self.get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.executemany(query, params_list)
                conn.commit()
        except psycopg2.Error as e:
            conn.rollback()
            logger.error(f"Batch execution failed: {e}")
            raise
    
    def health_check(self) -> bool:
        """Check if database connection is healthy.
        
        Returns:
            True if connection is healthy, False otherwise
        """
        try:
            result = self.execute_query("SELECT 1")
            return result is not None
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return False


def initialize_database():
    """Initialize database schema from SQL file."""
    db = DatabaseConnection()
    
    # Read schema file
    schema_path = os.path.join(os.path.dirname(__file__), 'schema.sql')
    with open(schema_path, 'r') as f:
        schema_sql = f.read()
    
    # Execute schema
    conn = db.get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(schema_sql)
            conn.commit()
        logger.info("Database schema initialized successfully")
    except psycopg2.Error as e:
        conn.rollback()
        logger.error(f"Failed to initialize database schema: {e}")
        raise
    finally:
        db.close()


# Global database connection instance for FastAPI dependency injection
_db_instance = None


def get_db_connection() -> DatabaseConnection:
    """Get or create global database connection instance.
    
    This function is used as a FastAPI dependency to provide
    a shared database connection across all endpoints.
    
    Returns:
        DatabaseConnection instance
    """
    global _db_instance
    if _db_instance is None:
        _db_instance = DatabaseConnection()
    return _db_instance
