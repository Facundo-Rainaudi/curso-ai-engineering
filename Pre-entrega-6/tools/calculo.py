"""Herramienta de cómputo del agente analista."""

from langchain_core.tools import tool


@tool
def calcular_diferencia(a: float, b: float) -> float:
    """Calcula la diferencia entre dos números (a - b).

    Usá esta herramienta cuando necesites comparar dos cantidades numéricas,
    por ejemplo dos plazos en días, dos montos o dos totales. No calcules de
    memoria: la herramienta garantiza el resultado exacto.

    Args:
        a: primer número (minuendo).
        b: segundo número (sustraendo).

    Returns:
        El resultado de a - b.
    """
    return a - b