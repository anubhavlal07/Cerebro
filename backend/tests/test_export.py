"""Report export to Word/PDF — unit + endpoint coverage."""

from __future__ import annotations

import io

import httpx
from docx import Document
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from cerebro import export
from cerebro.api.main import create_app
from cerebro.graph.build import compile_graph

_MD = "# Title\n\n**Summary.** A grounded claim [1].\n\n## Section\n\n- point one\n- point two\n\n[1] Src — http://x\n"


def _docx_text(content: bytes) -> str:
    return "\n".join(p.text for p in Document(io.BytesIO(content)).paragraphs)


def test_sources_markdown_numbers_findings() -> None:
    findings = [
        {"title": "A paper", "source": "https://x.org/a", "source_type": "academic"},
        {"title": "My doc", "source": "doc://d#chunk=2", "source_type": "corpus", "locator": "p.3"},
    ]
    md = export.sources_markdown(findings)
    assert "## Sources" in md
    assert "[1] A paper — https://x.org/a" in md
    assert "[2] My doc — your document · p.3" in md
    assert export.sources_markdown([]) == ""


def test_exporters_produce_valid_files() -> None:
    docx = export.to_docx("my question", _MD)
    pdf = export.to_pdf("my question", _MD)
    assert docx[:2] == b"PK" and len(docx) > 1000
    assert pdf[:4] == b"%PDF" and len(pdf) > 400
    assert export.slugify("My Question?!") == "my-question"


async def test_report_download_endpoints() -> None:
    app = create_app()
    graph = compile_graph(MemorySaver())
    app.state.graph = graph
    config = {"configurable": {"thread_id": "t-export"}}

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test", timeout=30) as client:
        assert (await client.get("/threads/t-export/report.pdf")).status_code == 404

        await graph.ainvoke({"research_question": "vector databases", "messages": [HumanMessage("q")]}, config)
        await graph.ainvoke(Command(resume={"action": "approve"}), config)
        assert (await graph.aget_state(config)).values.get("draft_report")

        pdf = await client.get("/threads/t-export/report.pdf")
        assert pdf.status_code == 200
        assert pdf.content[:4] == b"%PDF"
        assert "attachment" in pdf.headers["content-disposition"]

        docx = await client.get("/threads/t-export/report.docx")
        assert docx.status_code == 200
        assert docx.content[:2] == b"PK"
        assert docx.headers["content-type"].startswith("application/vnd.openxml")

        # The download carries its sources: a "Sources" section with source URLs.
        text = _docx_text(docx.content)
        assert "Sources" in text
        assert "http" in text
