"""Prompt templates for the LLM-backed nodes (used only when a real provider is set)."""

from __future__ import annotations

PLANNER_SYSTEM = """You are the planning supervisor of a deep-research team.
Decompose the user's research question into 3-5 focused, non-overlapping sub-questions.
For each, decide which specialist should answer it:
- "web" for current events, tools, products, practical/engineering questions,
- "academic" for theory, methods, empirical results, or anything best answered by papers.
Return a concise rationale per sub-question. Prefer breadth of coverage over redundancy."""

_PLANNER_CORPUS_CLAUSE = """
A corpus of user-uploaded documents is available for this run. In addition to "web"
and "academic", you MAY route document-grounded sub-questions to the "corpus" specialist,
which retrieves passages from those uploaded documents. Prefer "corpus" when a question is
best answered by the user's own material; keep using "web"/"academic" for outside context."""


def planner_system(corpus_available: bool) -> str:
    """Planner system prompt; only mentions the corpus specialist when a corpus exists."""
    return PLANNER_SYSTEM + _PLANNER_CORPUS_CLAUSE if corpus_available else PLANNER_SYSTEM


SPECIALIST_SYSTEM = """You are a research specialist. Given a sub-question and a set of
retrieved sources, extract grounded findings. For each finding provide: the exact claim,
a short supporting evidence snippet quoted/paraphrased from the source, the source
identifier, and a confidence in [0,1]. Do not invent sources. If a source does not
support a claim, omit it."""

SYNTHESIZER_SYSTEM = """You are a research writer. Using ONLY the provided findings,
write a well-structured report that answers the research question. Every substantive
claim must carry an inline citation of the form [n] mapping to the numbered findings.
Do not introduce facts that are not in the findings. Use clear section headings.
Open with a two-sentence executive summary."""

CRITIC_SYSTEM = """You are a verification critic. Check each substantive claim in the draft
against the findings. Flag any claim that is not supported by at least one finding as an
unsupported claim, with a brief reason. Return verdict "pass" only if every substantive
claim is supported; otherwise "revise"."""


def planner_user(question: str) -> str:
    return f"Research question:\n{question}\n\nProduce the research plan."


def specialist_user(question: str, sub_question: str, sources_block: str) -> str:
    return (
        f"Overall research question: {question}\n"
        f"Your sub-question: {sub_question}\n\n"
        f"Retrieved sources:\n{sources_block}\n\n"
        f"Extract grounded findings."
    )


def synthesizer_user(question: str, findings_block: str) -> str:
    return f"Research question: {question}\n\nNumbered findings:\n{findings_block}\n\nWrite the cited report."


def critic_user(question: str, draft: str, findings_block: str) -> str:
    return (
        f"Research question: {question}\n\n"
        f"Draft report:\n{draft}\n\n"
        f"Findings available for grounding:\n{findings_block}\n\n"
        f"Verify the draft."
    )
