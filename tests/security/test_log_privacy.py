"""Log files never contain cell values, documents, e-mails or file paths (BK-016).

The routes already log only exception types; PrivacyFilter is a second layer that
also covers messages and tracebacks written by libraries (pandas, uvicorn)."""
import logging
import logging.handlers

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.logging_setup import PrivacyFilter, configure_logging
from app.main import app
from app.services import batch_analysis_service

CANARY = "CANARIO_7f3a9c"
SECRETS = [CANARY, "ana.souza@empresa.com.br", "123.456.789-09", "12.345.678/0001-90", "(11) 98765-4321",
           r"C:\Users\Ana\Documents\salarios_2026.xlsx", "/home/ana/planilhas/salarios.csv"]


def _redact(message: str, *args) -> str:
    record = logging.LogRecord("t", logging.ERROR, __file__, 1, message, args, None)
    PrivacyFilter().filter(record)
    return record.getMessage()


@pytest.mark.parametrize("secret", SECRETS[1:])
def test_documents_contacts_and_paths_are_redacted(secret):
    assert secret not in _redact("contexto: %s.", secret)


def test_operational_messages_are_kept():
    line = _redact('%s - "%s %s HTTP/%s" %d', "127.0.0.1:50000", "POST", "/api/analyze-batch", "1.1", 200)
    assert line == '127.0.0.1:50000 - "POST /api/analyze-batch HTTP/1.1" 200'
    assert _redact("Unexpected analysis failure; error_type=%s", "ValueError") == \
        "Unexpected analysis failure; error_type=ValueError"


def test_traceback_keeps_exception_type_and_code_location_but_not_the_message():
    try:
        float(f"{CANARY} ana.souza@empresa.com.br")
    except ValueError:
        record = logging.LogRecord("pandas", logging.ERROR, __file__, 1, "falha", None, __import__("sys").exc_info())
    PrivacyFilter().filter(record)
    text = logging.Formatter().format(record)
    assert "ValueError" in text and "test_log_privacy.py" in text
    assert CANARY not in text and "empresa.com.br" not in text


def test_log_file_receives_errors_without_canary_values(tmp_path, monkeypatch):
    settings = Settings(log_to_file=True, log_dir=tmp_path)
    log_file = configure_logging(settings)
    try:
        def fail(*args, **kwargs):
            raise RuntimeError(f"pandas context: {CANARY} ana.souza@empresa.com.br")
        monkeypatch.setattr(batch_analysis_service, "analyze_file", fail)
        content = b"nome;email;cpf\nAna;ana.souza@empresa.com.br;123.456.789-09\n"
        with TestClient(app) as client:
            client.post("/api/analyze-batch", files=[("uploads", ("salarios_2026.csv", content))])
        # A library logging a full traceback with values (the worst case).
        try:
            raise ValueError(f"could not convert string to float: '{CANARY}' in {SECRETS[5]}")
        except ValueError:
            logging.getLogger("uvicorn.error").exception("Exception in ASGI application")
    finally:
        for handler in logging.getLogger().handlers:
            handler.flush()
    text = log_file.read_text(encoding="utf-8")
    assert "Unexpected batch analysis failure; error_type=RuntimeError" in text
    assert "ValueError" in text
    for secret in SECRETS:
        assert secret not in text
    assert "salarios_2026" not in text


def test_log_file_rotates_and_is_configured_once(tmp_path):
    settings = Settings(log_to_file=True, log_dir=tmp_path)
    configure_logging(settings)
    configure_logging(settings)
    file_handlers = [h for h in logging.getLogger().handlers if isinstance(h, logging.handlers.RotatingFileHandler)]
    assert len(file_handlers) == 1
    assert file_handlers[0].maxBytes == 1_000_000 and file_handlers[0].backupCount == 3


def test_file_logging_can_be_disabled(tmp_path):
    assert configure_logging(Settings(log_to_file=False, log_dir=tmp_path)) is None
    assert list(tmp_path.iterdir()) == []
