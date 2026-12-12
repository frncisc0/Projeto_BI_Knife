"""Regressions found analyzing the public DATATRAN files (PRF, 2021-2025): ~70 mil
accidents per file, 30 columns, ';' delimiter, decimal comma, time of day in its own
column. Each test fails on v3.1.0.
"""
import random
from io import BytesIO

import pandas as pd
from openpyxl import Workbook

from app.analyzers.date_parsing import parse_dates
from app.analyzers.schema_analyzer import infer_type
from app.core.config import get_settings
from app.services.analysis_service import analyze_file
from app.services.report_service import report_payload

UFS = ["MG", "SP", "PR", "SC", "RS", "BA"]
DIAS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]
TIPOS = ["Colisão traseira", "Tombamento", "Colisão frontal", "Atropelamento de Pedestre"]


def _datatran_csv(rows: int = 400, repeated: int = 0) -> bytes:
    rng = random.Random(7)
    lines = ["id;data_inversa;dia_semana;horario;uf;br;tipo_acidente;pessoas;mortos;feridos;latitude;longitude"]
    for index in range(rows):
        lines.append(";".join([
            str(500000 + index), f"2021-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}", rng.choice(DIAS),
            f"{rng.randrange(24):02d}:{rng.randrange(60):02d}:00", rng.choice(UFS), str(rng.choice([101, 116, 381])),
            rng.choice(TIPOS), str(rng.randint(1, 5)), str(rng.choice([0, 0, 0, 1])), str(rng.randint(0, 3)),
            f"-{rng.randint(5, 30)},{rng.randint(0, 999999):06d}", f"-{rng.randint(35, 60)},{rng.randint(0, 999999):06d}",
        ]))
    lines += lines[1:repeated + 1]
    return ("\n".join(lines) + "\n").encode("utf-8")


def _columns(report):
    return {column.name: column for column in report.tables[0].column_analyses}


# --- Time of day without a date ---------------------------------------------

def test_time_of_day_is_not_given_an_artificial_date():
    values = pd.Series(["08:30:00", "17:45", "23:59:59"])
    assert parse_dates(values).isna().all()
    assert infer_type(values, "horario") == "hora"


def test_full_timestamps_are_still_dates():
    assert infer_type(pd.Series(["2021-01-01 08:30:00", "2021-01-02 17:45:00"]), "momento") == "data/hora (texto)"
    assert infer_type(pd.Series(["01/02/2021", "15/03/2021"]), "data") == "data"


def test_horario_column_is_a_time_category_without_2026_dates():
    column = _columns(analyze_file("datatran.csv", "csv", _datatran_csv(), "utf-8", header_mode="true"))["horario"]
    assert column.inferred_type == "hora"
    assert column.semantic_role == "category"
    assert column.invalid_dates == 0
    assert "by_year" not in column.statistics.model_dump(exclude_none=True)


# --- Repeated rows are counted on the whole file, not on the sample -----------

def test_csv_repeated_rows_counted_over_whole_file_when_sampled(monkeypatch):
    monkeypatch.setattr(get_settings(), "max_cells_to_analyze", 12 * 100)  # 100 of 450 rows profiled
    report = analyze_file("datatran.csv", "csv", _datatran_csv(400, repeated=50), "utf-8", header_mode="true")
    table = report.tables[0]
    assert table.sampled and table.rows_analyzed == 100
    assert table.duplicate_rows == 50
    assert table.quality.uniqueness_pct == round(100 - 50 / 450 * 100, 1)
    assert report.quality.uniqueness_pct == table.quality.uniqueness_pct


def test_xlsx_repeated_rows_counted_over_whole_sheet_when_sampled(monkeypatch):
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["pedido", "cliente", "valor"])
    for index in range(300):
        sheet.append([index, f"C{index % 7}", index * 10])
    for index in range(30):
        sheet.append([index, f"C{index % 7}", index * 10])
    buffer = BytesIO()
    workbook.save(buffer)
    monkeypatch.setattr(get_settings(), "max_cells_to_analyze", 3 * 60)
    table = analyze_file("pedidos.xlsx", "xlsx", buffer.getvalue()).tables[0]
    assert table.sampled
    assert table.duplicate_rows == 30


# --- Dashboard pages for a CSV event table ----------------------------------

def test_csv_counts_are_measures_and_coordinates_are_not():
    columns = _columns(analyze_file("datatran.csv", "csv", _datatran_csv(), "utf-8", header_mode="true"))
    assert (columns["mortos"].semantic_role, columns["mortos"].semantic_role_confidence) == ("measure", "medium")
    assert columns["latitude"].semantic_role != "measure"
    assert columns["longitude"].semantic_role != "measure"
    assert columns["br"].semantic_role == "category"


def test_event_table_gets_row_count_measure_and_dashboard_pages():
    payload = report_payload(analyze_file("datatran.csv", "csv", _datatran_csv(), "utf-8", header_mode="true"))
    measures = [item["name"] for item in payload["semantic_model"]["measures"]]
    assert measures[0] == "Quantidade de registros"
    titles = [visual["title"] for page in payload["dashboard_blueprint"]["recommended_pages"]
              for visual in page["visuals"]]
    assert payload["dashboard_blueprint"]["recommended_pages"]
    assert "Quantidade de registros por uf" in titles
    assert not any("latitude" in title or "longitude" in title for title in titles)


# --- The score says what it measures -----------------------------------------

def test_quality_summary_says_business_rules_are_not_checked():
    payload = report_payload(analyze_file("datatran.csv", "csv", _datatran_csv(), "utf-8", header_mode="true"))
    assert "regras de negócio" in payload["human_summary"]["data_quality_summary"]
