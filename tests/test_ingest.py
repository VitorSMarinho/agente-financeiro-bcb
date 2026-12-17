from src.ingest import carregar_documentos


def test_documento_curto_vira_um_chunk():
    registros = carregar_documentos()
    chunks_selic = [r for r in registros if r["doc_id"] == "selic-o-que-e"]
    assert len(chunks_selic) == 1


def test_documento_com_headings_vira_multiplos_chunks():
    registros = carregar_documentos()
    chunks_tesouro = [r for r in registros if r["doc_id"] == "tesouro-direto-visao-geral"]
    # chunk 0 = introdução (sem heading) + 1 chunk por seção (Tesouro Selic, IPCA+, Prefixado)
    assert len(chunks_tesouro) == 4
    assert [c["chunk_index"] for c in chunks_tesouro] == [0, 1, 2, 3]
    assert chunks_tesouro[0]["titulo"] == "Tesouro Direto, visão geral dos tipos de título"
    assert chunks_tesouro[1]["titulo"] == "Tesouro Direto, visão geral dos tipos de título > Tesouro Selic"
    assert "pós-fixado" in chunks_tesouro[1]["conteudo"]


def test_todos_os_registros_tem_categoria_e_titulo():
    registros = carregar_documentos()
    assert len(registros) >= 14
    for r in registros:
        assert r["categoria"]
        assert r["titulo"]
        assert r["conteudo"].strip()
