"""Tests del grafo: autonomía, multi-paso, ciclo de retorno y recursion_limit."""

import unittest

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.errors import GraphRecursionError

from tests.fakes import LLMFalso, mensaje_con_llamada
from src.graph import compilar_grafo
from src.memory import crear_checkpointer
from src.state import recortar_mensajes


class TestGrafoReAct(unittest.IsolatedAsyncioTestCase):
    async def test_multipaso_invoca_dos_herramientas(self) -> None:
        """El agente debe encadenar >= 2 invocaciones para concluir."""
        guiones = [
            mensaje_con_llamada(
                "buscar_pedidos",
                {"cliente_id": 102, "incluir_detalle": True},
                "call_1",
            ),
            mensaje_con_llamada(
                "obtener_producto", {"producto_id": 7}, "call_2"
            ),
            AIMessage(
                content="El cliente 102 tuvo 3 pedidos por $14.500 y compró un Teclado mecánico."
            ),
        ]

        async with crear_checkpointer(":memory:") as checkpointer:
            grafo = compilar_grafo(LLMFalso(guiones=guiones), checkpointer)
            resultado = await grafo.ainvoke(
                {"messages": [HumanMessage(content="¿Qué compró el cliente 102?")]},
                config={"configurable": {"thread_id": "t-multipaso"}},
            )

        mensajes = resultado["messages"]
        ejecuciones = [m for m in mensajes if isinstance(m, ToolMessage)]

        self.assertEqual(len(ejecuciones), 2, "Debía ejecutar 2 herramientas.")
        self.assertEqual(len(resultado["registro_herramientas"]), 2)
        self.assertIsInstance(mensajes[-1], AIMessage)
        self.assertFalse(mensajes[-1].tool_calls, "El último paso debe ser respuesta.")

    async def test_error_de_herramienta_lleva_a_aclaracion(self) -> None:
        """Si la herramienta falla, el agente pide aclaración (sin bucle)."""
        guiones = [
            mensaje_con_llamada("buscar_pedidos", {"cliente_id": 999}, "call_1"),
            AIMessage(content="No encontré el cliente 999. ¿Podrías verificar el ID?"),
        ]

        async with crear_checkpointer(":memory:") as checkpointer:
            grafo = compilar_grafo(LLMFalso(guiones=guiones), checkpointer)
            resultado = await grafo.ainvoke(
                {"messages": [HumanMessage(content="¿Cuántos pedidos tuvo el cliente 999?")]},
                config={"configurable": {"thread_id": "t-error"}},
            )

        mensajes = resultado["messages"]
        ejecuciones = [m for m in mensajes if isinstance(m, ToolMessage)]

        self.assertEqual(len(ejecuciones), 1, "Solo debía intentar una vez.")
        self.assertIn("error", ejecuciones[0].content)
        self.assertIn("999", mensajes[-1].content)

    async def test_recursion_limit_detiene_bucles(self) -> None:
        """Un agente que siempre pide herramientas debe chocar con el límite."""
        guiones = [
            mensaje_con_llamada("buscar_pedidos", {"cliente_id": 102}, f"call_{i}")
            for i in range(10)
        ]

        async with crear_checkpointer(":memory:") as checkpointer:
            grafo = compilar_grafo(LLMFalso(guiones=guiones), checkpointer)
            with self.assertRaises(GraphRecursionError):
                await grafo.ainvoke(
                    {"messages": [HumanMessage(content="Iterá para siempre")]},
                    config={
                        "configurable": {"thread_id": "t-recursion"},
                        "recursion_limit": 3,
                    },
                )


class TestRecorteDeHistorial(unittest.TestCase):
    def test_no_rompe_pares_de_herramientas(self) -> None:
        """El recorte debe empezar en un HumanMessage, sin ToolMessages huérfanos."""
        llamada = mensaje_con_llamada(
            "buscar_pedidos", {"cliente_id": 102}, "call_1"
        )
        mensajes = [
            HumanMessage(content="h1"),
            llamada,
            ToolMessage(content="{}", tool_call_id="call_1", name="buscar_pedidos"),
            AIMessage(content="r1"),
            HumanMessage(content="h2"),
            AIMessage(content="r2"),
        ]

        recortados = recortar_mensajes(mensajes, max_mensajes=3)

        self.assertEqual([m.content for m in recortados], ["h2", "r2"])
        self.assertFalse(
            any(isinstance(m, ToolMessage) for m in recortados),
            "No deben quedar ToolMessages sin su tool_call.",
        )


if __name__ == "__main__":
    unittest.main()
