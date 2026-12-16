import types
from datetime import UTC, datetime
from unittest.mock import Mock

import grpc
import pytest

from grpc_timeseries.client import cli as client_cli
from grpc_timeseries.generated import timeseries_pb2_grpc





class TestClientCLI:
    """ Tests for the client CLI argument parsing and module execution."""

    def test_build_parser_includes_client_arguments(self):
        parser = client_cli.build_parser()

        args = parser.parse_args(
            [
                "set",
                "--server-address",
                "127.0.0.1:50052",
                "--entity-id",
                "meter-42",
                "--series-key",
                "power",
                "--point-value",
                "42.5",
                "--timestamp",
                "1_501_234_569",
            ]
        )

        assert args.module == "set"
        assert args.entity_id == "meter-42"
        assert args.series_key == "power"
        assert args.point_value == pytest.approx(42.5)
        assert args.server_address == "127.0.0.1:50052"
        assert args.timestamp == 1501234569

    @pytest.mark.parametrize(
        "timestamp",
        ["15012a34569", "123,2", "2024-01-15T10:30:00+02:00", "abc", ""],
    )
    def test_build_parser_rejects_invalid_timestamp(self, timestamp):
        parser = client_cli.build_parser()

        with pytest.raises(SystemExit):
            parser.parse_args(["--timestamp", timestamp])


    def test_client_build_entry_converts_ms_to_protobuf_timestamp(self):
        args = types.SimpleNamespace(
            entity_id="meter-1",
            series_key="power",
            timestamp=1_705_314_600_000,
            point_value=42.5,
        )

        entry = client_cli._client_build_entry(args)

        assert entry.key.timestamp_ms == 1_705_314_600_000


    def test_build_parser_includes_query_arguments(self):
        parser = client_cli.build_parser()

        args = parser.parse_args(
            [
                "query",
                "--start",
                "123904567",
                "--end",
                "145900432",
                "--limit",
                "10",
            ]
        )

        assert args.module == "query"
        assert args.start == 123_904_567
        assert args.end == 145_900_432
        assert args.limit == 10


    def test_run_client_module_delete(self, capsys):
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
                timestamp=1_234_345_678,
            )
            result = client_cli._run_client_module(args)

            assert result == 0
            output = capsys.readouterr().out
            assert "DeleteEntry: ok=True message=deleted" in output
        finally:
            grpc.insecure_channel = original_channel
            grpc.channel_ready_future = original_ready
            timeseries_pb2_grpc.TimeSeriesStub = original_stub


    def test_run_client_module_get_converts_ms_to_protobuf_timestamp(self, capsys):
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
                timestamp=1_705_314_600_000,
            )
            result = client_cli._run_client_module(args)

            assert result == 0
            request = client_mock.GetEntry.call_args.args[0]
            assert request.key.timestamp_ms == 1_705_314_600_000
            assert "GetEntry: found=False" in capsys.readouterr().out
        finally:
            grpc.insecure_channel = original_channel
            grpc.channel_ready_future = original_ready
            timeseries_pb2_grpc.TimeSeriesStub = original_stub


    def test_run_client_module_query(self, capsys):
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
                start=1000,
                end=2000,
                limit=0,
            )
            result = client_cli._run_client_module(args)

            assert result == 0
            request = client_mock.QueryRange.call_args.args[0]
            assert request.start_ms == 1000
            assert request.end_ms == 2000
            output = capsys.readouterr().out
            assert "QueryRange: found 2 points" in output
            assert "timestamp=1000 value=10.5" in output
            assert "timestamp=2000 value=20.5" in output
        finally:
            grpc.insecure_channel = original_channel
            grpc.channel_ready_future = original_ready
            timeseries_pb2_grpc.TimeSeriesStub = original_stub


    def test_run_client_module_version(self, capsys):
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
                entity_id="entity-1234",
                series_key="consumed_kwh",
                timestamp=datetime(2024, 8, 30, 5, 20, tzinfo=UTC),
            )
            result = client_cli._run_client_module(args)

            assert result == 0
            output = capsys.readouterr().out
            assert "Version: 1.0.0" in output
        finally:
            grpc.insecure_channel = original_channel
            grpc.channel_ready_future = original_ready
            timeseries_pb2_grpc.TimeSeriesStub = original_stub


    def test_run_client_module_query_missing_start(self):
        args = types.SimpleNamespace(
            module="query",
            server_address="localhost:50051",
            entity_id="meter-1",
            series_key="power",
            start=None,
            end=123456789,
            limit=0,
        )

        result = client_cli._run_client_module(args, err=lambda _: None)

        assert result == 1


    def test_run_client_module_query_missing_end(self):
        args = types.SimpleNamespace(
            module="query",
            server_address="localhost:50051",
            entity_id="meter-1",
            series_key="power",
            start=123456789,
            end=None,
            limit=0,
        )

        result = client_cli._run_client_module(args, err=lambda _: None)

        assert result == 1
