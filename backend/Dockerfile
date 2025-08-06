# Multi-stage Dockerfile for FastAPI backend with FastUI and enhanced security
FROM python:3.11-slim as base

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DEBIAN_FRONTEND=noninteractive

# Install system dependencies and security tools
RUN apt-get update && apt-get install -y \
    curl \
    wget \
    gcc \
    g++ \
    libpq-dev \
    libmagic1 \
    libxml2-dev \
    libxslt1-dev \
    zlib1g-dev \
    libjpeg-dev \
    libpng-dev \
    libfreetype6-dev \
    libffi-dev \
    libssl-dev \
    git \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean \
    && apt-get autoremove -y

# Create app user for security
RUN groupadd -r appuser && useradd -r -g appuser appuser

# Set work directory
WORKDIR /app

# Install Python dependencies with security verification
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip setuptools wheel \
    && pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir gunicorn uvicorn[standard] \
    && pip install --no-cache-dir prometheus-client

# Development stage
FROM base as development

# Install development dependencies
RUN pip install --no-cache-dir watchdog pytest pytest-asyncio httpx black isort flake8

# Copy application code
COPY . .

# Create necessary directories with proper permissions
RUN mkdir -p .cache logs uploads temp \
    && chown -R appuser:appuser .cache logs uploads temp \
    && chmod 755 .cache logs uploads temp

# Switch to non-root user
USER appuser

# Expose ports
EXPOSE 8000 9090

# Enhanced development health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=45s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Development command with auto-reload
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]

# Production stage
FROM base as production

# Copy application code
COPY . .

# Create directories and set secure permissions
RUN mkdir -p .cache logs uploads temp \
    && chown -R appuser:appuser /app \
    && chmod -R 755 /app \
    && chmod 700 .cache logs uploads temp

# Switch to non-root user
USER appuser

# Expose ports
EXPOSE 8000 9090

# Enhanced production health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Production command with enhanced configuration
CMD ["gunicorn", "app.main:app", \
     "-w", "4", \
     "-k", "uvicorn.workers.UvicornWorker", \
     "--bind", "0.0.0.0:8000", \
     "--access-logfile", "-", \
     "--error-logfile", "-", \
     "--log-level", "info", \
     "--timeout", "120", \
     "--keep-alive", "2", \
     "--max-requests", "1000", \
     "--max-requests-jitter", "100", \
     "--preload"]