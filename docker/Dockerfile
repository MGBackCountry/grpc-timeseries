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
# Distroless: no shell, no package manager, no coreutils - only glibc, libstdc++,
# libssl/libcrypto and zlib/zstd (which grpcio/cryptography's compiled extensions need).
# This means `docker exec -ti <container> bash` (or any other shell) cannot succeed,
# because there is no shell binary anywhere in the image to exec.
# Already runs as the built-in "nonroot" (uid/gid 65532) user by default.
FROM gcr.io/distroless/cc-debian13:nonroot AS runtime

WORKDIR /app

# Copy the CPython interpreter and standard library from the builder's base image.
# The distroless base only provides shared libraries, not Python itself, and the venv's
# entry-point scripts/symlinks resolve to these exact absolute paths.
COPY --from=builder /usr/local/bin/python3.15 /usr/local/bin/python3.15
COPY --from=builder /usr/local/bin/python3 /usr/local/bin/python3
COPY --from=builder /usr/local/bin/python /usr/local/bin/python
COPY --from=builder /usr/local/lib/libpython3.15.so.1.0 /usr/local/lib/libpython3.15.so.1.0
COPY --from=builder /usr/local/lib/libpython3.15.so /usr/local/lib/libpython3.15.so
COPY --from=builder /usr/local/lib/libpython3.so /usr/local/lib/libpython3.so
COPY --from=builder /usr/local/lib/python3.15 /usr/local/lib/python3.15

# Copy installed application and dependencies (includes bundled config/)
COPY --from=builder --chown=65532:65532 /app/.venv /app/.venv

# Activate virtual environment
ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONUNBUFFERED=1

# Start gRPC server
CMD ["grpc-timeseries-server"]
