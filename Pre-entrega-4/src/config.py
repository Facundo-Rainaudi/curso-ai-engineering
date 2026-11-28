"""Configuración central del proyecto.

Concentra:
1. La carga del archivo .env (con ruta explícita, para que funcione desde
   cualquier carpeta).
2. Las constantes de infraestructura, chunking y recuperación.
3. La creación del modelo de embeddings.

El resto de los módulos no lee variables de entorno directamente: si cambia
el modelo, la dimensión o los pesos, se toca un solo archivo.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from langchain_openai import OpenAIEmbeddings

# BASE_DIR es la carpeta Pre-entrega-4.
# __file__ -> .../Pre-entrega-4/src/config.py
BASE_DIR = Path(__file__).resolve().parent.parent

# Ruta explícita: funciona aunque el script se ejecute desde otra carpeta.
load_dotenv(BASE_DIR / ".env")

# ---------------------------------------------------------------------------
# Rutas
# ---------------------------------------------------------------------------
DATA_DIR = Path(os.getenv("DATA_DIR", str(BASE_DIR / "data")))
GOLDEN_SET_PATH = Path(
    os.getenv("GOLDEN_SET_PATH", str(BASE_DIR / "golden_set.json"))
)
DEFAULT_REPORT_PATH = Path(
    os.getenv("REPORT_PATH", str(BASE_DIR / "evaluation_report.json"))
)

# ---------------------------------------------------------------------------
# Pinecone
# ---------------------------------------------------------------------------
INDEX_NAME = os.getenv("INDEX_NAME", "curso-ai-rag")
PINECONE_CLOUD = os.getenv("PINECONE_CLOUD", "aws")
PINECONE_REGION = os.getenv("PINECONE_REGION", "us-east-1")
NAMESPACE = os.getenv("PINECONE_NAMESPACE", "docs")

# ---------------------------------------------------------------------------
# Embeddings
# ---------------------------------------------------------------------------
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
EMBEDDING_DIMENSION = int(os.getenv("EMBEDDING_DIMENSION", "1536"))

# ---------------------------------------------------------------------------
# Chunking y recuperación
# ---------------------------------------------------------------------------
CHUNK_SIZE_TOKENS = int(os.getenv("CHUNK_SIZE_TOKENS", "600"))
CHUNK_OVERLAP_TOKENS = int(os.getenv("CHUNK_OVERLAP_TOKENS", "80"))
TOP_K = int(os.getenv("TOP_K", "5"))
BM25_WEIGHT = float(os.getenv("BM25_WEIGHT", "0.4"))
SEMANTIC_WEIGHT = float(os.getenv("SEMANTIC_WEIGHT", "0.6"))

# Pinecone limita la metadata a 40 KB por vector. Dejamos margen para no
# rozar el límite por diferencias de encoding.
MAX_METADATA_BYTES = 38_000

# Marcadores que delatan que el .env todavía tiene el valor de ejemplo.
_PLACEHOLDER_MARKERS = ("reemplazar", "your-", "changeme", "xxx")


def _require_secret(name: str) -> str:
    """Devuelve una variable obligatoria o falla con un mensaje accionable.

    Es mejor fallar al inicio, con un mensaje claro, que dejar que el SDK
    falle más adelante con un error confuso.
    """
    value = os.getenv(name, "").strip()
    lowered = value.lower()

    if not value or any(marker in lowered for marker in _PLACEHOLDER_MARKERS):
        raise RuntimeError(
            f"Falta {name} o todavía tiene el valor de ejemplo. "
            "Copiá .env.example a .env y completá la clave real."
        )

    return value


def get_openai_api_key() -> str:
    """API key de OpenAI (embeddings)."""
    return _require_secret("OPENAI_API_KEY")


def get_pinecone_api_key() -> str:
    """API key de Pinecone."""
    return _require_secret("PINECONE_API_KEY")


@lru_cache(maxsize=1)
def get_embeddings() -> OpenAIEmbeddings:
    """Crea el modelo de embeddings una sola vez y lo reutiliza.

    La MISMA instancia se usa para indexar y para consultar. Si se usaran
    modelos distintos, los vectores vivirían en espacios diferentes.
    """
    kwargs = {
        "model": EMBEDDING_MODEL,
        "api_key": get_openai_api_key(),
    }

    # El parámetro dimensions solo lo aceptan los modelos text-embedding-3-*.
    if EMBEDDING_MODEL.startswith("text-embedding-3"):
        kwargs["dimensions"] = EMBEDDING_DIMENSION

    return OpenAIEmbeddings(**kwargs)
