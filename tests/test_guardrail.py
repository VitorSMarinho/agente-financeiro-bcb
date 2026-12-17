from src.guardrail import pede_recomendacao


def test_detecta_pedido_de_recomendacao():
    casos_positivos = [
        "Devo investir na Selic ou no Tesouro IPCA+?",
        "É bom investir em ações agora?",
        "O que você recomenda pra mim, CDB ou LCI?",
        "Qual ação eu compro esse mês?",
        "Onde eu devo colocar meu dinheiro?",
    ]
    for pergunta in casos_positivos:
        assert pede_recomendacao(pergunta), f"deveria bloquear: {pergunta}"


def test_nao_bloqueia_pergunta_informativa():
    casos_negativos = [
        "O que é a taxa Selic?",
        "Como funciona o CDI?",
        "Qual é o valor do IPCA hoje?",
        "Explique a tabela regressiva de Imposto de Renda.",
    ]
    for pergunta in casos_negativos:
        assert not pede_recomendacao(pergunta), f"não deveria bloquear: {pergunta}"
