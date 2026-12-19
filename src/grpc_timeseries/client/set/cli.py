"""Set module logic for the TimeSeries client CLI."""

import argparse
from collections.abc import Callable

from ...generated import timeseries_pb2, timeseries_pb2_grpc


def run_set_module(
    client: timeseries_pb2_grpc.TimeSeriesStub,
    args: argparse.Namespace,
    *,
    client_build_entry: Callable[[argparse.Namespace], timeseries_pb2.Entry],
    out: Callable[[str], None],
    err: Callable[[str], None],
) -> int:
    """Run the ``set`` module call and print its output."""
    if args.point_value is None:
        err("--point-value is required for the set module")
        return 1
    set_reply = client.SetEntry(timeseries_pb2.SetEntryRequest(entry=client_build_entry(args)))
    out(f"SetEntry: ok={set_reply.ok} message={set_reply.message}")
    return 0


__all__ = ["run_set_module"]
