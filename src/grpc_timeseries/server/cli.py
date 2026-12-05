"""Server-only CLI argument parsing.

This parser intentionally knows nothing about the client CLI (no
entity-id/series-key/module routing); it only exposes server-process
concerns.
"""

import argparse


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser for the standalone server entrypoint."""
    parser = argparse.ArgumentParser(prog="grpc-timeseries-server")
    parser.add_argument("--version", action="store_true",
                        help="Show the version of the server and exit")
    return parser


def main(argv: list[str] | None = None) -> int:
    from .app import serve

    args = build_parser().parse_args(argv)
    return serve(args=args)


__all__ = ["build_parser", "main"]
