import asyncio
import json
import logging
from io import BytesIO

from fastapi import APIRouter, Body, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile as StoredUploadFile

from app.core.config import get_settings
from app.core.exceptions import AnalysisError, FileValidationError
from app.security.file_validation import display_filename, validate_upload_detailed
from app.services.analysis_service import analyze_file
from app.services.batch_analysis_service import UNEXPECTED_FILE_ERROR, BatchAnalysis
from app.services.html_report_service import render_html_report
from app.services.markdown_report_service import render_markdown_report
from app.services.pdf_report_service import render_pdf_report
from app.services.progress_tracker import create_analysis_job, get_analysis_job
from app.services.report_filename_service import content_disposition, report_filename
from app.services.report_service import report_payload

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api")


def _validate_report_payload(payload: dict) -> None:
    """Bound local report generation and require the existing batch-result shape."""
    try:
        encoded_size = len(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail="Formato do relatório inválido.") from exc
    max_bytes = min(50 * 1024 * 1024, get_settings().report_max_bytes * max(1, get_settings().max_files_per_batch))
    if encoded_size > max_bytes:
        raise HTTPException(status_code=413, detail="O relatório é grande demais para exportação.")
    if not isinstance(payload.get("results"), list):
        raise HTTPException(status_code=400, detail="O resultado da análise não possui formato reconhecido.")


@router.post("/report-html")
def export_html_report(payload: dict = Body(...)) -> Response:
    _validate_report_payload(payload)
    content = render_html_report(payload)
    return Response(content=content, media_type="text/html; charset=utf-8",
                    headers={"Content-Disposition": content_disposition(report_filename(payload, "html")),
                             "Cache-Control": "no-store"})


@router.post("/report-markdown")
def export_markdown_report(payload: dict = Body(...)) -> Response:
    """Structure-only Markdown (no data values) to paste into an AI assistant."""
    _validate_report_payload(payload)
    content = render_markdown_report(payload)
    return Response(content=content.encode("utf-8"), media_type="text/markdown; charset=utf-8",
                    headers={"Content-Disposition": content_disposition(report_filename(payload, "md")),
                             "Cache-Control": "no-store"})


@router.post("/report-pdf")
def export_pdf_report(payload: dict = Body(...)) -> Response:
    _validate_report_payload(payload)
    try:
        content = render_pdf_report(payload)
    except ModuleNotFoundError as exc:
        if exc.name == "reportlab" or (exc.name and exc.name.startswith("reportlab.")):
            logger.error("PDF export dependency unavailable; dependency=%s", exc.name)
            raise HTTPException(
                status_code=503,
                detail="Dependência ReportLab ausente. Execute 'python -m pip install -r requirements.txt' no ambiente virtual.",
            ) from exc
        logger.error("PDF export import failure; error_type=%s", type(exc).__name__)
        raise HTTPException(status_code=500, detail="Falha interna ao carregar a exportação PDF.") from exc
    except ImportError as exc:
        logger.error("PDF export import failure; error_type=%s", type(exc).__name__)
        raise HTTPException(status_code=500, detail="Falha interna ao carregar a exportação PDF.") from exc
    return Response(content=content, media_type="application/pdf",
                    headers={"Content-Disposition": content_disposition(report_filename(payload, "pdf")),
                             "Cache-Control": "no-store"})


def _header_modes(raw: str | None, count: int, default: str) -> list[str]:
    """Per-file header choices (JSON list aligned with the uploads); default for every file when absent.

    The UI sends this after the user answers the ambiguous-header dialog, so the whole
    batch is analysed again together and cross-file relationships are preserved."""
    if not isinstance(raw, str) or raw == "":  # absent (or a Form default when called directly)
        return [default] * count
    try:
        modes = json.loads(raw)
    except ValueError as exc:
        raise FileValidationError("Escolhas de cabeçalho inválidas.") from exc
    if not isinstance(modes, list) or len(modes) != count or any(mode not in {"auto", "true", "false"} for mode in modes):
        raise FileValidationError("Escolhas de cabeçalho inválidas.")
    return modes


def _validate_csv_options(delimiter: str, decimal_separator: str, header_mode: str) -> None:
    if delimiter not in {"auto", ",", ";", "\t", "|"}:
        raise FileValidationError("Delimitador CSV inválido.")
    if decimal_separator not in {"auto", ".", ","}:
        raise FileValidationError("Separador decimal inválido.")
    if header_mode not in {"auto", "true", "false"}:
        raise FileValidationError("Configuração de cabeçalho inválida.")


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "privacy": "local-only"}


@router.post("/analyze")
async def analyze(
    upload: UploadFile = File(...),
    csv_delimiter: str = Form("auto"),
    decimal_separator: str = Form("auto"),
    header_mode: str = Form("auto"),
) -> dict:
    try:
        _validate_csv_options(csv_delimiter, decimal_separator, header_mode)
        max_bytes = get_settings().max_file_size_mb * 1024 * 1024
        chunks: list[bytes] = []
        total = 0
        while chunk := await upload.read(1024 * 1024):
            total += len(chunk)
            if total > max_bytes:
                raise FileValidationError(f"O arquivo excede o limite de {get_settings().max_file_size_mb} MB.")
            chunks.append(chunk)
        content = b"".join(chunks)
        chunks.clear()
        filename, file_type, encoding, security = validate_upload_detailed(upload.filename, content)
        # CPU-bound work runs in a worker thread so the event loop stays responsive.
        analysis = await run_in_threadpool(analyze_file, filename, file_type, content, encoding, csv_delimiter,
                                           decimal_separator, header_mode, security_metadata=security)
        return await run_in_threadpool(report_payload, analysis)
    except FileValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except AnalysisError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.error("Unexpected analysis failure; error_type=%s", type(exc).__name__)
        raise HTTPException(status_code=500, detail="Não foi possível concluir a análise. Verifique o arquivo e tente novamente.") from exc
    finally:
        await upload.close()


