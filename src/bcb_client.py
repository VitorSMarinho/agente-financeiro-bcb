"""Cliente para a API pública do SGS (Sistema Gerenciador de Séries Temporais) do Banco Central.

API sem autenticação, documentação: https://dadosabertos.bcb.gov.br/dataset/20542-taxa-de-juros---meta-selic-definida-pelo-copom
Cada série tem um código numérico fixo. Mantemos aqui só as usadas pelo agente; para adicionar
uma nova série basta achar o código em https://www3.bcb.gov.br/sgspub e incluir no dicionário.
"""

from __future__ import annotations

import requests

BASE_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados/ultimos/{n}"

SERIES = {
    "selic_meta": {"codigo": 432, "descricao": "Meta da taxa Selic definida pelo Copom (% a.a.)"},
    "ipca_mensal": {"codigo": 433, "descricao": "IPCA, variação mensal (%)"},
    "cambio_dolar_venda": {"codigo": 1, "descricao": "Taxa de câmbio Dólar americano (venda), PTAX diária"},
}


class BcbApiError(RuntimeError):
    pass


def get_ultimos(nome_serie: str, n: int = 1) -> list[dict]:
    """Busca os últimos n valores de uma série do SGS. Retorna [{"data": "dd/mm/aaaa", "valor": "x.xx"}, ...]."""
    if nome_serie not in SERIES:
        raise BcbApiError(f"série desconhecida: {nome_serie}. Disponíveis: {list(SERIES)}")

    codigo = SERIES[nome_serie]["codigo"]
    url = BASE_URL.format(codigo=codigo, n=n)
    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise BcbApiError(f"falha ao consultar SGS série {nome_serie} ({codigo}): {exc}") from exc

    return resp.json()


def get_ultimo_valor_formatado(nome_serie: str) -> str:
    """Retorna uma frase pronta com o dado mais recente da série, pra uso direto no agente."""
    dados = get_ultimos(nome_serie, n=1)
    if not dados:
        return f"Não há dado disponível agora para {nome_serie}."

    ponto = dados[0]
    descricao = SERIES[nome_serie]["descricao"]
    return f"{descricao}: {ponto['valor']} (referente a {ponto['data']}, fonte: SGS/Banco Central)."
