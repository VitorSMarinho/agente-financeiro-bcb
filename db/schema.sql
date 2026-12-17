-- Schema do Agente Analista Financeiro.
-- Modelo de embedding: intfloat/multilingual-e5-small -> dimensão 384.
-- Se trocar de modelo de embedding, ajuste vector(384) para a nova dimensão.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documentos (
    id            SERIAL PRIMARY KEY,
    doc_id        TEXT NOT NULL,          -- slug estável do documento fonte (usado no gabarito de avaliação)
    titulo        TEXT NOT NULL,
    categoria     TEXT NOT NULL,          -- filtro relacional: taxas_indices | renda_fixa | renda_variavel | tributacao | instituicoes
    chunk_index   INT NOT NULL DEFAULT 0, -- posição do chunk dentro do documento original
    conteudo      TEXT NOT NULL,
    embedding     vector(384)
);

-- Busca híbrida: filtro relacional por categoria + ordenação por distância vetorial (cosseno).
CREATE INDEX IF NOT EXISTS documentos_categoria_idx ON documentos (categoria);
CREATE INDEX IF NOT EXISTS documentos_embedding_hnsw_idx
    ON documentos USING hnsw (embedding vector_cosine_ops);
