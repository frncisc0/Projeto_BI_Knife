"""Executive PDF export from the finished report payload; never reads source files."""

from __future__ import annotations

from html import escape
from io import BytesIO
from types import SimpleNamespace
from typing import Any


def _safe(value: Any, fallback: str = "-") -> str:
    return escape(str(value if value is not None else fallback)).replace("\n", "<br/>")


def _reports(batch: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    return [(str(item.get("filename") or item.get("analysis", {}).get("filename") or "Arquivo"), item["analysis"])
            for item in batch.get("results", []) if isinstance(item.get("analysis"), dict)]


def _status(value: Any) -> str:
    return {"completed": "Concluída", "partial": "Parcial", "failed": "Falha"}.get(str(value), str(value or "-"))


def _confidence(value: Any) -> str:
    return {"high": "alta", "medium": "média", "low": "baixa"}.get(str(value), "não disponível")


def _duration(value: Any) -> str:
    try:
        seconds = max(0, int(value)) / 1000
    except (TypeError, ValueError):
        seconds = 0
    if seconds >= 60:
        return f"{int(seconds // 60):02d}:{int(seconds % 60):02d} min"
    return f"{seconds:.1f} s".replace(".", ",")


_SEVERITY_LABELS = {"critical": "Problema crítico", "attention": "Atenção", "information": "Informação"}
_SEVERITY_NAMES = {"critical": "Crítico", "attention": "Atenção", "information": "Informação"}
_KEY_LABELS = {"strong_candidate": "Candidato forte", "possible_identifier": "Possível identificador",
               "high_uniqueness_measure": "Medida única; não chave",
               "high_uniqueness_unconfirmed": "Unicidade sem evidência", "not_candidate": "-"}


def _kit() -> SimpleNamespace:
    """ReportLab classes and paragraph styles for one report.

    ReportLab is imported here, not at module level, so a missing dependency only
    disables the PDF export (HTTP 503) instead of the whole application."""
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        KeepTogether,
        LongTable,
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    ink = colors.HexColor("#17231D")
    green = colors.HexColor("#176B3D")
    muted = colors.HexColor("#617168")
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="ReportTitle", parent=styles["Title"], fontName="Helvetica-Bold",
                              fontSize=24, leading=29, textColor=ink, alignment=TA_LEFT, spaceAfter=4))
    styles.add(ParagraphStyle(name="Section", parent=styles["Heading2"], fontName="Helvetica-Bold",
                              fontSize=15, leading=19, textColor=green, spaceBefore=13, spaceAfter=8,
                              keepWithNext=True))
    styles.add(ParagraphStyle(name="SmallText", parent=styles["BodyText"], fontSize=8.5,
                              leading=12, textColor=muted))
    styles.add(ParagraphStyle(name="TableText", parent=styles["BodyText"], fontSize=8,
                              leading=10, textColor=ink, wordWrap="CJK"))
    styles.add(ParagraphStyle(name="AlertText", parent=styles["BodyText"], fontSize=9,
                              leading=13, textColor=ink, spaceAfter=3))
    return SimpleNamespace(
        colors=colors, A4=A4, mm=mm, styles=styles, green=green, muted=muted,
        pale=colors.HexColor("#EEF6F0"), KeepTogether=KeepTogether, LongTable=LongTable, PageBreak=PageBreak,
        Paragraph=Paragraph, SimpleDocTemplate=SimpleDocTemplate, Spacer=Spacer, Table=Table,
        TableStyle=TableStyle,
    )


def _p(k: SimpleNamespace, text: str, style: str) -> Any:
    return k.Paragraph(text, k.styles[style])


def _table(k: SimpleNamespace, rows: list[list[Any]], widths_mm: list[float], long: bool = True) -> Any:
    return _simple_table(rows, k.LongTable if long else k.Table, k.TableStyle, k.Paragraph, k.styles,
                         [width * k.mm for width in widths_mm], repeat_rows=1 if long else 0)


