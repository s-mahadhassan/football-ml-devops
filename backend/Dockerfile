# Flask API image. Build context: ./backend (see compose.yaml)
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install pinned runtime dependencies first so this layer is cached between code changes.
COPY requirements.txt backend/requirements.txt
RUN pip install -r backend/requirements.txt

# Application code + the trained model bundle (backend/ml, backend/models, backend/app.py).
COPY . backend/

# Run as a non-root user.
RUN useradd --create-home --uid 10001 appuser
USER appuser

EXPOSE 5000

# Docker marks the container healthy only after the model has loaded and /health answers.
HEALTHCHECK --interval=10s --timeout=3s --start-period=20s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:5000/health', timeout=2).status == 200 else 1)"

# Production WSGI server instead of Flask's development server.
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--timeout", "60", "backend.app:app"]
