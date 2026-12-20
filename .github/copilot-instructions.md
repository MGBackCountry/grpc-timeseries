# Copilot Instructions for `grpc-timeseries`

## Build, test, and run commands

- Install dependencies with `uv sync`.
- Regenerate protobuf/gRPC bindings after editing `protos/*.proto` with `make gen-protos` (only regenerates when `.proto` files changed, via a `.protos.stamp` file in the generated dir).
- Run the full test suite with `uv run pytest` (equivalently `make test`).
- Run the lightweight servicer tests with `make test-server` (`uv run pytest tests/test_server_integration.py`).
- Run the real gRPC client/server integration tests with `make test-grpc` (`uv run pytest tests/test_grpc_client_integration.py`).
- Run Redis store tests with `uv run pytest tests/test_redis_store.py`.
- Run a single test with `make test-one TEST=tests/test_server_integration.py::test_get_points_in_range_applies_limit` (or `uv run pytest <path>::<test_name>` directly).
- Start the server locally against a Dockerized Redis with `make dev` (runs `gen-protos` then starts a local Redis container and the server via `uv run`).
- Start the full stack (server only; Redis must already be reachable) with `docker compose up`, after setting `REDIS_HOST`/`REDIS_PORT`/`REDIS_USERNAME`/`REDIS_PASSWORD` in `.env`.
- Build the container image with `docker build -f docker/Dockerfile -t grpc-timeseries .` (or `make docker-build`).

There is no dedicated lint or type-check command configured in `pyproject.toml` or `Makefile`.

## High-level architecture

This repository is a small Python gRPC service backed by Redis, split into independent server and client packages (as of 5.0+; there is no unified CLI).

- `protos/timeseries.proto` defines the wire contract for the `TimeSeries` service (`SetEntry`, `GetEntry`, `UpdateEntry`, `DeleteEntry`, `QueryRange`, `GetVersion`).
- Generated protobuf/gRPC bindings live in `src/grpc_timeseries/generated/` (ignored by Git except `__init__.py`) and must be regenerated with `make gen-protos` after contract changes.
- `src/grpc_timeseries/server/` is the standalone server package: `app.py` owns `serve()`, gRPC server/health-service/reflection wiring, and signal handling (`SIGINT`/`SIGTERM`); `cli.py` builds its own argument parser (only `--version`, no client concerns); `__main__.py` always starts the server via `python -m grpc_timeseries.server`. The `grpc-timeseries-server` console script (defined in `pyproject.toml`) is the deployed entry point, and it's the only thing the Docker image runs.
- `serve()` registers the standard gRPC health-checking service and gRPC server reflection by default (`register_health_service`/`register_reflection_service` flags let tests/callers disable either). Reflection lets tools like `grpcurl` (and the `grpcurl` MCP server configured in `.mcp.json`) discover and call `timeseries.TimeSeries` RPCs on a running server without needing the `.proto` file locally.
- `src/grpc_timeseries/client/` is the standalone client package (`cli.py`, `__main__.py`) exposed via the `grpc-timeseries-client` console script. It only depends on the generated stubs and `__version__`, never on server or store code.
- `src/grpc_timeseries/service/timeseries_store.py` holds `TimeSeriesServicer` and the `TimeSeriesStore` protocol. Each RPC method translates a protobuf request into `TimeSeriesStore` calls and maps the result back into a protobuf reply, which is what lets tests inject `FakeRedisStore` in place of Redis.
- `src/grpc_timeseries/store/redis_time_series_store.py` implements `RedisTimeSeriesStore` plus `PointConflictError` and `RedisStoreDriftError`. `src/grpc_timeseries/redis_store.py` is a thin backward-compatible re-export shim over it — import from `store.redis_time_series_store` in new store code, but don't remove the shim.
- `RedisTimeSeriesStore` stores one logical time series per `(entity_id, stream)` pair using two Redis structures: a sorted set (`energy:ts:{entity_id}:{stream}`) for timestamp ordering and a hash (`energy:val:{entity_id}:{stream}`) for timestamp-to-value lookup. Range queries read ordered timestamps from the sorted set, then fetch values from the hash via `hmget`.
- Docker Compose runs only the gRPC server container; Redis is expected to be externally reachable (configured via `.env`), unlike the local-dev workflow in `README.md` which runs a throwaway Redis container directly with `docker run`.

## Key conventions

- Timestamp handling is always epoch milliseconds (`timestamp_ms`, `start_ms`, `end_ms`) internally; `EntryKey.timestamp_ms` is a protobuf `Timestamp` at the wire level and is converted to/from milliseconds at the servicer/client boundary (`_timestamp_to_milliseconds`/`_timestamp_from_milliseconds`). Range queries (`start_ms`/`end_ms`) are inclusive on both ends, and `limit = 0` (or negative) means no limit.
- A time series is keyed by the pair `(entity_id, stream)` everywhere: protobuf messages, Redis key layout, and tests. Do not collapse different streams for the same entity into one series.
- CRUD-style RPCs return status via protobuf payloads instead of gRPC status errors: `GetEntry` returns `found=False` for a missing point; `UpdateEntry`/`DeleteEntry` return `ok=False, message="not_found"`.
- `SetEntry` is idempotent only when a duplicate has the same value; a duplicate timestamp with a different value raises `PointConflictError` in the store, which the servicer translates to `ok=False, message="conflict"` without overwriting the stored point. Use `UpdateEntry` for intentional replacement.
- The Redis store must preserve its sorted-set/hash pair as one logical record. Its presence-check, idempotent-write, and delete paths compare both structures and raise `RedisStoreDriftError` on disagreement rather than silently repairing or ignoring drift.
- Tests never use a real Redis instance: `tests/support.py` provides `FakeRedisStore` (an in-memory dict keyed by `(entity_id, stream, timestamp_ms)`), used by `tests/conftest.py`'s `servicer` fixture and both the direct servicer tests and the real gRPC client/server tests. `tests/test_redis_store.py` covers `RedisTimeSeriesStore` behavior directly with mocks.
- pytest adds both `src` and `src/grpc_timeseries/generated` to `PYTHONPATH` (see `pyproject.toml`'s `[tool.pytest.ini_options]`), so tests can `import timeseries_pb2`-style generated modules directly. The Docker build additionally patches `src/grpc_timeseries/generated/timeseries_pb2_grpc.py` from `import timeseries_pb2` to a relative import before installing the package, since outside the dev `PYTHONPATH` trick the generated code must be imported as part of the `grpc_timeseries.generated` package.
- Client CLI datetimes (`--start`, `--end`, `--timestamp`) must be ISO 8601 with an explicit timezone (e.g. a trailing `Z`); the client converts them to UTC and then to protobuf `Timestamp`/milliseconds before sending the request.
