"""Inicialización del índice Serverless de Pinecone.

Uso:
    python setup_index.py            # crea el índice si no existe y lo valida
    python setup_index.py --check    # solo muestra el estado, no crea nada
    python setup_index.py --recreate # borra y recrea el índice (¡destructivo!)

El índice se crea con la dimensión de EMBEDDING_DIMENSION (1536 por defecto)
y métrica cosine. Si ya existe, se valida que coincida; si no coincide,
el script falla para evitar el clásico error de dimensiones.
"""

from __future__ import annotations

import argparse
import logging

from src.config import (
    EMBEDDING_DIMENSION,
    INDEX_NAME,
    NAMESPACE,
    PINECONE_CLOUD,
    PINECONE_REGION,
)
from src.index import (
    describe_index,
    ensure_index,
    get_client,
    namespace_count,
)


def print_status(index) -> None:
    """Muestra dimensión, métrica y vectores del namespace actual."""
    description = describe_index(INDEX_NAME)
    status = getattr(description, "status", None)
    ready = (
        status.get("ready")
        if isinstance(status, dict)
        else getattr(status, "ready", None)
    )

    print(f"\nÍndice:     {INDEX_NAME}")
    print(f"Dimensión:  {getattr(description, 'dimension', '?')}")
    print(f"Métrica:    {getattr(description, 'metric', '?')}")
    print(f"Cloud:      {PINECONE_CLOUD}/{PINECONE_REGION}")
    print(f"Estado:     {'ready' if ready else status}")
    print(f"Namespace:  {NAMESPACE}")
    print(f"Vectores:   {namespace_count(index, NAMESPACE)}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Crea y valida el índice Serverless de Pinecone."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Solo muestra el estado del índice; no crea ni modifica nada.",
    )
    parser.add_argument(
        "--recreate",
        action="store_true",
        help="Elimina el índice existente y lo crea de nuevo (destructivo).",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

    if args.check:
        client = get_client()

        if not client.has_index(INDEX_NAME):
            print(
                f"El índice '{INDEX_NAME}' no existe. "
                "Ejecutá: python setup_index.py"
            )
            return

        index = client.Index(INDEX_NAME)
        print_status(index)
        return

    print(
        f"Preparando índice '{INDEX_NAME}' "
        f"(dim={EMBEDDING_DIMENSION}, metric=cosine)..."
    )
    index = ensure_index(recreate=args.recreate)
    print_status(index)
    print("\nListo. Siguiente paso: python ingest.py")


if __name__ == "__main__":
    main()
