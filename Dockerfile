# Multi-stage production Dockerfile for Telecom CVM Churn & NBA Microservice

FROM python:3.11-slim AS builder

WORKDIR /build

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements-serving.txt .
RUN pip install --no-cache-dir --upgrade pip setuptools wheel \
    && pip install --no-cache-dir -r requirements-serving.txt


FROM python:3.11-slim AS runtime

# LightGBM requires OpenMP runtime on slim Debian images
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --shell /bin/bash cvmuser

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY --chown=cvmuser:cvmuser configs/ configs/
COPY --chown=cvmuser:cvmuser src/ src/
COPY --chown=cvmuser:cvmuser app/ app/
COPY --chown=cvmuser:cvmuser models/ models/
COPY --chown=cvmuser:cvmuser benchmarks/ benchmarks/
COPY --chown=cvmuser:cvmuser data/processed/test_features.parquet data/processed/test_features.parquet
COPY --chown=cvmuser:cvmuser setup.py .

RUN pip install --no-cache-dir --no-deps -e .

USER cvmuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
