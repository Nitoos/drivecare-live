# Build context: project root (both backend/ and frontend/ needed)
FROM python:3.11-slim

WORKDIR /app

# Install dependencies first (cached layer)
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# Copy source
COPY backend/ ./backend/
COPY frontend/ ./frontend/

WORKDIR /app/backend

# Use non-root user
RUN useradd -r -u 1001 drivecare && chown -R drivecare /app
USER drivecare

EXPOSE 8080

CMD ["uvicorn", "fast_api_app:app", "--host", "0.0.0.0", "--port", "8080"]
