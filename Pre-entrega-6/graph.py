"""Grafo del orquestador: supervisor + investigador + analista + síntesis."""

import logging
from typing import Any, Literal

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from agents.analyst_agent import crear_agente_analista
from agents.research_agent import crear_agente_investigador
from config import MAX_PASOS_SUPERVISOR, get_llm
from state import EstadoOrquestador

logger = logging.getLogger(__name__)


class DecisionSupervisor(BaseModel):
    """Decisión estructurada del supervisor (salida del LLM supervisor).

    El campo `siguiente` es un Literal: solo puede ser uno de los nodos
    válidos o FIN. Eso es lo que después usan las aristas condicionales.
    """

    siguiente: Literal["investigador", "analista", "sintesis", "FIN"] = Field(
        description="Nodo que debe ejecutarse a continuación."
    )
    justificacion: str = Field(description="Por qué elegiste ese nodo.")


# Prompt del supervisor con la RÚBRICA de validación (requisito 4).
SUPERVISOR_PROMPT = """Sos el supervisor de un equipo de especialistas.

Tu rol es decidir quién interviene a continuación, o si la tarea ya está
completa. Especialistas disponibles:
- investigador: busca información en la documentación técnica.
- analista: procesa los datos del investigador (cálculos, comparaciones).
- sintesis: redacta la respuesta final cuando hay datos suficientes.

Rúbrica para decidir:
1. Si NO hay hallazgos de investigación, elegí "investigador".
2. Si hay hallazgos pero NO hay análisis, elegí "analista".
3. Si hay hallazgos Y análisis y alcanzan para responder, elegí "sintesis".
4. Si la tarea ya está respondida, elegí "FIN".

No repitas un especialista que ya aportó su parte, salvo que su resultado
esté incompleto o sea erróneo.
"""


def _resumen_estado(state: EstadoOrquestador) -> str:
    """Resume el estado para el supervisor (solo lo que necesita decidir)."""
    return (
        f"TAREA: {state['tarea']}\n"
        f"HALLAZGOS_INVESTIGACION: {state.get('hallazgos_investigacion') or '(vacío)'}\n"
        f"RESULTADO_ANALISIS: {state.get('resultado_analisis') or '(vacío)'}\n"
        f"PASOS_SUPERVISOR: {state.get('pasos_supervisor', 0)}"
    )


def _texto_final(resultado_agente: dict) -> str:
    """Extrae el contenido del último mensaje de un sub-grafo ReAct."""
    ultimo = resultado_agente["messages"][-1]
    contenido = ultimo.content
    return contenido if isinstance(contenido, str) else str(contenido)


