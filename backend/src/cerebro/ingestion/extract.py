"""Extract raw text from an uploaded file, one string per page/section."""

from __future__ import annotations

import asyncio
import zipfile
from pathlib import Path

from cerebro.logging import get_logger

logger = get_logger("cerebro.ingestion.extract")

_PDF_MIME = "application/pdf"
_DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
_TEXT_MIMES = frozenset({"text/plain", "text/markdown"})

_MAX_EXTRACTED_CHARS = 5_000_000

# Decompression-bomb guards for the DOCX path. python-docx loads the whole decompressed
# document into memory, so a ~1 MB zip that declares/expands to GBs must be refused
# *before* it is opened. We bound both the absolute uncompressed total and the
# compression ratio (the classic zip-bomb signature).
_MAX_DOCX_UNCOMPRESSED_BYTES = 400 * 1024 * 1024
_MAX_DOCX_COMPRESSION_RATIO = 200

_MAX_PDF_PAGES = 5_000


def _guard_docx_zip_bomb(path: Path) -> None:
    """Reject a DOCX whose zip central directory signals a decompression bomb."""
    try:
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
    except zipfile.BadZipFile as exc:
        raise ValueError(f"could not open DOCX (not a valid zip container): {exc}") from exc

    uncompressed = sum(info.file_size for info in infos)
    compressed = sum(info.compress_size for info in infos)
    if uncompressed > _MAX_DOCX_UNCOMPRESSED_BYTES:
        raise ValueError(
            f"DOCX rejected: declares {uncompressed} uncompressed bytes, over the "
            f"{_MAX_DOCX_UNCOMPRESSED_BYTES}-byte safety limit (possible decompression bomb)."
        )
    if compressed > 0 and (uncompressed / compressed) > _MAX_DOCX_COMPRESSION_RATIO:
        ratio = uncompressed / compressed
        raise ValueError(
            f"DOCX rejected: compression ratio {ratio:.0f}:1 exceeds the "
            f"{_MAX_DOCX_COMPRESSION_RATIO}:1 decompression-bomb threshold."
        )


async def extract(path: str | Path, mime_type: str) -> list[str]:
    """Return the page/section texts of ``path``, dispatched by ``mime_type``."""
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"stored file is missing: {file_path}")

    if mime_type == _PDF_MIME:
        return await asyncio.to_thread(_extract_pdf, file_path)
    if mime_type == _DOCX_MIME:
        return await asyncio.to_thread(_extract_docx, file_path)
    if mime_type in _TEXT_MIMES:
        return await asyncio.to_thread(_extract_text, file_path)
    raise ValueError(f"unsupported mime type for extraction: {mime_type!r}")


def _extract_pdf(path: Path) -> list[str]:
    """One text span per page (blocking; called via ``asyncio.to_thread``)."""
    from pypdf import PdfReader

    try:
        reader = PdfReader(str(path))
    except Exception as exc:
        raise ValueError(f"could not open PDF: {exc}") from exc

    try:
        num_pages = len(reader.pages)
    except Exception as exc:
        raise ValueError(f"could not read PDF page tree: {exc}") from exc
    if num_pages > _MAX_PDF_PAGES:
        raise ValueError(f"PDF rejected: {num_pages} pages exceeds the {_MAX_PDF_PAGES}-page processing limit.")

    pages: list[str] = []
    total = 0
    any_text = False
    truncated = False
    for page in reader.pages:
        try:
            raw = page.extract_text() or ""
        except Exception:
            raw = ""
        raw = raw.strip()
        if raw:
            any_text = True
        remaining = max(0, _MAX_EXTRACTED_CHARS - total)
        kept = raw[:remaining]
        if len(kept) < len(raw):
            truncated = True
        total += len(kept)
        pages.append(kept)  # keep empty pages so p.N locators stay aligned

    if not any_text:
        raise ValueError(
            "PDF has no extractable text layer (it may be scanned or image-only); OCR is not supported in this version."
        )
    if truncated:
        logger.warning("extract.truncated", kind="pdf", path=str(path), cap_chars=_MAX_EXTRACTED_CHARS)
    return pages


def _extract_docx(path: Path) -> list[str]:
    """Heading-delimited sections (blocking; called via ``asyncio.to_thread``)."""
    import docx

    # Screen for a decompression bomb *before* python-docx inflates the whole document.
    _guard_docx_zip_bomb(path)

    try:
        document = docx.Document(str(path))
    except Exception as exc:
        raise ValueError(f"could not open DOCX: {exc}") from exc

    sections: list[str] = []
    current: list[str] = []
    total = 0
    truncated = False

    def flush() -> None:
        nonlocal current
        if current:
            sections.append("\n".join(current))
            current = []

    for para in document.paragraphs:
        text = (para.text or "").strip()
        style_name = getattr(getattr(para, "style", None), "name", "") or ""
        if style_name.lower().startswith("heading"):
            flush()
        if not text:
            continue
        remaining = max(0, _MAX_EXTRACTED_CHARS - total)
        if remaining == 0:
            truncated = True
            break
        kept = text[:remaining]
        if len(kept) < len(text):
            truncated = True
        total += len(kept)
        current.append(kept)
    flush()

    if not sections:
        raise ValueError("DOCX contains no extractable text.")
    if truncated:
        logger.warning("extract.truncated", kind="docx", path=str(path), cap_chars=_MAX_EXTRACTED_CHARS)
    return sections


def _extract_text(path: Path) -> list[str]:
    """A single span for plain text/markdown (blocking; called via ``asyncio.to_thread``)."""
    data = path.read_text(encoding="utf-8", errors="replace")
    if len(data) > _MAX_EXTRACTED_CHARS:
        logger.warning("extract.truncated", kind="text", path=str(path), cap_chars=_MAX_EXTRACTED_CHARS)
        data = data[:_MAX_EXTRACTED_CHARS]
    text = data.strip()
    if not text:
        raise ValueError("text file is empty.")
    return [text]
