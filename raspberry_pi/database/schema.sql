-- Raspberry Pi Database Schema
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

-- Documents table (synced from Processing Server)
CREATE TABLE IF NOT EXISTS documents (
    id UUID PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    filename TEXT NOT NULL,
    file_type TEXT NOT NULL,
    file_hash TEXT,
    file_size INTEGER,
    upload_timestamp TIMESTAMP NOT NULL,
    detected_languages TEXT[] NOT NULL,
    metadata JSONB
);

-- Chunks table with embeddings (synced from Processing Server)
CREATE TABLE IF NOT EXISTS chunks (
    id UUID PRIMARY KEY,
    document_id UUID REFERENCES documents(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id),
    chunk_index INTEGER NOT NULL,
    text_content TEXT NOT NULL,
    languages TEXT[] NOT NULL,
    char_start INTEGER,
    char_end INTEGER,
    embedding vector(1024),  -- Dimension depends on embedding model
    created_at TIMESTAMP NOT NULL,
    metadata JSONB
);

-- Conversations table
CREATE TABLE IF NOT EXISTS conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id INTEGER NOT NULL REFERENCES users(id),
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
    title TEXT,
    metadata JSONB
);

-- Messages table
CREATE TABLE IF NOT EXISTS messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    timestamp TIMESTAMP NOT NULL DEFAULT NOW(),
    sources JSONB,  -- Array of document IDs used for this response
    metadata JSONB
);

-- Indexes for efficient querying
CREATE INDEX IF NOT EXISTS idx_documents_user_id ON documents(user_id);
CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON chunks(document_id);
CREATE INDEX IF NOT EXISTS idx_chunks_user_id ON chunks(user_id);
CREATE INDEX IF NOT EXISTS idx_chunks_languages ON chunks USING GIN (languages);
CREATE INDEX IF NOT EXISTS idx_chunks_embedding ON chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
CREATE INDEX IF NOT EXISTS idx_conversations_user_id ON conversations(user_id);
CREATE INDEX IF NOT EXISTS idx_conversations_updated_at ON conversations(updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_messages_conversation_id ON messages(conversation_id);
CREATE INDEX IF NOT EXISTS idx_messages_timestamp ON messages(timestamp);
