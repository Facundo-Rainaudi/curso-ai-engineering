"""Herramienta de búsqueda documental del agente investigador.

Usa ChromaDB persistente con auto-ingesta del corpus de data/. Al primer uso,
si la colección está vacía, fragmenta e indexa los documentos; después la
reutiliza. El mismo modelo de embeddings se usa para indexar y consultar.
"""

import logging
from pathlib import Path

import chromadb
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.tools import tool
from langchain_text_splitters import RecursiveCharacterTextSplitter

from config import (
    CHUNK_OVERLAP_TOKENS,
    CHUNK_SIZE_TOKENS,
    COLLECTION_NAME,
    DATA_DIR,
    TOP_K_BUSQUEDA,
    VECTORSTORE_DIR,
    get_embeddings,
)

logger = logging.getLogger(__name__)


def _cargar_documentos(data_dir: Path) -> list[Document]:
    """Lee los .md/.txt de data/ como Documents con metadata de origen."""
    documentos = []
    for ruta in sorted(data_dir.rglob("*")):
        if not ruta.is_file() or ruta.suffix.lower() not in {".md", ".txt"}:
            continue
        contenido = ruta.read_text(encoding="utf-8").strip()
        if not contenido:
            continue
        documentos.append(
            Document(
                page_content=contenido,
                metadata={"source": str(ruta.relative_to(data_dir))},
            )
        )
    if not documentos:
        raise ValueError(f"No hay documentos .md/.txt en {data_dir}")
    return documentos


def _fragmentar(documentos: list[Document]) -> list[Document]:
    """Fragmenta en chunks de 500 tokens con 50 de overlap (medido en tokens)."""
    splitter = RecursiveCharacterTextSplitter.from_tiktoken_encoder(
        encoding_name="cl100k_base",
        chunk_size=CHUNK_SIZE_TOKENS,
        chunk_overlap=CHUNK_OVERLAP_TOKENS,
        separators=["\n## ", "\n### ", "\n\n", "\n", ". ", " ", ""],
    )
    return splitter.split_documents(documentos)


def _asegurar_vectorstore() -> Chroma:
    """Crea/reutiliza el vectorstore persistente. Auto-ingesta si está vacío."""
    client = chromadb.PersistentClient(path=str(VECTORSTORE_DIR))
    coleccion = client.get_or_create_collection(COLLECTION_NAME)

    if coleccion.count() == 0:
        logger.info("Vectorstore vacío: ingesta inicial de data/")
        documentos = _cargar_documentos(DATA_DIR)
        chunks = _fragmentar(documentos)
        Chroma.from_documents(
            documents=chunks,
            embedding=get_embeddings(),
            client=client,
            collection_name=COLLECTION_NAME,
        )
        logger.info("Ingesta completada: %s fragmentos", len(chunks))

    return Chroma(
        client=client,
        collection_name=COLLECTION_NAME,
        embedding_function=get_embeddings(),
    )


def _get_retriever():
    """Retriever con top_k=3 (evita el "contexto infinito")."""
    return _asegurar_vectorstore().as_retriever(
        search_type="similarity",
        search_kwargs={"k": TOP_K_BUSQUEDA},
    )


@tool
async def buscar_documentacion(consulta: str) -> str:
    """Busca información en la documentación técnica de PagoNube.

    Usá esta herramienta cuando necesites datos concretos de la documentación:
    plazos, límites, endpoints, errores, autenticación, reembolsos, etc.
    Es la única fuente confiable; no inventes datos.

    Args:
        consulta: la pregunta o tema a buscar (por ejemplo "plazo reembolso").

    Returns:
        Los fragmentos más relevantes con su archivo de origen.
    """
    logger.info("buscar_documentacion(consulta=%s)", consulta)
    retriever = _get_retriever()
    docs = await retriever.ainvoke(consulta)
    if not docs:
        return "No se encontraron fragmentos relevantes."
    return "\n\n".join(
        f"[Fuente: {d.metadata.get('source', '?')}]\n{d.page_content}" for d in docs
    )