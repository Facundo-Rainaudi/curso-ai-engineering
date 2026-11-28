"""Chunking determinístico con metadata lista para Pinecone.

Decisiones importantes:

- Se mide en TOKENS (``from_tiktoken_encoder``), no en caracteres.
- 600 tokens con 80 de overlap: dentro del rango 500-800 recomendado.
- Cada chunk guarda su texto en ``metadata["text"]``. Pinecone lo devuelve
  en la misma consulta, sin necesidad de una base relacional adicional.
- ``chunk_id`` se calcula con SHA-256 a partir del documento, la página, el
  índice y el texto. Es estable entre ejecuciones, así el upsert es
  idempotente y el mismo ID identifica al chunk en BM25 y en Pinecone.
"""

from __future__ import annotations

import hashlib
import json
import logging

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from src.config import (
    CHUNK_OVERLAP_TOKENS,
    CHUNK_SIZE_TOKENS,
    MAX_METADATA_BYTES,
)

logger = logging.getLogger(__name__)

# De la unidad más grande a la más chica: primero secciones Markdown,
# después párrafos, líneas, oraciones y por último palabras/caracteres.
SEPARATORS = [
    "\n## ",
    "\n### ",
    "\n#### ",
    "\n\n",
    "\n",
    ". ",
    " ",
    "",
]


def build_splitter(
    chunk_size: int = CHUNK_SIZE_TOKENS,
    chunk_overlap: int = CHUNK_OVERLAP_TOKENS,
) -> RecursiveCharacterTextSplitter:
    """Crea el splitter configurado en tokens."""
    if chunk_overlap >= chunk_size:
        raise ValueError(
            "chunk_overlap debe ser menor que chunk_size "
            f"({chunk_overlap} >= {chunk_size})."
        )

    return RecursiveCharacterTextSplitter.from_tiktoken_encoder(
        encoding_name="cl100k_base",
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=SEPARATORS,
        add_start_index=True,
    )


def make_chunk_id(
    doc_id: str,
    page: int | None,
    chunk_index: int,
    text: str,
) -> str:
    """ID estable y único del chunk (32 caracteres hexadecimales)."""
    digest = hashlib.sha256()
    digest.update(f"{doc_id}|{page}|{chunk_index}|".encode("utf-8"))
    digest.update(text.encode("utf-8"))
    return digest.hexdigest()[:32]


def metadata_size_bytes(metadata: dict) -> int:
    """Tamaño serializado de la metadata, para respetar el límite de Pinecone."""
    return len(
        json.dumps(metadata, ensure_ascii=False, separators=(",", ":")).encode(
            "utf-8"
        )
    )


def split_documents(
    documents: list[Document],
    chunk_size: int = CHUNK_SIZE_TOKENS,
    chunk_overlap: int = CHUNK_OVERLAP_TOKENS,
) -> list[Document]:
    """Divide los documentos y completa la metadata de cada chunk."""
    splitter = build_splitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    chunks = splitter.split_documents(documents)

    # Índice del chunk DENTRO de su documento (o de su página, en PDFs).
    # Usar un contador por documento (en vez de uno global) evita que los IDs
    # cambien cuando se agrega otro archivo al corpus.
    counters: dict[tuple[str, int | None], int] = {}

    for corpus_index, chunk in enumerate(chunks):
        metadata = dict(chunk.metadata)
        doc_id = str(metadata.get("doc_id") or metadata.get("source") or "doc")
        page = metadata.get("page")
        page = int(page) if page is not None else None

        key = (doc_id, page)
        chunk_index = counters.get(key, 0)
        counters[key] = chunk_index + 1

        text = chunk.page_content

        metadata.update(
            {
                "doc_id": doc_id,
                "page": page,
                "chunk_index": chunk_index,
                "corpus_index": corpus_index,
                "chunk_id": make_chunk_id(doc_id, page, chunk_index, text),
                # Texto original dentro de la metadata: requisito de la
                # consigna para evitar consultas a otra base de datos.
                "text": text,
            }
        )

        # Pinecone no acepta None como valor de metadata.
        chunk.metadata = {
            key_: value for key_, value in metadata.items() if value is not None
        }

        if metadata_size_bytes(chunk.metadata) > MAX_METADATA_BYTES:
            raise ValueError(
                f"La metadata del chunk {chunk.metadata['chunk_id']} supera "
                f"{MAX_METADATA_BYTES} bytes. Reducí CHUNK_SIZE_TOKENS."
            )

    logger.info(
        "Chunking completado: %s documentos -> %s fragmentos.",
        len(documents),
        len(chunks),
    )

    return chunks
