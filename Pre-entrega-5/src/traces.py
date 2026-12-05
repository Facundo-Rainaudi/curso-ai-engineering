"""Construcción y guardado de la traza ReAct (evidencia de la entrega).

La traza es el registro del ciclo de razonamiento: qué pensó el agente,
qué herramientas pidió, qué devolvieron y cómo llegó a la respuesta final.
"""

import json
import logging
from pathlib import Path
from typing import Sequence

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage

from src.schemas import PasoTraza, TrazaReAct, TurnoTraza

logger = logging.getLogger(__name__)


def texto_de_mensaje(mensaje: BaseMessage) -> str:
    """Devuelve el contenido de un mensaje como texto simple.

    En la práctica el contenido es un string, pero el formato de LangChain
    también admite bloques estructurados; cubrimos los dos casos.
    """
    contenido = mensaje.content

    if isinstance(contenido, str):
        return contenido

    return json.dumps(contenido, ensure_ascii=False, default=str)


def construir_turno(
    thread_id: str,
    pregunta: str,
    mensajes_turno: Sequence[BaseMessage],
) -> TurnoTraza:
    """Convierte los mensajes de UN turno en una TurnoTraza serializable.

    Un AIMessage con varias tool_calls se expande en varios pasos, así la
    traza refleja cada decisión del agente por separado.
    """
    pasos: list[PasoTraza] = []

    for mensaje in mensajes_turno:
        if isinstance(mensaje, HumanMessage):
            pasos.append(PasoTraza(tipo="humano", contenido=texto_de_mensaje(mensaje)))

        elif isinstance(mensaje, ToolMessage):
            pasos.append(
                PasoTraza(
                    tipo="herramienta",
                    herramienta=getattr(mensaje, "name", None) or "?",
                    resultado=texto_de_mensaje(mensaje),
                )
            )

        elif isinstance(mensaje, AIMessage):
            if mensaje.tool_calls:
                for llamada in mensaje.tool_calls:
                    pasos.append(
                        PasoTraza(
                            tipo="pensamiento",
                            contenido=texto_de_mensaje(mensaje),
                            herramienta=llamada["name"],
                            argumentos=dict(llamada["args"]),
                        )
                    )
            else:
                pasos.append(
                    PasoTraza(tipo="respuesta_final", contenido=texto_de_mensaje(mensaje))
                )

    # La respuesta del turno es el último mensaje (siempre un AIMessage final).
    respuesta = texto_de_mensaje(mensajes_turno[-1]) if mensajes_turno else ""

    return TurnoTraza(
        thread_id=thread_id,
        pregunta=pregunta,
        respuesta=respuesta,
        pasos=pasos,
    )


def guardar_traza(traza: TrazaReAct, ruta: Path) -> Path:
    """Guarda la traza como JSON legible (indent=2) y devuelve la ruta."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(traza.model_dump_json(indent=2), encoding="utf-8")
    logger.info("Traza guardada en %s", ruta)
    return ruta