def construir_grafo(
    llm_supervisor: BaseChatModel | None = None,
    llm_investigador: BaseChatModel | None = None,
    llm_analista: BaseChatModel | None = None,
    llm_sintesis: BaseChatModel | None = None,
):
    """Arma el StateGraph. Cada rol recibe su LLM (inyectable para tests)."""
    llm_supervisor = llm_supervisor or get_llm()
    llm_investigador = llm_investigador or get_llm()
    llm_analista = llm_analista or get_llm()
    llm_sintesis = llm_sintesis or get_llm()

    investigador = crear_agente_investigador(llm_investigador)
    analista = crear_agente_analista(llm_analista)

    async def nodo_supervisor(state: EstadoOrquestador) -> dict[str, Any]:
        """El supervisor decide el próximo nodo usando salida estructurada."""
        pasos = state.get("pasos_supervisor", 0) + 1

        modelo = llm_supervisor.with_structured_output(DecisionSupervisor)
        decision: DecisionSupervisor = await modelo.ainvoke(
            [
                SystemMessage(content=SUPERVISOR_PROMPT),
                HumanMessage(content=_resumen_estado(state)),
            ]
        )

        siguiente = decision.siguiente

        # Anti "Supervisor Infinito": si ya decidió demasiadas veces y no
        # cerró, forzamos la síntesis para terminar el flujo.
        if pasos > MAX_PASOS_SUPERVISOR and siguiente != "sintesis":
            logger.warning("Supervisor superó el techo de pasos: se fuerza síntesis.")
            siguiente = "sintesis"

        logger.info("Supervisor decide: %s (%s)", siguiente, decision.justificacion)

        return {
            "siguiente": siguiente,
            "pasos_supervisor": pasos,
            "registro_pasos": [
                f"supervisor -> {siguiente} ({decision.justificacion})"
            ],
        }

    async def nodo_investigador(state: EstadoOrquestador) -> dict[str, Any]:
        """El investigador busca datos. Recibe SOLO la tarea (no el historial)."""
        instruccion = (
            "Conseguí los datos necesarios para esta tarea usando tus "
            f"herramientas. TAREA: {state['tarea']}"
        )
        resultado = await investigador.ainvoke(
            {"messages": [HumanMessage(content=instruccion)]}
        )
        hallazgos = _texto_final(resultado)
        logger.info("Investigador aportó datos.")
        return {
            "hallazgos_investigacion": hallazgos,
            "messages": [AIMessage(content=f"Investigador: {hallazgos}")],
            "registro_pasos": ["investigador aportó hallazgos"],
        }

    async def nodo_analista(state: EstadoOrquestador) -> dict[str, Any]:
        """El analista procesa. Recibe SOLO los hallazgos del investigador."""
        instruccion = (
            f"Procesá estos datos para la tarea: {state['tarea']}\n\n"
            f"DATOS DEL INVESTIGADOR:\n{state.get('hallazgos_investigacion', '')}"
        )
        resultado = await analista.ainvoke(
            {"messages": [HumanMessage(content=instruccion)]}
        )
        analisis = _texto_final(resultado)
        logger.info("Analista procesó los datos.")
        return {
            "resultado_analisis": analisis,
            "messages": [AIMessage(content=f"Analista: {analisis}")],
            "registro_pasos": ["analista procesó los datos"],
        }

    async def nodo_sintesis(state: EstadoOrquestador) -> dict[str, Any]:
        """El sintetizador redacta la respuesta final a partir del estado."""
        prompt = (
            "Sos el sintetizador. Redactá la respuesta final al usuario en "
            "español, breve y con los números exactos, usando SOLO estos datos:\n\n"
            f"TAREA: {state['tarea']}\n"
            f"INVESTIGACIÓN: {state.get('hallazgos_investigacion', '')}\n"
            f"ANÁLISIS: {state.get('resultado_analisis', '')}"
        )
        respuesta = await llm_sintesis.ainvoke([HumanMessage(content=prompt)])
        contenido = respuesta.content
        texto = contenido if isinstance(contenido, str) else str(contenido)
        return {
            "messages": [AIMessage(content=texto)],
            "tarea_completada": True,
            "registro_pasos": ["sintesis produjo la respuesta final"],
        }

    def decidir_flujo(state: EstadoOrquestador) -> Literal[
        "investigador", "analista", "sintesis", "__end__"
    ]:
        """Arista condicional: mapea state["siguiente"] al nombre del nodo."""
        siguiente = state["siguiente"]
        if siguiente == "FIN":
            return END
        return siguiente

    grafo = StateGraph(EstadoOrquestador)
    grafo.add_node("supervisor", nodo_supervisor)
    grafo.add_node("investigador", nodo_investigador)
    grafo.add_node("analista", nodo_analista)
    grafo.add_node("sintesis", nodo_sintesis)

    grafo.add_edge(START, "supervisor")
    grafo.add_conditional_edges(
        "supervisor",
        decidir_flujo,
        {
            "investigador": "investigador",
            "analista": "analista",
            "sintesis": "sintesis",
            END: END,
        },
    )
    # Cada especialista devuelve el control al supervisor.
    grafo.add_edge("investigador", "supervisor")
    grafo.add_edge("analista", "supervisor")
    grafo.add_edge("sintesis", END)

    return grafo.compile()