"""Wrapper fino sobre a API da Groq, com fallback mockável quando não há GROQ_API_KEY.

O fallback existe pra rodar testes e o script de avaliação sem depender de chave/custo. Em produção real (com GROQ_API_KEY setada), usa a Groq de verdade.
"""

from __future__ import annotations

import json
import time

from src.config import GROQ_API_KEY, GROQ_MODEL


def _mock_chat_json(prompt: str) -> dict:
    # Fallback determinístico: pontua o primeiro candidato mais alto (usado só em teste, sem chave).
    if '"notas"' in prompt or "notas" in prompt:
        return {"notas": [{"indice": 0, "nota": 10}]}
    return {}


def _mock_chat_text(prompt: str) -> str:
    return "[modo teste sem GROQ_API_KEY] resposta simulada."


def chat_text(system: str, user: str) -> tuple[str, dict]:
    """Retorna (texto_resposta, uso). uso = {"prompt_tokens", "completion_tokens", "latencia_ms"}."""
    inicio = time.monotonic()
    if not GROQ_API_KEY:
        texto = _mock_chat_text(user)
        return texto, {"prompt_tokens": 0, "completion_tokens": 0, "latencia_ms": 0}

    from groq import Groq

    client = Groq(api_key=GROQ_API_KEY)
    resp = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        temperature=0.1,
    )
    latencia_ms = int((time.monotonic() - inicio) * 1000)
    uso = {
        "prompt_tokens": resp.usage.prompt_tokens,
        "completion_tokens": resp.usage.completion_tokens,
        "latencia_ms": latencia_ms,
    }
    return resp.choices[0].message.content, uso


def chat_json(prompt: str) -> dict:
    """Pede resposta estruturada em JSON. Usado pelo rerank e pela classificação de intenção."""
    if not GROQ_API_KEY:
        return _mock_chat_json(prompt)

    from groq import Groq

    client = Groq(api_key=GROQ_API_KEY)
    resp = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": "Responda sempre em JSON válido, sem texto fora do JSON."},
            {"role": "user", "content": prompt},
        ],
        temperature=0,
        response_format={"type": "json_object"},
    )
    return json.loads(resp.choices[0].message.content)
