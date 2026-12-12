
import pandas as pd

from app.analyzers.date_parsing import is_time_of_day, parse_dates
from app.analyzers.statistics_analyzer import numeric_values
from app.core.text import tokens

# Term sets are matched against accent-folded tokens (app.core.text.tokens), so they hold unaccented words.
IDENTIFIER_TERMS = frozenset({"id", "codigo", "chave", "contrato", "numero", "cpf", "cnpj", "pedido", "processo"})
SEMANTIC_IDENTIFIER_TERMS = {"id", "codigo", "cod", "chave", "contrato", "cpf", "cnpj", "pedido", "sku", "registro", "matricula"}
MEASURE_TERMS = {
    "custo", "valor", "risco", "faturamento", "salario", "encargo", "retencao", "garantia", "passivo",
    "aderencia", "conformidade", "processo", "quantidade", "qtd", "colaborador", "colaboradores", "count", "total",
    "amount", "cost", "revenue", "salary", "charge", "withholding", "liability",
}
CATEGORY_TERMS = {
    "rodovia", "br", "empresa", "contratada", "gestor", "diretoria", "gerencia", "status", "funcao", "linha", "negocio",
    "department", "departamento", "area", "fornecedor", "supplier", "manager", "company",
}
# Coordinates are numeric but never additive: summing or averaging them answers no question.
GEO_COORDINATE_TERMS = {"latitude", "longitude", "lat", "lng", "lon", "coordenada", "coordenadas"}
SENSITIVE_NAME_CATEGORIES = {
    "cpf": {"cpf"}, "cnpj": {"cnpj"}, "telefone": {"telefone", "celular", "phone", "mobile", "whatsapp"},
    "email": {"email", "mail"}, "rg": {"rg"}, "documento": {"documento", "document", "national_id", "ssn",
                                                         "cnh", "passaporte", "passport", "pis", "nis"},
    "remuneração": {"salario", "salary", "salarios", "remuneracao", "proventos", "vencimentos", "wage", "wages"},
    "dados bancários": {"agencia", "pix", "iban", "swift", "cartao", "card"},
    "nascimento": {"nascimento", "birth", "birthday", "birthdate", "dob"},
    "endereço": {"endereco", "address", "logradouro"},
}
# Ambiguous terms are personal only together with a personal context:
# "nome" alone or "nome_cliente" is personal; "nome_produto" is not.
_PERSONAL_CONTEXT = {"cliente", "customer", "completo", "full", "colaborador", "funcionario", "employee",
                     "pessoa", "person", "usuario", "user", "contato", "contact", "responsavel", "mae", "pai",
                     "titular", "paciente", "aluno", "candidato", "beneficiario", "social", "solicitante",
                     "fornecedor_pf", "dependente", "conjuge", "segurado", "motorista", "vendedor", "gestor"}
_AMBIGUOUS_PERSONAL_TERMS = {
    "nome": ({"nome", "name", "first", "last", "sobrenome", "surname"}, "nome"),
    "conta": ({"conta", "account"}, "dados bancários"),
}
_BANK_CONTEXT = {"bancaria", "bancario", "banco", "bank", "corrente", "poupanca", "deposito", "checking", "savings"}


def sensitivity_details(column_name: str, series: pd.Series | None = None, physical: str | None = None,
                        inferred: str | None = None, role: str | None = None,
                        confidence: str | None = None) -> tuple[str | None, str | None, str]:
    name_tokens = tokens(column_name)
    for category, terms in SENSITIVE_NAME_CATEGORIES.items():
        if name_tokens & terms:
            return f"O nome da coluna identifica diretamente um dado pessoal ({category}).", category, "high"
    name_terms, name_category = _AMBIGUOUS_PERSONAL_TERMS["nome"]
    if name_tokens & name_terms and (name_tokens <= name_terms | {"de", "do", "da"} or name_tokens & _PERSONAL_CONTEXT):
        return f"O nome da coluna indica um dado pessoal ({name_category}).", name_category, "high"
    account_terms, account_category = _AMBIGUOUS_PERSONAL_TERMS["conta"]
    if name_tokens & account_terms and name_tokens & _BANK_CONTEXT:
        return f"O nome da coluna indica um dado pessoal ({account_category}).", account_category, "high"
    # Content-pattern detection is limited to e-mail text. Numeric formatting alone
    # cannot distinguish phone/document identifiers from amounts, ranks, or scores.
    if (series is not None and physical == "string" and inferred in {"categórico", "texto"}
            and role in {"text", "category", "unknown"}):
        sample = series.dropna().astype(str).str.strip().head(1000)
        if len(sample) >= 2:
            match_rate = sample.str.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", case=False).mean()
            if match_rate >= 0.8:
                pattern_confidence = "high" if match_rate >= 0.95 and len(sample) >= 5 and confidence == "high" else "medium"
                return "Os valores de texto têm formato consistente de e-mail.", "email", pattern_confidence
    return None, None, "low"


