"""Demo del agente ReAct con memoria persistente.

Ejecuta tres turnos en la MISMA sesión (mismo thread_id):

1. Multi-paso: para responder, el agente tiene que invocar herramientas
   al menos dos veces (buscar_pedidos y luego obtener_producto).
2. Memoria: "¿Y cuál fue el último pedido?" se resuelve con el contexto
   del turno anterior (prueba de Resiliencia de Estado).
3. Ciclo de retorno: el cliente 999 no existe; la herramienta devuelve un
   error y el agente tiene que pedir aclaraciones en lugar de inventar.

Al terminar guarda la traza ReAct en traces/traza_react.json y el log de la
ejecución en traces/agente.log.
"""

import asyncio
import logging
from typing import TYPE_CHECKING

from langchain_core.messages import HumanMessage

from src.config import (
    CHECKPOINT_PATH,
    LLM_MODEL,
    RECURSION_LIMIT,
    TRACES_DIR,
    crear_config,
    get_llm,
)
from src.graph import compilar_grafo
from src.memory import crear_checkpointer
from src.schemas import TrazaReAct, TurnoTraza
from src.traces import construir_turno, guardar_traza

if TYPE_CHECKING:
    from langgraph.graph.state import CompiledStateGraph

THREAD_ID: str = "sesion-demo"

PREGUNTA_MULTIPASO: str = (
    "¿Cuántos pedidos tuvo el cliente 102, cuál fue el total y qué productos compró?"
)
PREGUNTA_MEMORIA: str = "¿Y cuál fue el último pedido?"
PREGUNTA_ERROR: str = "¿Cuántos pedidos tuvo el cliente 999?"


def configurar_logging() -> None:
    """Loggea en consola Y en traces/agente.log (la traza en modo texto)."""
    TRACES_DIR.mkdir(parents=True, exist_ok=True)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(TRACES_DIR / "agente.log", mode="w", encoding="utf-8"),
        ],
    )


async def ejecutar_turno(
    grafo: "CompiledStateGraph",
    thread_id: str,
    pregunta: str,
    corte: int,
) -> tuple[dict, TurnoTraza]:
    """Ejecuta un turno y devuelve el estado final y su traza.

    'corte' es cuántos mensajes ya había ANTES del turno: sirve para separar
    en la traza qué mensajes pertenecen a este turno.
    """
    resultado = await grafo.ainvoke(
        {"messages": [HumanMessage(content=pregunta)]},
        config=crear_config(thread_id),
    )

    mensajes_turno = resultado["messages"][corte:]
    turno = construir_turno(thread_id, pregunta, mensajes_turno)

    return resultado, turno


async def main() -> None:
    """Corre la sesión completa y guarda la traza."""
    configurar_logging()

    # Limpiar el archivo de checkpoints antes de generar la traza: así cada
    # corrida parte de un estado limpio y la traza es reproducible, sin
    # mezclar el historial de ejecuciones anteriores.
    if CHECKPOINT_PATH.exists():
        CHECKPOINT_PATH.unlink()

    turnos = []

    # El bloque async with mantiene abierto el checkpointer SQLite durante
    # toda la sesión. Al salir, la conexión se cierra y los datos quedan en
    # disco (AsyncSqliteSaver es la variante async de SqliteSaver).
    async with crear_checkpointer() as checkpointer:
        grafo = compilar_grafo(get_llm(), checkpointer)

        corte = 0  # mensajes acumulados antes del turno actual

        for numero, pregunta in enumerate(
            (PREGUNTA_MULTIPASO, PREGUNTA_MEMORIA, PREGUNTA_ERROR),
            start=1,
        ):
            print(f"\n{'=' * 70}")
            print(f"Turno {numero} [{THREAD_ID}]: {pregunta}")
            print("=" * 70)

            resultado, turno = await ejecutar_turno(
                grafo, THREAD_ID, pregunta, corte
            )
            corte = len(resultado["messages"])
            turnos.append(turno)

            print(turno.respuesta)

        traza = TrazaReAct(
            modelo=LLM_MODEL,
            recursion_limit=RECURSION_LIMIT,
            turnos=turnos,
        )
        ruta_traza = guardar_traza(traza, TRACES_DIR / "traza_react.json")

    print(f"\nTraza ReAct guardada en: {ruta_traza}")
    print("Ejecutá los tests con: python -m unittest discover -s tests -v")


if __name__ == "__main__":
    asyncio.run(main())