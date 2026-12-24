import importlib
import types
from datetime import UTC, datetime
from unittest.mock import Mock, patch

import grpc
import pytest

from grpc_timeseries.client import cli as client_cli
from grpc_timeseries.generated import timeseries_pb2_grpc


class TestClientVersionCli:

    def test_main_version_prints_app_version(self, capsys):
        result = client_cli.main_version()

        assert result == 0
        assert capsys.readouterr().out.strip() == client_cli.APP_VERSION

    def test_main_version_prints_mocked_version(self, monkeypatch, capsys):
        monkeypatch.setattr(client_cli, "APP_VERSION", "1.2.3")

        result = client_cli.main_version()

        assert result == 0
        assert capsys.readouterr().out.strip() == "1.2.3"

    def test_main_version_uses_fallback_when_package_not_found(self, capsys):
        import grpc_timeseries

        with patch("importlib.metadata.version", side_effect=importlib.metadata.PackageNotFoundError):
            with patch("tomllib.load", return_value={"project": {"version": "1.2.3"}}):
                importlib.reload(grpc_timeseries)
                importlib.reload(client_cli)
                result = client_cli.main_version()

                assert result == 0
                assert capsys.readouterr().out.strip() == "1.2.3"

        importlib.reload(grpc_timeseries)
        importlib.reload(client_cli)



class TestClientCli:
    '''Test the client CLI argument parsing and main function.'''

    def test_build_parser_includes_version_flag(self):
        parser = client_cli.build_parser()
        args = parser.parse_args(["--version"])
        assert args.version is True

    def test_build_parser_defaults_to_no_version_flag(self):
        args = client_cli.build_parser().parse_args([])
        assert args.version is False

    def test_build_parser_uses_client_program_name(self):
        parser = client_cli.build_parser()
        assert parser.prog == "grpc-timeseries-client"

def test_build_parser_includes_client_arguments():
    parser = client_cli.build_parser()

    args = parser.parse_args(
        [
            "set",
            "--server-address", "127.0.0.1:50052",
            "--entity-id", "meter-42",
            "--series-key", "power",
            "--point-value", "42.5",
            "--timestamp", "2024-01-15T10:30:00Z"
        ]
    )

    assert args.module == "set"
    assert args.entity_id == "meter-42"
    assert args.series_key == "power"
    assert args.point_value == pytest.approx(42.5)
    assert args.server_address == "127.0.0.1:50052"
    assert args.timestamp == datetime(2024, 1, 15, 10, 30, tzinfo=UTC)


@pytest.mark.parametrize(
    "timestamp",
    ["2024-01-15T10:30:00", "not-a-datetime"],
)
def test_build_parser_rejects_invalid_timestamp(timestamp):
    parser = client_cli.build_parser()

    with pytest.raises(SystemExit):
        parser.parse_args(["--timestamp", timestamp])


def test_client_build_entry_converts_datetime_to_protobuf_timestamp():
    args = types.SimpleNamespace(
        entity_id="meter-1",
        series_key="power",
        timestamp=datetime(2024, 1, 15, 10, 30, tzinfo=UTC),
        point_value=42.5,
    )

    entry = client_cli._client_build_entry(args)

    assert entry.key.timestamp_ms.ToMilliseconds() == 1_705_314_600_000


def test_format_timestamp_uses_readable_utc_iso_format():
    timestamp = client_cli._timestamp_from_milliseconds(1_705_314_600_000)

    assert client_cli._format_timestamp(timestamp) == "2024-01-15T10:30:00Z"


def test_build_parser_includes_query_arguments():
    parser = client_cli.build_parser()

    args = parser.parse_args(
        [
            "query",
            "--start",
            "2024-01-15T10:30:00Z",
            "--end",
            "2024-01-15T11:30:00Z",
            "--limit",
            "10",
        ]
    )

    assert args.module == "query"
    assert args.start == datetime(2024, 1, 15, 10, 30, tzinfo=UTC)
    assert args.end == datetime(2024, 1, 15, 11, 30, tzinfo=UTC)
    assert args.limit == 10


def test_run_client_module_delete(capsys):
    client_mock = Mock()
    delete_reply = Mock(ok=True, message="deleted")
    client_mock.DeleteEntry.return_value = delete_reply

    grpc_channel_mock = Mock()
    grpc_channel_mock.__enter__ = Mock(return_value=grpc_channel_mock)
    grpc_channel_mock.__exit__ = Mock(return_value=False)

    original_channel = grpc.insecure_channel
    grpc.insecure_channel = Mock(return_value=grpc_channel_mock)

    original_ready = grpc.channel_ready_future
    ready_future = Mock()
    ready_future.result = Mock(return_value=None)
    grpc.channel_ready_future = Mock(return_value=ready_future)

    original_stub = timeseries_pb2_grpc.TimeSeriesStub
    timeseries_pb2_grpc.TimeSeriesStub = Mock(return_value=client_mock)

    try:
        args = types.SimpleNamespace(
            module="delete",
            server_address="localhost:50051",
            entity_id="meter-1",
            series_key="power",
            timestamp=datetime(1970, 1, 1, tzinfo=UTC),
        )
        result = client_cli._run_client_module(args)

        assert result == 0
        output = capsys.readouterr().out
        assert "DeleteEntry: ok=True message=deleted" in output
    finally:
        grpc.insecure_channel = original_channel
        grpc.channel_ready_future = original_ready
        timeseries_pb2_grpc.TimeSeriesStub = original_stub


