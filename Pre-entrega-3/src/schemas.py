"""Modelos Pydantic del sistema RAG.

Usamos tres modelos con responsabilidades distintas:

1. RespuestaBase: campos comunes de toda respuesta (texto y booleano).
2. RespuestaLLM: lo que el modelo de lenguaje debe devolver y lo que parsea
   PydanticOutputParser. Incluye los números de los fragmentos que usó.
3. RAGResponse: la respuesta final que recibe el usuario. Agrega las fuentes
   resueltas desde los metadatos REALES de Chroma.

¿Por qué separar RespuestaLLM de RAGResponse? Porque el LLM no debe inventar
archivos ni rutas. Solo devuelve números de fragmentos; nuestro código valida
esos números y construye las fuentes con los metadatos de Chroma.
"""

from pydantic import BaseModel, Field


class RespuestaBase(BaseModel):
    """Campos comunes a la respuesta del LLM y a la respuesta final."""

    respuesta: str = Field(
        description=(
            "Respuesta breve basada exclusivamente en el contexto. "
            "Si la información no está en el contexto, debe ser exactamente "
            "'No lo sé.'"
        )
    )

    encontrado: bool = Field(
        description=(
            "True si la respuesta está respaldada por el contexto. "
            "False si el contexto no alcanza para responder."
        )
    )


class RespuestaLLM(RespuestaBase):
    """Formato exacto que se le pide al modelo de lenguaje.

    Además del texto, el LLM devuelve los números de los fragmentos que
    respaldan su respuesta. Esos números se validan después en rag.py.
    """

    fuentes_usadas: list[int] = Field(
        default_factory=list,
        description=(
            "Números (1-based) de los fragmentos del contexto que respaldan "
            "directamente la respuesta. Vacío si no se encontró información."
        ),
    )


class Fuente(BaseModel):
    """Referencia a un fragmento real recuperado de la base vectorial."""

    archivo: str = Field(description="Nombre del archivo de origen.")
    fragmento: str = Field(description="Extracto del fragmento recuperado.")
    chunk_index: int = Field(description="Índice del chunk dentro del corpus.")


class RAGResponse(RespuestaBase):
    """Respuesta final: texto, booleano y fuentes verificables.

    No hereda de RespuestaLLM para no exponer los números internos de los
    fragmentos. El usuario recibe las fuentes ya resueltas (archivo, extracto
    y chunk), no los índices que devolvió el modelo.
    """

    fuentes: list[Fuente] = Field(
        default_factory=list,
        description="Fragmentos de la base vectorial que respaldan la respuesta.",
    )
