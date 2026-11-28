"""Cliente de Pinecone: creación, validación y estadísticas del índice.

El índice es Serverless. El script ``setup_index.py`` usa ``ensure_index``
para crearlo si no existe; el resto de los módulos lo reutilizan.

La validación de dimensión y métrica es deliberadamente estricta: si el
índice existente no coincide con el modelo de embeddings configurado,
fallamos con un mensaje claro en lugar de subir vectores incompatibles.
"""

from __future__ import annotations

import logging
import time
from functools import lru_cache
from typing import Any

from pinecone import Pinecone, ServerlessSpec

from src.config import (
    EMBEDDING_DIMENSION,
    EMBEDDING_MODEL,
    INDEX_NAME,
    NAMESPACE,
    PINECONE_CLOUD,
    PINECONE_REGION,
    get_pinecone_api_key,
)

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_client() -> Pinecone:
    """Cliente de Pinecone reutilizable durante todo el proceso."""
    return Pinecone(api_key=get_pinecone_api_key())


def describe_index(name: str = INDEX_NAME) -> Any:
    """Devuelve la descripción del índice (lanza si no existe)."""
    return get_client().describe_index(name)


def _is_ready(description: Any) -> bool:
    status = getattr(description, "status", None)
    if isinstance(status, dict):
        return bool(status.get("ready"))
    return bool(getattr(status, "ready", False))


def wait_until_ready(
    name: str = INDEX_NAME,
    timeout: float = 180,
    interval: float = 2,
) -> Any:
    """Espera a que el índice termine de crearse."""
    deadline = time.monotonic() + timeout

    while True:
        description = describe_index(name)
        if _is_ready(description):
            return description
        if time.monotonic() >= deadline:
            raise TimeoutError(
                f"El índice '{name}' no estuvo listo en {timeout} segundos."
            )
        time.sleep(interval)


def wait_until_deleted(
    name: str = INDEX_NAME,
    timeout: float = 120,
    interval: float = 2,
) -> None:
    """Espera a que el índice desaparezca (usado por --recreate)."""
    client = get_client()
    deadline = time.monotonic() + timeout

    while client.has_index(name):
        if time.monotonic() >= deadline:
            raise TimeoutError(
                f"El índice '{name}' no se eliminó en {timeout} segundos."
            )
        time.sleep(interval)


def validate_index(description: Any) -> None:
    """Verifica dimensión y métrica contra la configuración de embeddings."""
    dimension = getattr(description, "dimension", None)
    metric = getattr(description, "metric", None)

    if dimension != EMBEDDING_DIMENSION:
        raise ValueError(
            f"El índice '{INDEX_NAME}' tiene dimensión {dimension}, pero "
            f"'{EMBEDDING_MODEL}' produce {EMBEDDING_DIMENSION}. "
            "Usá otro índice o recrealo con la dimensión correcta."
        )

    if metric != "cosine":
        raise ValueError(
            f"El índice '{INDEX_NAME}' usa la métrica '{metric}', pero este "
            "proyecto espera 'cosine'. Recreá el índice."
        )


def ensure_index(recreate: bool = False) -> Any:
    """Crea el índice Serverless si falta y devuelve un cliente Index.

    - Si existe, valida dimensión/métrica.
    - Si no existe, lo crea y espera a que esté listo.
    - Con ``recreate=True`` lo elimina y lo vuelve a crear.
    """
    client = get_client()
    exists = client.has_index(INDEX_NAME)

    if recreate and exists:
        logger.warning("Eliminando el índice existente '%s'.", INDEX_NAME)
        client.delete_index(INDEX_NAME)
        wait_until_deleted()
        exists = False

    if exists:
        description = describe_index()
        validate_index(description)
        logger.info(
            "Índice existente '%s' validado (dim=%s, metric=%s).",
            INDEX_NAME,
            getattr(description, "dimension", "?"),
            getattr(description, "metric", "?"),
        )
    else:
        logger.info(
            "Creando índice serverless '%s' (dim=%s, metric=cosine, %s/%s).",
            INDEX_NAME,
            EMBEDDING_DIMENSION,
            PINECONE_CLOUD,
            PINECONE_REGION,
        )
        client.create_index(
            name=INDEX_NAME,
            dimension=EMBEDDING_DIMENSION,
            metric="cosine",
            spec=ServerlessSpec(
                cloud=PINECONE_CLOUD,
                region=PINECONE_REGION,
            ),
        )
        wait_until_ready()
        logger.info("Índice '%s' listo.", INDEX_NAME)

    return client.Index(INDEX_NAME)


def namespace_count(index: Any, namespace: str = NAMESPACE) -> int:
    """Cantidad de vectores en un namespace (0 si no existe)."""
    stats = index.describe_index_stats()
    namespaces = getattr(stats, "namespaces", None) or {}

    info = namespaces.get(namespace)
    if info is None:
        return 0

    if isinstance(info, dict):
        return int(info.get("vector_count", 0))

    return int(getattr(info, "vector_count", 0))


def delete_namespace(index: Any, namespace: str = NAMESPACE) -> None:
    """Borra todos los vectores de un namespace, sin tocar los demás."""
    try:
        index.delete(delete_all=True, namespace=namespace)
        logger.info("Namespace '%s' vaciado.", namespace)
    except Exception as exc:  # Pinecone varía el error si no existe
        if "not found" in str(exc).lower():
            logger.info("El namespace '%s' no existía.", namespace)
            return
        raise


def wait_for_namespace_count(
    index: Any,
    expected: int,
    namespace: str = NAMESPACE,
    timeout: float = 90,
    interval: float = 2,
) -> int:
    """Espera la consistencia eventual del índice serverless.

    Después de un upsert, Pinecone puede tardar unos segundos en reflejar
    los vectores en las estadísticas y en las consultas. Si evaluamos
    inmediatamente, podríamos obtener resultados incompletos.
    """
    deadline = time.monotonic() + timeout
    last_count = 0

    while True:
        last_count = namespace_count(index, namespace)
        if last_count >= expected:
            return last_count

        if time.monotonic() >= deadline:
            logger.warning(
                "El namespace '%s' tiene %s/%s vectores después de %s s. "
                "Continuamos; puede deberse a consistencia eventual.",
                namespace,
                last_count,
                expected,
                timeout,
            )
            return last_count

        time.sleep(interval)
