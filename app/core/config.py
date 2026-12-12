"""Application settings, read from BI_* environment variables and validated at startup.

Example: ``BI_MAX_FILE_SIZE_MB=200`` raises the per-file limit. A value that is not
valid (``BI_MAX_FILE_SIZE_MB=cem``) stops the application with an error naming the
setting, instead of failing later during an analysis.

Code reads settings through ``get_settings()``. Tests change a value with
``monkeypatch.setattr(get_settings(), ...)`` or by setting the environment variable
and calling ``get_settings.cache_clear()``; no module needs to be reimported.
"""
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, ClassVar, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

PositiveInt = Annotated[int, Field(gt=0)]
Percent = Annotated[float, Field(ge=0, le=100)]
Weight = Annotated[float, Field(ge=0, le=1)]


def _comma_list(value: Any) -> Any:
    """Environment values such as "10,90" or "127.0.0.1,localhost" become lists."""
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    return value


class Settings(BaseSettings):
    """Centralized settings with conservative local defaults."""

    model_config = SettingsConfigDict(env_prefix="BI_", extra="ignore")

    # Constants: not configurable by environment.
    app_name: ClassVar[str] = "BI Swiss Knife"
    version: ClassVar[str] = "3.0.3"  # kept equal to pyproject.toml by tests/unit/test_settings.py
    allowed_extensions: ClassVar[frozenset[str]] = frozenset({".xlsx", ".xlsm", ".csv"})
    frontend_dir: ClassVar[Path] = Path(__file__).resolve().parents[2] / "frontend"

    # Upload limits
    max_file_size_mb: PositiveInt = 100
    max_xlsx_uncompressed_mb: PositiveInt = 500
    max_files_per_batch: PositiveInt = 50
    max_batch_size_mb: PositiveInt = 500
    report_max_bytes: PositiveInt = 25 * 1024 * 1024

    # Profiling limits
    max_rows_to_analyze: PositiveInt = 200_000
    max_columns_to_analyze: PositiveInt = 100
    max_cells_to_analyze: PositiveInt = 250_000
    max_xlsx_profile_cells: PositiveInt = 1_000_000
    max_tables_to_analyze: PositiveInt = 20
    max_relationship_value_rows: PositiveInt = 10_000
    max_batch_relationship_cells: PositiveInt = 250_000
    max_relationship_candidates: PositiveInt = 100
    max_key_candidates: PositiveInt = 10
    enable_sampling: bool = True
    sample_size: PositiveInt = 100_000
    analysis_timeout_seconds: PositiveInt = 300
    percentiles: Annotated[tuple[Percent, ...], NoDecode] = (10.0, 90.0)

    # Quality thresholds (percent) and weights (fractions of the score)
    null_attention_threshold_pct: Percent = 5
    null_moderate_threshold_pct: Percent = 20
    null_critical_threshold_pct: Percent = 20
    quality_excellent_threshold: Percent = 95
    quality_good_threshold: Percent = 85
    quality_attention_threshold: Percent = 65
    quality_completeness_weight: Weight = 0.3
    quality_uniqueness_weight: Weight = 0.25
    quality_consistency_weight: Weight = 0.15
    quality_validity_weight: Weight = 0.2
    quality_integrity_weight: Weight = 0.1

    # Logging: rotating file in the user's local data folder (see app/core/logging_setup.py)
    log_to_file: bool = True
    log_dir: Path | None = None
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # Security: Host headers accepted by the local server (DNS rebinding protection)
    allowed_hosts: Annotated[list[str], NoDecode] = ["127.0.0.1", "localhost", "testserver"]

    _split_lists = field_validator("percentiles", "allowed_hosts", mode="before")(_comma_list)


@lru_cache
def get_settings() -> Settings:
    return Settings()
