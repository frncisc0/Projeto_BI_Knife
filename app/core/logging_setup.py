"""Logging to the console and to a rotating local file, with a privacy filter.

The application logs only exception types and operational facts. PrivacyFilter
is a second layer for everything that reaches a handler, including libraries:
exception messages are dropped from tracebacks (pandas quotes cell values in
them), and e-mails, CPF/CNPJ, phone numbers and file paths are replaced.
"""
from __future__ import annotations

import logging
import logging.handlers
import os
import re
import sys
from pathlib import Path

from app.core.config import Settings, get_settings

LOG_FILE_NAME = "bi-knife.log"
_MAX_BYTES = 1_000_000
_BACKUP_COUNT = 3
_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"
_OWNED = "_bi_knife_handler"

_PATTERNS = [
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "<email>"),
    (re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b"), "<documento>"),  # CNPJ
    (re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b"), "<documento>"),  # CPF
    (re.compile(r"(?:\(\d{2}\)\s?|\b\d{2}\s)?\b9?\d{4}-?\d{4}\b"), "<telefone>"),
    (re.compile(r"\b[A-Za-z]:\\[^\s'\"<>|]*"), "<caminho>"),  # Windows path
    (re.compile(r"(?<![\w.])/(?:home|Users|tmp|var|mnt|media|private|root)/[^\s'\"<>|]*"), "<caminho>"),
]
_SOURCE_FILE = re.compile(r'File "([^"]+)"')
# Unindented lines of a traceback that state an exception: "ValueError: message".
_EXCEPTION_LINE = re.compile(r"^([A-Za-z_][\w.]*(?:Error|Exception|Warning|Exit|Interrupt|Iteration))(?::.*)?$")


def redact(text: str) -> str:
    for pattern, replacement in _PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def _redact_traceback(text: str) -> str:
    lines = []
    for line in text.splitlines():
        exception = _EXCEPTION_LINE.match(line)
        if exception:
            # Keep only the exception type: its message may quote cell values.
            lines.append(f"{exception.group(1)}: <mensagem omitida>")
            continue
        # Keep the source file name of each frame, not the directory (it names the user).
        line = _SOURCE_FILE.sub(lambda match: f'File "{Path(match.group(1).replace(chr(92), "/")).name}"', line)
        lines.append(redact(line))
    return "\n".join(lines)


class PrivacyFilter(logging.Filter):
    """Redacts a record in place before any handler formats it."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(record.getMessage())
        record.args = None
        if record.exc_info:
            record.exc_text = logging.Formatter().formatException(record.exc_info)
            record.exc_info = None
        if record.exc_text:
            record.exc_text = _redact_traceback(record.exc_text)
        if record.stack_info:
            record.stack_info = _redact_traceback(record.stack_info)
        return True


def default_log_dir() -> Path:
    """%LOCALAPPDATA%\\BIKnife\\logs on Windows; the XDG state directory elsewhere."""
    if sys.platform == "win32" and os.getenv("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"]) / "BIKnife" / "logs"
    state = os.getenv("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(state) / "bi-knife" / "logs"


def _own(handler: logging.Handler) -> logging.Handler:
    handler.setFormatter(logging.Formatter(_FORMAT))
    handler.addFilter(PrivacyFilter())
    setattr(handler, _OWNED, True)
    return handler


def configure_logging(settings: Settings | None = None) -> Path | None:
    """Install the console and file handlers; safe to call more than once.

    Returns the log file path, or None when file logging is disabled or unavailable."""
    settings = settings or get_settings()
    root = logging.getLogger()
    for handler in [h for h in root.handlers if getattr(h, _OWNED, False)]:
        root.removeHandler(handler)
        handler.close()
    root.setLevel(settings.log_level)
    handlers = [_own(logging.StreamHandler())]
    log_file = None
    if settings.log_to_file:
        log_dir = settings.log_dir or default_log_dir()
        try:
            log_dir.mkdir(parents=True, exist_ok=True)
            log_file = log_dir / LOG_FILE_NAME
            handlers.append(_own(logging.handlers.RotatingFileHandler(
                log_file, maxBytes=_MAX_BYTES, backupCount=_BACKUP_COUNT, encoding="utf-8")))
        except OSError as exc:
            log_file = None
            logging.getLogger(__name__).warning("Log em arquivo indisponível; error_type=%s", type(exc).__name__)
    for handler in handlers:
        root.addHandler(handler)
    # uvicorn installs its own handlers and does not propagate to the root logger.
    for name in ("uvicorn", "uvicorn.access"):
        library_logger = logging.getLogger(name)
        for handler in list(library_logger.handlers):
            if getattr(handler, _OWNED, False):
                library_logger.removeHandler(handler)
            elif not any(isinstance(f, PrivacyFilter) for f in handler.filters):
                handler.addFilter(PrivacyFilter())
        if not library_logger.propagate:
            for handler in handlers[1:]:
                library_logger.addHandler(handler)
    return log_file
