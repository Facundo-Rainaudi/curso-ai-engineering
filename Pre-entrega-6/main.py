"""Demo del orquestador multi-agente con ChromaDB."""

import asyncio
import json
import logging

from langchain_core.messages import HumanMessage

from config import RECURSION_LIMIT, TRACES_DIR
from graph import construir_grafo

PREGUNTA = (
    "¿Cuál es el plazo máximo para solicitar un reembolso total y "
    "cuántos días menos tiene el reembolso parcial?"
)


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

    grafo = construir_grafo()  # todos los roles usan get_llm()

    estado_inicial = {
        "tarea": PREGUNTA,
        "messages": [HumanMessage(content=PREGUNTA)],
        "pasos_supervisor": 0,
        "tarea_completada": False,
    }

    resultado = await grafo.ainvoke(
        estado_inicial,
        config={"recursion_limit": RECURSION_LIMIT},
    )

    print("\n" + "=" * 70)
    print("FLUJO DE DELEGACIÓN:")
    for paso in resultado.get("registro_pasos", []):
        print("  -", paso)

    print("\n" + "=" * 70)
    print("RESPUESTA FINAL:")
    print(resultado["messages"][-1].content)

    # Guardar la traza de delegación (evidencia de la entrega).
    TRACES_DIR.mkdir(parents=True, exist_ok=True)
    traza = {
        "pregunta": PREGUNTA,
        "registro_pasos": resultado.get("registro_pasos", []),
        "hallazgos_investigacion": resultado.get("hallazgos_investigacion", ""),
        "resultado_analisis": resultado.get("resultado_analisis", ""),
        "respuesta_final": resultado["messages"][-1].content,
        "tarea_completada": resultado.get("tarea_completada", False),
    }
    ruta = TRACES_DIR / "delegacion.json"
    ruta.write_text(
        json.dumps(traza, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"\nTraza guardada en: {ruta}")


if __name__ == "__main__":
    asyncio.run(main())