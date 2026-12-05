"""Estado del grafo y gestión del historial de mensajes."""

import operator
from typing import Annotated, Sequence

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langgraph.graph import MessagesState

from src.config import MAX_MENSAJES_CONTEXTO

 
class EstadoAgente(MessagesState):
    """Estado del agente.

    Hereda de MessagesState, que ya define:
        messages: Annotated[list[AnyMessage], add_messages]

    add_messages es un reducer: cuando un nodo devuelve {"messages": [...]},
    LangGraph ACUMULA esos mensajes en lugar de pisar los anteriores (y
    además deduplica por ID de mensaje). Por eso el historial nunca se
    pierde mientras el thread_id siga vivo.

    Agregamos registro_herramientas con un reducer propio, operator.add:
    cada nodo devuelve una lista nueva y LangGraph la concatena con lo que
    ya había. Sirve como auditoría plana de cada herramienta ejecutada.
    """

    registro_herramientas: Annotated[list[str], operator.add]

def recortar_mensajes(
    mensajes: Sequence[BaseMessage],
    max_mensajes: int = MAX_MENSAJES_CONTEXTO,
) -> list[BaseMessage]:
    """Recorta el historial que se le envía al LLM.

    El ESTADO nunca se recorta (la memoria tiene que seguir completa); lo que
    se recorta es la copia que viaja al modelo, para no desbordar la ventana
    de contexto si la conversación se hace larga ("estado sucio").

    Reglas:
    1. Los SystemMessage se conservan siempre.
    2. Se conservan los últimos max_mensajes mensajes.
    3. La ventana se corre hacia adelante hasta el próximo HumanMessage,
       para no empezar en el medio de un ciclo herramienta/respuesta y dejar
       un ToolMessage huérfano sin su tool_call.
    """
    sistema = [m for m in mensajes if isinstance(m, SystemMessage)]
    resto = [m for m in mensajes if not isinstance(m, SystemMessage)]

    if len(resto) <= max_mensajes:
        return list(mensajes)

    ventana = resto[-max_mensajes:]

    # Corremos el inicio hasta un mensaje humano.
    while ventana and not isinstance(ventana[0], HumanMessage):
        ventana = ventana[1:]

    # Caso extremo: no había ningún humano en la ventana. Mejor recortar
    # igual que dejar el contexto completo y desbordar.
    if not ventana:
        ventana = resto[-max_mensajes:]

    return sistema + ventana