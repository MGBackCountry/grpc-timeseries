"""Update module logic for the TimeSeries client CLI."""

import argparse
from collections.abc import Callable

from ...generated import timeseries_pb2, timeseries_pb2_grpc


def run_update_module(
    client: timeseries_pb2_grpc.TimeSeriesStub,
    args: argparse.Namespace,
    *,
    client_build_entry: Callable[[argparse.Namespace], timeseries_pb2.Entry],
    out: Callable[[str], None],
    err: Callable[[str], None],
) -> int:
    """Run the ``update`` module call and print its output."""
    if args.point_value is None:
        err("--point-value is required for the update module")
        return 1
    update_reply = client.UpdateEntry(
        timeseries_pb2.UpdateEntryRequest(entry=client_build_entry(args))
    )
    out(f"UpdateEntry: ok={update_reply.ok} message={update_reply.message}")
    return 0


__all__ = ["run_update_module"]
