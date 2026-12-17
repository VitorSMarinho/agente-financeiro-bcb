"""Guardrail de compliance: o agente informa, não recomenda.

Regra determinística (não usa LLM): rápida, sem custo, sem risco de o próprio modelo "decidir"
se pode dar conselho de investimento. Um agente financeiro real não pode responder "compre X"
sem ser uma pessoa/entidade regulamentada pra isso (CVM). Isso é o nó de pausa do grafo: em vez
de aprovação humana assíncrona, aqui a "ação
irreversível" evitada é dar uma recomendação de investimento sem regulação, então o guardrail
recusa direto e explica o motivo, em vez de pausar esperando aprovação.
"""

from __future__ import annotations

import re

PADROES_RECOMENDACAO = [
    r"\bdevo (comprar|vender|investir)\b",
    r"\b(é bom|vale a pena) investir\b",
    r"\bo que (você|voce) recomenda\b",
    r"\bqual (ação|acao|ativo|fundo)\b.{0,20}\b(compr|investi)",
    r"\bmelhor investimento (pra|para) mim\b",
    r"\bonde (eu )?devo colocar (meu|o) dinheiro\b",
]

_REGEX = re.compile("|".join(PADROES_RECOMENDACAO), re.IGNORECASE)


def pede_recomendacao(pergunta: str) -> bool:
    return bool(_REGEX.search(pergunta))


MENSAGEM_RECUSA = (
    "Não posso recomendar onde investir seu dinheiro. Isso é uma atividade regulamentada "
    "(consultoria de investimentos), que exige certificação e registro na CVM. Posso explicar "
    "como cada produto funciona, sua tributação e seus riscos, com fontes citadas, pra você "
    "decidir com uma pessoa ou instituição habilitada."
)
