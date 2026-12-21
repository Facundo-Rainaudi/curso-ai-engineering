"""Agente investigador: busca datos en la documentación con create_react_agent."""

from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.prebuilt import create_react_agent

from tools.busqueda import buscar_documentacion

# Prompt de rol: el investigador aporta DATOS, no responde al usuario.
PROMPT_INVESTIGADOR = """Sos el agente investigador de un equipo multi-agente.

Tu única tarea es conseguir DATOS CONCRETOS de la documentación usando la
herramienta buscar_documentacion. No inventes información.

Instrucciones:
1. Pensá qué dato necesita el usuario y buscalo con la herramienta.
2. Si el primer resultado no alcanza, probá con otra consulta más específica.
3. Cuando tengas los datos, devolvé un resumen corto con los valores exactos
   y el archivo de origen. No respondas la pregunta del usuario: tu rol es
   aportar los datos para que otro agente los procese.
"""


def crear_agente_investigador(llm: BaseChatModel):
    """Crea el sub-grafo ReAct del investigador con su herramienta acotada."""
    return create_react_agent(
        model=llm,
        tools=[buscar_documentacion],
        prompt=PROMPT_INVESTIGADOR,
    )