def _cover(reports: list[tuple[str, dict[str, Any]]], k: SimpleNamespace) -> list[Any]:
    story = [_p(k, "BI SWISS KNIFE", "SmallText"), k.Spacer(1, 3 * k.mm),
             _p(k, "Relatório de Diagnóstico de Dados", "ReportTitle"),
             _p(k, "Resumo executivo gerado localmente a partir do resultado da análise.", "SmallText"),
             k.Spacer(1, 6 * k.mm)]
    for filename, report in reports:
        story.extend([_p(k, f"Arquivo: {_safe(filename)}", "Heading3"),
                      _p(k, f"Data da análise: {_safe(report.get('analyzed_at'))} &nbsp; | &nbsp; "
                            f"Tempo: {_safe(_duration(report.get('processing_time_ms', 0)))} &nbsp; | &nbsp; "
                            f"Status: {_safe(_status(report.get('status')))}", "SmallText")])
    return story


def _executive_quality(human: dict[str, Any], quality: dict[str, Any], k: SimpleNamespace) -> list[Any]:
    story = [_p(k, "Qualidade dos dados", "Heading3"),
             _p(k, _safe(human.get("data_quality_summary", quality.get("classification", "Qualidade não informada."))),
                "BodyText")]
    components = human.get("quality_components", [])
    if components:
        component_rows = [["Aspecto", "Resultado", "O que significa"]]
        component_rows.extend([[item.get("name", "-"), f"{item.get('value', '-') }%", item.get("description", "-")]
                               for item in components])
        story.append(_table(k, component_rows, [37, 26, 100]))
    else:
        story.append(_p(k, f"Qualidade geral: {_safe(quality.get('score', '-'))}/100 · "
                           f"{_safe(quality.get('classification', '-'))}.", "SmallText"))
    return story


def _executive_findings(human: dict[str, Any], k: SimpleNamespace) -> list[Any]:
    story = [_p(k, "Principais descobertas", "Heading3")]
    findings = human.get("key_findings", [])
    for item in findings[:6]:
        story.append(k.KeepTogether([_p(k,
            f"<b>{_safe(item.get('title'))}</b> · {_safe(item.get('importance'))} · {_safe(item.get('type'))}<br/>"
            f"{_safe(item.get('description'))}<br/><font color='#617168'>Por que: {_safe(item.get('why'))}</font>",
            "AlertText"), k.Spacer(1, 2 * k.mm)]))
    if not findings:
        story.append(_p(k, "Não há análises prioritárias com evidência suficiente para destacar.", "SmallText"))

    story.append(_p(k, "Pontos de atenção", "Heading3"))
    attention = human.get("attention_points", [])
    for point in attention[:12]:
        story.append(_p(k, f"<b>{_safe(_SEVERITY_LABELS.get(point.get('severity'), 'Informação'))}</b> · "
                           f"{_safe(point.get('message'))}", "AlertText"))
    if not attention:
        story.append(_p(k, "Nenhum ponto de atenção foi registrado.", "SmallText"))

    story.append(_p(k, "O que pode ser analisado", "Heading3"))
    opportunities = human.get("analysis_opportunities", [])
    for group in opportunities:
        questions = group.get("questions", [])[:6]
        story.append(_p(k, f"<b>{_safe(group.get('category'))}</b>: "
                           f"{_safe(' · '.join(str(question) for question in questions))}", "SmallText"))
    if not opportunities:
        story.append(_p(k, "Não foram encontradas oportunidades com evidência suficiente.", "SmallText"))
    return story


