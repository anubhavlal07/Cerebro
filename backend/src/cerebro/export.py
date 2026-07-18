"""Render a research report (markdown) to Word (.docx) or PDF bytes."""

from __future__ import annotations

import io
import re
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass

from docx import Document
from fpdf import FPDF
from fpdf.enums import XPos, YPos

_BULLET_RE = re.compile(r"^\s*[-*]\s+")
_RULE_RE = re.compile(r"^\s*([-*_])\1{2,}\s*$")

_LATIN1_MAP = {
    "—": "-",
    "–": "-",
    "‘": "'",
    "’": "'",
    "“": '"',
    "”": '"',
    "…": "...",
    "•": "-",
    " ": " ",
    "→": "->",
}


@dataclass(frozen=True, slots=True)
class Block:
    kind: str
    text: str


def parse_blocks(markdown: str) -> Iterator[Block]:
    """Parse report markdown into a flat sequence of blocks."""
    for raw in markdown.splitlines():
        line = raw.rstrip()
        if not line.strip():
            continue
        if line.startswith("### "):
            yield Block("h3", line[4:].strip())
        elif line.startswith("## "):
            yield Block("h2", line[3:].strip())
        elif line.startswith("# "):
            yield Block("h1", line[2:].strip())
        elif _RULE_RE.match(line):
            yield Block("rule", "")
        elif _BULLET_RE.match(line):
            yield Block("bullet", _BULLET_RE.sub("", line).strip())
        else:
            yield Block("para", line.strip())


def _latin1(text: str) -> str:
    for src, dst in _LATIN1_MAP.items():
        text = text.replace(src, dst)
    return text.encode("latin-1", "replace").decode("latin-1")


def _add_runs(paragraph: object, text: str) -> None:
    """Add ``text`` to a docx paragraph, honouring ``**bold**`` spans."""
    for i, part in enumerate(re.split(r"\*\*", text)):
        if not part:
            continue
        run = paragraph.add_run(part)  # type: ignore[attr-defined]
        run.bold = i % 2 == 1


def to_docx(title: str, markdown: str) -> bytes:
    """Render the report to a Word document."""
    doc = Document()
    for block in parse_blocks(markdown):
        if block.kind == "h1":
            doc.add_heading(block.text, level=0)
        elif block.kind == "h2":
            doc.add_heading(block.text, level=1)
        elif block.kind == "h3":
            doc.add_heading(block.text, level=2)
        elif block.kind == "bullet":
            _add_runs(doc.add_paragraph(style="List Bullet"), block.text)
        elif block.kind == "rule":
            doc.add_paragraph()
        else:
            _add_runs(doc.add_paragraph(), block.text)
    buffer = io.BytesIO()
    doc.core_properties.title = title
    doc.save(buffer)
    return buffer.getvalue()


def to_pdf(title: str, markdown: str) -> bytes:
    """Render the report to a PDF."""
    pdf = FPDF(format="A4")
    pdf.set_title(title)
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.set_margins(20, 18, 20)
    pdf.add_page()

    def line(text: str, *, size: int, style: str = "", gap: float = 1.0, bullet: bool = False) -> None:
        pdf.set_font("Helvetica", style, size)
        body = ("  -  " + text) if bullet else text
        pdf.multi_cell(0, size * 0.55 + 2, _latin1(body), markdown=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        if gap:
            pdf.ln(gap)

    for block in parse_blocks(markdown):
        if block.kind == "h1":
            line(block.text, size=18, style="B", gap=2)
        elif block.kind == "h2":
            pdf.ln(2)
            line(block.text, size=14, style="B", gap=1)
        elif block.kind == "h3":
            line(block.text, size=12, style="B", gap=1)
        elif block.kind == "bullet":
            line(block.text, size=11, gap=0.5, bullet=True)
        elif block.kind == "rule":
            pdf.ln(2)
        else:
            line(block.text, size=11, gap=1.5)

    return bytes(pdf.output())


def sources_markdown(findings: Sequence[Mapping[str, object]]) -> str:
    """A numbered "## Sources" section built from the run's findings.

    Numbering matches the inline ``[n]`` citations in the report body (findings order).
    Appended to the report before export so PDF/Word downloads carry their sources.
    """
    if not findings:
        return ""
    lines = ["", "## Sources", ""]
    for i, f in enumerate(findings, start=1):
        title = str(f.get("title") or f.get("claim") or "Untitled source")
        if str(f.get("source_type") or "") == "corpus":
            locator = f.get("locator")
            where = f"your document · {locator}" if locator else "your document"
        else:
            where = str(f.get("source") or "")
        lines.append(f"[{i}] {title} — {where}" if where else f"[{i}] {title}")
    return "\n".join(lines)


def slugify(text: str) -> str:
    """A filesystem-safe slug for the download filename."""
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60]
    return slug or "cerebro-report"
