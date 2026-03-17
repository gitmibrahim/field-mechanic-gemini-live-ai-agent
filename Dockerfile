FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY backend/main.py .
COPY backend/agents/gemini_client.py .
COPY backend/streaming/vad_detector.py .
COPY backend/storage/storage.py .
COPY backend/storage/manual_retriever.py .
COPY state_machine.py .
COPY agent_prompts.md .
COPY adk_tools.json .

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import requests; requests.get('http://localhost:8080/health')"

# Run with Cloud Run's expected PORT env var
CMD exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8080}