def test_run_client_module_get_converts_datetime_to_protobuf_timestamp(capsys):
    client_mock = Mock()
    client_mock.GetEntry.return_value = Mock(found=False)

    grpc_channel_mock = Mock()
    grpc_channel_mock.__enter__ = Mock(return_value=grpc_channel_mock)
    grpc_channel_mock.__exit__ = Mock(return_value=False)

    original_channel = grpc.insecure_channel
    grpc.insecure_channel = Mock(return_value=grpc_channel_mock)

    original_ready = grpc.channel_ready_future
    ready_future = Mock()
    ready_future.result = Mock(return_value=None)
    grpc.channel_ready_future = Mock(return_value=ready_future)

    original_stub = timeseries_pb2_grpc.TimeSeriesStub
    timeseries_pb2_grpc.TimeSeriesStub = Mock(return_value=client_mock)

    try:
        args = types.SimpleNamespace(
            module="get",
            server_address="localhost:50051",
            entity_id="meter-1",
            series_key="power",
            timestamp=datetime(2024, 1, 15, 10, 30, tzinfo=UTC),
        )
        result = client_cli._run_client_module(args)

        assert result == 0
        request = client_mock.GetEntry.call_args.args[0]
        assert request.key.timestamp_ms.ToMilliseconds() == 1_705_314_600_000
        assert "GetEntry: found=False" in capsys.readouterr().out
    finally:
        grpc.insecure_channel = original_channel
        grpc.channel_ready_future = original_ready
        timeseries_pb2_grpc.TimeSeriesStub = original_stub


def test_run_client_module_query(capsys):
    client_mock = Mock()
    point1 = Mock(timestamp_ms=1000, value=10.5)
    point2 = Mock(timestamp_ms=2000, value=20.5)
    query_reply = Mock(points=[point1, point2])
    client_mock.QueryRange.return_value = query_reply

    grpc_channel_mock = Mock()
    grpc_channel_mock.__enter__ = Mock(return_value=grpc_channel_mock)
    grpc_channel_mock.__exit__ = Mock(return_value=False)

    original_channel = grpc.insecure_channel
    grpc.insecure_channel = Mock(return_value=grpc_channel_mock)

    original_ready = grpc.channel_ready_future
    ready_future = Mock()
    ready_future.result = Mock(return_value=None)
    grpc.channel_ready_future = Mock(return_value=ready_future)

    original_stub = timeseries_pb2_grpc.TimeSeriesStub
    timeseries_pb2_grpc.TimeSeriesStub = Mock(return_value=client_mock)

    try:
        args = types.SimpleNamespace(
            module="query",
            server_address="localhost:50051",
            entity_id="meter-1",
            series_key="power",
            start=datetime(1970, 1, 1, 0, 0, 1, tzinfo=UTC),
            end=datetime(1970, 1, 1, 0, 0, 2, tzinfo=UTC),
            limit=0,
        )
        result = client_cli._run_client_module(args)

        assert result == 0
        request = client_mock.QueryRange.call_args.args[0]
        assert request.start_ms == 1000
        assert request.end_ms == 2000
        output = capsys.readouterr().out
        assert "QueryRange: found 2 points" in output
        assert "timestamp=1970-01-01 01:00:01 CET value=10.5" in output
        assert "timestamp=1970-01-01 01:00:02 CET value=20.5" in output
    finally:
        grpc.insecure_channel = original_channel
        grpc.channel_ready_future = original_ready
        timeseries_pb2_grpc.TimeSeriesStub = original_stub


def test_run_client_module_version(capsys):
    client_mock = Mock()
    version_reply = Mock(version="1.0.0")
    client_mock.GetVersion.return_value = version_reply

    grpc_channel_mock = Mock()
    grpc_channel_mock.__enter__ = Mock(return_value=grpc_channel_mock)
    grpc_channel_mock.__exit__ = Mock(return_value=False)

    original_channel = grpc.insecure_channel
    grpc.insecure_channel = Mock(return_value=grpc_channel_mock)

    original_ready = grpc.channel_ready_future
    ready_future = Mock()
    ready_future.result = Mock(return_value=None)
    grpc.channel_ready_future = Mock(return_value=ready_future)

    original_stub = timeseries_pb2_grpc.TimeSeriesStub
    timeseries_pb2_grpc.TimeSeriesStub = Mock(return_value=client_mock)

    try:
        args = types.SimpleNamespace(
            module="version",
            server_address="localhost:50051",
        )
        result = client_cli._run_client_module(args)

        assert result == 0
        output = capsys.readouterr().out
        assert "Version: 1.0.0" in output
    finally:
        grpc.insecure_channel = original_channel
        grpc.channel_ready_future = original_ready
        timeseries_pb2_grpc.TimeSeriesStub = original_stub


def test_run_client_module_query_missing_start():
    args = types.SimpleNamespace(
        module="query",
        server_address="localhost:50051",
        entity_id="meter-1",
        series_key="power",
        start=None,
        end=datetime(1970, 1, 1, tzinfo=UTC),
        limit=0,
    )

    result = client_cli._run_client_module(args, err=lambda _: None)

    assert result == 1


def test_run_client_module_query_missing_end():
    args = types.SimpleNamespace(
        module="query",
        server_address="localhost:50051",
        entity_id="meter-1",
        series_key="power",
        start=datetime(1970, 1, 1, tzinfo=UTC),
        end=None,
        limit=0,
    )

    result = client_cli._run_client_module(args, err=lambda _: None)

    assert result == 1


