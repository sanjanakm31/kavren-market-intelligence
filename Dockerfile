FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential curl \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 10001 kavren \
    && useradd --system --uid 10001 --gid kavren --home-dir /app kavren

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt
COPY --chown=kavren:kavren . .
RUN chmod +x scripts/start.sh

USER kavren
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=90s --retries=3 CMD curl -fsS http://127.0.0.1:8000/health/ready || exit 1
CMD ["./scripts/start.sh"]
