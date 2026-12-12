from __future__ import annotations

from typing import Any

from app.core.text import fold
from app.models.analysis_models import FileAnalysis
from app.models.discovery_models import SemanticField, SemanticModel, SemanticTable


def _format(column: Any) -> str:
    inferred = fold(column.inferred_type)
    if "moeda" in inferred or any(word in fold(column.name) for word in ("custo", "valor", "risco", "salario", "passivo", "encargo", "retencao", "garantia")):
        return "currency"
    if "percent" in inferred or "percent" in fold(column.name) or "aderencia" in fold(column.name):
        return "percentage"
    if "inteiro" in inferred:
        return "integer"
    if "decimal" in inferred or "numer" in inferred:
        return "decimal"
    return "number"


def _evidence(column: Any) -> list[str]:
    return [
        f"Papel semântico do AnalysisResult: {column.semantic_role} ({column.semantic_role_confidence}).",
        f"Preenchimento: {column.completeness_pct:.1f}%; cardinalidade: {column.cardinality} ({column.distinct_count} valores distintos).",
    ]


def _confidence(column: Any, sampled: bool) -> str:
    confidence = column.semantic_role_confidence
    if column.completeness_pct < 70:
        confidence = "low"
    elif column.completeness_pct < 90 and confidence == "high":
        confidence = "medium"
    if sampled and confidence == "high":
        confidence = "medium"
    return confidence


def _field(table: Any, column: Any, role: str, reason: str, *, format: str | None = None) -> SemanticField:
    statistics = column.statistics.model_dump(mode="python")
    periods = int(statistics.get("periods", 0) or 0) if role in {"date", "datetime"} else None
    temporal_support = bool(role in {"date", "datetime"} and periods >= 3
                            and column.distinct_count >= 6 and column.completeness_pct >= 80)
    return SemanticField(
        table=table.name, name=column.name, role=role,
        confidence=_confidence(column, table.sampled), evidence=_evidence(column),
        reason=reason, format=format, distinct_count=column.distinct_count,
        completeness_pct=column.completeness_pct,
        temporal_periods=periods, temporal_support=temporal_support,
    )


def _table_kind(table: Any, dimensions: list[SemanticField], measures: list[SemanticField]) -> tuple[str, str, str]:
    existing = table.table_type or "tipo indeterminado"
    if existing != "tipo indeterminado":
        return existing, table.table_type_confidence, table.table_type_reason
    # Enrichment is deliberately conservative and keeps a confidence label.
    if measures and len(measures) >= len(dimensions):
        return "provável fato/transacional", "medium", "Predomínio de medidas reconhecidas sobre dimensões; classificação heurística baseada no AnalysisResult."
    if dimensions and len(dimensions) >= 2 and len(dimensions) > len(measures):
        return "provável dimensão/cadastro", "medium", "Predomínio de atributos categóricos; classificação heurística baseada no AnalysisResult."
    return existing, "low", table.table_type_reason


def _relationship_role(column_name: str, table_name: str, tables: dict[str, Any]) -> str:
    table = tables.get(table_name)
    if not table:
        return "unknown"
    column = next((item for item in table.column_analyses if item.name == column_name), None)
    return column.semantic_role if column else "unknown"


_DOMAIN_RULES = {
    "trabalhista": ("trabalh", "rescis", "admiss", "passivo"),
    "financeiro": ("custo", "valor", "faturamento", "encargo", "retencao", "garantia"),
    "contratos": ("contrato", "vigencia", "fornecedor", "contratada"),
    "recursos humanos": ("colaborador", "funcionario", "gestor", "salario"),
}


def _semantic_field(table: Any, column: Any) -> tuple[str, SemanticField] | None:
    """Classify one column as (dimension | measure | date | identifier, field); None when not eligible."""
    # Sensitive fields are intentionally excluded from discovery, even as names.
    if column.sensitive or column.empty or column.completeness_pct < 50:
        return None
    role = column.semantic_role
    if role == "category":
        if column.completeness_pct < 80 or column.distinct_count < 2 or column.distinct_count > 1000:
            return None
        reason = "Campo categórico com preenchimento e cardinalidade compatíveis com segmentação."
        return "dimension", _field(table, column, "dimension", reason)
    if role == "measure":
        reason = "Campo identificado como medida pelo papel semântico; alta unicidade não o transforma em chave."
        return "measure", _field(table, column, "measure", reason, format=_format(column))
    if role in {"date", "datetime"}:
        stats = column.statistics.model_dump(mode="python")
        period_count = int(stats.get("periods", 0) or 0)
        reason = (f"Campo data/hora com {period_count} períodos mensais observados; tendência só é elegível com pelo menos 3 períodos, 6 datas distintas e 80% de preenchimento."
                  if period_count else "Campo identificado como data/hora; sem evidência de cobertura em períodos suficiente para uma tendência.")
        return "date", _field(table, column, role, reason, format="date" if role == "date" else "datetime")
    if role in {"identifier", "code"}:
        classification = "identifier" if column.key_candidate else "possible_identifier"
        reason = ("Nome/papel semântico compatível e critérios de chave atendidos." if column.key_candidate
                  else "Nome/papel semântico de identificador; unicidade insuficiente ou ausente para confirmar chave.")
        return "identifier", _field(table, column, classification, reason)
    return None


ROW_COUNT_MEASURE = "Quantidade de registros"


