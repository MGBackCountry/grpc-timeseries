"""Dedicated entrypoint: ``python -m grpc_timeseries.server``.

Running this module always starts the gRPC server; it never dispatches to
client commands (unlike the unified ``grpc_timeseries`` CLI).
"""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
