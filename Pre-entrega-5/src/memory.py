"""Persistencia del estado del grafo con SQLite (AsyncSqliteSaver).

El checkpointer es lo que convierte al agente de efímero a persistente:
cada paso del grafo se guarda en SQLite asociado a un thread_id. Al invocar
otra vez con el mismo thread_id, LangGraph reconstruye el estado completo
(mensajes incluidos) y el agente "recuerda" la conversación previa.

Nota sobre AsyncSqliteSaver: LangGraph tiene dos variantes del saver SQLite.
- SqliteSaver: solo síncrono, sirve para grafos que se corren con invoke().
- AsyncSqliteSaver: la variante asíncrona, para grafos que se corren con
  ainvoke() (nuestro caso, porque todo el proyecto es asyncio).

Requiere el paquete aiosqlite (ya viene como dependencia de
langgraph-checkpoint-sqlite).
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from src.config import CHECKPOINT_PATH


@asynccontextmanager
async def crear_checkpointer(
    ruta: str | Path = CHECKPOINT_PATH,
) -> AsyncIterator[AsyncSqliteSaver]:
    """Abre el checkpointer y lo cierra al salir del bloque async with.

    Uso:
        async with crear_checkpointer() as checkpointer:
            grafo = compilar_grafo(get_llm(), checkpointer)

    Para tests se puede pasar ":memory:" (base volátil) o una ruta temporal.
    """
    async with AsyncSqliteSaver.from_conn_string(str(ruta)) as checkpointer:
        yield checkpointer
