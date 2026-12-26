# grpc-timeseries

Small Python gRPC service for storing and querying energy time-series data in Redis.

## What's New in 5.1.0

**Version 5.1.0** removes the legacy unified CLI in favor of the dedicated server/client entrypoints:

- 🧹 **Removed the obsolete unified `grpc_timeseries` CLI** - `uv run python -m grpc_timeseries ...` and its `cli.py`/`__main__.py` are gone; use `grpc-timeseries-server` and `grpc-timeseries-client` instead

**Version 5.0.0** split the service into dedicated server and client packages:

- 🏗️ **Server/client split** - Server and client implementations now live in separate packages (`grpc_timeseries.server` and `grpc_timeseries.client`) with their own entrypoints, `grpc-timeseries-server` and `grpc-timeseries-client`
- 🔌 **Decoupled client from server store** - The client no longer imports server-side storage code

**⚠️ Breaking Changes:**
- The unified `grpc-timeseries`/`python -m grpc_timeseries` CLI no longer exists. Use `grpc-timeseries-server` (or `python -m grpc_timeseries.server`) and `grpc-timeseries-client` (or `python -m grpc_timeseries.client`) instead.
- The Redis database is now set on a new dedicated server configuration. If you're running 3.x with inline Redis configuration, you'll need to update your environment variables and potentially your Redis instance setup.

Each data point is identified by:

- `entity_id`
- `stream`
- `EntryKey.timestamp_ms` (a protobuf `Timestamp`)

Examples of streams are `consumed_kwh`, `produced_kwh`, `power`, or `voltage`.

## What the service does

The service exposes a `TimeSeries` gRPC API with CRUD-style operations for single points plus a range query:

- `SetEntry` stores or overwrites one point
- `GetEntry` fetches one point by exact key
- `UpdateEntry` updates an existing point and returns `not_found` if it does not exist
- `DeleteEntry` removes an existing point and returns `not_found` if it does not exist
- `QueryRange` returns points for one `(entity_id, stream)` series between two timestamps
- `GetVersion` returns the application version

The API contract is defined in `protos/timeseries.proto`.

## Data model

A time series is always scoped to the pair `(entity_id, stream)`. Different streams for the same meter are stored separately.

- `EntryKey.timestamp_ms` accepts a protobuf `Timestamp` date-time (for example, `2024-01-15T10:30:00Z`) and the server converts it to **epoch milliseconds** for storage
- The protobuf `start_ms` and `end_ms` fields use **epoch milliseconds**; the CLI converts
  ISO 8601 `--start` and `--end` values to milliseconds before sending the request
- `start_ms` and `end_ms` are **inclusive**
- `limit = 0` means no limit
- Negative limits are currently treated the same as no limit

Single-record read/update/delete operations report status in the protobuf response payload instead of using gRPC status codes for missing records:

- `GetEntry` returns `found=false` when the point is missing
- `UpdateEntry` and `DeleteEntry` return `ok=false` with `message="not_found"` when the point is missing

## Redis storage layout

`RedisTimeSeriesStore` stores each logical series in two Redis structures:

1. A **sorted set** for timestamp ordering
2. A **hash** for timestamp-to-value lookup

For a `(entity_id, stream)` pair:

- sorted set key: `energy:ts:{entity_id}:{stream}`
- hash key: `energy:val:{entity_id}:{stream}`

Range queries read timestamps from the sorted set and then fetch matching values from the hash. The store also checks for drift between those two Redis structures and raises an error if they disagree about whether a point exists.

## Project structure

