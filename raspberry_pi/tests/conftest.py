"""Pytest configuration for raspberry_pi tests."""
import sys
import os
import pytest
from unittest.mock import Mock, patch, MagicMock

# Add raspberry_pi directory to path
raspberry_pi_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if raspberry_pi_dir not in sys.path:
    sys.path.insert(0, raspberry_pi_dir)


@pytest.fixture(scope="session")
def test_database():
    """Set up test database with schema."""
    import psycopg2
    from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
    
    # Check if we should use real database (Docker environment)
    use_real_db = os.getenv('USE_REAL_DB', 'false').lower() == 'true'
    
    if not use_real_db:
        # Skip database setup if not using real DB
        yield None
        return
    
    # Database connection parameters from environment
    db_params = {
        'host': os.getenv('DB_HOST', 'localhost'),
        'port': int(os.getenv('DB_PORT', '5433')),  # Default to Raspberry Pi port
        'user': os.getenv('DB_USER', 'postgres'),
        'password': os.getenv('DB_PASSWORD', 'postgres_dev_password'),
        'database': os.getenv('DB_NAME', 'chatbot_raspberry_pi')
    }
    
    try:
        # Connect and initialize schema
        conn = psycopg2.connect(**db_params)
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = conn.cursor()
        
        # Enable pgvector extension
        cursor.execute("CREATE EXTENSION IF NOT EXISTS vector;")
        
        # Read and execute schema
        schema_path = os.path.join(raspberry_pi_dir, 'database', 'schema.sql')
        if os.path.exists(schema_path):
            with open(schema_path, 'r') as f:
                schema_sql = f.read()
                cursor.execute(schema_sql)
        
        cursor.close()
        conn.close()
        
        yield db_params
        
    except Exception as e:
        print(f"Warning: Could not set up test database: {e}")
        yield None


@pytest.fixture(scope="function")
def mock_database_for_unit_tests():
    """Mock database connection for unit tests that don't need real DB."""
    # Only mock if not using real database
    use_real_db = os.getenv('USE_REAL_DB', 'false').lower() == 'true'
    
    if use_real_db:
        # Don't mock - use real database
        yield None
        return
    
    # Mock the database connection module before any imports
    with patch('database.connection.DatabaseConnection') as mock_db_class:
        mock_db_instance = Mock()
        mock_db_instance.execute_query = Mock(return_value=[])
        mock_db_instance.get_connection = Mock()
        mock_db_instance.health_check = Mock(return_value=True)
        mock_db_class.return_value = mock_db_instance
        
        # Also mock get_db_connection
        with patch('database.connection.get_db_connection', return_value=mock_db_instance):
            yield mock_db_instance