def _executive_dashboard(human: dict[str, Any], report: dict[str, Any], k: SimpleNamespace) -> list[Any]:
    blueprint = report.get("dashboard_blueprint") or {}
    story = [_p(k, "Dashboard recomendado", "Heading3"),
             _p(k, _safe(human.get("dashboard_summary", blueprint.get("objective", "Não há recomendação de dashboard."))),
                "BodyText")]
    if blueprint.get("audience"):
        story.append(_p(k, f"Público: {_safe(blueprint.get('audience'))}", "SmallText"))
    for page in blueprint.get("recommended_pages", [])[:5]:
        story.append(_p(k, f"<b>{_safe(page.get('name'))}</b> — {_safe(page.get('purpose'))}", "SmallText"))
    kpi_names = [item.get("name", "") for item in blueprint.get("kpis", [])[:6]]
    if kpi_names:
        story.append(_p(k, f"Indicadores priorizados: {_safe(', '.join(kpi_names))}", "SmallText"))
    return story


def _executive_section(filename: str, report: dict[str, Any], k: SimpleNamespace) -> list[Any]:
    """Plain-language summary of one file: findings, quality, attention points and dashboard."""
    human = report.get("human_summary") or {}
    story = [_p(k, "Resumo Executivo", "Section"),
             _p(k, _safe(human.get("executive_summary", f"Análise do arquivo {filename}.")), "BodyText"),
             k.Spacer(1, 3 * k.mm)]
    if human.get("what_was_found"):
        story.append(_p(k, "O que encontramos", "Heading3"))
        for finding in human.get("what_was_found", [])[:12]:
            story.append(_p(k, f"• {_safe(finding)}", "SmallText"))
    story += _executive_quality(human, report.get("quality", {}), k)
    story += _executive_findings(human, k)
    story += _executive_dashboard(human, report, k)
    return story


def _structure_section(reports: list[tuple[str, dict[str, Any]]], k: SimpleNamespace) -> list[Any]:
    story = [k.PageBreak(), _p(k, "Detalhes técnicos", "Section"),
             _p(k, "A partir desta seção, o relatório apresenta estrutura, métricas, evidências e informações de segurança para revisão técnica.", "SmallText"),
             _p(k, "Compreensão estrutural das tabelas", "Heading3")]
    for filename, report in reports:
        for profile in report.get("structure_profiles", []):
            grain = profile.get("grain_hypothesis") or {}
            story.append(_p(k, f"<b>{_safe(filename)} / {_safe(profile.get('table_name'))}</b> · "
                               f"{_safe(profile.get('summary'))}", "AlertText"))
            story.append(_p(k, f"O que cada linha pode representar: {_safe(grain.get('label'))} "
                               f"(confiança {_safe(_confidence(grain.get('confidence')))}). "
                               f"Evidências: {_safe('; '.join(grain.get('evidence', [])))} "
                               f"Limitações: {_safe('; '.join(grain.get('limitations', [])))}", "SmallText"))
            for hypothesis in profile.get("table_type_hypotheses", []):
                story.append(_p(k, f"Tipo estrutural possível: {_safe(hypothesis.get('label'))} "
                                   f"(confiança {_safe(_confidence(hypothesis.get('confidence')))}). "
                                   f"{_safe('; '.join(hypothesis.get('evidence', [])))}", "SmallText"))
    return story


def _all_alerts(reports: list[tuple[str, dict[str, Any]]]) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    return [(table, alert) for _, report in reports for table in report.get("tables", [])
            for alert in table.get("quality", {}).get("alerts", []) if alert.get("severity") != "ok"]


