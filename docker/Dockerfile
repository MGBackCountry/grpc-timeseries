# =========================
# 1) BUILD STAGE
# =========================
FROM python:3.15-slim AS builder

WORKDIR /app

# System tools
RUN apt-get update && apt-get install -y --no-install-recommends \
    make \
    && rm -rf /var/lib/apt/lists/*

# Install a pinned version of uv
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /uvx /bin/

# Configure Python environment
ENV UV_PROJECT_ENVIRONMENT=/app/.venv
ENV UV_PYTHON_DOWNLOADS=never
ENV PATH="/app/.venv/bin:$PATH"

# Copy dependency metadata first
COPY pyproject.toml uv.lock README.md ./

# Install dependencies from uv.lock
# Do not install the project yet because src/ is not available
RUN uv sync \
    --locked \
    --no-install-project \
    --no-editable \
    --no-dev

# Copy application and build files
COPY Makefile ./
COPY protos/ ./protos/
COPY config/ /app/.venv/lib/python3.15/config/
COPY --exclude=src/generated src/ ./src/

# Prepare generated protobuf package
RUN mkdir -p /app/src/grpc_timeseries/generated \
    && touch /app/src/grpc_timeseries/generated/__init__.py \
    && rm -f /app/src/grpc_timeseries/generated/.protos.stamp

# Generate protobuf and gRPC Python code
RUN make gen-protos

# Install the application into the existing environment
RUN uv sync \
    --locked \
    --no-editable \
    --no-dev


# =========================
# 2) RUNTIME STAGE
# =========================
FROM python:3.15-slim AS runtime

WORKDIR /app

# Create an unprivileged, non-login system user to run the server
RUN useradd --system --no-create-home --shell /usr/sbin/nologin grpc

# Copy installed application and dependencies (includes bundled config/)
COPY --from=builder --chown=grpc:grpc /app/.venv /app/.venv

# Activate virtual environment
ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONUNBUFFERED=1

# Run as the unprivileged user
USER grpc

# Start gRPC server
CMD ["grpc-timeseries-server"]
