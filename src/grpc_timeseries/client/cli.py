"""gRPC client CLI for the TimeSeries service.

This module owns everything needed to talk to a running TimeSeries gRPC
server from the command line (get/set/update/delete/query/version). It has
no knowledge of the server implementation; it only depends on the generated
stubs and the shared ``APP_VERSION`` constant.
"""

import argparse
import sys
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import grpc
from google.protobuf import empty_pb2
from google.protobuf.timestamp_pb2 import Timestamp

from .delete import run_delete_module
from .get import run_get_module
from .query import run_query_module
from .set import run_set_module
from .update import run_update_module
from .. import __version__
from ..generated import timeseries_pb2, timeseries_pb2_grpc

APP_VERSION = __version__

NETHERLANDS_TZ = ZoneInfo("Europe/Amsterdam")

CLIENT_MODULES = ("get", "set", "update", "delete", "query", "version")


def _timestamp_to_milliseconds(timestamp: Timestamp) -> int:
    return timestamp.seconds * 1_000 + timestamp.nanos // 1_000_000


def _timestamp_from_milliseconds(timestamp_ms: int) -> Timestamp:
    seconds, milliseconds = divmod(timestamp_ms, 1_000)
    protobuf_timestamp = Timestamp()
    protobuf_timestamp.seconds = seconds
    protobuf_timestamp.nanos = milliseconds * 1_000_000
    return protobuf_timestamp


def _parse_datetime(value: str) -> datetime:
    normalized_value = f"{value[:-1]}+00:00" if value.endswith("Z") else value
    try:
        timestamp = datetime.fromisoformat(normalized_value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            "must be an ISO 8601 datetime such as 2024-01-15T10:30:00Z"
        ) from exc
    if timestamp.tzinfo is None:
        raise argparse.ArgumentTypeError("must include a timezone, such as Z")
    return timestamp.astimezone(UTC)


def _timestamp_from_datetime(timestamp: datetime) -> Timestamp:
    protobuf_timestamp = Timestamp()
    protobuf_timestamp.FromDatetime(timestamp)
    return protobuf_timestamp


def _format_timestamp(timestamp: Timestamp) -> str:
    return timestamp.ToDatetime(tzinfo=UTC).isoformat().replace("+00:00", "Z")


def _format_timestamp_ms(timestamp_ms: int) -> str:
    return datetime.fromtimestamp(timestamp_ms / 1_000, tz=UTC).astimezone(NETHERLANDS_TZ).strftime(
        "%Y-%m-%d %H:%M:%S %Z"
    )


def _build_entry(entity_id: str, stream: str, timestamp_ms: int, value: float) -> timeseries_pb2.Entry:
    return timeseries_pb2.Entry(
        key=timeseries_pb2.EntryKey(
            entity_id=entity_id,
            stream=stream,
            timestamp_ms=_timestamp_from_milliseconds(timestamp_ms),
        ),
        value=value,
    )


def _client_build_entry(args: argparse.Namespace) -> timeseries_pb2.Entry:
    return timeseries_pb2.Entry(
        key=timeseries_pb2.EntryKey(
            entity_id=args.entity_id,
            stream=args.series_key,
            timestamp_ms=_timestamp_from_datetime(args.timestamp),
        ),
        value=args.point_value,
    )


def _run_client_module(
        args: argparse.Namespace,
        out=print,
        err=lambda text: print(text, file=sys.stderr),
) -> int:
    try:
        with grpc.insecure_channel(args.server_address) as channel:
            grpc.channel_ready_future(channel).result(timeout=5)
            client = timeseries_pb2_grpc.TimeSeriesStub(channel)

            match args.module:
                case "get":
                    return run_get_module(client, args,
                                          timestamp_from_datetime=_timestamp_from_datetime,
                                          format_timestamp=_format_timestamp, out=out)
                case "set":
                    return run_set_module(client, args,
                                          client_build_entry=_client_build_entry,
                                          out=out, err=err)
                case "update":
                    return run_update_module(client, args,
                                             client_build_entry=_client_build_entry,
                                             out=out, err=err)
                case "delete":
                    return run_delete_module(client, args,
                                             timestamp_from_datetime=_timestamp_from_datetime,
                                             out=out)
                case "query":
                    return run_query_module(client, args,
                                            timestamp_from_datetime=_timestamp_from_datetime,
                                            timestamp_to_milliseconds=_timestamp_to_milliseconds,
                                            format_timestamp_ms=_format_timestamp_ms,
                                            out=out, err=err)
                case "version":
                    version_reply = client.GetVersion(empty_pb2.Empty())
                    out(f"Version: {version_reply.version}")
                    return 0
                case _:
                    err(f"Unsupported module: {args.module}")
                    return 1

            raise AssertionError("unreachable module branch")
    except grpc.RpcError as exc:
        err(f"gRPC request failed: {exc.code().name} {exc.details()}")
        return 1
    except grpc.FutureTimeoutError:
        err(f"Could not connect to gRPC server at {args.server_address}")
        return 1


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser for the standalone client CLI."""
    parser = argparse.ArgumentParser(prog="grpc-timeseries-client")
    parser.add_argument("--version", action="store_true",
                        help="Show the version of the client")
    parser.add_argument("--server-address", default="localhost:50051",
                        help="Address of the gRPC server")
    parser.add_argument("--entity-id", dest="entity_id", default="entity-1234",
                        help="ID of the entity for get, set, update, or delete modules")
    parser.add_argument("--series-key", default="consumed_kwh",
                        help="Name of the time series for get, set, update, or delete modules")
    parser.add_argument("--timestamp", type=_parse_datetime,
                        default=_parse_datetime("2024-08-30T05:20:00Z"),
                        help="ISO 8601 datetime with timezone for get, set, update, or delete modules")
    parser.add_argument("module", choices=CLIENT_MODULES,
                        nargs="?", default="version",
                        help="Module to run (get, set, update, delete, query, version)")
    parser.add_argument("--point-value", type=float, help="Value for set or update module")
    parser.add_argument("--start", type=_parse_datetime,
                        help="ISO 8601 start datetime with timezone for query module")
    parser.add_argument("--end", type=_parse_datetime,
                        help="ISO 8601 end datetime with timezone for query module")
    parser.add_argument("--limit", type=int, default=0,
                        help="Limit number of results for query module (0 = no limit)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.version:
        print(APP_VERSION)
        return 0
    return _run_client_module(args)


__all__ = [
    "APP_VERSION",
    "CLIENT_MODULES",
    "__version__",
    "_build_entry",
    "_client_build_entry",
    "_format_timestamp",
    "_format_timestamp_ms",
    "_parse_datetime",
    "_run_client_module",
    "_timestamp_from_datetime",
    "_timestamp_from_milliseconds",
    "_timestamp_to_milliseconds",
    "build_parser",
    "main",
]
