"""Server package for the TimeSeries gRPC service.

Public API is re-exported from :mod:`grpc_timeseries.server.app` and
:mod:`grpc_timeseries.server.cli` for backward compatibility (for example
``from grpc_timeseries import server; server.serve(...)``).
"""

from . import app
from .app import (
    APP_VERSION,
    TimeSeriesServicer,
    Timestamp,
    _install_signal_handlers,
    serve,
)
from .cli import build_parser, main
