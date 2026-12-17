"""Geração da resposta final do RAG, com citação obrigatória de fonte."""

from __future__ import annotations

from src.llm import chat_text
from src.retrieval import busca_hibrida, rerank_llm

SYSTEM_PROMPT = (
    "Você é um assistente que explica conceitos financeiros brasileiros usando SOMENTE o "
    "contexto fornecido abaixo. Nunca responda com conhecimento próprio se ele não estiver no "
    "contexto. Toda afirmação da sua resposta precisa citar o título do documento fonte entre "
    "colchetes retos ASCII, EXATAMENTE neste formato: [O que é a taxa Selic]. Nunca use os "
    "caracteres 【 ou 】 em nenhuma parte da resposta, mesmo combinados com colchetes retos: "
    "a citação usa só um '[' e um ']' comuns, nada mais ao redor deles. Se o contexto não "
    "tiver informação suficiente pra responder, diga isso claramente em vez de inventar."
)


def responder_com_rag(pergunta: str, categoria: str | None = None) -> dict:
    candidatos = busca_hibrida(pergunta, categoria=categoria, top_k=8)
    if not candidatos:
        return {"resposta": "Não encontrei documentos relevantes na base.", "citacoes": [], "uso": {}}

    selecionados = rerank_llm(pergunta, candidatos, top_n=3)

    contexto = "\n\n".join(f"[{c['titulo']}]\n{c['conteudo']}" for c in selecionados)
    user_prompt = f"Contexto:\n{contexto}\n\nPergunta: {pergunta}"

    resposta, uso = chat_text(SYSTEM_PROMPT, user_prompt)

    return {
        "resposta": resposta,
        "citacoes": [{"doc_id": c["doc_id"], "titulo": c["titulo"]} for c in selecionados],
        "uso": uso,
    }
