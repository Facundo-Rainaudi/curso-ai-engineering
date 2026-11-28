"""Demo del recuperador híbrido.

Uso:
    python main.py
    python main.py "¿Cómo configuro un proxy SOCKS?"

Muestra el top-k combinando BM25 y búsqueda semántica en Pinecone.
No genera respuestas con un LLM: la entrega se centra en recuperación y
evaluación.
"""

from __future__ import annotations

import argparse
import logging

from src.config import TOP_K
from src.retriever import RAGSystem

DEFAULT_QUERY = "¿Cómo mantengo las cookies entre varias peticiones?"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Demo del recuperador híbrido (BM25 + Pinecone)."
    )
    parser.add_argument(
        "query",
        nargs="*",
        help="Consulta en lenguaje natural. Si se omite, usa una de ejemplo.",
    )
    parser.add_argument(
        "--k",
        type=int,
        default=TOP_K,
        help=f"Cantidad de resultados (por defecto: {TOP_K}).",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

    query = " ".join(args.query).strip() or DEFAULT_QUERY

    rag = RAGSystem(k=args.k)
    results = rag.retrieve(query, k=args.k)

    print("=" * 90)
    print(f"Consulta: {query}")
    print("=" * 90)

    if not results:
        print("No se recuperaron fragmentos.")
        return

    for result in results:
        score = f"{result.score:.4f}" if result.score is not None else "—"
        print(
            f"\n[{result.rank}] {result.doc_id} "
            f"(categoría={result.category}, chunk={result.chunk_index}, "
            f"score={score})"
        )
        snippet = " ".join(result.text.split())
        print(f"    {snippet[:280]}{'...' if len(snippet) > 280 else ''}")


if __name__ == "__main__":
    main()
