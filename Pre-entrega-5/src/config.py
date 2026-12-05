"""Configuración central del agente.

Concentra la lectura del .env, la fábrica del LLM y los valores globales
(límites de recursión y de historial). Ningún otro módulo lee variables de
entorno: si mañana cambia el modelo o la clave, se toca un solo archivo.
"""

import os
from functools import lru_cache
from pathlib import Path
from typing import Final

from dotenv import load_dotenv
from langchain_core.runnables import RunnableConfig
from langchain_openai import ChatOpenAI

# BASE_DIR es la carpeta Pre-entrega-5 (src/ está un nivel adentro).
BASE_DIR: Final[Path] = Path(__file__).resolve().parent.parent

# Cargamos el .env de la raíz de la entrega, sin importar desde dónde se ejecute.
load_dotenv(BASE_DIR / ".env")

# Seguridad de la deserialización de checkpoints (recomendación oficial de
# langgraph-checkpoint-sqlite). setdefault no pisa una configuración previa.
os.environ.setdefault("LANGGRAPH_STRICT_MSGPACK", "true")

LLM_MODEL: Final[str] = os.getenv("LLM_MODEL", "gpt-4o-mini")

# El checkpoint de SQLite vive en la raíz de la entrega.
CHECKPOINT_PATH: Final[Path] = BASE_DIR / "checkpoints.sqlite"

# Carpeta donde guardamos la traza ReAct y el log.
TRACES_DIR: Final[Path] = BASE_DIR / "traces"

# Techo de pasos del grafo. Cada ejecución de un nodo cuenta como un paso
# (nodo agente y nodo herramientas alternan). Sin este límite, un agente que
# no encuentra la respuesta puede buclearse y quemar tokens sin control.
RECURSION_LIMIT: Final[int] = 10

# Máximo de mensajes del historial que se envían al LLM.
# IMPORTANTE: el estado del grafo nunca se recorta (eso es la memoria);
# esto limita solo el contexto que viaja al modelo.
MAX_MENSAJES_CONTEXTO: Final[int] = 20

def _get_api_key() -> str:
    """Devuelve la API key o lanza un error claro si falta.

    Es mejor fallar acá, al inicio, que dejar que el SDK falle más adelante
    con un mensaje confuso.
    """
    api_key = os.getenv("OPENAI_API_KEY", "").strip()

    if not api_key or api_key.startswith("sk-reemplazar"):
        raise ValueError(
            "Falta OPENAI_API_KEY. Copiá .env.example a .env y completá tu clave."
        )

    return api_key

@lru_cache(maxsize=1)
def get_llm() -> ChatOpenAI:
    """Crea el modelo de chat una sola vez y lo reutiliza.

    temperature=0 favorece respuestas deterministas: importante cuando el
    agente tiene que decidir entre herramientas y citar números exactos.
    """
    return ChatOpenAI(
        model=LLM_MODEL,
        temperature=0,
        api_key=_get_api_key(),
        max_tokens=800,
    )

def crear_config(thread_id: str) -> RunnableConfig:
    """Arma la configuración de una invocación del grafo.

    - configurable.thread_id: identifica la sesión. Mismo thread_id = misma
      memoria (el checkpointer recupera el historial previo).
    - recursion_limit: máximo de pasos del grafo para esa invocación.
    """
    return {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": RECURSION_LIMIT,
    }