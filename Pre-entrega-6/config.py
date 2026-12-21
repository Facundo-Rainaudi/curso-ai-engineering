"""Configuración central del orquestador multi-agente.

Concentra la lectura del .env, la fábrica del LLM y de los embeddings, y los
límites globales (recursion_limit del grafo y techo de pasos del supervisor).
Ningún otro módulo lee variables de entorno directamente.
"""

import os
from functools import lru_cache
from pathlib import Path
from typing import Final

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

# Raíz de la entrega
BASE_DIR: Final[Path] = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

LLM_MODEL: Final[str] = os.getenv("LLM_MODEL", "gpt-4o-mini")
EMBEDDING_MODEL: Final[str] = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")

DATA_DIR: Final[Path] = BASE_DIR / "data"
VECTORSTORE_DIR: Final[Path] = BASE_DIR / "vectorstore"
TRACES_DIR: Final[Path] = BASE_DIR / "traces"
DOCS_DIR: Final[Path] = BASE_DIR / "docs"
COLLECTION_NAME: Final[str] = os.getenv("COLLECTION_NAME", "pagonube_docs")

# Techo de pasos del grafo completo (nodo agente + herramienta cuentan).
RECURSION_LIMIT: Final[int] = 20

# Techo de decisiones del supervisor: evita el "Supervisor Infinito".
# Si no logra cerrar la tarea en este número de decisiones, se fuerza la
# síntesis para no quedar en un bucle de correcciones eternas.
MAX_PASOS_SUPERVISOR: Final[int] = 6

# Búsqueda: cuántos fragmentos recupera el investigador.
TOP_K_BUSQUEDA: Final[int] = 3

# Chunking en tokens (medido con tiktoken, no en caracteres).
CHUNK_SIZE_TOKENS: Final[int] = 500
CHUNK_OVERLAP_TOKENS: Final[int] = 50


def _get_api_key() -> str:
    """Devuelve la API key o lanza un error claro si falta."""
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key or api_key.startswith("sk-reemplazar"):
        raise ValueError(
            "Falta OPENAI_API_KEY. Copiá .env.example a .env y completá tu clave."
        )
    return api_key


@lru_cache(maxsize=1)
def get_llm() -> ChatOpenAI:
    """Crea el modelo de chat una sola vez (temperature=0 = determinista)."""
    return ChatOpenAI(
        model=LLM_MODEL,
        temperature=0,
        api_key=_get_api_key(),
        max_tokens=1000,
    )


@lru_cache(maxsize=1)
def get_embeddings() -> OpenAIEmbeddings:
    """Crea el modelo de embeddings una sola vez.

    IMPORTANTE: se usa el mismo para indexar y para consultar """
    return OpenAIEmbeddings(model=EMBEDDING_MODEL, api_key=_get_api_key())