def _summary_and_quality(reports: list[tuple[str, dict[str, Any]]], k: SimpleNamespace) -> list[Any]:
    """Sections 1 (totals) and 2 (quality dimensions per file)."""
    tables = [table for _, report in reports for table in report.get("tables", [])]
    metrics = [("Abas", len(tables)),
               ("Registros avaliados", sum(int(table.get("rows_analyzed", 0) or 0) for table in tables)),
               ("Colunas", sum(int(table.get("columns", 0) or 0) for table in tables)),
               ("Tipos de pontos de atenção", len(_all_alerts(reports)))]
    story = [_p(k, "1. Resumo", "Section"),
             _metric_table(metrics, k.Table, k.TableStyle, k.colors, k.pale, k.styles),
             _p(k, "O score resume regras heurísticas. Uma aba auxiliar, template ou destinada a preenchimento pode ter score baixo sem representar erro; interprete as dimensões e os alertas no contexto.", "SmallText"),
             _p(k, "2. Qualidade dos dados", "Section")]
    for filename, report in reports:
        quality = report.get("quality", {})
        score = _safe(quality.get("score", "-"))
        story.append(_p(k, f"{_safe(filename)} - {score}/100 · {_safe(quality.get('classification'))}", "Heading4"))
        dimensions = [("Dimensão", "Resultado"),
                      ("Completude", f"{_safe(quality.get('completeness_pct'))}%"),
                      ("Unicidade", f"{_safe(quality.get('uniqueness_pct'))}%"),
                      ("Consistência", f"{_safe(quality.get('consistency_pct'))}%"),
                      ("Validade", f"{_safe(quality.get('validity_pct'))}%")]
        if quality.get("integrity_assessed"):
            dimensions.append(("Integridade", f"{_safe(quality.get('integrity_pct'))}%"))
        story.append(_table(k, dimensions, [67, 70], long=False))
    return story


def _alerts_section(reports: list[tuple[str, dict[str, Any]]], k: SimpleNamespace) -> list[Any]:
    story = [_p(k, "3. Principais pontos de atenção", "Section")]
    all_alerts = _all_alerts(reports)
    for table, alert in all_alerts[:30]:
        count = alert.get("count")
        count_text = f" - {int(count):,} ocorrência(s)".replace(",", ".") if isinstance(count, (int, float)) and count else ""
        message = _safe(alert.get("message", "Ponto para revisão"))
        title = _SEVERITY_NAMES.get(alert.get("severity"), "Informação")
        affected = (f"<br/>Colunas afetadas: {_safe(alert.get('affected_columns'))}."
                    if alert.get("affected_columns") else "")
        recommendation = _safe(alert.get("recommendation", "Revise o contexto antes de interpretar como problema."))
        paragraph = _p(k, f"<b>{title}{count_text}</b> · {message}{affected}<br/>Aba: {_safe(table.get('name'))}. "
                          f"{recommendation}", "AlertText")
        story.append(k.KeepTogether([paragraph, k.Spacer(1, 2 * k.mm)]))
    if not all_alerts:
        story.append(_p(k, "Nenhum alerta de qualidade foi registrado.", "BodyText"))
    return story


def _sheets_and_columns(reports: list[tuple[str, dict[str, Any]]], k: SimpleNamespace) -> list[Any]:
    """Sections 4 (sheets) and 5 (column structure and identifier candidates)."""
    sheet_rows = [["Arquivo / aba", "Linhas disponíveis / avaliadas", "Colunas", "Qualidade", "Pontos de atenção"]]
    column_rows = [["Arquivo / aba / coluna", "Tipo físico", "Tipo inferido", "Papel", "Nulos"]]
    candidates = []
    for filename, report in reports:
        for table in report.get("tables", []):
            alerts = sum(1 for alert in table.get("quality", {}).get("alerts", []) if alert.get("severity") != "ok")
            sheet_rows.append([f"{filename} / {table.get('name', '-')}",
                               f"{table.get('rows_available', table.get('rows', 0))} / {table.get('rows_analyzed', 0)}",
                               str(table.get("columns", 0)),
                               f"{table.get('quality', {}).get('classification', '-')} ({table.get('quality', {}).get('score', 0)}/100)",
                               str(alerts)])
            for column in table.get("column_analyses", []):
                label = f"{filename} / {table.get('name', '-')} / {column.get('name', '-')}"
                role = f"{column.get('semantic_role', '-')}\n{_KEY_LABELS.get(column.get('key_assessment', 'not_candidate'), '-')}"
                column_rows.append([label, column.get("physical_type") or column.get("original_type", "-"),
                                    column.get("inferred_type", "-"), role,
                                    f"{column.get('null_count', 0)} ({column.get('null_pct', 0)}%)"])
            for candidate in table.get("key_candidates", []):
                labels = " + ".join(str(name) for name in candidate.get("columns", []))
                reasons = "; ".join(candidate.get("reasons", []))
                candidates.append(_p(k, f"Possível identificador em {_safe(filename)} / {_safe(table.get('name'))}: "
                                        f"{_safe(labels)} · {_safe(candidate.get('assessment', 'possible_identifier'))} · "
                                        f"{_safe(candidate.get('uniqueness_pct', '-'))}% único. {_safe(reasons)}",
                                     "SmallText"))
    return [_p(k, "4. Abas analisadas", "Section"), _table(k, sheet_rows, [55, 38, 17, 39, 27]),
            _p(k, "5. Estrutura das colunas", "Section"), _table(k, column_rows, [61, 25, 37, 31, 22]),
            *candidates]


