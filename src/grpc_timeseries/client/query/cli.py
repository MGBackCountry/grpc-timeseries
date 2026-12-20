"""Query module logic for the TimeSeries client CLI."""

import argparse
from collections.abc import Callable
from datetime import datetime

from google.protobuf.timestamp_pb2 import Timestamp

from ...generated import timeseries_pb2, timeseries_pb2_grpc


def run_query_module(
    client: timeseries_pb2_grpc.TimeSeriesStub,
    args: argparse.Namespace,
    *,
    timestamp_from_datetime: Callable[[datetime], Timestamp],
    timestamp_to_milliseconds: Callable[[Timestamp], int],
    format_timestamp_ms: Callable[[int], str],
    out: Callable[[str], None],
    err: Callable[[str], None],
) -> int:
    """Run the ``query`` module call and print its output."""
    start = getattr(args, "start", None)
    end = getattr(args, "end", None)
    limit = getattr(args, "limit", 0)
    if start is None or end is None:
        err("--start and --end are required for the query module")
        return 1
    query_reply = client.QueryRange(
        timeseries_pb2.QueryRangeRequest(
            entity_id=args.entity_id,
            stream=args.series_key,
            start_ms=timestamp_to_milliseconds(timestamp_from_datetime(start)),
            end_ms=timestamp_to_milliseconds(timestamp_from_datetime(end)),
            limit=limit,
        )
    )
    out(f"QueryRange: found {len(query_reply.points)} points")
    for point in query_reply.points:
        out(f"  timestamp={format_timestamp_ms(point.timestamp_ms)} value={point.value}")
    return 0


__all__ = ["run_query_module"]
