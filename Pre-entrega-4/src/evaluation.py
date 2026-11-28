"""Métricas de evaluación: Recall@k y Precision@k.

Definiciones usadas (estándar en recuperación de información):

- **Recall@k**: de todos los documentos relevantes para la pregunta, qué
  fracción aparece en el top-k. Con un solo documento esperado es 1.0 si
  aparece y 0.0 si no.
- **Precision@k**: de los k resultados recuperados, qué fracción proviene de
  documentos relevantes. Se cuenta por chunk: si 2 de los 5 chunks vienen del
  documento correcto, Precision@5 = 0.4.

También se reporta el **hit rate**: porcentaje de preguntas cuyo
``documento_id_esperado`` está en el top-k.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Protocol

from src.config import GOLDEN_SET_PATH
from src.schemas import (
    EvaluationReport,
    GoldenItem,
    QuestionResult,
    RetrievedChunk,
)

logger = logging.getLogger(__name__)

MIN_QUESTIONS = 5


class RetrieverProtocol(Protocol):
    """Interfaz mínima que necesita la evaluación (facilita los tests)."""

    def retrieve(self, query: str, k: int | None = None) -> list[RetrievedChunk]:
        ...


def load_golden_set(path: Path = GOLDEN_SET_PATH) -> list[GoldenItem]:
    """Carga y valida el Golden Set."""
    if not path.is_file():
        raise FileNotFoundError(f"No existe el Golden Set: {path}")

    raw = json.loads(path.read_text(encoding="utf-8"))

    if not isinstance(raw, list):
        raise ValueError("El Golden Set debe ser una lista JSON de preguntas.")

    items = [GoldenItem.model_validate(item) for item in raw]

    if len(items) < MIN_QUESTIONS:
        raise ValueError(
            f"El Golden Set debe tener al menos {MIN_QUESTIONS} preguntas; "
            f"tiene {len(items)}."
        )

    ids = [item.id for item in items]
    if len(ids) != len(set(ids)):
        raise ValueError("Los IDs del Golden Set no pueden repetirse.")

    return items


def score_question(
    item: GoldenItem,
    retrieved: list[RetrievedChunk],
    k: int,
) -> QuestionResult:
    """Calcula Recall@k y Precision@k para una pregunta."""
    if k <= 0:
        raise ValueError("k debe ser mayor que 0.")

    top = retrieved[:k]
    retrieved_ids = [chunk.doc_id for chunk in top]
    relevant = item.relevantes

    # Para recall contamos documentos únicos: si el mismo documento aporta
    # tres chunks, sigue siendo un solo documento recuperado.
    found_documents = {doc_id for doc_id in retrieved_ids if doc_id in relevant}

    recall = len(found_documents) / len(relevant) if relevant else 0.0

    # Precision se mide sobre los k puestos (denominador fijo k), tal como
    # se define habitualmente P@k.
    relevant_chunks = sum(1 for doc_id in retrieved_ids if doc_id in relevant)
    precision = relevant_chunks / k

    return QuestionResult(
        id=item.id,
        pregunta=item.pregunta,
        esperado=item.documento_id_esperado,
        retrieved_doc_ids=retrieved_ids,
        recall_at_k=round(recall, 4),
        precision_at_k=round(precision, 4),
        hit=item.documento_id_esperado in retrieved_ids,
    )


def evaluate(
    retriever: RetrieverProtocol,
    items: list[GoldenItem],
    k: int = 5,
) -> EvaluationReport:
    """Ejecuta el benchmark completo y agrega las métricas."""
    if not items:
        raise ValueError("No hay preguntas para evaluar.")

    results: list[QuestionResult] = []

    for item in items:
        retrieved = retriever.retrieve(item.pregunta, k=k)
        result = score_question(item, retrieved, k=k)
        results.append(result)

        logger.info(
            "%s: R@%s=%.2f P@%s=%.2f | esperado=%s | top=%s",
            item.id,
            k,
            result.recall_at_k,
            k,
            result.precision_at_k,
            item.documento_id_esperado,
            result.retrieved_doc_ids,
        )

    total = len(results)

    return EvaluationReport(
        k=k,
        total_questions=total,
        recall_at_k=round(sum(r.recall_at_k for r in results) / total, 4),
        precision_at_k=round(sum(r.precision_at_k for r in results) / total, 4),
        hit_rate=round(sum(1 for r in results if r.hit) / total, 4),
        results=results,
    )


def _short(text: str, width: int) -> str:
    """Recorta texto para que la tabla no se desborde."""
    return text if len(text) <= width else text[: width - 1] + "…"


def format_report(report: EvaluationReport) -> str:
    """Devuelve el reporte legible que imprime ``evaluate.py``."""
    header = (
        f"Evaluación del recuperador híbrido — k={report.k}\n"
        f"Preguntas: {report.total_questions}"
    )
    lines = [
        "=" * 100,
        header,
        "=" * 100,
    ]

    for result in report.results:
        lines.append(
            f"{result.id:<4} {_short(result.pregunta, 42):<43} "
            f"R@{report.k}={result.recall_at_k:.2f}  "
            f"P@{report.k}={result.precision_at_k:.2f}  "
            f"hit={'sí' if result.hit else 'no'}"
        )
        lines.append(f"     esperado: {result.esperado}")
        lines.append(
            "     top-" + str(report.k) + ": "
            + " | ".join(result.retrieved_doc_ids)
        )
        lines.append("")

    lines.extend(
        [
            "-" * 100,
            f"Recall@{report.k} promedio:    {report.recall_at_k:.4f}",
            f"Precision@{report.k} promedio: {report.precision_at_k:.4f}",
            (
                f"Hit rate:                {report.hit_rate:.4f} "
                f"({sum(1 for r in report.results if r.hit)}/"
                f"{report.total_questions})"
            ),
            "-" * 100,
        ]
    )

    return "\n".join(lines)


def save_report(report: EvaluationReport, path: Path) -> None:
    """Guarda el reporte completo en JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(report.model_dump(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
