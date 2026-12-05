"""LLM falso para testear el grafo sin consumir la API.

Devuelve mensajes preprogramados en orden. Así el grafo se puede probar de
forma determinística (siempre pasa lo mismo) y gratis. En producción el
"guion" lo escribe el LLM real; en los tests lo escribimos nosotros.
"""

from typing import Any, Sequence

from langchain_core.callbacks import (
    AsyncCallbackManagerForLLMRun,
    CallbackManagerForLLMRun,
)
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult


def mensaje_con_llamada(
    nombre: str,
    argumentos: dict[str, Any],
    call_id: str,
) -> AIMessage:
    """Crea un AIMessage que pide ejecutar una herramienta (un tool_call).

    Es el mismo formato que produce un LLM real cuando decide usar una
    herramienta: nombre, argumentos y un id para emparejar la respuesta.
    """
    return AIMessage(
        content="",
        tool_calls=[
            {"name": nombre, "args": argumentos, "id": call_id, "type": "tool_call"}
        ],
    )


class LLMFalso(BaseChatModel):
    """Chat model guionizado que devuelve mensajes preprogramados.

    - guiones: mensajes a devolver, en orden.
    - indice: cuál sigue. Avanza uno por cada invocación.
    - bind_tools() devuelve self: las herramientas reales las aporta el grafo.
    """

    guiones: list[AIMessage]
    indice: int = 0

    @property
    def _llm_type(self) -> str:
        return "llm-falso"

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any) -> "LLMFalso":
        """Simula la vinculación de herramientas sin hacer nada."""
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        return ChatResult(
            generations=[ChatGeneration(message=self._siguiente())]
        )

    async def _agenerate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        return self._generate(messages, stop, run_manager, **kwargs)

    def _siguiente(self) -> AIMessage:
        if self.indice >= len(self.guiones):
            raise AssertionError(
                "El LLM falso se quedó sin guiones: revisá la lista del test."
            )
        respuesta = self.guiones[self.indice]
        self.indice += 1
        return respuesta
