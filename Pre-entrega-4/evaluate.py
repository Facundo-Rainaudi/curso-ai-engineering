"""Evaluación cuantitativa del recuperador híbrido.

Uso:
    python evaluate.py                  # Recall@5 y Precision@5
    python evaluate.py --k 10           # cambiar el corte
    python evaluate.py --json           # además guarda evaluation_report.json
    python evaluate.py --json out.json  # ruta personalizada

El Golden Set está en golden_set.json: cada pregunta declara el doc_id que
debería recuperarse.
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from src.config import DEFAULT_REPORT_PATH, GOLDEN_SET_PATH, NAMESPACE, TOP_K
from src.evaluation import evaluate, format_report, load_golden_set, save_report
from src.retriever import RAGSystem


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Calcula Recall@k y Precision@k sobre el Golden Set."
    )
    parser.add_argument(
        "--k",
        type=int,
        default=TOP_K,
        help=f"Corte del top-k (por defecto: {TOP_K}).",
    )
    parser.add_argument(
        "--golden",
        type=Path,
        default=GOLDEN_SET_PATH,
        help="Ruta del Golden Set.",
    )
    parser.add_argument(
        "--json",
        nargs="?",
        const=str(DEFAULT_REPORT_PATH),
        default=None,
        metavar="RUTA",
        help="Guarda el reporte completo en JSON.",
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

    items = load_golden_set(args.golden)

    # Construimos el sistema con el k pedido para que cada motor recupere
    # suficientes candidatos (por defecto 2*k, mínimo 10).
    rag = RAGSystem(k=args.k, namespace=args.namespace)

    report = evaluate(rag, items, k=args.k)

    print("\n" + format_report(report))

    if args.json:
        save_report(report, Path(args.json))
        print(f"\nReporte JSON guardado en: {args.json}")


if __name__ == "__main__":
    main()
