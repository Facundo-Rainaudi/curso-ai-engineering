"""Ingesta de documentos a Pinecone.

Uso:
    python ingest.py             # upsert idempotente en el namespace configurado
    python ingest.py --dry-run   # solo carga y chunkea, sin tocar Pinecone
    python ingest.py --reindex   # vacía el namespace y reconstruye todo

Antes de ejecutar, el índice tiene que existir:
    python setup_index.py
"""

from __future__ import annotations

import argparse
import json
import logging

from src.config import NAMESPACE
from src.ingest import run_ingest


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Carga los documentos de data/ en Pinecone."
    )
    parser.add_argument(
        "--reindex",
        action="store_true",
        help="Vacía el namespace y vuelve a subir todo el corpus.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Solo procesa los documentos localmente, sin subir nada.",
    )
    parser.add_argument(
        "--namespace",
        default=NAMESPACE,
        help=f"Namespace de Pinecone (por defecto: {NAMESPACE}).",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

    summary = run_ingest(
        reindex=args.reindex,
        dry_run=args.dry_run,
        namespace=args.namespace,
    )

    print("\nResumen de la ingesta:")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print("\nSiguiente paso: python evaluate.py")


if __name__ == "__main__":
    main()
