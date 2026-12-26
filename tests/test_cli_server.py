import argparse
import types
from unittest.mock import Mock

from grpc_timeseries.server import app as server_app
from grpc_timeseries.server import cli


class TestServerCli:
    '''Test the server CLI argument parsing and main function.'''

    def test_build_parser_includes_version_flag(self):
        parser = cli.build_parser()
        args = parser.parse_args(["--version"])
        assert args.version is True

    def test_build_parser_defaults_to_no_version_flag(self):
        args = cli.build_parser().parse_args([])
        assert args.version is False

    def test_build_parser_uses_server_program_name(self):
        parser = cli.build_parser()
        assert parser.prog == "grpc-timeseries-server"

    def test_main_routes_to_server_serve(self, monkeypatch):
        serve_mock = Mock(return_value=0)
        monkeypatch.setattr("grpc_timeseries.server.app.serve", serve_mock)

        result = cli.main([])

        assert result == 0
        serve_mock.assert_called_once()
        called_args = serve_mock.call_args.kwargs["args"]
        assert called_args == argparse.Namespace(version=False)

    def test_main_returns_nonzero_exit_code_from_serve(self, monkeypatch):
        serve_mock = Mock(return_value=2)
        monkeypatch.setattr("grpc_timeseries.server.app.serve", serve_mock)

        result = cli.main([])

        assert result == 2
        serve_mock.assert_called_once()

    def test_main_passes_version_flag_to_serve(self, monkeypatch):
        serve_mock = Mock(return_value=0)
        monkeypatch.setattr("grpc_timeseries.server.app.serve", serve_mock)

        result = cli.main(["--version"])

        assert result == 0
        serve_mock.assert_called_once()
        called_args = serve_mock.call_args.kwargs["args"]
        assert called_args == argparse.Namespace(version=True)


class TestServerApp:
    '''Test the server app functions.'''

    def test_serve_parses_args_when_not_provided(self, monkeypatch):
        parser = Mock()
        parser.parse_args.return_value = types.SimpleNamespace(version=True)
        monkeypatch.setattr(server_app, "build_parser", Mock(return_value=parser))

        result = server_app.serve(args=None, out=lambda _: None)

        assert result == 0
        parser.parse_args.assert_called_once_with()

    def test_serve_returns_error_when_server_start_raises_oserror(self):
        fake_server = Mock(name="grpc_server_instance")
        fake_server.add_insecure_port.return_value = 50051
        fake_server.start.side_effect = OSError("address in use")

        result = server_app.serve(
            args=types.SimpleNamespace(version=False),
            grpc_server_factory=Mock(return_value=fake_server),
            register_servicer=Mock(),
            servicer_factory=Mock(),
            register_health_service=False,
            register_reflection_service=False,
        )

        assert result == 1
        fake_server.wait_for_termination.assert_not_called()

    def test_serve_uses_shutdown_grace_seconds_from_settings(self, monkeypatch):
        fake_server = Mock(name="grpc_server_instance")
        fake_server.add_insecure_port.return_value = 50052
        install_signal_handlers = Mock()
        fake_settings = Mock()
        fake_settings.grpc.host = "[::]"
        fake_settings.grpc.port = 50052
        fake_settings.grpc.shutdown.grace.seconds = 7.5
        monkeypatch.setattr(server_app, "get_settings", Mock(return_value=fake_settings))
        monkeypatch.setattr(server_app, "_install_signal_handlers", install_signal_handlers)

        result = server_app.serve(
            args=types.SimpleNamespace(version=False),
            grpc_server_factory=Mock(return_value=fake_server),
            register_servicer=Mock(),
            servicer_factory=Mock(),
            register_health_service=False,
            register_reflection_service=False,
        )

        assert result == 0
        install_signal_handlers.assert_called_once_with(fake_server, 7.5, None)

    def test_serve_overrides_shutdown_grace_seconds_argument_takes_precedence(self, monkeypatch):
        fake_server = Mock(name="grpc_server_instance")
        fake_server.add_insecure_port.return_value = 50051
        install_signal_handlers = Mock()
        monkeypatch.setattr(server_app, "_install_signal_handlers", install_signal_handlers)

        result = server_app.serve(
            args=types.SimpleNamespace(version=False),
            grpc_server_factory=Mock(return_value=fake_server),
            register_servicer=Mock(),
            servicer_factory=Mock(),
            register_health_service=False,
            register_reflection_service=False,
            shutdown_grace_seconds=2.0,
        )

        assert result == 0
        install_signal_handlers.assert_called_once_with(fake_server, 2.0, None)

    def test_install_signal_handlers_skips_registration_outside_main_thread(self, monkeypatch):
        fake_server = Mock(name="grpc_server_instance")
        signal_register = Mock()
        monkeypatch.setattr(
            server_app.threading,
            "current_thread",
            Mock(return_value=types.SimpleNamespace(name="worker-thread")),
        )
        monkeypatch.setattr(
            server_app.threading,
            "main_thread",
            Mock(return_value=types.SimpleNamespace(name="main-thread")),
        )
        monkeypatch.setattr(server_app.signal, "signal", signal_register)

        server_app._install_signal_handlers(fake_server, shutdown_grace_seconds=3.0, health_servicer=None)

        signal_register.assert_not_called()
        fake_server.stop.assert_not_called()
