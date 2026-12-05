"""Base de datos simulada del agente.

Reemplaza a una base real: los datos viven en diccionarios de Python.
Las herramientas consultan este módulo como si fuera una base de datos,
así el agente tiene una fuente de verdad única y determinista.

Los IDs fueron elegidos a propósito para los escenarios de prueba:
- Cliente 102: tiene 3 pedidos que suman $14.500 (el caso del enunciado).
- Cliente 205: tiene 1 pedido (útil para comparaciones).
- Cliente 999: NO existe (para probar el ciclo error -> aclaración).
- Producto 99: NO existe (para probar errores en obtener_producto).
"""

from typing import Final

from src.schemas import PedidoDict, ProductoDict

# Catálogo de productos. Se consulta con la herramienta obtener_producto().
CATALOGO_PRODUCTOS: Final[dict[int, ProductoDict]] = {
    7: {"nombre": "Teclado mecánico", "categoria": "periféricos", "precio": 4500.0},
    8: {"nombre": "Mouse inalámbrico", "categoria": "periféricos", "precio": 3200.0},
    9: {"nombre": "Monitor 24 pulgadas", "categoria": "pantallas", "precio": 3600.0},
}

# Pedidos por cliente, en orden cronológico ascendente (el último elemento
# es el pedido más reciente: sirve para preguntas tipo "¿y el último?").
PEDIDOS_POR_CLIENTE: Final[dict[int, list[PedidoDict]]] = {
    102: [
        {"id": "P-1001", "producto_id": 7, "cantidad": 1, "monto": 4500.0, "fecha": "2024-05-02"},
        {"id": "P-1002", "producto_id": 8, "cantidad": 2, "monto": 6400.0, "fecha": "2024-05-14"},
        {"id": "P-1003", "producto_id": 9, "cantidad": 1, "monto": 3600.0, "fecha": "2024-06-01"},
    ],
    205: [
        {"id": "P-2001", "producto_id": 7, "cantidad": 1, "monto": 4500.0, "fecha": "2024-06-10"},
    ],
}