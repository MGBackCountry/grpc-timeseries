# Plan: Connect grpc-timeseries to the Redis container on `gmds1525:6379`

## Goal

Point the `grpc-timeseries` gRPC server at an existing Redis instance that
runs in Docker on a separate host (`gmds1525`), reachable at
`gmds1525:6379`, instead of the local `redis` service started by
`compose.yml`.

## Current state (why changes are needed)

- `src/grpc_timeseries/config.py` reads `REDIS_HOST` (default `127.0.0.1`)
  and `REDIS_PORT` (default `16379`) from the environment.
- `compose.yml` runs its own `redis` service and injects
  `REDIS_HOST=redis` / `REDIS_PORT=6379` into the `grpc-timeseries`
  container, so the app currently always talks to the Redis container
  defined in this repo's compose file.
- `RedisTimeSeriesStore.__init__` (`src/grpc_timeseries/store/redis_time_series_store.py`)
  builds the client with `redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)`
  — no TLS/auth options are wired up today.

## Steps

1. **Stop running a local Redis container for this use case.**
   - In `compose.yml`, remove (or comment out) the `redis` service and the
     `depends_on: redis` block under `grpc-timeseries`, since Redis now
     lives on `gmds1525`, not in this compose project.
   - Keep `docker/Dockerfile.redis` only if it's still used elsewhere
     (e.g. local dev without remote access); otherwise it becomes unused
     for this flow.

2. **Point configuration at the remote host.**
   - Update `compose.yml`'s `grpc-timeseries.environment` to:
     ```yaml
     environment:
       - REDIS_HOST=gmds1525
       - REDIS_PORT=6379
     ```
   - For local (non-compose) runs, update `.env` (or export directly):
     ```
     REDIS_HOST=gmds1525
     REDIS_PORT=6379
     ```
   - No code change is required in `config.py` itself since it already
     reads these two variables from the environment.

3. **Verify network reachability from the gRPC container/host to `gmds1525:6379`.**
   - `gmds1525` must resolve via DNS or `/etc/hosts`; if it's only a Docker
     Compose/Swarm service name on another stack, add an explicit host
     entry (`extra_hosts: ["gmds1525:<ip>"]`) in `compose.yml` or configure
     DNS so the container can resolve it.
   - Confirm the Redis host's firewall/security group allows inbound
     connections on port 6379 from this service's host.
   - Quick manual check: `redis-cli -h gmds1525 -p 6379 ping` from the
     machine/container that will run `grpc-timeseries`.

4. **Auth (confirmed required).** ✅ Done
   - The remote Redis on `gmds1525:6379` rejects unauthenticated clients
     (`HELLO must be called with the client already authenticated`), so
     this step is required, not optional.
   - Added `REDIS_USERNAME` / `REDIS_PASSWORD` to `config.py`, both
     optional (default `None`), and passed them through to
     `redis.Redis(host=..., port=..., username=..., password=...,
     decode_responses=True)` in `RedisTimeSeriesStore.__init__`.
   - `compose.yml` now passes `REDIS_USERNAME`/`REDIS_PASSWORD` through to
     the container via `${REDIS_USERNAME:-}` / `${REDIS_PASSWORD:-}`, read
     from a local `.env` file (gitignored) that holds the real
     credentials — never commit real secrets to `compose.yml` or the repo.
   - TLS was not required by this instance; skipped for now. Revisit if
     `gmds1525` later enforces TLS.

5. **Update documentation.**
   - Update `README.md`'s "Local development" section to describe running
     against the remote Redis on `gmds1525:6379` (no local `redis`
     service needed) alongside the existing local-Docker-Redis workflow.
   - Document the new/changed environment variables (`REDIS_HOST`,
     `REDIS_PORT`, and any auth/TLS variables added in step 4).

6. **Validate end-to-end.**
   - Run `uv sync`, `make gen-protos`.
   - Run `uv run pytest tests/test_redis_store.py` — these tests use a
     real Redis the way they're currently configured, so confirm they're
     either pointed at `gmds1525:6379` via env vars or still runnable
     against a local instance when `gmds1525` isn't reachable from CI.
   - Start the server with `REDIS_HOST=gmds1525 REDIS_PORT=6379 uv run
     grpc-timeseries serve` and confirm a `SetEntry`/`GetEntry` round trip
     succeeds against the remote Redis.
   - If using Compose, run `docker compose up grpc-timeseries` (without
     the local `redis` service) and verify the container logs show a
     successful start and successful Redis operations.

## Summary of files to touch

| File | Change |
| --- | --- |
| `compose.yml` | Remove local `redis` service/dependency; set `REDIS_HOST=gmds1525`, `REDIS_PORT=6379` for `grpc-timeseries` |
| `.env` | Set `REDIS_HOST=gmds1525`, `REDIS_PORT=6379` for local runs |
| `src/grpc_timeseries/config.py` | Only if auth/TLS is required: add `REDIS_PASSWORD`/TLS env vars |
| `src/grpc_timeseries/store/redis_time_series_store.py` | Only if auth/TLS is required: pass new options to `redis.Redis(...)` |
| `README.md` | Document connecting to the remote Redis host instead of the bundled compose service |
