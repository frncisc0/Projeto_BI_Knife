"""Settings come from BI_* environment variables, are validated, and can be
changed in tests without reimporting modules (BK-015)."""
import tomllib
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import Settings, get_settings


@pytest.fixture(autouse=True)
def fresh_settings():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_defaults_are_the_documented_conservative_limits():
    settings = Settings()
    assert settings.max_file_size_mb == 100
    assert settings.max_files_per_batch == 50
    assert settings.max_batch_size_mb == 500
    assert settings.max_xlsx_profile_cells == 1_000_000
    assert settings.percentiles == (10.0, 90.0)
    assert settings.allowed_hosts == ["127.0.0.1", "localhost", "testserver"]
    assert settings.enable_sampling is True


def test_environment_changes_a_limit_without_reimporting(monkeypatch):
    monkeypatch.setenv("BI_MAX_FILE_SIZE_MB", "7")
    assert get_settings().max_file_size_mb == 7
    monkeypatch.setenv("BI_MAX_FILE_SIZE_MB", "9")
    get_settings.cache_clear()
    assert get_settings().max_file_size_mb == 9


def test_comma_separated_lists_are_read_from_the_environment(monkeypatch):
    monkeypatch.setenv("BI_ALLOWED_HOSTS", " 127.0.0.1 , bi.local ,")
    monkeypatch.setenv("BI_PERCENTILES", "5,50,95")
    settings = Settings()
    assert settings.allowed_hosts == ["127.0.0.1", "bi.local"]
    assert settings.percentiles == (5.0, 50.0, 95.0)


@pytest.mark.parametrize(("name", "value"), [
    ("BI_MAX_FILE_SIZE_MB", "cem"),
    ("BI_MAX_FILE_SIZE_MB", "0"),
    ("BI_MAX_FILES_PER_BATCH", "-1"),
    ("BI_PERCENTILES", "10,cento"),
    ("BI_PERCENTILES", "10,150"),
    ("BI_ENABLE_SAMPLING", "talvez"),
])
def test_invalid_values_fail_at_startup_naming_the_setting(monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(ValidationError, match=name.removeprefix("BI_").lower()):
        Settings()


def test_constants_cannot_be_overridden_by_the_environment(monkeypatch):
    monkeypatch.setenv("BI_ALLOWED_EXTENSIONS", '[".exe"]')
    monkeypatch.setenv("BI_VERSION", "9.9.9")
    settings = Settings()
    assert settings.allowed_extensions == frozenset({".xlsx", ".xlsm", ".csv"})
    assert settings.version != "9.9.9"


def test_version_matches_pyproject():
    pyproject = tomllib.loads((Path(__file__).resolve().parents[2] / "pyproject.toml").read_text(encoding="utf-8"))
    assert Settings().version == pyproject["project"]["version"]
