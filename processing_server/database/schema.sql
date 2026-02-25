-- Processing Server Database Schema
-- PostgreSQL with pgvector extension

-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Users table (hardcoded users)
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY CHECK (id IN (1, 2, 3)),
    username TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL
);

-- Insert hardcoded users
INSERT INTO users (id, username, display_name) VALUES 
    (1, 'harry', 'Harry'),
    (2, 'ryan', 'Ryan'),
    (3, 'mom', 'Mom')
ON CONFLICT (id) DO NOTHING;

-- Documents table
CREATE TABLE IF NOT EXISTS documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id INTEGER NOT NULL REFERENCES users(id),
    filename TEXT NOT NULL,
    file_type TEXT NOT NULL,
    file_hash TEXT,
    file_size INTEGER,
    upload_timestamp TIMESTAMP NOT NULL DEFAULT NOW(),
    detected_languages TEXT[] NOT NULL,
    metadata JSONB
);

-- Chunks table with embeddings
CREATE TABLE IF NOT EXISTS chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID REFERENCES documents(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id),
    chunk_index INTEGER NOT NULL,
    text_content TEXT NOT NULL,
    languages TEXT[] NOT NULL,
    char_start INTEGER,
    char_end INTEGER,
    embedding vector(1024),  -- Dimension depends on embedding model
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    metadata JSONB
);

-- Indexes for efficient querying
CREATE INDEX IF NOT EXISTS idx_documents_user_id ON documents(user_id);
CREATE INDEX IF NOT EXISTS idx_documents_file_hash ON documents(file_hash);
CREATE INDEX IF NOT EXISTS idx_documents_user_hash ON documents(user_id, file_hash);
CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON chunks(document_id);
CREATE INDEX IF NOT EXISTS idx_chunks_user_id ON chunks(user_id);
CREATE INDEX IF NOT EXISTS idx_chunks_languages ON chunks USING GIN (languages);
CREATE INDEX IF NOT EXISTS idx_chunks_embedding ON chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
