"""Avaliação do pipeline de retrieval: mede se o doc_id esperado aparece entre os citados.

Roda as perguntas de perguntas_gabarito.json contra busca_hibrida + rerank_llm (o pipeline real
usado pelo agente) e reporta: taxa de citação correta, quantas vieram com fonte errada, e
quantas vieram sem nenhuma citação.

Rodar com: python -m eval.avaliar_rag
"""

from __future__ import annotations

import json
from pathlib import Path

from src.retrieval import busca_hibrida, rerank_llm

GABARITO_PATH = Path(__file__).parent / "perguntas_gabarito.json"


def avaliar(top_n: int = 3) -> dict:
    casos = json.loads(GABARITO_PATH.read_text(encoding="utf-8"))

    acertos = 0
    errados = []
    sem_citacao = []

    for caso in casos:
        candidatos = busca_hibrida(caso["pergunta"], top_k=8)
        selecionados = rerank_llm(caso["pergunta"], candidatos, top_n=top_n)
        doc_ids_citados = [c["doc_id"] for c in selecionados]

        if not doc_ids_citados:
            sem_citacao.append(caso["pergunta"])
        elif caso["doc_id_esperado"] in doc_ids_citados:
            acertos += 1
        else:
            errados.append(
                {
                    "pergunta": caso["pergunta"],
                    "esperado": caso["doc_id_esperado"],
                    "citado": doc_ids_citados,
                }
            )

    total = len(casos)
    resultado = {
        "total_perguntas": total,
        "acertos": acertos,
        "taxa_citacao_correta": round(acertos / total, 3) if total else 0.0,
        "erros": errados,
        "sem_citacao": sem_citacao,
    }
    return resultado


if __name__ == "__main__":
    resultado = avaliar()
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
    print(f"\nTaxa de citação correta: {resultado['taxa_citacao_correta'] * 100:.1f}%")
