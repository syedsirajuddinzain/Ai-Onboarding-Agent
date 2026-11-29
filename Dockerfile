# ==============================================================================
# Multi-Stage Production Dockerfile for Nexora HRMS & AI Knowledge Platform
# Builds both Frontend (Vite/React) and Backend (FastAPI + SentenceTransformers)
# into a single high-performance production container.
# ==============================================================================

# ------------------------------------------------------------------------------
# Stage 1: Build Frontend Assets
# ------------------------------------------------------------------------------
FROM node:20-alpine AS frontend-builder
WORKDIR /build/frontend

COPY frontend/package*.json ./
RUN npm install

COPY frontend/ ./
RUN npm run build

# ------------------------------------------------------------------------------
# Stage 2: Install Python Dependencies
# ------------------------------------------------------------------------------
FROM python:3.11-slim AS python-builder
WORKDIR /build/backend

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# ------------------------------------------------------------------------------
# Stage 3: Final Production Runtime Image
# ------------------------------------------------------------------------------
FROM python:3.11-slim
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy installed Python packages from builder
COPY --from=python-builder /root/.local /root/.local
ENV PATH=/root/.local/bin:$PATH
ENV PYTHONUNBUFFERED=1

# Pre-cache embedding model so container starts instantly without network latency
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"

# Copy backend application source and knowledge documents
COPY backend/ ./
COPY data/ ./data/
COPY data/ /data/

# Copy built frontend assets into static_frontend for unified single-service hosting
COPY --from=frontend-builder /build/frontend/dist ./static_frontend

EXPOSE 8000
ENV PORT=8000

CMD ["python", "-m", "app.start"]
