"""Pipeline de ingesta: documentos -> chunks -> embeddings -> Pinecone.

Usa el SDK nativo de Pinecone (permitido por la consigna) para tener control
sobre el batching, los IDs y la metadata. Los vectores se insertan en un
namespace, de modo que distintos corpus no se mezclan.

El pipeline es idempotente: el ID de cada vector es el ``chunk_id``
determinístico. Volver a ejecutarlo actualiza los mismos vectores en lugar de
duplicarlos. Para reconstruir desde cero (por ejemplo, tras cambiar el
chunking) se usa ``--reindex``.
"""

from __future__ import annotations

import logging
from collections import Counter
from typing import Any

import tiktoken
from langchain_core.documents import Document

from src.chunking import split_documents
from src.config import EMBEDDING_DIMENSION, NAMESPACE, get_embeddings
from src.index import (
    ensure_index,
    namespace_count,
    delete_namespace,
    wait_for_namespace_count,
)
from src.loaders import load_documents

logger = logging.getLogger(__name__)

# 100 chunks por lote es un buen equilibrio entre cantidad de llamadas a
# OpenAI y tamaño de los upserts a Pinecone.
BATCH_SIZE = 100


def build_chunks() -> list[Document]:
    """Carga data/ y devuelve los chunks con metadata completa."""
    documents = load_documents()
    chunks = split_documents(documents)

    if not chunks:
        raise ValueError("El chunking no produjo fragmentos.")

    logger.info(
        "Corpus: %s documentos, %s chunks, %s categorías.",
        len(documents),
        len(chunks),
        len({doc.metadata.get("category", "general") for doc in documents}),
    )

    return chunks


def corpus_summary(chunks: list[Document]) -> dict[str, Any]:
    """Resumen legible del corpus, útil para --dry-run."""
    categories = Counter(
        chunk.metadata.get("category", "general") for chunk in chunks
    )
    documents = {
        chunk.metadata.get("doc_id", "desconocido") for chunk in chunks
    }

    encoding = tiktoken.get_encoding("cl100k_base")
    total_tokens = sum(
        len(encoding.encode(chunk.page_content)) for chunk in chunks
    )

    return {
        "documentos": len(documents),
        "chunks": len(chunks),
        "por_categoria": dict(sorted(categories.items())),
        "tokens_promedio": round(total_tokens / len(chunks), 1),
    }


def _validate_embeddings(vectors: list[list[float]]) -> None:
    """Falla temprano si el modelo no devolvió la dimensión esperada."""
    for index, vector in enumerate(vectors):
        if len(vector) != EMBEDDING_DIMENSION:
            raise ValueError(
                f"El embedding {index} tiene {len(vector)} dimensiones, pero "
                f"el índice espera {EMBEDDING_DIMENSION}. Revisá "
                "EMBEDDING_MODEL / EMBEDDING_DIMENSION."
            )


def upsert_chunks(
    index: Any,
    chunks: list[Document],
    namespace: str = NAMESPACE,
    batch_size: int = BATCH_SIZE,
) -> int:
    """Genera embeddings y sube los chunks en lotes. Devuelve el total."""
    embeddings = get_embeddings()
    total = len(chunks)

    for start in range(0, total, batch_size):
        batch = chunks[start : start + batch_size]
        texts = [chunk.page_content for chunk in batch]

        vectors = embeddings.embed_documents(texts)
        _validate_embeddings(vectors)

        payload = [
            {
                "id": chunk.metadata["chunk_id"],
                "values": vector,
                "metadata": chunk.metadata,
            }
            for chunk, vector in zip(batch, vectors)
        ]

        index.upsert(vectors=payload, namespace=namespace)

        logger.info(
            "Upsert %s/%s chunks en el namespace '%s'.",
            min(start + batch_size, total),
            total,
            namespace,
        )

    return total


def run_ingest(
    reindex: bool = False,
    dry_run: bool = False,
    namespace: str = NAMESPACE,
) -> dict[str, Any]:
    """Ejecuta el pipeline completo y devuelve un resumen.

    ``dry_run`` hace todo el trabajo local (carga + chunking) sin conectarse
    a Pinecone ni gastar embeddings.
    """
    chunks = build_chunks()
    summary = corpus_summary(chunks)

    if dry_run:
        logger.info("Dry-run: no se subió nada a Pinecone.")
        return {**summary, "namespace": namespace, "subidos": 0}

    index = ensure_index()

    if reindex:
        delete_namespace(index, namespace)

    before = namespace_count(index, namespace)
    logger.info(
        "Namespace '%s': %s vectores antes de la ingesta.", namespace, before
    )

    uploaded = upsert_chunks(index, chunks, namespace=namespace)

    # La consistencia eventual puede tardar unos segundos. Esperamos a que
    # las estadísticas reflejen al menos los chunks del corpus actual.
    after = wait_for_namespace_count(index, len(chunks), namespace=namespace)

    logger.info("Namespace '%s': %s vectores después de la ingesta.", namespace, after)

    return {
        **summary,
        "namespace": namespace,
        "subidos": uploaded,
        "vectores_antes": before,
        "vectores_despues": after,
    }
