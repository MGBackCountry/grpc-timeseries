# =========================
# 1) BUILD STAGE
# =========================
FROM python:3.15-slim AS builder

WORKDIR /app

# System tools
RUN apt update && apt install -y --no-install-recommends \
    make \
    && rm -rf /var/lib/apt/lists/*

# Install uv
RUN pip install --no-cache-dir uv

# Copy dependency metadata first (best cache reuse)
COPY pyproject.toml /app/
COPY README.md /app/

# Install dependencies only (skip building/installing this project, since
# src/ isn't copied yet). This repository does not commit a uv.lock file.
RUN uv sync --no-install-project

COPY Makefile /app/
COPY protos/ /app/protos/
COPY --exclude=src/generated src/ /app/src/

# Create generated package directory (force regeneration, ignore any stray stamp)
RUN mkdir -p /app/src/grpc_timeseries/generated \
    && touch /app/src/grpc_timeseries/generated/__init__.py \
    && rm -f /app/src/grpc_timeseries/generated/.protos.stamp

# Generate gRPC code
# This layer is only invalidated if:
# - Makefile changes
# - protos/ changes
RUN make gen-protos

# Fix relative imports in generated files
RUN sed -i 's/^import timeseries_pb2 as timeseries__pb2$/from . import timeseries_pb2 as timeseries__pb2/' /app/src/grpc_timeseries/generated/timeseries_pb2_grpc.py

# Install package into system Python
RUN uv pip install --system .

# =========================
# 2) RUNTIME STAGE
# =========================
FROM python:3.15-slim AS runtime

WORKDIR /app

# Copy installed Python environment from builder
COPY --from=builder /usr/local /usr/local

# Set Python to run in unbuffered mode for better logging
ENV PYTHONUNBUFFERED=1

# Run the dedicated server-only entrypoint (never imports client CLI code)
CMD ["grpc-timeseries-server"]
