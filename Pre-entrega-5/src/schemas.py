"""Esquemas de datos compartidos: salidas de herramientas y traza ReAct.

Usamos TypedDict para lo que "ve" el LLM (salidas de herramientas) y
Pydantic para la traza (necesitamos serializarla a JSON con validación).
"""

from typing import Any, NotRequired, TypedDict

from pydantic import BaseModel, Field

# ---------- Datos internos de la base simulada ----------

class ProductoDict(TypedDict):
    nombre: str
    categoria: str
    precio: float


class PedidoDict(TypedDict):
    id: str
    producto_id: int
    cantidad: int
    monto: float
    fecha: str

# ---------- Salidas de las herramientas ----------

class ResultadoBuscarPedidos(TypedDict):
    """Salida de buscar_pedidos.

    'detalle' y 'error' son NotRequired: aparecen solo cuando corresponde.
    Así el LLM recibe exactamente lo que necesita, sin ruido.
    """

    cliente_id: int
    pedidos: int
    total: float
    detalle: NotRequired[list[PedidoDict]]
    error: NotRequired[str]


class ResultadoObtenerProducto(TypedDict):
    """Salida de obtener_producto (campos presentes solo si no hay error)."""

    producto_id: int
    nombre: NotRequired[str]
    categoria: NotRequired[str]
    precio: NotRequired[float]
    error: NotRequired[str]

# ---------- Traza ReAct ----------

class PasoTraza(BaseModel):
    """Un paso del ciclo: pensamiento, ejecución de herramienta o respuesta."""

    tipo: str  # "humano" | "pensamiento" | "herramienta" | "respuesta_final"
    contenido: str = ""
    herramienta: str | None = None
    argumentos: dict[str, Any] | None = None
    resultado: str | None = None

class TurnoTraza(BaseModel):
    """Un turno completo (pregunta -> ciclo -> respuesta)."""

    thread_id: str
    pregunta: str
    respuesta: str
    pasos: list[PasoTraza] = Field(default_factory=list)

class TrazaReAct(BaseModel):
    """Traza completa de la sesión, lista para guardar como .json."""

    modelo: str
    recursion_limit: int
    turnos: list[TurnoTraza] = Field(default_factory=list)