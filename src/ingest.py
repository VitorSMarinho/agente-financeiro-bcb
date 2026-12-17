"""Ingestão: lê data/docs/*.md, aplica a estratégia de chunking, gera embedding e carrega no Postgres.

Estratégia de chunking (documentada, não é tamanho fixo):
- Cada arquivo .md é um documento conceitual pequeno e autocontido (uma definição financeira).
  Na maioria dos casos o documento inteiro já é uma unidade de sentido única, então vira 1 chunk.
- Quando o documento tem seções "## Heading" (ex.: tesouro-direto-visao-geral.md, que cobre 3
  tipos de título num único arquivo fonte), cada seção vira um chunk separado. Cortar por
  tamanho fixo de caractere quebraria a explicação de "Tesouro Selic" no meio da frase; cortar
  por heading preserva cada subtópico como um chunk recuperável e citável de forma independente.

Rodar com: python -m src.ingest
"""

from __future__ import annotations

import re
from pathlib import Path

import psycopg
from pgvector.psycopg import register_vector

from src.config import DATABASE_URL
from src.embeddings import embed_passages

DOCS_DIR = Path(__file__).resolve().parent.parent / "data" / "docs"

FRONTMATTER_RE = re.compile(r"^---\n(?P<meta>.*?)\n---\n(?P<body>.*)$", re.DOTALL)


def _parse_frontmatter(texto: str) -> tuple[dict, str]:
    m = FRONTMATTER_RE.match(texto)
    if not m:
        raise ValueError("arquivo sem frontmatter --- ... --- no topo")
    meta = {}
    for linha in m.group("meta").splitlines():
        chave, _, valor = linha.partition(":")
        meta[chave.strip()] = valor.strip()
    return meta, m.group("body").strip()


def _chunk_por_heading(body: str) -> list[tuple[str | None, str]]:
    """Se o corpo tem headings '## ', quebra em um chunk por seção: (heading, conteudo_sem_heading).

    O primeiro chunk (introdução antes de qualquer heading, se houver) tem heading=None. Documento
    sem heading nenhum vira um único chunk (None, corpo inteiro).
    """
    partes = re.split(r"\n(?=## )", body.strip())
    partes = [p.strip() for p in partes if p.strip()]

    if len(partes) <= 1:
        return [(None, body.strip())]

    resultado = []
    for parte in partes:
        m = re.match(r"^##\s+(.+?)\n+(.*)", parte, re.DOTALL)
        if m:
            resultado.append((m.group(1).strip(), m.group(2).strip()))
        else:
            resultado.append((None, parte))
    return resultado


def carregar_documentos() -> list[dict]:
    """Lê todos os .md de data/docs e devolve a lista de chunks prontos pra indexar."""
    registros = []
    for path in sorted(DOCS_DIR.glob("*.md")):
        meta, body = _parse_frontmatter(path.read_text(encoding="utf-8"))
        chunks = _chunk_por_heading(body)
        for i, (heading, conteudo) in enumerate(chunks):
            titulo_chunk = f"{meta['titulo']} > {heading}" if heading else meta["titulo"]
            registros.append(
                {
                    "doc_id": meta["doc_id"],
                    "titulo": titulo_chunk,
                    "categoria": meta["categoria"],
                    "chunk_index": i,
                    "conteudo": conteudo,
                }
            )
    return registros


def ingest() -> int:
    registros = carregar_documentos()
    if not registros:
        raise RuntimeError(f"nenhum documento encontrado em {DOCS_DIR}")

    print(f"Lidos {len(registros)} chunks de {len(list(DOCS_DIR.glob('*.md')))} documentos fonte.")

    vetores = embed_passages([r["conteudo"] for r in registros])

    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        register_vector(conn)
        with conn.cursor() as cur:
            cur.execute("TRUNCATE documentos RESTART IDENTITY")
            for reg, vetor in zip(registros, vetores):
                cur.execute(
                    """
                    INSERT INTO documentos (doc_id, titulo, categoria, chunk_index, conteudo, embedding)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (reg["doc_id"], reg["titulo"], reg["categoria"], reg["chunk_index"], reg["conteudo"], vetor),
                )

    print(f"Indexados {len(registros)} chunks no Postgres.")
    return len(registros)


if __name__ == "__main__":
    ingest()