def sensitive_reason(column_name: str, series: pd.Series | None = None) -> str | None:
    return sensitivity_details(column_name, series, physical_type(series) if series is not None else None,
                               infer_type(series, column_name) if series is not None else None,
                               None, None)[0]


def infer_type(series: pd.Series, column_name: str = "") -> str:
    values = series.dropna()
    if values.empty:
        return "vazio"
    normalized_name = column_name.casefold()
    text_values = values.astype(str).str.strip()
    if text_values.str.endswith("%").mean() >= 0.8 or "percent" in normalized_name or "percentual" in normalized_name:
        return "percentual"
    if text_values.str.contains(r"R\$|\$|€|£", regex=True).mean() >= 0.5 or any(token in normalized_name for token in ("valor", "preco", "preço", "salario", "salário", "custo", "receita", "amount")):
        if pd.api.types.is_numeric_dtype(series.dtype) or numeric_values(values).notna().mean() >= 0.8:
            return "moeda"
    if pd.api.types.is_bool_dtype(series.dtype):
        return "booleano"
    if pd.api.types.is_integer_dtype(series.dtype):
        if _has_identifier_term(normalized_name) and series.nunique(dropna=True) / max(1, len(series)) >= 0.5:
            return "identificador"
        return "inteiro"
    if pd.api.types.is_numeric_dtype(series.dtype):
        return "decimal"
    numeric = numeric_values(values)
    if not numeric.empty and numeric.notna().mean() >= 0.8:
        if _has_identifier_term(normalized_name) and numeric.nunique() / max(1, len(values)) >= 0.5:
            return "identificador"
        return "numérico (texto)"
    if is_time_of_day(text_values).mean() >= 0.8:
        return "hora"
    parsed_dates = parse_dates(values)
    if parsed_dates.notna().mean() >= 0.8:
        return "data/hora (texto)" if (parsed_dates.dt.hour != 0).any() else "data"
    if text_values.str.casefold().isin({"true", "false", "yes", "no", "sim", "não", "nao"}).mean() >= 0.8:
        return "booleano"
    return "categórico"


def type_confidence(series: pd.Series, inferred_type: str) -> str:
    if inferred_type == "vazio":
        return "low"
    if inferred_type in {"identificador", "moeda", "percentual", "numérico (texto)", "data/hora (texto)"}:
        return "medium"
    if pd.api.types.is_numeric_dtype(series.dtype) or pd.api.types.is_bool_dtype(series.dtype) or pd.api.types.is_datetime64_any_dtype(series.dtype):
        return "high"
    non_null = series.dropna()
    if inferred_type in {"data", "booleano"} and len(non_null) > 0:
        return "medium"
    return "medium" if len(non_null) >= 5 else "low"


def type_reason(series: pd.Series, column_name: str, inferred_type: str) -> str:
    values = series.dropna()
    if inferred_type == "vazio":
        return "A coluna não contém valores não nulos na amostra analisada."
    if inferred_type == "identificador":
        return "Tipo numérico com alta unicidade e nome compatível com identificador." \
            if _has_identifier_term(column_name.casefold()) else "Alta unicidade sugere um identificador; confirme a regra de negócio."
    if inferred_type == "moeda":
        return "Valores numéricos e/ou nome da coluna sugerem medida monetária."
    if inferred_type == "percentual":
        return "Valores ou nome da coluna sugerem percentual."
    if "numérico (texto)" == inferred_type:
        rate = numeric_values(values).notna().mean() * 100
        return f"{rate:.1f}% dos valores de texto podem ser convertidos em números."
    if inferred_type == "hora":
        rate = is_time_of_day(values.astype(str).str.strip()).mean() * 100
        return (f"{rate:.1f}% dos valores são horários sem data (hh:mm ou hh:mm:ss); "
                "não recebem data artificial. No Power BI, use o tipo Hora.")
    if "data" in inferred_type:
        rate = parse_dates(values).notna().mean() * 100
        return f"{rate:.1f}% dos valores correspondem a datas interpretáveis."
    if inferred_type == "booleano":
        return "Os valores são booleanos ou correspondem a rótulos booleanos conhecidos."
    if inferred_type in {"inteiro", "decimal"}:
        return "O tipo numérico foi inferido pelo leitor do arquivo."
    return "Os valores não atenderam aos critérios de tipo numérico, data ou booleano; foram tratados como categoria."


