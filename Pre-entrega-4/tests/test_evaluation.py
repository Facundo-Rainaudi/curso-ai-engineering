"""Tests unitarios de métricas y Golden Set (no consumen APIs)."""

from __future__ import annotations

import unittest
from pathlib import Path

from src.config import BASE_DIR
from src.evaluation import (
    evaluate,
    format_report,
    load_golden_set,
    score_question,
)
from src.schemas import GoldenItem, RetrievedChunk


def chunk(doc_id: str, rank: int = 1) -> RetrievedChunk:
    """Crea un RetrievedChunk mínimo para los tests."""
    return RetrievedChunk(
        rank=rank,
        chunk_id=f"{doc_id}-{rank}",
        doc_id=doc_id,
        source=doc_id,
        category="test",
        chunk_index=rank - 1,
        text=f"texto de {doc_id}",
    )


def item(expected: str, relevant: list[str] | None = None) -> GoldenItem:
    return GoldenItem(
        id="q1",
        pregunta="¿pregunta de prueba?",
        documento_id_esperado=expected,
        documentos_relevantes=relevant or [],
    )


class TestScoreQuestion(unittest.TestCase):
    def test_hit_con_chunks_repetidos(self) -> None:
        retrieved = [
            chunk("a.md", 1),
            chunk("b.md", 2),
            chunk("a.md", 3),
            chunk("c.md", 4),
            chunk("d.md", 5),
        ]

        result = score_question(item("a.md"), retrieved, k=5)

        self.assertTrue(result.hit)
        # Dos chunks del documento correcto de cinco: Precision@5 = 0.4.
        self.assertAlmostEqual(result.precision_at_k, 0.4)
        # Un único documento relevante encontrado: Recall@5 = 1.0.
        self.assertAlmostEqual(result.recall_at_k, 1.0)

    def test_miss_total(self) -> None:
        retrieved = [chunk("b.md", i) for i in range(1, 6)]

        result = score_question(item("a.md"), retrieved, k=5)

        self.assertFalse(result.hit)
        self.assertEqual(result.precision_at_k, 0.0)
        self.assertEqual(result.recall_at_k, 0.0)

    def test_varios_documentos_relevantes(self) -> None:
        retrieved = [
            chunk("a.md", 1),
            chunk("x.md", 2),
            chunk("y.md", 3),
            chunk("z.md", 4),
        ]

        result = score_question(item("a.md", ["a.md", "b.md"]), retrieved, k=5)

        # Solo se encontró a.md de los dos relevantes.
        self.assertAlmostEqual(result.recall_at_k, 0.5)
        # Un chunk relevante sobre k=5.
        self.assertAlmostEqual(result.precision_at_k, 0.2)

    def test_respeta_el_corte_k(self) -> None:
        retrieved = [chunk("x.md", i) for i in range(1, 6)] + [chunk("a.md", 6)]

        result = score_question(item("a.md"), retrieved, k=5)

        self.assertFalse(result.hit)
        self.assertEqual(result.recall_at_k, 0.0)

    def test_k_invalido(self) -> None:
        with self.assertRaises(ValueError):
            score_question(item("a.md"), [], k=0)


class FakeRetriever:
    """Retriever determinístico para probar el agregado."""

    def __init__(self, mapping: dict[str, list[RetrievedChunk]]) -> None:
        self.mapping = mapping
        self.calls: list[tuple[str, int | None]] = []

    def retrieve(
        self, query: str, k: int | None = None
    ) -> list[RetrievedChunk]:
        self.calls.append((query, k))
        return self.mapping[query][:k]


class TestEvaluate(unittest.TestCase):
    def test_agregado(self) -> None:
        items = [
            GoldenItem(id="q1", pregunta="p1", documento_id_esperado="a.md"),
            GoldenItem(id="q2", pregunta="p2", documento_id_esperado="b.md"),
        ]
        retriever = FakeRetriever(
            {
                "p1": [chunk("a.md", 1)] + [chunk(f"x{i}.md", i) for i in range(2, 6)],
                "p2": [chunk(f"y{i}.md", i) for i in range(1, 6)],
            }
        )

        report = evaluate(retriever, items, k=5)

        self.assertEqual(report.total_questions, 2)
        self.assertAlmostEqual(report.recall_at_k, 0.5)
        self.assertAlmostEqual(report.precision_at_k, 0.1)
        self.assertAlmostEqual(report.hit_rate, 0.5)
        self.assertIn("Recall@5 promedio", format_report(report))

    def test_llama_al_retriever_con_k(self) -> None:
        items = [GoldenItem(id="q1", pregunta="p1", documento_id_esperado="a.md")]
        retriever = FakeRetriever({"p1": [chunk("a.md")]})

        evaluate(retriever, items, k=7)

        self.assertEqual(retriever.calls, [("p1", 7)])


class TestGoldenSet(unittest.TestCase):
    def test_golden_set_real(self) -> None:
        path = Path(BASE_DIR) / "golden_set.json"
        items = load_golden_set(path)

        self.assertGreaterEqual(len(items), 5)
        self.assertEqual(len({item.id for item in items}), len(items))

        for golden in items:
            self.assertTrue(golden.documento_id_esperado.endswith(".md"))
            self.assertTrue((Path(BASE_DIR) / "data" / golden.documento_id_esperado).is_file())


if __name__ == "__main__":
    unittest.main()