def _relationships_section(reports: list[tuple[str, dict[str, Any]]], k: SimpleNamespace) -> list[Any]:
    story = [_p(k, "6. Relações potenciais", "Section")]
    relationships = [(filename, relationship) for filename, report in reports
                     for relationship in report.get("relationships", [])]
    if not relationships:
        return [*story, _p(k, "Nenhuma relação com evidência suficiente foi sugerida.", "BodyText")]
    relation_rows = [["Arquivo", "Origem", "Destino", "Correspondência", "Evidência"]]
    for filename, relationship in relationships:
        relation_rows.append([filename,
                              f"{relationship.get('source_table')}.{relationship.get('source_column')}",
                              f"{relationship.get('target_table')}.{relationship.get('target_column')}",
                              f"{relationship.get('coverage_pct')}% · {relationship.get('cardinality')}",
                              relationship.get("reason", "Possível relação; confirme a regra de negócio.")])
    return [*story, _table(k, relation_rows, [30, 35, 35, 29, 47])]


def _opportunities_section(reports: list[tuple[str, dict[str, Any]]], k: SimpleNamespace) -> list[Any]:
    story = [_p(k, "7. Principais oportunidades de análise", "Section")]
    for filename, report in reports:
        candidates = (report.get("insights") or {}).get("items", [])
        candidates = [item for item in candidates if item.get("priority") in {"high", "medium"}]
        candidates.sort(key=lambda item: (0 if item.get("priority") == "high" else 1, item.get("type", ""), item.get("title", "")))
        if not candidates:
            story.append(_p(k, f"{_safe(filename)}: não há sugestões com evidência suficiente.", "SmallText"))
            continue
        story.append(_p(k, _safe(filename), "Heading4"))
        for item in candidates[:8]:
            refs = [*item.get("dimensions", []), *item.get("measures", []), *item.get("dates", [])]
            fields = ", ".join(f"{ref.get('table')}.{ref.get('column')}" for ref in refs)
            story.append(k.KeepTogether([_p(k,
                f"<b>{_safe(item.get('title'))}</b> · {_safe(item.get('priority'))} · confiança {_safe(item.get('confidence'))}<br/>"
                f"Pergunta: {_safe(item.get('business_question'))}<br/>Campos: {_safe(fields)}<br/>"
                f"Visual: {_safe(item.get('visual'))}<br/>Por que: {_safe(item.get('reason'))}", "AlertText"),
                k.Spacer(1, 2 * k.mm)]))
        blueprint = report.get("dashboard_blueprint") or {}
        story.append(_p(k, "Blueprint sugerido de dashboard", "Heading4"))
        for page in blueprint.get("recommended_pages", [])[:4]:
            story.append(_p(k, f"• <b>{_safe(page.get('name'))}</b>: {_safe(page.get('purpose'))}", "SmallText"))
        kpis = (report.get("kpis") or {}).get("suggested", [])
        kpi_names = [item.get("name", "") for item in kpis if item.get("priority") in {"high", "medium"}][:8]
        if kpi_names:
            story.append(_p(k, f"KPIs candidatos: {_safe(', '.join(kpi_names))}", "SmallText"))
    return story