| Path | Purpose |
| --- | --- |
| `protos/timeseries.proto` | gRPC and protobuf contract |
| `src/grpc_timeseries/server/` | gRPC servicer, server startup, and server CLI |
| `src/grpc_timeseries/client/` | gRPC client and client CLI |
| `src/grpc_timeseries/store/redis_time_series_store.py` | Redis-backed time-series storage |
| `src/grpc_timeseries/generated/` | generated protobuf/gRPC bindings |
| `tests/test_server_integration.py` | fast servicer tests using a fake store |
| `tests/test_grpc_client_integration.py` | real gRPC client/server integration tests |
| `tests/test_redis_store.py` | focused Redis store behavior tests |
| `.mcp.json` | workspace MCP server config (`grpcurl` introspection, see [Inspecting the running server with grpcurl](#inspecting-the-running-server-with-grpcurl)) |

## Local development

### Install the package and run it with Redis in Docker

**Prerequisite:** the server defaults to connecting to Redis at `127.0.0.1:16379`, so this
workflow only works once a local Redis container publishing port `16379:6379` is running.
Start it before running the server, and keep it running for as long as you use this workflow.

```bash
uv sync
make gen-protos
docker run -d --name grpc-timeseries-redis -p 127.0.0.1:16379:6379 redis:8
uv run grpc-timeseries-server
```

`uv sync` installs the project into its virtual environment and makes the
`grpc-timeseries-server` command available through `uv run`. `make gen-protos` creates
the protobuf bindings needed by the service. The Docker command starts a
standalone Redis container; the Python gRPC server runs locally and connects
to its published host port `16379` by default. Ensure any existing `REDIS_HOST`,
`REDIS_PORT`, `REDIS_USERNAME`, and `REDIS_PASSWORD` environment variables
match this local instance. The server listens on gRPC port `50051`.
This container has no persistent volume; remove it with
`docker rm -f grpc-timeseries-redis` when finished.

### Run both Redis and the gRPC server in Docker

The workflow above runs the gRPC server locally with `uv run` and only Redis in
Docker. To run the server itself from `docker/Dockerfile` as well, put both
containers on a shared Docker network so the server can reach Redis by
container name:

```bash
docker build -f docker/Dockerfile -t grpc-timeseries .
docker network create grpc-timeseries-net
docker run -d --name grpc-timeseries-redis \
  --network grpc-timeseries-net \
  redis:8
docker run -d --name grpc-timeseries \
  --network grpc-timeseries-net \
  -e REDIS_HOST=grpc-timeseries-redis \
  -e REDIS_PORT=6379 \
  -p 50051:50051 \
  grpc-timeseries
```

`REDIS_PORT` is `6379` here (Redis's port inside the container network), not
the host-mapped `16379` used in the local-dev workflow above, since both
containers communicate over `grpc-timeseries-net` rather than through
published host ports. Remove both containers and the network with
`docker rm -f grpc-timeseries grpc-timeseries-redis && docker network rm grpc-timeseries-net`
when finished. Alternatively, use `docker compose up` (see
[Docker](#docker) below), which wires this up automatically.

### Connect to a remote Redis instance (4.0.0+)

To connect to a Redis instance running on a remote server (such as a Synology NAS or cloud Redis), set the environment variables in a `.env` file and pass them through `docker compose`:

```bash
# .env
REDIS_HOST=gmds1525.local
REDIS_PORT=6379
REDIS_USERNAME=default
REDIS_PASSWORD=your-secure-password
```

Then start the services:

```bash
docker compose up
```

The `.env` file is automatically loaded by Docker Compose and passed to the gRPC server container. See `docs/connect-remote-redis-gmds1525.md` for detailed setup instructions.

### Dedicated server and client entrypoints

The server and client implementations live in separate packages
(`grpc_timeseries.server` and `grpc_timeseries.client`), each with its own CLI.
Single-entry commands accept `--timestamp`, and range queries accept `--start`
and `--end`, as ISO 8601 datetimes with a timezone.

```bash
# Server only (never imports client code)
uv run grpc-timeseries-server
uv run python -m grpc_timeseries.server
```

#### Get a single entry
```bash
uv run grpc-timeseries-client get --entity-id entity-1234 --series-key consumed_kwh --timestamp 2024-08-30T05:20:00Z
```

#### Set a new entry
```bash
uv run grpc-timeseries-client set --entity-id entity-1234 --series-key consumed_kwh --timestamp 2024-08-30T05:20:00Z --point-value 12.5
```

#### Update an existing entry
```bash
uv run grpc-timeseries-client update --entity-id entity-1234 --series-key consumed_kwh --timestamp 2024-08-30T05:20:00Z --point-value 18.75
```

#### Delete an entry
```bash
uv run grpc-timeseries-client delete --entity-id entity-1234 --series-key consumed_kwh --timestamp 2024-08-30T05:20:00Z
```

#### Query a range of entries
```bash
uv run grpc-timeseries-client query --entity-id entity-1234 --series-key consumed_kwh --start 2024-08-30T05:20:00Z --end 2024-08-31T05:20:00Z --limit 10
```

#### Get client version
```bash
uv run grpc-timeseries-client version
```

Or with the module entrypoint:

```bash
uv run python -m grpc_timeseries.client version
```

`scripts/local_client.py` is a compatibility wrapper that executes the installed
`grpc-timeseries-client` CLI in the running `grpc-timeseries` Compose container. It does not
require generated protobuf bindings on the host:

```bash
docker compose up -d
uv run scripts/local_client.py version
```

The server reads these environment variables:

- `REDIS_HOST` (default: `127.0.0.1`; Compose sets this to point at the Redis
  instance the server should use, e.g. a remote host such as `gmds1525.local`)
- `REDIS_PORT` (default: `16379`; Compose sets this to `6379` for the
  containerized/remote server)
- `REDIS_USERNAME` (optional; set this if the Redis instance enforces ACL
  authentication; **(new in 4.0.0)**)
- `REDIS_PASSWORD` (optional; set this if the Redis instance requires a
  password, e.g. `HELLO must be called with the client already
  authenticated` errors indicate this is required; **(new in 4.0.0)**)
- `GRPC_HOST` (default: `[::]`; the address the gRPC server binds to)
- `GRPC_PORT` (default: `50051`)
- `LOG_LEVEL` (default: `INFO`; controls the verbosity of the server's log
  output)

The shutdown grace period (how long in-flight RPCs get to finish after a
`SIGINT`/`SIGTERM` before the server force-closes) is configured via
`grpc.shutdown.grace.seconds` in `config/application.yml` (default: `5`
seconds), not an environment variable.

On `SIGINT`/`SIGTERM` the server stops accepting new RPCs, marks the gRPC
health service (`grpc.health.v1.Health`) as `NOT_SERVING`, and waits up to
the configured grace period for in-flight requests to finish before exiting.

### Inspecting the running server with grpcurl

`serve()` registers standard [gRPC server
reflection](https://github.com/grpc/grpc/blob/master/doc/server-reflection.md)
by default (alongside the health service), so tools like
[`grpcurl`](https://github.com/fullstorydev/grpcurl) can list, describe, and
invoke RPCs on a running server without needing `protos/timeseries.proto`
locally. Pass `register_reflection_service=False` to `serve()` to disable it
(for example in tests that don't care about introspection).

```bash
grpcurl -plaintext localhost:50051 list
grpcurl -plaintext localhost:50051 describe timeseries.TimeSeries
grpcurl -plaintext -d '{}' localhost:50051 timeseries.TimeSeries/GetVersion
```

#### Using it from Copilot via MCP

This repository's `.mcp.json` registers a workspace-scoped
[`mcp-grpcurl`](https://github.com/wricardo/mcp-grpcurl) MCP server (name
`grpcurl`) pointed at `localhost:50051`, the default `GRPC_PORT`. It exposes
`list`, `describe`, and `invoke` tools backed by the same reflection API as
the `grpcurl` commands above, so Copilot can introspect and call this
service's RPCs directly during a session (run the server first, e.g. via
`make dev` or `docker compose up`).

To make the `mcp-grpcurl` binary available:

1. Install [`grpcurl`](https://github.com/fullstorydev/grpcurl) and a Go
   toolchain.
2. Build `mcp-grpcurl` from source. Its `go.mod` has a `replace` directive, so
   `go install github.com/wricardo/mcp-grpcurl@latest` fails with `... must
   not contain directives that would cause it to be interpreted
   differently...`; clone and build it as the main module instead:

   ```bash
   git clone https://github.com/wricardo/mcp-grpcurl.git /tmp/mcp-grpcurl
   cd /tmp/mcp-grpcurl
   go build -o "$(go env GOPATH)/bin/mcp-grpcurl" .
   ```
3. Make sure `$(go env GOPATH)/bin` (typically `~/go/bin`) is on your `PATH`,
   since `.mcp.json` references the binary as plain `mcp-grpcurl` rather than
   a machine-specific absolute path.
4. Verify it's picked up with `copilot mcp list` / `copilot mcp get grpcurl`.

### Regenerate protobuf bindings

After editing `protos/*.proto`, regenerate the Python bindings:

```bash
make gen-protos
```

Generated code is written to `src/grpc_timeseries/generated/`.

## Testing

Run the full suite:

```bash
uv run pytest
```

Useful targeted commands:

```bash
make test-server
make test-grpc
make test-one TEST=tests/test_server_integration.py::test_query_range_applies_limit
```

## Docker

Compose starts only the gRPC server, not Redis. Configure a reachable Redis
instance as described in [Connect to a remote Redis instance](#connect-to-a-remote-redis-instance-400)
before starting it
before starting it:

```bash
docker compose up
```

The standalone local Redis container described above is bound to the host's
loopback interface; it is not reachable through `localhost` inside the gRPC
container.

Build the Python service image:

```bash
docker build -f docker/Dockerfile -t grpc-timeseries .
```

## Notes on tests

The test suite does not depend on a real Redis instance. The servicer and gRPC integration tests use an in-memory fake store for fast, isolated coverage, while `tests/test_redis_store.py` covers the Redis-backed store behavior directly with mocks.
