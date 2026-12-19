"""Server package for the TimeSeries gRPC service.

Public API is re-exported from :mod:`grpc_timeseries.server.app` and
:mod:`grpc_timeseries.server.cli` for backward compatibility (for example
``from grpc_timeseries import server; server.serve(...)``).
"""

from . import app
from .app import (
    APP_VERSION,
    DEFAULT_MAX_WORKERS,
    DEFAULT_SHUTDOWN_GRACE_SECONDS,
    OutFn,
    Point,
    PointConflictError,
    RedisStoreDriftError,
    RedisTimeSeriesStore,
    TimeSeriesServicer,
    TimeSeriesStore,
    Timestamp,
    __version__,
    _default_grpc_server_factory,
    _install_signal_handlers,
    _mark_health_not_serving,
    _register_health_service,
    _register_reflection_service,
    empty_pb2,
    grpc,
    serve,
    timeseries_pb2,
    timeseries_pb2_grpc,
)
from .cli import build_parser, main

__all__ = [
    "APP_VERSION",
    "DEFAULT_MAX_WORKERS",
    "DEFAULT_SHUTDOWN_GRACE_SECONDS",
    "OutFn",
    "Point",
    "PointConflictError",
    "RedisStoreDriftError",
    "RedisTimeSeriesStore",
    "TimeSeriesServicer",
    "TimeSeriesStore",
    "Timestamp",
    "__version__",
    "_default_grpc_server_factory",
    "_install_signal_handlers",
    "_mark_health_not_serving",
    "_register_health_service",
    "_register_reflection_service",
    "app",
    "build_parser",
    "empty_pb2",
    "grpc",
    "main",
    "serve",
    "timeseries_pb2",
    "timeseries_pb2_grpc",
]
