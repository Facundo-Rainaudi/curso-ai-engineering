"""Estado compartido del orquestador multi-agente."""

import operator
from typing import Annotated, Literal

from langgraph.graph import MessagesState


class EstadoOrquestador(MessagesState):
    """Estado que viaja por todos los nodos del grafo.

    Hereda de MessagesState: el campo `messages` se acumula con el reducer
    add_messages (los mensajes nuevos se agregan sin pisar los anteriores).

    Campos propios:
    - tarea: la solicitud original del usuario.
    - siguiente: qué nodo debe ejecutarse ahora (lo escribe el supervisor).
    - hallazgos_investigacion: lo que aportó el investigador.
    - resultado_analisis: lo que aportó el analista.
    - pasos_supervisor: cuántas decisiones tomó el supervisor (anti-bucle).
    - tarea_completada: True cuando la síntesis ya produjo la respuesta.
    - registro_pasos: auditoría plana del flujo de delegación. Usa el reducer
      operator.add para ir concatenando cada paso sin perder los anteriores.

    Por qué un campo por agente: así se rastrea quién aportó qué información,
    sin pérdida de contexto entre agentes (requisito 3 de la consigna).
    """

    tarea: str
    siguiente: Literal["investigador", "analista", "sintesis", "FIN"]
    hallazgos_investigacion: str
    resultado_analisis: str
    pasos_supervisor: int
    tarea_completada: bool
    registro_pasos: Annotated[list[str], operator.add]