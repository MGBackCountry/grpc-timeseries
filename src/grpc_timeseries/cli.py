"""Unified top-level CLI: dispatches between the server and the client.

This is the only module in the package allowed to depend on both
``grpc_timeseries.server`` and ``grpc_timeseries.client`` — it exists purely
to preserve the historical ``grpc-timeseries <module>`` / ``python -m
grpc_timeseries <module>`` interface where ``serve`` starts the server and
every other module runs a client command against a running server.
"""

import argparse
from collections.abc import Callable
from typing import Any

from .client.cli import CLIENT_MODULES, _parse_datetime
from .service.timeseries_store import APP_VERSION

OutFn = Callable[[str], Any]

ALL_MODULES = ("serve", *CLIENT_MODULES)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="grpc-timeseries")
    parser.add_argument("--version", action="store_true",
                        help="Show the version and exit")
    parser.add_argument("--server-address", default="localhost:50051",
                        help="Address of the gRPC server (client modules only)")
    parser.add_argument("--entity-id", dest="entity_id", default="entity-1234",
                        help="ID of the entity for get, set, update, or delete modules")
    parser.add_argument("--series-key", default="consumed_kwh",
                        help="Name of the time series for get, set, update, or delete modules")
    parser.add_argument("--timestamp", type=_parse_datetime,
                        default=_parse_datetime("2024-08-30T05:20:00Z"),
                        help="ISO 8601 datetime with timezone for get, set, update, or delete modules")
    parser.add_argument("module", choices=ALL_MODULES,
                        nargs="?", default="serve",
                        help="Module to run (serve, get, set, update, delete, query, version)")
    parser.add_argument("--point-value", type=float, help="Value for set or update module")
    parser.add_argument("--start", type=_parse_datetime,
                        help="ISO 8601 start datetime with timezone for query module")
    parser.add_argument("--end", type=_parse_datetime,
                        help="ISO 8601 end datetime with timezone for query module")
    parser.add_argument("--limit", type=int, default=0,
                        help="Limit number of results for query module (0 = no limit)")
    return parser


def main(argv: list[str] | None = None, out: OutFn = print) -> int:
    args = build_parser().parse_args(argv)

    if args.version:
        out(APP_VERSION)
        return 0

    if args.module == "serve":
        from .server.app import serve

        return serve(args=argparse.Namespace(version=False), out=out)

    from .client.cli import _run_client_module

    return _run_client_module(args, out=out)


__all__ = ["ALL_MODULES", "build_parser", "main"]
