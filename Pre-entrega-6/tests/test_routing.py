"""Test del flujo de delegación completo con fakes (sin API)."""

import unittest

from langchain_core.messages import AIMessage

from graph import DecisionSupervisor, construir_grafo
from tests.fakes import LLMFalso, SupervisorFalso


def decision(nodo: str) -> DecisionSupervisor:
    return DecisionSupervisor(siguiente=nodo, justificacion=f"test {nodo}")


class TestRouting(unittest.IsolatedAsyncioTestCase):
    async def test_flujo_completo(self) -> None:
        # El supervisor guionizado decide: investigador -> analista -> sintesis.
        supervisor = SupervisorFalso([
            decision("investigador"),
            decision("analista"),
            decision("sintesis"),
        ])
        investigador = LLMFalso(guiones=[
            AIMessage(content="Plazo total: 30 días. Plazo parcial: 15 días.")
        ])
        analista = LLMFalso(guiones=[
            AIMessage(content="La diferencia es 15 días (30 - 15).")
        ])
        sintesis = LLMFalso(guiones=[
            AIMessage(content="El plazo total es 30 días y el parcial tiene 15 días menos.")
        ])

        grafo = construir_grafo(
            llm_supervisor=supervisor,
            llm_investigador=investigador,
            llm_analista=analista,
            llm_sintesis=sintesis,
        )

        resultado = await grafo.ainvoke(
            {
                "tarea": "plazo total y diferencia con parcial",
                "messages": [],
                "pasos_supervisor": 0,
                "tarea_completada": False,
            },
            config={"recursion_limit": 20},
        )

        self.assertIn("30", resultado["hallazgos_investigacion"])
        self.assertIn("15", resultado["resultado_analisis"])
        self.assertTrue(resultado["tarea_completada"])
        self.assertEqual(
            resultado["messages"][-1].content,
            "El plazo total es 30 días y el parcial tiene 15 días menos.",
        )

        registro = resultado["registro_pasos"]
        self.assertTrue(any("investigador" in paso for paso in registro))
        self.assertTrue(any("analista" in paso for paso in registro))
        self.assertTrue(any("sintesis" in paso for paso in registro))


if __name__ == "__main__":
    unittest.main()