def _row_count_measure(table: Any, dimensions: list[SemanticField], dates: list[SemanticField],
                       measures: list[SemanticField]) -> SemanticField | None:
    """Counting rows is the first question of an event table (accidents, orders, tickets):
    "how many per state, per weekday, per month?". It needs no numeric column, only a
    dimension or a usable date to break it down by."""
    if not table.rows or not (dimensions or any(date.temporal_support for date in dates)):
        return None
    if any(fold(field.name) == fold(ROW_COUNT_MEASURE) for field in measures):
        return None
    return SemanticField(
        table=table.name, name=ROW_COUNT_MEASURE, role="measure", confidence="medium",
        source="contagem de linhas",
        evidence=[f"A aba tem {table.rows:,} linhas; cada linha é contada como um registro (COUNTROWS no Power BI)."],
        reason=("Medida calculada, não uma coluna: conta as linhas da tabela. Renomeie conforme o que cada "
                "linha representa (por exemplo, acidentes ou pedidos)."),
        format="integer", completeness_pct=100.0,
    )


def _semantic_table(table: Any) -> SemanticTable:
    buckets: dict[str, list[SemanticField]] = {"dimension": [], "measure": [], "date": [], "identifier": []}
    for column in table.column_analyses:
        classified = _semantic_field(table, column)
        if classified is not None:
            bucket, candidate = classified
            buckets[bucket].append(candidate)
    table_dimensions, table_measures = buckets["dimension"], buckets["measure"]
    row_count = _row_count_measure(table, table_dimensions, buckets["date"], table_measures)
    if row_count is not None:
        table_measures.insert(0, row_count)
    kind, kind_confidence, kind_reason = _table_kind(table, table_dimensions, table_measures)
    evidence = [f"Classificação V1: {table.table_type} ({table.table_type_confidence})."]
    if len(table_dimensions) or len(table_measures):
        evidence.append(f"Semantic layer: {len(table_dimensions)} dimensões e {len(table_measures)} medidas elegíveis.")
    return SemanticTable(
        name=table.name, table_type=kind, confidence=kind_confidence, evidence=evidence,
        reason=kind_reason, dimensions=table_dimensions, measures=table_measures,
        dates=buckets["date"], identifiers=buckets["identifier"],
    )


def _table_warnings(table: Any) -> list[str]:
    warnings = []
    if table.sampled:
        warnings.append(f"A semântica da aba '{table.name}' foi inferida sobre uma amostra.")
    if table.status not in {"completed", "completed_empty"}:
        warnings.append(f"A aba '{table.name}' não foi analisada integralmente (status: {table.status}).")
    return warnings


def _semantic_relationships(analysis: FileAnalysis) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Relationships between non-measure columns, and those that involve an identifier (possible FKs)."""
    by_name: dict[str, Any] = {table.name: table for table in analysis.tables}
    relationships: list[dict[str, Any]] = []
    possible_foreign_keys: list[dict[str, Any]] = []
    for relationship in analysis.relationships:
        source_role = _relationship_role(relationship.source_column, relationship.source_table, by_name)
        target_role = _relationship_role(relationship.target_column, relationship.target_table, by_name)
        if source_role == "measure" or target_role == "measure":
            continue
        item = {
            "source_table": relationship.source_table, "source_column": relationship.source_column,
            "target_table": relationship.target_table, "target_column": relationship.target_column,
            "confidence": relationship.confidence, "reason": relationship.reason,
            "relationship_type": relationship.cardinality,
        }
        relationships.append(item)
        if {source_role, target_role} & {"identifier", "code"}:
            possible_foreign_keys.append(item)
    return relationships, possible_foreign_keys


def _business_domains(analysis: FileAnalysis) -> list[str]:
    names = " ".join([table.name for table in analysis.tables] + [column.name for table in analysis.tables for column in table.column_analyses])
    normalized_names = fold(names)
    return [domain for domain, terms in _DOMAIN_RULES.items() if any(fold(term) in normalized_names for term in terms)]


def _dominant_type(semantic_tables: list[SemanticTable]) -> str:
    all_types = [table.table_type for table in semantic_tables]
    if all_types and all(item.startswith("provável fato") or "transacional" in item for item in all_types):
        return "provável fato/transacional"
    if all_types and all("dimensão" in item or "cadastro" in item for item in all_types):
        return "provável dimensão/cadastro"
    return "desconhecida"


def build_semantic_model(analysis: FileAnalysis) -> SemanticModel:
    """Build a semantic view strictly from the completed AnalysisResult metadata."""
    semantic_tables = [_semantic_table(table) for table in analysis.tables]
    warnings = [warning for table in analysis.tables for warning in _table_warnings(table)]
    relationships, possible_foreign_keys = _semantic_relationships(analysis)
    if not semantic_tables:
        warnings.append("Nenhuma tabela produziu evidência semântica suficiente.")
    dominant_type = _dominant_type(semantic_tables)
    return SemanticModel(
        tables=semantic_tables, table_type=dominant_type,
        table_type_confidence="medium" if dominant_type != "desconhecida" else "low",
        dimensions=[field for table in semantic_tables for field in table.dimensions],
        measures=[field for table in semantic_tables for field in table.measures],
        dates=[field for table in semantic_tables for field in table.dates],
        identifiers=[field for table in semantic_tables for field in table.identifiers],
        possible_foreign_keys=possible_foreign_keys, relationships=relationships,
        business_domains=_business_domains(analysis), semantic_warnings=list(dict.fromkeys(warnings)),
    )
