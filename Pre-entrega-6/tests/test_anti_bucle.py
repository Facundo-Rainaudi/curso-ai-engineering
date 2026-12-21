"""Test del contador anti-bucle del supervisor."""

import unittest

from langchain_core.messages import AIMessage

from graph import DecisionSupervisor, construir_grafo
from tests.fakes import LLMFalso, SupervisorFalso


def decision(nodo: str) -> DecisionSupervisor:
    return DecisionSupervisor(siguiente=nodo, justificacion=f"test {nodo}")


class TestAntiBucle(unittest.IsolatedAsyncioTestCase):
    async def test_supervisor_infinito_se_corta(self) -> None:
        # Un supervisor que SIEMPRE pide investigador no debería cerrar solo;
        # el contador pasos_supervisor tiene que forzar la síntesis.
        supervisor = SupervisorFalso([decision("investigador")] * 20)
        investigador = LLMFalso(guiones=[AIMessage(content="datos")] * 20)
        sintesis = LLMFalso(guiones=[AIMessage(content="respuesta forzada")])

        grafo = construir_grafo(
            llm_supervisor=supervisor,
            llm_investigador=investigador,
            llm_analista=LLMFalso(guiones=[AIMessage(content="analisis")]),
            llm_sintesis=sintesis,
        )

        resultado = await grafo.ainvoke(
            {
                "tarea": "tarea que nunca se completa",
                "messages": [],
                "pasos_supervisor": 0,
                "tarea_completada": False,
            },
            config={"recursion_limit": 50},
        )

        self.assertTrue(resultado["tarea_completada"])
        self.assertEqual(resultado["messages"][-1].content, "respuesta forzada")


if __name__ == "__main__":
    unittest.main()
