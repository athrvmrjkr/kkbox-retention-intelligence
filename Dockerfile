# Multi-stage production Dockerfile for Telecom CVM Churn & NBA Microservice

FROM python:3.11-slim AS builder

WORKDIR /build

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip wheel --no-cache-dir --no-deps --wheel-dir /build/wheels -r requirements.txt


FROM python:3.11-slim AS runtime

# LightGBM requires OpenMP runtime on slim Debian images
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --shell /bin/bash cvmuser

WORKDIR /app

COPY --from=builder /build/wheels /wheels
RUN pip install --no-cache-dir /wheels/* && rm -rf /wheels

COPY --chown=cvmuser:cvmuser configs/ configs/
COPY --chown=cvmuser:cvmuser src/ src/
COPY --chown=cvmuser:cvmuser app/ app/
COPY --chown=cvmuser:cvmuser models/ models/
COPY --chown=cvmuser:cvmuser data/processed/ data/processed/
COPY --chown=cvmuser:cvmuser setup.py .

RUN pip install --no-cache-dir --no-deps -e .

USER cvmuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
