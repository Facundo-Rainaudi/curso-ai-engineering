"""Fakes para testear el orquestador sin consumir la API.

LLMFalso: chat model guionizado para investigador/analista/síntesis.
SupervisorFalso: devuelve decisiones preprogramadas del supervisor.

Así los tests del grafo son determinísticos y gratuitos: el "guion" de lo que
haría el LLM real lo escribimos nosotros.
"""

from typing import Any, Sequence

from langchain_core.callbacks import (
    AsyncCallbackManagerForLLMRun,
    CallbackManagerForLLMRun,
)
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from graph import DecisionSupervisor


class LLMFalso(BaseChatModel):
    """LLM guionizado que devuelve mensajes preprogramados en orden."""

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
        return ChatResult(generations=[ChatGeneration(message=self._siguiente())])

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
            raise AssertionError("LLMFalso se quedó sin guiones.")
        respuesta = self.guiones[self.indice]
        self.indice += 1
        return respuesta


class SupervisorFalso:
    """Fake del supervisor: devuelve decisiones preprogramadas en orden.

    Solo necesita implementar with_structured_output(), que es lo único que
    el nodo supervisor usa del LLM.
    """

    def __init__(self, decisiones: list[DecisionSupervisor]):
        self._decisiones = list(decisiones)
        self._indice = 0

    def with_structured_output(self, schema: Any, **kwargs: Any) -> "_RunnableDecision":
        return _RunnableDecision(self)

    def _siguiente(self) -> DecisionSupervisor:
        if self._indice >= len(self._decisiones):
            raise AssertionError("SupervisorFalso sin decisiones.")
        decision = self._decisiones[self._indice]
        self._indice += 1
        return decision


class _RunnableDecision:
    """Objeto mínimo con ainvoke() para imitar with_structured_output."""

    def __init__(self, supervisor: SupervisorFalso):
        self._supervisor = supervisor

    async def ainvoke(self, mensajes: Any, **kwargs: Any) -> DecisionSupervisor:
        return self._supervisor._siguiente()
