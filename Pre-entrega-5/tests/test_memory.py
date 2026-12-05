"""Tests de persistencia: AsyncSqliteSaver + thread_id."""

import tempfile
import unittest
from pathlib import Path

from langchain_core.messages import AIMessage, HumanMessage

from tests.fakes import LLMFalso
from src.graph import compilar_grafo
from src.memory import crear_checkpointer


class TestPersistencia(unittest.IsolatedAsyncioTestCase):
    async def test_persiste_entre_ejecuciones(self) -> None:
        """Cerrar y reabrir la base debe conservar el historial del hilo."""
        with tempfile.TemporaryDirectory() as temp_dir:
            ruta = Path(temp_dir) / "checkpoints.sqlite"

            # Primera "aplicación": corre un turno y cierra la conexión.
            async with crear_checkpointer(ruta) as checkpointer:
                grafo = compilar_grafo(
                    LLMFalso(guiones=[AIMessage(content="respuesta uno")]),
                    checkpointer,
                )
                await grafo.ainvoke(
                    {"messages": [HumanMessage(content="primera pregunta")]},
                    config={"configurable": {"thread_id": "hilo"}},
                )

            # Segunda "aplicación": otra conexión a la MISMA base.
            async with crear_checkpointer(ruta) as checkpointer:
                grafo = compilar_grafo(
                    LLMFalso(guiones=[AIMessage(content="respuesta dos")]),
                    checkpointer,
                )
                resultado = await grafo.ainvoke(
                    {"messages": [HumanMessage(content="segunda pregunta")]},
                    config={"configurable": {"thread_id": "hilo"}},
                )

            contenidos = [m.content for m in resultado["messages"]]
            self.assertIn("primera pregunta", contenidos)
            self.assertIn("segunda pregunta", contenidos)
            self.assertEqual(len(resultado["messages"]), 4)

    async def test_aislamiento_entre_thread_ids(self) -> None:
        """Dos thread_id distintos no comparten memoria."""
        async with crear_checkpointer(":memory:") as checkpointer:
            grafo = compilar_grafo(
                LLMFalso(
                    guiones=[
                        AIMessage(content="respuesta A"),
                        AIMessage(content="respuesta B"),
                    ]
                ),
                checkpointer,
            )

            resultado_a = await grafo.ainvoke(
                {"messages": [HumanMessage(content="pregunta del hilo A")]},
                config={"configurable": {"thread_id": "hilo-a"}},
            )
            resultado_b = await grafo.ainvoke(
                {"messages": [HumanMessage(content="pregunta del hilo B")]},
                config={"configurable": {"thread_id": "hilo-b"}},
            )

        self.assertEqual(len(resultado_a["messages"]), 2)
        self.assertEqual(len(resultado_b["messages"]), 2)

        contenidos_b = [m.content for m in resultado_b["messages"]]
        self.assertNotIn("pregunta del hilo A", contenidos_b)


if __name__ == "__main__":
    unittest.main()
