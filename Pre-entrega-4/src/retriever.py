"""Recuperador híbrido: BM25 (léxico) + Pinecone (semántico).

La consigna permite usar ``PineconeVectorStore`` de LangChain o el SDK nativo
de Pinecone. Acá usamos el SDK nativo, porque:

- ``langchain-pinecone`` no publica versiones compatibles con Python 3.14.
- El SDK nativo nos da el score de similitud, útil para depurar y mostrar.
- Igual exponemos un ``BaseRetriever`` de LangChain, así ``EnsembleRetriever``
  combina ambos motores exactamente como pide la consigna.

``EnsembleRetriever`` aplica Reciprocal Rank Fusion (RRF) con los pesos
configurados: 40% léxico y 60% semántico por defecto.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from functools import lru_cache
from typing import Any

from langchain_community.retrievers import BM25Retriever
from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from langchain.retrievers import EnsembleRetriever
from pydantic import ConfigDict

from src.config import (
    BM25_WEIGHT,
    NAMESPACE,
    SEMANTIC_WEIGHT,
    TOP_K,
    get_embeddings,
)
from src.ingest import build_chunks
from src.index import ensure_index, namespace_count
from src.schemas import RetrievedChunk

logger = logging.getLogger(__name__)


def preprocess(text: str) -> list[str]:
    """Tokenizador para BM25 pensado en español y nombres técnicos.

    - Pasa a minúsculas.
    - Quita acentos (búsqueda -> busqueda).
    - Conserva guiones bajos, importantes en API como raise_for_status.
    """
    normalized = unicodedata.normalize("NFKD", text.lower())
    normalized = "".join(
        char for char in normalized if not unicodedata.combining(char)
    )
    return re.findall(r"[a-z0-9_]+", normalized)


class PineconeRetriever(BaseRetriever):
    """Retriever de LangChain sobre el SDK nativo de Pinecone."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    index: Any
    embeddings: Any
    namespace: str = NAMESPACE
    k: int = 10
    filter: dict[str, Any] | None = None

    def _get_relevant_documents(
        self,
        query: str,
        *,
        run_manager: CallbackManagerForRetrieverRun | None = None,
    ) -> list[Document]:
        vector = self.embeddings.embed_query(query)

        response = self.index.query(
            vector=vector,
            top_k=self.k,
            namespace=self.namespace,
            include_metadata=True,
            include_values=False,
            filter=self.filter,
        )

        documents: list[Document] = []

        for match in response.matches:
            metadata = dict(match.metadata or {})

            # El texto viaja dentro de la metadata: no hace falta otra DB.
            text = metadata.pop("text", "")

            metadata["score"] = (
                float(match.score) if match.score is not None else None
            )
            metadata["vector_id"] = match.id

            documents.append(Document(page_content=text, metadata=metadata))

        return documents


class RAGSystem:
    """Encapsula el recuperador híbrido y devuelve el top-k.

    Uso:
        rag = RAGSystem()
        resultados = rag.retrieve("¿Cómo mantengo cookies entre requests?")
    """

    def __init__(
        self,
        k: int = TOP_K,
        namespace: str = NAMESPACE,
        bm25_weight: float = BM25_WEIGHT,
        semantic_weight: float = SEMANTIC_WEIGHT,
    ) -> None:
        if k <= 0:
            raise ValueError("k debe ser mayor que 0.")
        if bm25_weight < 0 or semantic_weight < 0:
            raise ValueError("Los pesos no pueden ser negativos.")
        if bm25_weight + semantic_weight == 0:
            raise ValueError("Al menos un peso debe ser mayor que 0.")

        self.k = k
        self.namespace = namespace
        self.bm25_weight = bm25_weight
        self.semantic_weight = semantic_weight

        # El corpus local se usa para BM25 y debe coincidir con lo indexado.
        self.chunks = build_chunks()
        self.index = ensure_index()

        indexed = namespace_count(self.index, namespace)
        if indexed == 0:
            raise RuntimeError(
                f"El namespace '{namespace}' está vacío. "
                "Ejecutá primero: python ingest.py"
            )

        if indexed != len(self.chunks):
            logger.warning(
                "El namespace '%s' tiene %s vectores y el corpus local %s "
                "chunks. Puede haber restos de una ingesta anterior; "
                "considerá ejecutar: python ingest.py --reindex",
                namespace,
                indexed,
                len(self.chunks),
            )

        # Cada motor trae más candidatos que k: la fusión RRF necesita
        # variedad para combinar rankings. Después recortamos al top-k.
        candidate_k = max(k * 2, 10)

        self._bm25 = BM25Retriever.from_documents(
            self.chunks,
            preprocess_func=preprocess,
        )
        self._bm25.k = candidate_k

        self._semantic = PineconeRetriever(
            index=self.index,
            embeddings=get_embeddings(),
            namespace=namespace,
            k=candidate_k,
        )

        self._ensemble = EnsembleRetriever(
            retrievers=[self._bm25, self._semantic],
            weights=[bm25_weight, semantic_weight],
            id_key="chunk_id",
        )

        logger.info(
            "RAGSystem listo: %s chunks, namespace='%s', "
            "pesos BM25=%.2f / semántico=%.2f, top_k=%s.",
            len(self.chunks),
            namespace,
            bm25_weight,
            semantic_weight,
            k,
        )

    def retrieve_documents(
        self,
        query: str,
        k: int | None = None,
    ) -> list[Document]:
        """Devuelve los Documents crudos del top-k (sin duplicados)."""
        if not query or not query.strip():
            raise ValueError("La consulta no puede estar vacía.")

        k = k or self.k
        results = self._ensemble.invoke(query.strip())

        selected: list[Document] = []
        seen: set[str] = set()

        for document in results:
            chunk_id = document.metadata.get("chunk_id")
            if not chunk_id:
                # Fallback defensivo: identifica por texto si faltara el ID.
                chunk_id = f"text:{hash(document.page_content)}"

            if chunk_id in seen:
                continue

            seen.add(chunk_id)
            selected.append(document)

            if len(selected) >= k:
                break

        return selected

    def retrieve(self, query: str, k: int | None = None) -> list[RetrievedChunk]:
        """Devuelve el top-k como modelos Pydantic listos para evaluar."""
        documents = self.retrieve_documents(query, k=k)

        chunks: list[RetrievedChunk] = []

        for rank, document in enumerate(documents, start=1):
            metadata = document.metadata or {}
            score = metadata.get("score")

            chunks.append(
                RetrievedChunk(
                    rank=rank,
                    chunk_id=str(metadata.get("chunk_id", "")),
                    doc_id=str(
                        metadata.get("doc_id")
                        or metadata.get("source")
                        or "desconocido"
                    ),
                    source=str(metadata.get("source", "desconocido")),
                    category=str(metadata.get("category", "general")),
                    page=metadata.get("page"),
                    chunk_index=int(metadata.get("chunk_index", 0)),
                    text=document.page_content,
                    score=float(score) if score is not None else None,
                )
            )

        return chunks


@lru_cache(maxsize=1)
def get_rag_system() -> RAGSystem:
    """Instancia única del sistema, para no reconstruir BM25 en cada llamada."""
    return RAGSystem()
