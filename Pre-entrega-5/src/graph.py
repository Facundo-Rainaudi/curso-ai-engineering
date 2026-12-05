"""Construcción del StateGraph del agente ReAct.

El ciclo es el clásico ReAct (Reason + Act):

    START -> agente -> [¿pidió herramientas?] -> herramientas -> agente -> ...
                          \\__ no -> END

- Nodo "agente": llama al LLM con las herramientas vinculadas (bind_tools)
  y decide por sí mismo si necesita datos externos. NO hay if/else sobre el
  texto del usuario: la autonomía la tiene el modelo.
- Nodo "herramientas": ejecuta las herramientas que pidió el LLM.
- tools_condition: arista condicional estándar de LangGraph; mira si el
  último AIMessage tiene tool_calls y enruta en consecuencia.
"""

import logging
from typing import TYPE_CHECKING, Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    SystemMessage,
    ToolMessage,
)
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from src.state import EstadoAgente, recortar_mensajes
from src.tools import buscar_pedidos, obtener_producto

if TYPE_CHECKING:
    # Solo para tipado estático: no se importa en tiempo de ejecución.
    from langgraph.graph.state import CompiledStateGraph

logger = logging.getLogger(__name__)

# Catálogo de herramientas que se le ofrecen al LLM.
HERRAMIENTAS = [buscar_pedidos, obtener_producto]

# Prompt de sistema del agente. Regla clave del "ciclo de retorno": si la
# herramienta devuelve error o datos incompletos, reintentar o pedir datos.
SYSTEM_PROMPT = """Sos el asistente de una tienda online.

Reglas obligatorias:
1. Para responder preguntas sobre pedidos, clientes, montos, fechas o
   productos, usá SIEMPRE las herramientas disponibles. No recuerdes ni
   inventes datos.
2. Si una herramienta devuelve una clave "error", no respondas con
   suposiciones: volvé a intentar con otros argumentos si tiene sentido, o
   pedile al usuario que verifique el dato.
3. Si la información que devuelve una herramienta no alcanza para responder,
   volvé a llamarla con parámetros más completos (por ejemplo
   incluir_detalle=True) antes de decir que no tenés datos.
4. Para preguntas de seguimiento como "¿y el último?", usá el historial de la
   conversación para saber a qué se refiere el usuario.
5. Respondé en español, en una o dos oraciones, citando números exactos.
"""


def compilar_grafo(
    llm: BaseChatModel,
    checkpointer: BaseCheckpointSaver,
) -> "CompiledStateGraph":
    """Arma y compila el StateGraph.

    Recibe el LLM por parámetro (y no lo crea acá) para poder testear el
    grafo con un LLM falso, sin consumir la API.

    Args:
        llm: modelo de chat (real o de prueba). Se le vinculan las
            herramientas con bind_tools().
        checkpointer: donde LangGraph persiste los estados por thread_id.

    Returns:
        Grafo compilado, listo para ainvoke().
    """
    # bind_tools le "presenta" las herramientas al LLM: a partir de acá el
    # modelo puede devolver tool_calls en lugar de texto.
    modelo = llm.bind_tools(HERRAMIENTAS)

    # ToolNode viene con LangGraph: ejecuta las tool_calls del último mensaje
    # y las convierte en ToolMessage con su tool_call_id correspondiente.
    nodo_herramientas_prebuilt = ToolNode(HERRAMIENTAS)

    async def nodo_agente(state: EstadoAgente) -> dict[str, Any]:
        """Nodo del modelo: piensa y decide si necesita herramientas."""
        # Le mandamos al LLM una copia recortada del historial; el estado
        # del grafo se conserva intacto (esa es la memoria).
        mensajes: list[BaseMessage] = [
            SystemMessage(content=SYSTEM_PROMPT),
            *recortar_mensajes(state["messages"]),
        ]

        respuesta: AIMessage = await modelo.ainvoke(mensajes)

        if respuesta.tool_calls:
            nombres = [llamada["name"] for llamada in respuesta.tool_calls]
            logger.info("El agente pide herramientas: %s", nombres)
        else:
            logger.info("El agente responde sin herramientas.")

        return {"messages": [respuesta]}

    async def nodo_herramientas(state: EstadoAgente) -> dict[str, Any]:
        """Nodo de herramientas: ejecuta lo que pidió el agente."""
        resultado = await nodo_herramientas_prebuilt.ainvoke(
            {"messages": state["messages"]}
        )

        # Auditoría plana: acumulamos "herramienta -> resultado" en el estado
        # usando el reducer operator.add que definimos en EstadoAgente.
        ejecuciones = [
            f"{getattr(mensaje, 'name', None) or '?'} -> {mensaje.content}"
            for mensaje in resultado["messages"]
            if isinstance(mensaje, ToolMessage)
        ]

        return {**resultado, "registro_herramientas": ejecuciones}

    grafo = StateGraph(EstadoAgente)
    grafo.add_node("agente", nodo_agente)
    grafo.add_node("herramientas", nodo_herramientas)

    grafo.add_edge(START, "agente")

    # Arista condicional: tools_condition devuelve "tools" si el último
    # mensaje tiene tool_calls, o END si no. El path_map traduce esos valores
    # a nuestros nombres de nodos ("herramientas" y fin del grafo).
    grafo.add_conditional_edges(
        "agente",
        tools_condition,
        {"tools": "herramientas", END: END},
    )

    # Después de ejecutar herramientas siempre se vuelve al agente: ese es el
    # ciclo de retorno que permite el razonamiento multi-paso.
    grafo.add_edge("herramientas", "agente")

    return grafo.compile(checkpointer=checkpointer)
