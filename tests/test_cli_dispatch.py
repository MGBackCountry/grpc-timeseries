import argparse
from unittest.mock import Mock

from grpc_timeseries import cli


def test_build_parser_defaults_to_serve_module():
    args = cli.build_parser().parse_args([])
    assert args.module == "serve"


def test_main_routes_serve_module_to_server(monkeypatch):
    serve_mock = Mock(return_value=0)
    monkeypatch.setattr("grpc_timeseries.server.app.serve", serve_mock)

    result = cli.main(["serve"])

    assert result == 0
    serve_mock.assert_called_once()
    called_args = serve_mock.call_args.kwargs["args"]
    assert called_args == argparse.Namespace(version=False)


def test_main_routes_client_modules_to_client(monkeypatch):
    run_client_mock = Mock(return_value=0)
    monkeypatch.setattr("grpc_timeseries.client.cli._run_client_module", run_client_mock)

    result = cli.main(["version"])

    assert result == 0
    run_client_mock.assert_called_once()
    called_args = run_client_mock.call_args.args[0]
    assert called_args.module == "version"


def test_main_prints_version_without_dispatching(capsys, monkeypatch):
    serve_mock = Mock(return_value=0)
    run_client_mock = Mock(return_value=0)
    monkeypatch.setattr("grpc_timeseries.server.app.serve", serve_mock)
    monkeypatch.setattr("grpc_timeseries.client.cli._run_client_module", run_client_mock)

    result = cli.main(["--version"])

    assert result == 0
    serve_mock.assert_not_called()
    run_client_mock.assert_not_called()
