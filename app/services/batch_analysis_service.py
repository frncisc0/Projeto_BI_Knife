"""Use case: analyze the files of one batch and relate them to each other.

The HTTP layer reads each upload (with its size limits) and hands the bytes to
BatchAnalysis one file at a time, so only one file is in memory at once. This
module owns everything else: validation, analysis, the shared budget of cells
kept for relationship detection, and the cross-file relationships with the
integrity score they imply.
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.analyzers.quality_score import classify_quality
from app.analyzers.relationship_analyzer import suggest_relationships
from app.core.config import get_settings
from app.core.exceptions import AnalysisError, FileValidationError
from app.security.file_validation import display_filename, validate_upload_detailed
from app.services.analysis_service import analyze_file
from app.services.report_service import refresh_discovery_payload, report_payload

logger = logging.getLogger(__name__)
ProgressCallback = Callable[[dict], None]
UNEXPECTED_FILE_ERROR = "Não foi possível analisar este arquivo. Verifique-o e tente novamente."


def _is_csv(filename: str | None) -> bool:
    return (filename or "").casefold().endswith(".csv")


def _strip_index(table: str) -> str:
    """Relationship tables are keyed "<file index>:<file name>"; reports show only the name."""
    return table.split(":", 1)[1]


def apply_integrity_quality(quality: dict, report_settings: dict, integrity_pct: float) -> None:
    """Recalculate the existing weighted score after batch relationships are known."""
    weights = report_settings.get("quality_weights", {})
    dimensions = {
        "completeness": quality["completeness_pct"],
        "uniqueness": quality["uniqueness_pct"],
        "consistency": quality["consistency_pct"],
        "validity": quality["validity_pct"],
        "integrity": integrity_pct,
    }
    total_weight = sum(weights.get(name, 0) for name in dimensions)
    if not total_weight:
        return
    score = round(sum(dimensions[name] * weights.get(name, 0) for name in dimensions) / total_weight, 1)
    thresholds = report_settings.get("quality_thresholds", {})
    quality["score"] = score
    quality["classification"] = classify_quality(
        score, thresholds.get("excellent", 95), thresholds.get("good", 85), thresholds.get("attention", 65))
    quality["integrity_pct"] = round(integrity_pct, 1)
    quality["integrity_assessed"] = True
    if integrity_pct < 95:
        quality.setdefault("alerts", []).append({
            "severity": "attention", "count": round(100 - integrity_pct, 1),
            "message": f"Candidatos a relacionamento apresentam {100 - integrity_pct:.1f}% de valores sem correspondência estimada.",
        })


def _attach_relationships(results: list[dict], relationships: list) -> None:
    """Add cross-file relationships to both files' reports and rescore their integrity."""
    relationships_by_file: dict[int, list] = {}
    for relation in relationships:
        relation_payload = relation.model_dump(mode="json")
        try:
            source_index = int(relation.source_table.split(":", 1)[0])
            target_index = int(relation.target_table.split(":", 1)[0])
        except (ValueError, IndexError):
            continue
        relation_payload["source_table"] = _strip_index(relation.source_table)
        relation_payload["target_table"] = _strip_index(relation.target_table)
        for result_index in {source_index, target_index}:
            if 0 <= result_index < len(results) and results[result_index].get("analysis"):
                results[result_index]["analysis"]["relationships"].append(relation_payload)
                relationships_by_file.setdefault(result_index, []).append(relation)
    for result_index, report_relations in relationships_by_file.items():
        report = results[result_index]["analysis"]
        integrity = sum(item.coverage_pct for item in report_relations) / len(report_relations)
        apply_integrity_quality(report["quality"], report["settings"], integrity)
        for table in report["tables"]:
            apply_integrity_quality(table["quality"], report["settings"], integrity)
        refresh_discovery_payload(report)


@dataclass
class FileSlot:
    """One file of the batch, between start_file and its result."""
    index: int
    raw_filename: str | None
    filename: str
    budget_share: int
    relationship_budget: list[int] | None  # mutable: analyze_file spends from it


