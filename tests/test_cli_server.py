import argparse
from unittest.mock import Mock

from grpc_timeseries.server import cli


def test_build_parser_defaults_to_no_version_flag():
    args = cli.build_parser().parse_args([])
    assert args.version is False


def test_main_routes_to_server_serve(monkeypatch):
    serve_mock = Mock(return_value=0)
    monkeypatch.setattr("grpc_timeseries.server.app.serve", serve_mock)

    result = cli.main([])

    assert result == 0
    serve_mock.assert_called_once()
    called_args = serve_mock.call_args.kwargs["args"]
    assert called_args == argparse.Namespace(version=False)


def test_main_passes_version_flag_to_serve(monkeypatch):
    serve_mock = Mock(return_value=0)
    monkeypatch.setattr("grpc_timeseries.server.app.serve", serve_mock)

    result = cli.main(["--version"])

    assert result == 0
    serve_mock.assert_called_once()
    called_args = serve_mock.call_args.kwargs["args"]
    assert called_args == argparse.Namespace(version=True)
