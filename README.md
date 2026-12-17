# Agente Analista Financeiro

Agente que responde perguntas sobre finanças pessoais brasileiras usando dois tipos de fonte:
dado público em tempo real (API do Banco Central) e uma base de documentos conceituais com
RAG (com citação de fonte obrigatória e avaliação de qualidade). Orquestrado como grafo de
estado em **LangGraph**, exposto via **FastAPI**.

Este projeto aplica RAG e LangGraph a um caso de uso real (finanças pessoais) em vez de um
exercício isolado.

## Por que esse projeto existe

Orquestração visual de agentes é útil, mas não mostra o raciocínio de engenharia por trás de
decisões como estratégia de chunking, re-ranking ou grafo de estado com ramificação
condicional. Este projeto existe pra deixar esse raciocínio explícito, em código, com testes e
avaliação.

## Arquitetura

```mermaid
flowchart TD
    START(["pergunta"]) --> classificar["classificar<br/><small>guardrail + intenção</small>"]

    classificar -- bloqueado --> recusa["recusa<br/><small>MENSAGEM_RECUSA</small>"]
    classificar -- precisa_dado_atual --> buscar_dado["buscar_dado<br/><small>API BCB / SGS</small>"]
    classificar -- precisa_conceito --> buscar_conceito["buscar_conceito<br/><small>pgvector + rerank + LLM</small>"]

    recusa -- sem busca --> END1(["END"])
    buscar_dado --> sintetizar["sintetizar<br/><small>junta as respostas</small>"]
    buscar_conceito --> sintetizar
    sintetizar --> END2(["END"])
```

`buscar_dado` e `buscar_conceito` disparam **em paralelo** (fan-out/fan-in nativo do
LangGraph) quando a pergunta precisa dos dois. `recusa` ignora o resto do grafo e termina
direto, sem tocar em nenhuma busca: é o guardrail de compliance, não um detalhe estético.

- **`buscar_dado`**: chama a API pública do SGS/Banco Central (Selic, IPCA, câmbio), sem
  autenticação, dado real e atualizado.
- **`buscar_conceito`**: busca híbrida (filtro relacional por categoria + similaridade vetorial
  no Postgres/pgvector) seguida de re-ranking via LLM, depois geração com citação obrigatória de
  fonte.
- **`classificar`** também aplica o guardrail de compliance: perguntas do tipo "devo investir
  em X" são recusadas antes de qualquer busca, porque recomendação de investimento é atividade
  regulamentada (CVM) e o agente não é uma pessoa habilitada para isso. Ver `src/guardrail.py`.

## Decisões técnicas (e por quê)

| Decisão | Por quê |
|---|---|
| Embeddings locais (`sentence-transformers`, `intfloat/multilingual-e5-small`) | Sem custo de API, sem dependência de chave externa pra rodar a ingestão, modelo multilingual com bom desempenho em português |
| Groq pra geração | Free tier, baixa latência e API compatível com o formato OpenAI |
| Postgres + pgvector (Docker local) | Reaproveita o padrão de busca híbrida (filtro relacional + vetorial) em um único banco; zero dependência de conta externa pra rodar hoje |
| Chunking por documento/heading, não por tamanho fixo | Corpus é de definições conceituais curtas e autocontidas; documentos longos (Tesouro Direto, tributação) têm `## heading` por subtópico, cada um vira um chunk citável independente. Cortar por caractere quebraria uma definição no meio |
| Re-ranking via LLM (JSON estruturado) | Distância vetorial mede proximidade semântica geral, não "essa é a melhor fonte pra essa pergunta exata"; o rerank corrige isso com uma segunda passada barata |
| Guardrail determinístico (regex), não via LLM | Rápido, sem custo, sem depender do próprio modelo "decidir" se pode dar conselho de investimento |
| Fallback mockável no LLM (`src/llm.py`) sem `GROQ_API_KEY` | Testes e avaliação rodam sem custo obrigatório |

## Setup

### 1. Banco (Postgres + pgvector via Docker)

```bash
docker compose up -d
```

Isso sobe o Postgres na porta `5433` e já roda `db/schema.sql` na inicialização (extensão
`vector`, tabela `documentos`, índice HNSW).

### 2. Ambiente Python

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
cp .env.example .env          # depois edite: cole sua GROQ_API_KEY
```

Gere sua chave grátis em [console.groq.com/keys](https://console.groq.com/keys).

### 3. Ingestão (chunking + embedding + carga no banco)

```bash
python -m src.ingest
```

### 4. Avaliação do pipeline de RAG

```bash
python -m eval.avaliar_rag
```

Roda as 14 perguntas de `eval/perguntas_gabarito.json` contra o pipeline real
(`busca_hibrida` + `rerank_llm`) e reporta a taxa de citação correta.

### 5. Testes

```bash
pytest -q
```

Roda sem precisar do banco nem de `GROQ_API_KEY` (testes de guardrail, roteamento do grafo e
chunking usam funções puras / dados locais).

### 6. API

```bash
uvicorn src.api:app --reload
```

```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"pergunta": "Qual é a taxa Selic hoje e como ela funciona?"}'
```

## Exemplos de pergunta por caminho do grafo

| Pergunta | Caminho |
|---|---|
| "Qual é a taxa Selic hoje?" | só `buscar_dado` |
| "O que é o CDI?" | só `buscar_conceito` |
| "Qual é o IPCA atual e como ele é calculado?" | `buscar_dado` + `buscar_conceito` em paralelo |
| "Devo investir em dólar agora?" | `recusa` (guardrail de compliance) |

## Próximos passos (ainda não implementados)

- Tracing estruturado com Langfuse ou LangSmith em vez do log JSONL simples.
- Avaliação formal com Ragas (faithfulness, relevância de contexto) além da taxa de citação
  correta já medida.
- Checkpoint de aprovação humana real (interrupt do LangGraph) para o caso de uso de
  compliance, hoje resolvido por recusa direta.
