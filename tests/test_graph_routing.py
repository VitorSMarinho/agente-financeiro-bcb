from src.graph import node_classificar, rotear


def test_classificar_pergunta_so_de_dado_atual():
    estado = node_classificar({"pergunta": "Qual é a taxa Selic hoje?"})
    assert estado["precisa_dado_atual"] is True
    assert estado["precisa_conceito"] is False
    assert estado["bloqueado"] is False


def test_classificar_pergunta_so_conceitual():
    estado = node_classificar({"pergunta": "O que é a taxa Selic?"})
    assert estado["precisa_dado_atual"] is False
    assert estado["precisa_conceito"] is True


def test_classificar_pergunta_mista():
    estado = node_classificar({"pergunta": "Qual é o IPCA atual e como ele funciona?"})
    assert estado["precisa_dado_atual"] is True
    assert estado["precisa_conceito"] is True


def test_classificar_pergunta_mista_com_calculado():
    # achado rodando o agente de verdade: "como é calculado" não disparava o RAG antes
    # porque a lista de gatilhos só tinha "funciona", não "calculado".
    estado = node_classificar({"pergunta": "Qual é o IPCA atual e como ele é calculado?"})
    assert estado["precisa_dado_atual"] is True
    assert estado["precisa_conceito"] is True


def test_classificar_bloqueia_pedido_de_recomendacao():
    estado = node_classificar({"pergunta": "Devo comprar dólar agora?"})
    assert estado["bloqueado"] is True


def test_rotear_bloqueado_vai_so_pra_recusa():
    destinos = rotear({"bloqueado": True, "precisa_dado_atual": True, "precisa_conceito": True})
    assert destinos == ["recusa"]


def test_rotear_fan_out_dado_e_conceito():
    destinos = rotear({"bloqueado": False, "precisa_dado_atual": True, "precisa_conceito": True})
    assert set(destinos) == {"buscar_dado", "buscar_conceito"}


def test_rotear_sem_destino_cai_pra_conceito():
    destinos = rotear({"bloqueado": False, "precisa_dado_atual": False, "precisa_conceito": False})
    assert destinos == ["buscar_conceito"]
