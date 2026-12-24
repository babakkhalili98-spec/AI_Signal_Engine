from pathlib import Path

from core.platform_config import RuntimeSettings, deployment_capabilities


def test_runtime_paths_can_be_configured_for_cloud(tmp_path):
    settings = RuntimeSettings.from_env({
        "APP_ENV": "cloud",
        "APP_DATA_DIR": str(tmp_path / "persistent"),
        "APP_TIMEZONE": "Europe/Berlin",
    })
    assert settings.environment == "cloud"
    assert settings.timezone == "Europe/Berlin"
    settings.prepare_directories()
    assert settings.database_path.parent.exists()
    assert settings.cache_dir.exists()
    assert settings.log_dir.exists()


def test_windows_mode_uses_localappdata_override():
    settings = RuntimeSettings.from_env({
        "APP_ENV": "windows",
        "LOCALAPPDATA": "C:/Users/Test/AppData/Local",
    })
    assert settings.data_dir.as_posix().startswith("C:/Users/Test")


def test_deployment_is_analysis_only_and_api_optional():
    capabilities = deployment_capabilities()
    assert capabilities["api_keys_required_for_core"] is False
    assert capabilities["broker_execution"] is False