class BatchAnalysis:
    """Analyze files one at a time (start_file, then analyze or fail), then finish()."""

    def __init__(self, filenames: list[str | None], csv_delimiter: str, decimal_separator: str,
                 progress_callback: ProgressCallback | None = None) -> None:
        self.total_files = len(filenames)
        self.csv_delimiter = csv_delimiter
        self.decimal_separator = decimal_separator
        self.progress_callback = progress_callback
        self.csv_files_remaining = sum(_is_csv(name) for name in filenames)
        self.relationship_remaining = get_settings().max_batch_relationship_cells
        self.relationship_frames: dict[str, Any] = {}
        self.results: list[dict] = []
        self.batch_bytes = 0

    def _report(self, event: dict, slot: FileSlot) -> None:
        if self.progress_callback:
            self.progress_callback({**event, "current_file": slot.index + 1, "total_files": self.total_files,
                                    "filename": slot.filename})

    def start_file(self, index: int, raw_filename: str | None) -> FileSlot:
        """Announce the next file and reserve its share of the relationship budget (CSV only)."""
        is_csv = _is_csv(raw_filename)
        budget_share = self.relationship_remaining // max(1, self.csv_files_remaining) if is_csv else 0
        if is_csv:
            self.csv_files_remaining -= 1
        slot = FileSlot(index, raw_filename, display_filename(raw_filename), budget_share,
                        [budget_share] if is_csv else None)
        self._report({"stage": "validating", "message": f"Validando arquivo {index + 1} de {self.total_files}"}, slot)
        return slot

    def _close(self, slot: FileSlot, result: dict) -> dict:
        if slot.relationship_budget is not None:
            self.relationship_remaining -= slot.budget_share - slot.relationship_budget[0]
        self.results.append(result)
        return result

    def fail(self, slot: FileSlot, error: str) -> dict:
        """Record a file that could not be read; the batch goes on."""
        return self._close(slot, {"filename": slot.filename, "analysis": None, "error": error})

    def analyze(self, slot: FileSlot, content: bytes, header_mode: str) -> dict:
        """Validate and analyze one file; a failure becomes a per-file error, not a failed batch."""
        self.batch_bytes += len(content)
        self._report({"stage": "security", "message": "Verificando a segurança do arquivo"}, slot)
        try:
            safe_name, file_type, encoding, security = validate_upload_detailed(slot.raw_filename, content)
            name = slot.filename or safe_name

            def report_progress(event: dict) -> None:
                self._report({**event, "file_type": file_type}, slot)

            analysis = analyze_file(name, file_type, content, encoding, self.csv_delimiter, self.decimal_separator,
                                    header_mode, relationship_frames=self.relationship_frames,
                                    relationship_budget=slot.relationship_budget,
                                    relationship_prefix=f"{slot.index}:{name}",
                                    security_metadata=security, progress_callback=report_progress)
            return self._close(slot, {"filename": name, "analysis": report_payload(analysis), "error": None})
        except (FileValidationError, AnalysisError) as exc:
            return self.fail(slot, str(exc))
        except Exception as exc:
            logger.error("Unexpected batch analysis failure; error_type=%s", type(exc).__name__)
            return self.fail(slot, UNEXPECTED_FILE_ERROR)

    def finish(self) -> dict:
        """Relate the analyzed files and return the batch payload."""
        frames = self.relationship_frames
        relationships = suggest_relationships(frames, []) if len(frames) > 1 else []
        _attach_relationships(self.results, relationships)
        frames.clear()
        if self.progress_callback:
            self.progress_callback({"stage": "finalizing", "current_file": self.total_files,
                                    "total_files": self.total_files,
                                    "message": "Finalizando relatório e relacionamentos"})
        return {"results": self.results, "file_count": len(self.results), "total_bytes": self.batch_bytes,
                "relationships": [
                    {**relation.model_dump(mode="json"),
                     "source_table": _strip_index(relation.source_table),
                     "target_table": _strip_index(relation.target_table)}
                    for relation in relationships
                ]}