def physical_type(series: pd.Series) -> str:
    dtype = series.dtype
    if pd.api.types.is_bool_dtype(dtype):
        return "boolean"
    if pd.api.types.is_integer_dtype(dtype):
        return "integer"
    if pd.api.types.is_numeric_dtype(dtype):
        return "number"
    if pd.api.types.is_datetime64_any_dtype(dtype):
        return "datetime"
    if isinstance(dtype, pd.CategoricalDtype):
        return "category"
    # CSV cells are retained as text to avoid pandas stripping leading zeros.
    # Still report their apparent physical numeric type when every populated
    # value is safely numeric and has no zero-padded integer representation.
    if pd.api.types.is_string_dtype(dtype) or pd.api.types.is_object_dtype(dtype):
        values = series.dropna().astype(str).str.strip()
        if not values.empty and values.str.fullmatch(r"[+-]?(?:0|[1-9]\d*)").all():
            return "integer"
        if not values.empty and not values.str.match(r"[+-]?0\d+").any() and numeric_values(values).notna().all():
            return "number"
    if pd.api.types.is_string_dtype(dtype) or pd.api.types.is_object_dtype(dtype):
        return "string"
    return "unknown"


def semantic_role(series: pd.Series, column_name: str, inferred_type: str) -> tuple[str, str]:
    """Infer a cautious semantic role from the header, physical values, and their pattern."""
    values = series.dropna()
    if values.empty:
        return "unknown", "low"
    name_tokens = tokens(column_name)
    quantity_context = bool(name_tokens & {"quantidade", "qtd", "colaborador", "colaboradores"})
    identifier_hint = bool(name_tokens & SEMANTIC_IDENTIFIER_TERMS) or ("numero" in name_tokens and not quantity_context)
    measure_hint = bool(name_tokens & MEASURE_TERMS)
    category_hint = bool(name_tokens & CATEGORY_TERMS)

    if "data/hora" in inferred_type:
        return "datetime", "medium"
    if "data" in inferred_type:
        return "date", "medium"
    if inferred_type == "booleano":
        return "boolean", "medium"
    if inferred_type == "hora":
        # Time of day without a date: a grouping attribute (e.g. accidents by hour), never a timeline.
        return "category", "medium"

    if name_tokens & GEO_COORDINATE_TERMS:
        return "unknown", "medium"

    numeric_ratio = _numeric_compatibility(values)
    unique_ratio = values.nunique(dropna=True) / max(1, len(values))

    # A quantity phrase takes precedence over the generic word "número".
    if quantity_context and numeric_ratio >= 0.8:
        return "measure", "high" if numeric_ratio == 1.0 and len(values) >= 5 else "medium"

    # Explicit identifier semantics do not imply that the column is a table key.
    if identifier_hint:
        return "identifier", "high" if inferred_type == "identificador" else "medium"

    if measure_hint:
        if numeric_ratio >= 0.8:
            return "measure", "high" if numeric_ratio == 1.0 and len(values) >= 5 else "medium"
        if category_hint:
            return "category", "medium"
        return "unknown", "low"

    if category_hint:
        if not pd.api.types.is_numeric_dtype(series.dtype):
            return "category", "high" if len(values) >= 5 else "medium"
        if unique_ratio <= 0.8 or values.nunique(dropna=True) <= 20:
            return "category", "medium"
        return "unknown", "low"

    if inferred_type in {"moeda", "percentual", "inteiro", "decimal"} and numeric_ratio >= 0.8:
        return "measure", "medium" if len(values) >= 5 else "low"
    if inferred_type == "numérico (texto)" and numeric_ratio >= 0.8:
        # CSV cells are kept as text on purpose, so clean numbers there are as reliable as
        # numeric cells of a workbook; only mixed or formatted text stays low.
        clean = numeric_ratio == 1.0 and len(values) >= 5 and physical_type(series) in {"integer", "number"}
        return "measure", "medium" if clean else "low"
    if unique_ratio <= 0.5:
        return "category", "medium" if len(values) >= 5 else "low"
    text = values.astype(str).str.strip()
    if text.str.len().median() >= 40:
        return "text", "medium"
    if unique_ratio >= 0.9 and len(values) >= 5:
        return "text", "low"
    return "unknown", "low"


def _numeric_compatibility(values: pd.Series) -> float:
    """Return the fraction of values that are numeric or clearly formatted as numbers."""
    if values.empty:
        return 0.0
    if pd.api.types.is_numeric_dtype(values.dtype):
        return 1.0
    text = values.astype(str).str.strip()
    formatted_number = text.str.fullmatch(r"(?i)[\sR$€£+\-()?0-9.,%]+")
    if not formatted_number.any():
        return 0.0
    parsed = numeric_values(values.loc[formatted_number]).notna().sum()
    return float(parsed / len(values))


def _has_identifier_term(name: str) -> bool:
    return bool(tokens(name) & IDENTIFIER_TERMS)