def _security_and_notes(reports: list[tuple[str, dict[str, Any]]], k: SimpleNamespace) -> list[Any]:
    """Sections 8 (security guarantees per file) and 9 (observations and warnings)."""
    checks = []
    for filename, report in reports:
        security = report.get("security") or {}
        formula_action = {"cached_values_only": "valores armazenados em cache; sem recálculo",
                          "not_applicable": "não aplicável"}.get(str(security.get("formulas_action")),
                                                                      str(security.get("formulas_action") or "não informado"))
        checks.append([filename,
                       "Arquivo original não alterado · Processado localmente · Macros: não executadas · Objetos: não executados · Relações externas: não seguidas · "
                       "Conexões: não acessadas/atualizadas · Fórmulas: "
                       f"{formula_action} · Relações externas detectadas: {int(security.get('external_relationship_count', 0) or 0)}.",
                       "Conteúdo potencialmente ativo detectado, mas não executado." if security.get("active_content_detected")
                       else "Nenhum conteúdo potencialmente ativo detectado."])
    story = [_p(k, "8. Segurança", "Section"),
             _table(k, [["Arquivo", "Proteções", "Observação"], *checks], [48, 81, 47]),
             _p(k, "9. Observações", "Section"),
             _p(k, "Os resultados são heurísticos e podem refletir amostragem. Valores fora da faixa de 1,5 × IQR "
                   "podem ser legítimos e não representam necessariamente erros. Verifique as regras de negócio "
                   "antes de usar candidatos a identificador ou relacionamentos.", "BodyText")]
    for _, report in reports:
        for warning in [*report.get("warnings", []), *report.get("security_warnings", [])][:30]:
            story.append(_p(k, "• " + _safe(warning), "SmallText"))
    return story


def _anomalies_section(reports: list[tuple[str, dict[str, Any]]], k: SimpleNamespace) -> list[Any]:
    story = [_p(k, "10. Anomalias", "Section")]
    anomaly_rows = [["Arquivo", "Coluna", "Método", "Ocorrências", "Gravidade", "Descrição"]]
    for filename, report in reports:
        for anomaly in report.get("anomalies", []):
            anomaly_rows.append([filename, anomaly.get("column", "-"), anomaly.get("method", "-"),
                                 str(anomaly.get("count", 0)),
                                 _SEVERITY_NAMES.get(anomaly.get("severity"), "Informação"),
                                 anomaly.get("description", "Anomalia identificada.")])
    if len(anomaly_rows) == 1:
        return [*story, _p(k, "Nenhuma anomalia foi registrada.", "BodyText")]
    return [*story, _table(k, anomaly_rows, [30, 30, 29, 19, 21, 47])]


def _technical_section(reports: list[tuple[str, dict[str, Any]]], k: SimpleNamespace) -> list[Any]:
    technical_rows = [["Arquivo", "Tipo", "Tamanho", "Linhas analisadas / disponíveis", "Colunas", "Amostragem"]]
    for filename, report in reports:
        tables = report.get("tables", [])
        analyzed_rows = sum(int(table.get("rows_analyzed", 0) or 0) for table in tables)
        available_rows = sum(int(table.get("rows_available", table.get("rows", 0)) or 0) for table in tables)
        columns = sum(int(table.get("columns_analyzed", table.get("columns", 0)) or 0) for table in tables)
        sampled_tables = [table for table in tables if table.get("sampled")]
        sampling = (", ".join(sorted({str(table.get("sampling_method", "amostragem"))
                                     for table in sampled_tables})) if sampled_tables else "Não")
        technical_rows.append([filename, report.get("file_type", "-"),
                               f"{int(report.get('file_size_bytes', 0) or 0) / (1024 * 1024):.2f} MB",
                               f"{analyzed_rows} / {available_rows}", str(columns), sampling])
    story = [_p(k, "11. Detalhes técnicos", "Section"), _table(k, technical_rows, [43, 17, 22, 42, 17, 35])]
    for filename, report in reports:
        story.append(_p(k, f"{_safe(filename)} - identificador da análise: {_safe(report.get('analysis_id'))}; "
                           f"duração: {_safe(_duration(report.get('processing_time_ms', 0)))}; "
                           f"abas registradas: {len(report.get('tables', []))}.", "SmallText"))
    return story


