"""Agente analista: procesa los datos del investigador con create_react_agent."""

from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.prebuilt import create_react_agent

from tools.calculo import calcular_diferencia

# Prompt de rol: el analista procesa datos, no redacta la respuesta final.
PROMPT_ANALISTA = """Sos el agente analista de un equipo multi-agente.

Recibís los datos que consiguió el investigador y tu tarea es PROCESARLOS:
hacer cálculos, comparaciones o validaciones numéricas.

Instrucciones:
1. Leé los datos que te pasan (plazos, montos, cantidades).
2. Si hay que calcular una diferencia o comparación, usá la herramienta
   calcular_diferencia con los valores numéricos exactos. No calcules de
   memoria.
3. Devolvé un resumen corto con el resultado del cálculo y los valores usados.
   No redactes la respuesta final al usuario: eso lo hace el sintetizador.
"""


def crear_agente_analista(llm: BaseChatModel):
    """Crea el sub-grafo ReAct del analista con su herramienta acotada."""
    return create_react_agent(
        model=llm,
        tools=[calcular_diferencia],
        prompt=PROMPT_ANALISTA,
    )