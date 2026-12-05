"""Herramientas del agente.

El LLM decide cuándo usarlas leyendo EXCLUSIVAMENTE los docstrings de estas
funciones. Por eso tienen que ser precisos: describen qué hacen, cuándo
usarlas, qué devuelven y qué pasa ante un error. Un docstring vago = un
agente que no usa la herramienta.

Las herramientas son async porque en un escenario real consultarían una base
de datos o una API externa; acá simulan esa operación con datos en memoria.

Criterio de la consigna: si una herramienta devuelve un error o información
incompleta, el agente debe poder reintentar o pedir aclaraciones. Por eso:
- Los errores se devuelven como dict con la clave "error" (no como excepción),
  para que el LLM pueda LEER el error y decidir qué hacer.
- Existe el parámetro incluir_detalle: con False la respuesta es un resumen;
  si no alcanza, el agente puede volver a llamar con True.
"""

import logging

from langchain_core.tools import tool

from src.database import CATALOGO_PRODUCTOS, PEDIDOS_POR_CLIENTE
from src.schemas import ResultadoBuscarPedidos, ResultadoObtenerProducto

logger = logging.getLogger(__name__)

@tool
async def buscar_pedidos(
    cliente_id: int,
    incluir_detalle: bool = False,
) -> ResultadoBuscarPedidos:
    """Busca los pedidos de un cliente en la base de datos de la tienda.

    Usá esta herramienta SIEMPRE que el usuario pregunte por pedidos, compras,
    montos, totales, fechas o productos comprados por un cliente. Es la única
    fuente confiable de esa información: no la recuerdes ni la inventes.

    Args:
        cliente_id: ID numérico del cliente, por ejemplo 102.
        incluir_detalle: si es True, además del resumen devuelve la lista de
            pedidos individuales (id, producto, cantidad, monto y fecha) en
            orden cronológico, del más viejo al más nuevo. Usá True cuando el
            usuario pregunte por los pedidos concretos, por el último pedido o
            por los productos comprados. Con False alcanza para preguntas de
            cantidad o de total.

    Returns:
        Diccionario con cliente_id, pedidos (cantidad), total (suma de montos)
        y, solo si incluir_detalle=True, la lista detalle. Si el cliente no
        existe, devuelve la clave "error" con la causa; en ese caso pedile al
        usuario que verifique el ID en lugar de adivinar.
    """
    logger.info(
        "buscar_pedidos(cliente_id=%s, incluir_detalle=%s)",
        cliente_id,
        incluir_detalle,
    )

    pedidos = PEDIDOS_POR_CLIENTE.get(cliente_id)

    if pedidos is None:
        # Error ESTRUCTURADO (no excepción): el LLM lo lee y decide reintentar
        # o pedir aclaraciones. Es el mecanismo del "ciclo de retorno".
        return ResultadoBuscarPedidos(
            cliente_id=cliente_id,
            pedidos=0,
            total=0.0,
            error=f"cliente_no_encontrado: no existe el cliente {cliente_id}.",
        )

    resultado = ResultadoBuscarPedidos(
        cliente_id=cliente_id,
        pedidos=len(pedidos),
        total=sum(pedido["monto"] for pedido in pedidos),
    )

    # Detalle opcional: si no se pidió, el campo directamente no aparece.
    if incluir_detalle:
        resultado["detalle"] = pedidos

    return resultado

@tool
async def obtener_producto(producto_id: int) -> ResultadoObtenerProducto:
    """Obtiene la ficha de un producto del catálogo por su ID numérico.

    Usá esta herramienta cuando tengas un producto_id (por ejemplo el que
    aparece en un pedido de buscar_pedidos) y necesites saber su nombre,
    categoría o precio. No asumas el nombre del producto sin consultarlo.

    Args:
        producto_id: ID numérico del producto, por ejemplo 7.

    Returns:
        Diccionario con producto_id, nombre, categoria y precio. Si el
        producto no existe, devuelve la clave "error" con la causa.
    """
    logger.info("obtener_producto(producto_id=%s)", producto_id)

    producto = CATALOGO_PRODUCTOS.get(producto_id)

    if producto is None:
        return ResultadoObtenerProducto(
            producto_id=producto_id,
            error=f"producto_no_encontrado: no existe el producto {producto_id}.",
        )

    return ResultadoObtenerProducto(producto_id=producto_id, **producto)