# Python ML inference microservice (Flask + scikit-learn). Build context: ./ml-service
# Internal service: only the PHP backend calls it over the Docker network.
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Pinned runtime dependencies first so this layer is cached between code changes.
COPY requirements.txt ./requirements.txt
RUN pip install -r requirements.txt

# Application code + trained model bundle (app.py, ml/, scouting/, models/).
COPY . .

# Run as a non-root user.
RUN useradd --create-home --uid 10001 appuser
USER appuser

EXPOSE 5000

HEALTHCHECK --interval=10s --timeout=3s --start-period=20s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:5000/health', timeout=2).status == 200 else 1)"

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--timeout", "60", "app:app"]
