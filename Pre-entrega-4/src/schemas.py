"""Modelos Pydantic del sistema RAG.

Separan tres responsabilidades:

1. GoldenItem: una pregunta del benchmark y los documentos que la responden.
2. RetrievedChunk: un fragmento recuperado, con metadatos ya resueltos.
3. EvaluationReport: el resultado agregado de Recall@k y Precision@k.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class GoldenItem(BaseModel):
    """Pregunta del Golden Set con el documento que debería recuperarse."""

    id: str = Field(description="Identificador corto de la pregunta (q1, q2...).")
    pregunta: str = Field(description="Consulta en lenguaje natural.")
    documento_id_esperado: str = Field(
        description="doc_id que el recuperador debería encontrar en el top-k."
    )
    documentos_relevantes: list[str] = Field(
        default_factory=list,
        description=(
            "Documentos que se consideran útiles para la pregunta. "
            "Si está vacío, se usa solo documento_id_esperado."
        ),
    )
    respuesta_esperada: str | None = Field(
        default=None,
        description="Respuesta de referencia (opcional, informativa).",
    )

    @property
    def relevantes(self) -> set[str]:
        """Conjunto de doc_id relevantes; nunca queda vacío."""
        documentos = {d for d in self.documentos_relevantes if d}
        return documentos or {self.documento_id_esperado}


class RetrievedChunk(BaseModel):
    """Fragmento devuelto por el recuperador híbrido."""

    rank: int = Field(description="Posición en el ranking final (1-based).")
    chunk_id: str = Field(description="ID estable del chunk en Pinecone.")
    doc_id: str = Field(description="Documento de origen.")
    source: str = Field(description="Ruta relativa del archivo de origen.")
    category: str = Field(default="general", description="Categoría del corpus.")
    page: int | None = Field(default=None, description="Página (solo PDFs).")
    chunk_index: int = Field(default=0, description="Índice del chunk en su documento.")
    text: str = Field(description="Texto del fragmento.")
    score: float | None = Field(
        default=None,
        description="Similitud coseno cuando el fragmento vino de Pinecone.",
    )


class QuestionResult(BaseModel):
    """Resultado de evaluar una pregunta del Golden Set."""

    id: str
    pregunta: str
    esperado: str
    retrieved_doc_ids: list[str]
    recall_at_k: float
    precision_at_k: float
    hit: bool = Field(description="True si el documento esperado está en el top-k.")


class EvaluationReport(BaseModel):
    """Resumen agregado del benchmark."""

    k: int
    total_questions: int
    recall_at_k: float
    precision_at_k: float
    hit_rate: float
    results: list[QuestionResult]
