"""Render the compiled graph topology to Mermaid text (+ PNG when possible).

Produces a slide-ready picture of Cerebro's graph. Mermaid *text* is always written
(no network needed); the PNG is attempted via ``draw_mermaid_png`` and skipped with a
clear message if it can't be produced offline.

    uv run python scripts/render_graph.py [output_dir]
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from cerebro.graph.build import build_graph


async def _render(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    async with build_graph() as graph:
        drawable = graph.get_graph()

        mermaid = drawable.draw_mermaid()
        mmd_path = out_dir / "graph.mmd"
        mmd_path.write_text(mermaid, encoding="utf-8")
        print(f"wrote {mmd_path}")

        try:
            png = drawable.draw_mermaid_png()
            png_path = out_dir / "graph.png"
            png_path.write_bytes(png)
            print(f"wrote {png_path}")
        except Exception as exc:  # offline / no renderer available
            print(f"PNG skipped ({type(exc).__name__}: {exc}).")
            print("The Mermaid text above renders at https://mermaid.live or in any Mermaid viewer.")


def main() -> None:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "docs"
    asyncio.run(_render(out_dir))


if __name__ == "__main__":
    main()
