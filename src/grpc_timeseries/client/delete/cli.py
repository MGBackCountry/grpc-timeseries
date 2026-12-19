"""Delete module logic for the TimeSeries client CLI."""

import argparse
from collections.abc import Callable
from datetime import datetime

from google.protobuf.timestamp_pb2 import Timestamp

from ...generated import timeseries_pb2, timeseries_pb2_grpc


def run_delete_module(
    client: timeseries_pb2_grpc.TimeSeriesStub,
    args: argparse.Namespace,
    *,
    timestamp_from_datetime: Callable[[datetime], Timestamp],
    out: Callable[[str], None],
) -> int:
    """Run the ``delete`` module call and print its output."""
    delete_reply = client.DeleteEntry(
        timeseries_pb2.DeleteEntryRequest(
            key=timeseries_pb2.EntryKey(
                entity_id=args.entity_id,
                stream=args.series_key,
                timestamp_ms=timestamp_from_datetime(args.timestamp),
            )
        )
    )
    out(f"DeleteEntry: ok={delete_reply.ok} message={delete_reply.message}")
    return 0


__all__ = ["run_delete_module"]
