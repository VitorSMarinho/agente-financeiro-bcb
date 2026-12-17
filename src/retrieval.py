"""Busca híbrida (filtro relacional + similaridade vetorial) e re-ranking via LLM."""

from __future__ import annotations

import psycopg
from pgvector.psycopg import register_vector

from src.config import DATABASE_URL
from src.embeddings import embed_query
from src.llm import chat_json


def busca_hibrida(query: str, categoria: str | None = None, top_k: int = 8) -> list[dict]:
    """Busca vetorial por similaridade de cosseno, com filtro relacional opcional por categoria.

    O filtro por categoria acontece no WHERE antes da ordenação por distância vetorial (não é
    decorativo): reduz o espaço de busca a candidatos daquela categoria antes de comparar vetores.
    """
    vetor = embed_query(query)

    # Cast explícito ::vector é necessário aqui: dentro de uma expressão (não numa coluna de
    # destino de INSERT), o Postgres não tem como inferir que o parâmetro é um vector e não um
    # array de double precision comum, então o operador <=> não resolve sem o cast.
    sql = """
        SELECT id, doc_id, titulo, categoria, chunk_index, conteudo,
               embedding <=> %(vetor)s::vector AS distancia
        FROM documentos
    """
    params: dict = {"vetor": vetor, "top_k": top_k}
    if categoria:
        sql += " WHERE categoria = %(categoria)s"
        params["categoria"] = categoria
    sql += " ORDER BY distancia ASC LIMIT %(top_k)s"

    with psycopg.connect(DATABASE_URL) as conn:
        register_vector(conn)
        with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
            cur.execute(sql, params)
            return cur.fetchall()


def rerank_llm(query: str, candidatos: list[dict], top_n: int = 3) -> list[dict]:
    """Segundo passo: o próprio LLM pontua relevância real (0-10) de cada candidato pra query.

    Distância vetorial mede proximidade semântica geral, não necessariamente "responde essa
    pergunta específica". O rerank corrige casos em que um chunk é semanticamente próximo mas
    não é a melhor fonte pra responder (ex.: dois documentos sobre "renda fixa" próximos no
    espaço vetorial, mas só um responde a pergunta exata feita).
    """
    if not candidatos:
        return []

    listagem = "\n".join(f"[{i}] {c['titulo']}: {c['conteudo'][:300]}" for i, c in enumerate(candidatos))
    prompt = (
        f"Pergunta do usuário: {query}\n\n"
        f"Candidatos (índice, título, trecho):\n{listagem}\n\n"
        "Para cada índice, dê uma nota de 0 a 10 de quão bem esse candidato responde a pergunta. "
        'Responda em JSON: {"notas": [{"indice": 0, "nota": 8}, ...]}'
    )
    resposta = chat_json(prompt)
    notas = {item["indice"]: item["nota"] for item in resposta.get("notas", [])}

    ordenado = sorted(range(len(candidatos)), key=lambda i: notas.get(i, 0), reverse=True)
    return [candidatos[i] for i in ordenado[:top_n]]