def render_pdf_report(batch: dict[str, Any]) -> bytes:
    """Build a compact executive PDF from existing JSON fields only."""
    k = _kit()
    reports = _reports(batch)
    story: list[Any] = _cover(reports, k)
    for filename, report in reports:
        story += _executive_section(filename, report, k)
    for section in (_structure_section, _summary_and_quality, _alerts_section, _sheets_and_columns,
                    _relationships_section, _opportunities_section, _security_and_notes, _anomalies_section,
                    _technical_section):
        story += section(reports, k)

    def page_chrome(canvas: Any, doc_obj: Any) -> None:
        canvas.saveState()
        width, height = k.A4
        canvas.setStrokeColor(k.colors.HexColor("#DBE4DD"))
        canvas.line(17 * k.mm, 13 * k.mm, width - 17 * k.mm, 13 * k.mm)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(k.muted)
        canvas.drawString(17 * k.mm, 8 * k.mm, "BI Swiss Knife · relatório local")
        canvas.drawRightString(width - 17 * k.mm, 8 * k.mm, f"Página {doc_obj.page}")
        canvas.restoreState()

    buffer = BytesIO()
    doc = k.SimpleDocTemplate(buffer, pagesize=k.A4, rightMargin=17 * k.mm, leftMargin=17 * k.mm,
                              topMargin=19 * k.mm, bottomMargin=17 * k.mm,
                              title="Relatório de Diagnóstico de Dados - BI Swiss Knife",
                              author="BI Swiss Knife")
    doc.build(story, onFirstPage=page_chrome, onLaterPages=page_chrome)
    return buffer.getvalue()


def _metric_table(metrics: list[tuple[str, Any]], table_cls: Any, style_cls: Any,
                  colors: Any, pale: Any, styles: Any) -> Any:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph

    data = [[Paragraph(f"<font color='#176B3D'><b>{_safe(value)}</b></font><br/><font size='8'>{_safe(label)}</font>",
                       styles["BodyText"]) for label, value in metrics]]
    table = table_cls(data, colWidths=[(A4[0] - 34 * mm) / len(metrics)] * len(metrics))
    table.setStyle(style_cls([("BACKGROUND", (0, 0), (-1, -1), pale), ("BOX", (0, 0), (-1, -1), .5, colors.HexColor("#DBE4DD")),
                              ("INNERGRID", (0, 0), (-1, -1), .5, colors.white), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                              ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                              ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 10)]))
    return table


def _simple_table(data: list[list[Any]], table_cls: Any, style_cls: Any, paragraph_cls: Any,
                  styles: Any, widths: list[float], repeat_rows: int = 0) -> Any:
    from reportlab.lib import colors
    from reportlab.platypus import Paragraph

    rows = []
    for row_index, row in enumerate(data):
        rows.append([Paragraph("<b>" + _safe(cell) + "</b>", styles["TableText"]) if row_index == 0
                     else Paragraph(_safe(cell), styles["TableText"]) for cell in row])
    table = table_cls(rows, colWidths=widths, repeatRows=repeat_rows)
    table.setStyle(style_cls([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF6F0")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#176B3D")),
        ("GRID", (0, 0), (-1, -1), .35, colors.HexColor("#DBE4DD")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FAFCFA")]),
    ]))
    return table
