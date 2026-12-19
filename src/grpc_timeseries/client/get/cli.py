"""Get module logic for the TimeSeries client CLI."""

import argparse
from collections.abc import Callable
from datetime import datetime

from google.protobuf.timestamp_pb2 import Timestamp

from ...generated import timeseries_pb2, timeseries_pb2_grpc


def run_get_module(
    client: timeseries_pb2_grpc.TimeSeriesStub,
    args: argparse.Namespace,
    *,
    timestamp_from_datetime: Callable[[datetime], Timestamp],
    format_timestamp: Callable[[Timestamp], str],
    out: Callable[[str], None],
) -> int:
    """Run the ``get`` module call and print its output."""
    get_reply = client.GetEntry(
        timeseries_pb2.GetEntryRequest(
            key=timeseries_pb2.EntryKey(
                entity_id=args.entity_id,
                stream=args.series_key,
                timestamp_ms=timestamp_from_datetime(args.timestamp),
            )
        )
    )
    out(f"GetEntry: found={get_reply.found}")
    if get_reply.found:
        out(
            "Entry:"
            f" entity_id={get_reply.entry.key.entity_id}"
            f" stream={get_reply.entry.key.stream}"
            f" timestamp={format_timestamp(get_reply.entry.key.timestamp_ms)}"
            f" value={get_reply.entry.value}"
        )
    return 0


__all__ = ["run_get_module"]
