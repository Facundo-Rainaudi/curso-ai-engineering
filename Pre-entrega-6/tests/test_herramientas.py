"""Test de la herramienta de cómputo (pura, sin API)."""

import unittest

from tools.calculo import calcular_diferencia


class TestCalculoDiferencia(unittest.IsolatedAsyncioTestCase):
    async def test_diferencia(self) -> None:
        resultado = await calcular_diferencia.ainvoke({"a": 30, "b": 15})
        self.assertEqual(resultado, 15)

    async def test_diferencia_invertida(self) -> None:
        resultado = await calcular_diferencia.ainvoke({"a": 15, "b": 30})
        self.assertEqual(resultado, -15)


if __name__ == "__main__":
    unittest.main()
