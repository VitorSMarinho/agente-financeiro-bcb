"""API FastAPI que expõe o agente. Rodar com: uvicorn src.api:app --reload"""

from __future__ import annotations

import json
import time
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel

from src.graph import AGENTE, perguntar

app = FastAPI(title="Agente Analista Financeiro", version="0.1.0")

LOG_PATH = Path(__file__).resolve().parent.parent / "logs" / "requests.jsonl"
CONSOLE_PATH = Path(__file__).resolve().parent / "static" / "console.html"


class PerguntaIn(BaseModel):
    pergunta: str


class RespostaOut(BaseModel):
    resposta: str
    citacoes: list
    bloqueado: bool
    latencia_ms: int


def _log_request(pergunta: str, estado: dict, latencia_ms: int) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    registro = {
        "timestamp": time.time(),
        "pergunta": pergunta,
        "bloqueado": estado.get("bloqueado", False),
        "precisa_dado_atual": estado.get("precisa_dado_atual", False),
        "precisa_conceito": estado.get("precisa_conceito", False),
        "citacoes": estado.get("citacoes", []),
        "latencia_ms": latencia_ms,
        "uso_llm": (estado.get("resposta_rag") or {}).get("uso", {}),
    }
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(registro, ensure_ascii=False) + "\n")


@app.post("/ask", response_model=RespostaOut)
def ask(payload: PerguntaIn) -> RespostaOut:
    inicio = time.monotonic()
    estado = perguntar(payload.pergunta)
    latencia_ms = int((time.monotonic() - inicio) * 1000)

    _log_request(payload.pergunta, estado, latencia_ms)

    return RespostaOut(
        resposta=estado.get("resposta_final", ""),
        citacoes=estado.get("citacoes", []),
        bloqueado=estado.get("bloqueado", False),
        latencia_ms=latencia_ms,
    )


def _sse(evento: str, dados: dict) -> str:
    return f"event: {evento}\ndata: {json.dumps(dados, ensure_ascii=False)}\n\n"


@app.get("/ask/stream")
def ask_stream(pergunta: str):
    """Igual a /ask, mas emite um evento SSE por nó do grafo conforme ele executa.

    Usado pelo console web (GET /) pra mostrar o agente trabalhando em tempo real, não só o
    resultado final. EventSource do browser só suporta GET, por isso a pergunta vai como
    query param aqui em vez de body JSON como no /ask.
    """

    def gerador():
        inicio = time.monotonic()
        estado_final: dict = {"pergunta": pergunta}
        for update in AGENTE.stream({"pergunta": pergunta}, stream_mode="updates"):
            for node_name, delta in update.items():
                estado_final.update(delta)
                yield _sse("node", {"node": node_name, "delta": delta})

        latencia_ms = int((time.monotonic() - inicio) * 1000)
        _log_request(pergunta, estado_final, latencia_ms)

        yield _sse(
            "done",
            {
                "resposta": estado_final.get("resposta_final", ""),
                "citacoes": estado_final.get("citacoes", []),
                "bloqueado": estado_final.get("bloqueado", False),
                "latencia_ms": latencia_ms,
            },
        )

    return StreamingResponse(gerador(), media_type="text/event-stream")


@app.get("/observability")
def observability(limit: int = 20) -> dict:
    if not LOG_PATH.exists():
        return {"total": 0, "bloqueados": 0, "latencia_media_ms": 0, "tokens_totais": 0, "recentes": []}

    registros = [json.loads(linha) for linha in LOG_PATH.read_text(encoding="utf-8").splitlines() if linha.strip()]
    total = len(registros)
    bloqueados = sum(1 for r in registros if r.get("bloqueado"))
    latencias = [r.get("latencia_ms", 0) for r in registros]
    tokens_totais = sum(
        (r.get("uso_llm") or {}).get("prompt_tokens", 0) + (r.get("uso_llm") or {}).get("completion_tokens", 0)
        for r in registros
    )

    return {
        "total": total,
        "bloqueados": bloqueados,
        "latencia_media_ms": round(sum(latencias) / total) if total else 0,
        "tokens_totais": tokens_totais,
        "recentes": list(reversed(registros))[:limit],
    }


@app.get("/", response_class=HTMLResponse)
def console() -> str:
    return CONSOLE_PATH.read_text(encoding="utf-8")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