async def _read_upload(upload: UploadFile, file_limit: int, batch_remaining: int, batch_limit_mb: int) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while chunk := await upload.read(1024 * 1024):
        total += len(chunk)
        if total > file_limit:
            raise FileValidationError("O arquivo excede o limite individual configurado.")
        if total > batch_remaining:
            raise FileValidationError(f"A seleção excedeu o limite total de {batch_limit_mb} MB.")
        chunks.append(chunk)
    return b"".join(chunks)


@router.post("/analyze-batch")
async def analyze_batch(
    uploads: list[UploadFile] = File(...),
    csv_delimiter: str = Form("auto"),
    decimal_separator: str = Form("auto"),
    header_mode: str = Form("auto"),
    header_modes: str | None = Form(None),
) -> dict:
    """Analyze multiple local uploads independently and retain per-file errors."""
    return await _analyze_batch_impl(uploads, csv_delimiter, decimal_separator, header_mode,
                                     header_modes=header_modes)


async def _close_all(uploads: list[UploadFile]) -> None:
    for upload in uploads:
        await upload.close()


async def _validated_header_modes(uploads: list[UploadFile], csv_delimiter: str, decimal_separator: str,
                                  header_mode: str, header_modes: str | None) -> list[str]:
    """Validate a batch request before any file is read; reject it with HTTP 400."""
    settings = get_settings()
    try:
        _validate_csv_options(csv_delimiter, decimal_separator, header_mode)
        file_header_modes = _header_modes(header_modes, len(uploads), header_mode)
    except FileValidationError as exc:
        await _close_all(uploads)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not uploads:
        raise HTTPException(status_code=400, detail="Selecione pelo menos um arquivo.")
    if len(uploads) > settings.max_files_per_batch:
        await _close_all(uploads)
        raise HTTPException(status_code=400, detail=f"Selecione no máximo {settings.max_files_per_batch} arquivos por vez.")
    return file_header_modes


async def _analyze_batch_impl(
    uploads: list[UploadFile],
    csv_delimiter: str,
    decimal_separator: str,
    header_mode: str,
    progress_callback=None,
    header_modes: str | None = None,
) -> dict:
    """Shared batch implementation for synchronous and progress-job routes.

    Reads each upload within the size limits and hands it to the BatchAnalysis use case."""
    file_header_modes = await _validated_header_modes(uploads, csv_delimiter, decimal_separator,
                                                      header_mode, header_modes)
    settings = get_settings()
    batch_limit = settings.max_batch_size_mb * 1024 * 1024
    batch = BatchAnalysis([upload.filename for upload in uploads], csv_delimiter, decimal_separator,
                          progress_callback)
    over_batch_limit = False
    try:
        for index, upload in enumerate(uploads):
            slot = batch.start_file(index, upload.filename)
            if over_batch_limit:
                batch.fail(slot, f"A seleção excedeu o limite total de {settings.max_batch_size_mb} MB.")
                continue
            try:
                content = await _read_upload(upload, settings.max_file_size_mb * 1024 * 1024,
                                             batch_limit - batch.batch_bytes, settings.max_batch_size_mb)
            except FileValidationError as exc:
                over_batch_limit = "limite total" in str(exc)
                batch.fail(slot, str(exc))
                continue
            except Exception as exc:
                logger.error("Unexpected upload read failure; error_type=%s", type(exc).__name__)
                batch.fail(slot, UNEXPECTED_FILE_ERROR)
                continue
            finally:
                await upload.close()
            # CPU-bound work runs in a worker thread so the event loop stays responsive.
            await run_in_threadpool(batch.analyze, slot, content, file_header_modes[index])
    finally:
        await _close_all(uploads)
    return await run_in_threadpool(batch.finish)


@router.post("/analyze-progress")
async def start_analysis_with_progress(
    uploads: list[UploadFile] = File(...),
    csv_delimiter: str = Form("auto"),
    decimal_separator: str = Form("auto"),
    header_mode: str = Form("auto"),
    header_modes: str | None = Form(None),
) -> dict[str, str]:
    """Accept local uploads and start a background job whose polling state follows backend work."""
    settings = get_settings()
    await _validated_header_modes(uploads, csv_delimiter, decimal_separator, header_mode, header_modes)
    batch_limit = settings.max_batch_size_mb * 1024 * 1024
    file_limit = settings.max_file_size_mb * 1024 * 1024
    stored_files: list[tuple[str, bytes]] = []
    total_bytes = 0
    try:
        for upload in uploads:
            content = await _read_upload(upload, file_limit, batch_limit - total_bytes, settings.max_batch_size_mb)
            total_bytes += len(content)
            stored_files.append((upload.filename or "arquivo", content))
    except FileValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        await _close_all(uploads)

    async def run_batch(progress_callback):
        stored_uploads = [StoredUploadFile(filename=name, file=BytesIO(content)) for name, content in stored_files]
        return await _analyze_batch_impl(stored_uploads, csv_delimiter, decimal_separator, header_mode,
                                         progress_callback=progress_callback, header_modes=header_modes)

    def worker(progress_callback):
        return asyncio.run(run_batch(progress_callback))

    job_id = create_analysis_job(display_filename(uploads[0].filename) if uploads else "",
                                 len(stored_files), worker)
    return {"job_id": job_id, "status": "running"}


@router.get("/analyze-jobs/{job_id}/progress")
def analysis_progress(job_id: str) -> dict:
    job = get_analysis_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Análise não encontrada ou expirada.")
    return job
