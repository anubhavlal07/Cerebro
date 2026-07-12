"""Pydantic schemas — the typed API contract shared with the frontend.

These models are the single source of truth for the wire format: the backend
validates against them and the frontend's TypeScript types are generated from the
OpenAPI document they produce.
"""
