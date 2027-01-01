import pytest

from grpc_timeseries import config


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    '''Ensure get_settings' lru_cache does not leak state between tests.'''
    config.get_settings.cache_clear()
    yield
    config.get_settings.cache_clear()


class TestLoadYaml:
    def test_load_yaml_returns_parsed_dict(self, tmp_path):
        path = tmp_path / "application.yml"
        path.write_text("redis:\n  host: example-host\n  port: 1234\n")

        result = config.load_yaml(path)

        assert result == {"redis": {"host": "example-host", "port": 1234}}

    def test_load_yaml_returns_empty_dict_for_empty_file(self, tmp_path):
        path = tmp_path / "empty.yml"
        path.write_text("")

        assert config.load_yaml(path) == {}

    def test_load_yaml_raises_file_not_found_error_for_missing_file(self, tmp_path):
        path = tmp_path / "does-not-exist.yml"

        with pytest.raises(FileNotFoundError, match="Configuratiebestand ontbreekt"):
            config.load_yaml(path)


class TestDeepMerge:
    def test_deep_merge_overrides_scalar_values(self):
        base = {"redis": {"host": "localhost", "port": 6379}}
        override = {"redis": {"port": 1234}}

        result = config.deep_merge(base, override)

        assert result == {"redis": {"host": "localhost", "port": 1234}}

    def test_deep_merge_merges_nested_dicts_recursively(self):
        base = {"grpc": {"max": {"workers": 10}, "shutdown": {"grace": {"seconds": 5.0}}}}
        override = {"grpc": {"shutdown": {"grace": {"seconds": 1.0}}}}

        result = config.deep_merge(base, override)

        assert result == {
            "grpc": {"max": {"workers": 10}, "shutdown": {"grace": {"seconds": 1.0}}}
        }

    def test_deep_merge_adds_new_keys_from_override(self):
        base = {"redis": {"host": "localhost"}}
        override = {"grpc": {"port": 50051}}

        result = config.deep_merge(base, override)

        assert result == {"redis": {"host": "localhost"}, "grpc": {"port": 50051}}

    def test_deep_merge_replaces_dict_with_non_dict_override(self):
        base = {"redis": {"host": "localhost"}}
        override = {"redis": "disabled"}

        result = config.deep_merge(base, override)

        assert result == {"redis": "disabled"}

    def test_deep_merge_does_not_mutate_base_argument(self):
        base = {"redis": {"host": "localhost"}}
        override = {"redis": {"host": "example-host"}}

        config.deep_merge(base, override)

        assert base == {"redis": {"host": "localhost"}}


class TestGetSettings:
    def test_get_settings_defaults_to_dev_environment(self, monkeypatch):
        monkeypatch.delenv("APP_ENV", raising=False)

        settings = config.get_settings()

        assert settings.redis.host == "localhost"
        assert settings.redis.port == 6379
        assert settings.grpc.host == "[::]"
        assert settings.grpc.port == 50051

    def test_get_settings_merges_base_application_yml_values(self, monkeypatch):
        monkeypatch.setenv("APP_ENV", "dev")

        settings = config.get_settings()

        assert settings.redis.username == "default"
        assert settings.grpc.max.workers == 10
        assert settings.grpc.shutdown.grace.seconds == 5.0
        assert settings.log.level == "DEBUG"

    def test_get_settings_is_case_insensitive_for_environment(self, monkeypatch):
        monkeypatch.setenv("APP_ENV", "DEV")

        settings = config.get_settings()

        assert settings.redis.host == "localhost"

    def test_get_settings_raises_value_error_for_unknown_environment(self, monkeypatch):
        monkeypatch.setenv("APP_ENV", "staging")

        with pytest.raises(ValueError, match="Onbekende omgeving"):
            config.get_settings()

    def test_get_settings_raises_file_not_found_for_environment_without_yaml(self, monkeypatch):
        monkeypatch.setenv("APP_ENV", "prd")

        with pytest.raises(FileNotFoundError):
            config.get_settings()

    def test_get_settings_result_is_cached(self, monkeypatch):
        monkeypatch.setenv("APP_ENV", "dev")

        first = config.get_settings()
        second = config.get_settings()

        assert first is second

    def test_get_settings_merges_custom_config_dir(self, tmp_path, monkeypatch):
        (tmp_path / "application.yml").write_text(
            "log:\n"
            "   level: INFO\n"
            "   format: '%(asctime)s - %(levelname)s - %(message)s'\n"
            "   date_format: '%Y-%m-%d %H:%M:%S'\n"
            "redis:\n"
            "  username: base-user\n"
            "grpc:\n"
            "  max:\n"
            "    workers: 3\n"
        )
        (tmp_path / "application-tst.yml").write_text(
            "log:\n"
            "   level: DEBUG\n"
            "redis:\n"
            "  host: tst-host\n"
            "  port: 7000\n"
        )
        monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
        monkeypatch.setenv("APP_ENV", "tst")

        settings = config.get_settings()

        assert settings.redis.host == "tst-host"
        assert settings.redis.port == 7000
        assert settings.redis.username == "base-user"
        assert settings.grpc.max.workers == 3
        assert settings.log.level == "DEBUG"
