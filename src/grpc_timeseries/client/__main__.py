"""Dedicated entrypoint: ``python -m grpc_timeseries.client``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
