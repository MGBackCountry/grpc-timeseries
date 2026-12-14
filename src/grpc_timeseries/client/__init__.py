"""Client package for the TimeSeries gRPC service.

Public API is re-exported from :mod:`grpc_timeseries.client.cli` for
convenience (``from grpc_timeseries.client import build_parser`` etc.).
"""

from .cli import (
    APP_VERSION,
    CLIENT_MODULES,
    _build_entry,
    _client_build_entry,
    _run_client_module,
    build_parser,
    main,
)

__all__ = [
    "APP_VERSION",
    "CLIENT_MODULES",
    "_build_entry",
    "_client_build_entry",
    "_run_client_module",
    "build_parser",
    "main",
]
