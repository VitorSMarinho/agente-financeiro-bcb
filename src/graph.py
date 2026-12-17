"""Orquestração do agente com LangGraph: grafo de estado, não cadeia linear.

Fluxo:
  classificar -> (ramificação condicional) -> [recusa] | [buscar_dado, buscar_conceito] -> sintetizar

A ramificação é uma aresta condicional de primeira classe (função `rotear`), não um `if`
espalhado no código chamador. Uma pergunta pode disparar só busca de dado atual (API do BCB),
só busca conceitual (RAG), os dois em paralelo (fan-out/fan-in nativo do LangGraph), ou ser
barrada pelo guardrail de compliance antes de qualquer busca acontecer.
"""

from __future__ import annotations

import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from src import bcb_client
from src.guardrail import MENSAGEM_RECUSA, pede_recomendacao
from src.rag import responder_com_rag

PALAVRAS_TEMPO_REAL = re.compile(r"\b(hoje|atual|atualmente|agora|no momento|valor atual|quanto est[áa])\b", re.I)
PALAVRAS_CONCEITO = re.compile(
    r"\b(o que [ée]|funciona|calculad[ao]|definid[ao]|medid[ao]|composto|aplicad[ao]|"
    r"por qu[êe]|explique|o que significa)\b",
    re.I,
)

KEYWORDS_SERIE = [
    (re.compile(r"\bselic\b", re.I), "selic_meta"),
    (re.compile(r"\bipca\b|infla[çc][ãa]o\b", re.I), "ipca_mensal"),
    (re.compile(r"\bd[óo]lar\b|c[âa]mbio\b", re.I), "cambio_dolar_venda"),
]


class EstadoAgente(TypedDict, total=False):
    pergunta: str
    bloqueado: bool
    precisa_dado_atual: bool
    precisa_conceito: bool
    resposta_dado: str | None
    resposta_rag: dict | None
    resposta_final: str
    citacoes: list


def _identificar_serie(pergunta: str) -> str | None:
    for regex, nome_serie in KEYWORDS_SERIE:
        if regex.search(pergunta):
            return nome_serie
    return None


def node_classificar(state: EstadoAgente) -> dict:
    pergunta = state["pergunta"]
    bloqueado = pede_recomendacao(pergunta)
    menciona_serie = _identificar_serie(pergunta) is not None
    quer_dado_atual = menciona_serie and bool(PALAVRAS_TEMPO_REAL.search(pergunta))
    quer_conceito = bool(PALAVRAS_CONCEITO.search(pergunta)) or not quer_dado_atual

    return {
        "bloqueado": bloqueado,
        "precisa_dado_atual": quer_dado_atual,
        "precisa_conceito": quer_conceito,
    }


def node_recusa(state: EstadoAgente) -> dict:
    return {"resposta_final": MENSAGEM_RECUSA, "citacoes": []}


def node_buscar_dado(state: EstadoAgente) -> dict:
    nome_serie = _identificar_serie(state["pergunta"])
    if not nome_serie:
        return {"resposta_dado": None}
    try:
        texto = bcb_client.get_ultimo_valor_formatado(nome_serie)
    except bcb_client.BcbApiError as exc:
        texto = f"Não consegui buscar o dado em tempo real agora ({exc})."
    return {"resposta_dado": texto}


def node_buscar_conceito(state: EstadoAgente) -> dict:
    resultado = responder_com_rag(state["pergunta"])
    return {"resposta_rag": resultado}


def node_sintetizar(state: EstadoAgente) -> dict:
    partes = []
    citacoes = []

    if state.get("resposta_dado"):
        partes.append(state["resposta_dado"])

    resposta_rag = state.get("resposta_rag")
    if resposta_rag:
        partes.append(resposta_rag["resposta"])
        citacoes.extend(resposta_rag["citacoes"])

    if not partes:
        partes.append("Não consegui montar uma resposta com os dados disponíveis.")

    return {"resposta_final": "\n\n".join(partes), "citacoes": citacoes}


def rotear(state: EstadoAgente) -> list[str]:
    if state["bloqueado"]:
        return ["recusa"]
    destinos = []
    if state["precisa_dado_atual"]:
        destinos.append("buscar_dado")
    if state["precisa_conceito"]:
        destinos.append("buscar_conceito")
    return destinos or ["buscar_conceito"]


def build_graph():
    builder = StateGraph(EstadoAgente)
    builder.add_node("classificar", node_classificar)
    builder.add_node("recusa", node_recusa)
    builder.add_node("buscar_dado", node_buscar_dado)
    builder.add_node("buscar_conceito", node_buscar_conceito)
    builder.add_node("sintetizar", node_sintetizar)

    builder.add_edge(START, "classificar")
    builder.add_conditional_edges(
        "classificar", rotear, ["recusa", "buscar_dado", "buscar_conceito"]
    )
    builder.add_edge("buscar_dado", "sintetizar")
    builder.add_edge("buscar_conceito", "sintetizar")
    builder.add_edge("recusa", END)
    builder.add_edge("sintetizar", END)

    return builder.compile()


AGENTE = build_graph()


def perguntar(pergunta: str, stream: bool = False) -> EstadoAgente:
    """Executa o grafo. Com stream=True, imprime cada nó no terminal conforme executa."""
    estado_inicial: EstadoAgente = {"pergunta": pergunta}

    if not stream:
        return AGENTE.invoke(estado_inicial)

    estado_final: EstadoAgente = dict(estado_inicial)
    for update in AGENTE.stream(estado_inicial, stream_mode="updates"):
        for node_name, delta in update.items():
            print(f"[grafo] nó '{node_name}' -> {delta}")
            estado_final.update(delta)
    return estado_final
