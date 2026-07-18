-- The placeholders below are substituted at setup time from settings:
--   __EMBEDDING_DIM__          -> settings.embedding_dim   (must match the embedder)

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS corpus_meta (
    key    text PRIMARY KEY,
    value  text NOT NULL
);

CREATE TABLE IF NOT EXISTS documents (
    id           text        PRIMARY KEY,
    filename     text        NOT NULL,
    mime_type    text        NOT NULL,
    size_bytes   bigint      NOT NULL,
    status       text        NOT NULL,
    error        text,
    page_count   integer,
    chunk_count  integer,
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS document_chunks (
    id           text        PRIMARY KEY,
    document_id  text        NOT NULL REFERENCES documents (id) ON DELETE CASCADE,
    ordinal      integer     NOT NULL,
    content      text        NOT NULL,
    locator      text,
    token_count  integer     NOT NULL,
    content_sha  text        NOT NULL,
    embedding    vector(__EMBEDDING_DIM__),
    tsv          tsvector    GENERATED ALWAYS AS (to_tsvector('english', content)) STORED,
    UNIQUE (document_id, ordinal)
);

CREATE INDEX IF NOT EXISTS document_chunks_embedding_hnsw
    ON document_chunks USING hnsw (embedding vector_cosine_ops)
    WITH (m = __HNSW_M__, ef_construction = __HNSW_EF_CONSTRUCTION__);

CREATE INDEX IF NOT EXISTS document_chunks_tsv_gin
    ON document_chunks USING gin (tsv);

CREATE INDEX IF NOT EXISTS document_chunks_document_id
    ON document_chunks (document_id);
