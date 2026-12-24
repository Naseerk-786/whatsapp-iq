# Stage 1: Build React frontend (optional fallback UI served by FastAPI at /)
FROM node:20-slim AS frontend-build
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Python FastAPI + ML + Multimodal Backend
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/tmp/hf_cache \
    TORCH_HOME=/tmp/torch_cache \
    XDG_CACHE_HOME=/tmp/cache \
    PORT=7860

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libgl1 \
    libglib2.0-0 \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Hugging Face Spaces requires non-root UID 1000
RUN useradd -m -u 1000 user

WORKDIR /app

# Install CPU PyTorch first so pip does not pull the ~2.5GB CUDA wheel
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir torch==2.5.1+cpu --index-url https://download.pytorch.org/whl/cpu

COPY backend/requirements-server.txt /app/backend/requirements-server.txt
RUN pip install --no-cache-dir -r /app/backend/requirements-server.txt

COPY --chown=user:user backend/ /app/backend/
COPY --chown=user:user --from=frontend-build /src/frontend/dist /app/frontend/dist

RUN mkdir -p /tmp/hf_cache /tmp/torch_cache /tmp/cache && chown -R user:user /tmp/hf_cache /tmp/torch_cache /tmp/cache

USER user
WORKDIR /app/backend

EXPOSE 7860

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
