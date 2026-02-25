# Processing Server Dockerfile
# Runs ONLY on the personal computer with RTX 4080 (never on Raspberry Pi)
# Handles document processing, embedding generation, and sync to Pi

FROM python:3.11-slim

# poppler-utils: required by pdf2image to render PDF pages for vision processing
# postgresql-client: optional, useful for db debugging
RUN apt-get update && apt-get install -y \
    poppler-utils \
    postgresql-client \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8000/health

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
