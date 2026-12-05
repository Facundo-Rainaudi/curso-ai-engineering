"""Tests de las herramientas (sin API: todo contra datos simulados)."""

import unittest

from src.tools import buscar_pedidos, obtener_producto


class TestBuscarPedidos(unittest.IsolatedAsyncioTestCase):
    async def test_resumen_del_cliente_102(self) -> None:
        resultado = await buscar_pedidos.ainvoke({"cliente_id": 102})
        self.assertEqual(resultado["pedidos"], 3)
        self.assertEqual(resultado["total"], 14500.0)
        self.assertNotIn("detalle", resultado)

    async def test_detalle_incluye_orden_cronologico(self) -> None:
        resultado = await buscar_pedidos.ainvoke(
            {"cliente_id": 102, "incluir_detalle": True}
        )
        self.assertEqual(len(resultado["detalle"]), 3)
        self.assertEqual(resultado["detalle"][0]["id"], "P-1001")
        self.assertEqual(resultado["detalle"][-1]["id"], "P-1003")

    async def test_cliente_inexistente_devuelve_error(self) -> None:
        resultado = await buscar_pedidos.ainvoke({"cliente_id": 999})
        self.assertIn("error", resultado)
        self.assertIn("cliente_no_encontrado", resultado["error"])


class TestObtenerProducto(unittest.IsolatedAsyncioTestCase):
    async def test_producto_existente(self) -> None:
        resultado = await obtener_producto.ainvoke({"producto_id": 7})
        self.assertEqual(resultado["nombre"], "Teclado mecánico")

    async def test_producto_inexistente_devuelve_error(self) -> None:
        resultado = await obtener_producto.ainvoke({"producto_id": 99})
        self.assertIn("error", resultado)


if __name__ == "__main__":
    unittest.main()
