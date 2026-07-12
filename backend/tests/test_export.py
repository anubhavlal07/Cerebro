"""Report export to Word/PDF — unit + endpoint coverage."""

from __future__ import annotations

import httpx
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from cerebro import export
from cerebro.api.main import create_app
from cerebro.graph.build import compile_graph

_MD = "# Title\n\n**Summary.** A grounded claim [1].\n\n## Section\n\n- point one\n- point two\n\n[1] Src — http://x\n"


def test_exporters_produce_valid_files() -> None:
    docx = export.to_docx("my question", _MD)
    pdf = export.to_pdf("my question", _MD)
    assert docx[:2] == b"PK" and len(docx) > 1000  # a real .docx (zip container)
    assert pdf[:4] == b"%PDF" and len(pdf) > 400
    assert export.slugify("My Question?!") == "my-question"


async def test_report_download_endpoints() -> None:
    app = create_app()
    graph = compile_graph(MemorySaver())
    app.state.graph = graph
    config = {"configurable": {"thread_id": "t-export"}}

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test", timeout=30) as client:
        # No report yet -> 404
        assert (await client.get("/threads/t-export/report.pdf")).status_code == 404

        # Drive the graph to the draft gate so a report exists.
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
