"""Async document ingestion: extract -> chunk -> embed -> store."""

from __future__ import annotations

from cerebro.ingestion.extract import extract
from cerebro.ingestion.pipeline import ingest_document, stored_file_path
from cerebro.ingestion.queue import IngestionQueue, InProcessIngestionQueue

__all__ = [
    "IngestionQueue",
    "InProcessIngestionQueue",
    "extract",
    "ingest_document",
    "stored_file_path",
]
