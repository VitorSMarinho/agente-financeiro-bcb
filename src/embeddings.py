"""Geração de embeddings local, via sentence-transformers, sem chamada de API paga.

Modelo padrão multilingual-e5-small (384 dimensões) porque o corpus é em português e o modelo
tem bom desempenho em recuperação semântica pra esse tamanho. A família e5 espera prefixos
"query: " e "passage: " nos textos (convenção do próprio modelo, definida no paper E5) para
diferenciar o texto da pergunta do texto do documento indexado. Sem isso a qualidade do
retrieval cai.
"""

from __future__ import annotations

from functools import lru_cache

from sentence_transformers import SentenceTransformer

from src.config import EMBEDDING_MODEL


@lru_cache(maxsize=1)
def _get_model() -> SentenceTransformer:
    return SentenceTransformer(EMBEDDING_MODEL)


def embed_passages(textos: list[str]) -> list[list[float]]:
    """Embeddings para textos que vão ser indexados (documentos)."""
    model = _get_model()
    prefixados = [f"passage: {t}" for t in textos]
    vetores = model.encode(prefixados, normalize_embeddings=True)
    return vetores.tolist()


def embed_query(texto: str) -> list[float]:
    """Embedding para o texto de uma pergunta do usuário."""
    model = _get_model()
    vetor = model.encode([f"query: {texto}"], normalize_embeddings=True)
    return vetor[0].tolist()
