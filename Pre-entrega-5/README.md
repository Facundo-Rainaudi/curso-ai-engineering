# Pre-entrega 5 — Agente de razonamiento cíclico con memoria persistente

Agente autónomo construido con **LangGraph** que sigue el patrón **ReAct**
(Reason + Act): piensa, decide por sí mismo si necesita una herramienta, la
ejecuta, evalúa el resultado y vuelve a pensar hasta poder responder.

La memoria es **persistente**: cada paso se guarda en SQLite usando
**`AsyncSqliteSaver`** (la variante asíncrona de `SqliteSaver`), asociado a
un `thread_id`, así el agente recuerda interacciones previas dentro de una
misma sesión.

## Arquitectura

```text
        START
          │
          ▼
     ┌─────────┐  tool_calls   ┌──────────────┐
     │ agente  │ ────────────► │ herramientas │
     └─────────┘               └──────────────┘
          ▲   │                       │
          │   │ sin tool_calls        │
          │   ▼                       │
          │  END ◄─── tools_condition │
          └───────────────────────────┘
```

- **Nodo `agente`**: LLM con `llm.bind_tools()`. Decide autónomamente si
  responder o invocar herramientas (no hay rutas `if/else` sobre la pregunta).
- **Nodo `herramientas`**: `ToolNode` ejecuta las tools pedidas.
- **Arista condicional**: `tools_condition`.
- **Checkpointer**: `AsyncSqliteSaver` + `thread_id` = memoria entre turnos.

## Estructura

```text
Pre-entrega-5/
├── main.py              # demo: multi-paso + memoria + error
├── src/
│   ├── config.py        # .env, LLM, recursion_limit
│   ├── database.py      # base de datos simulada
│   ├── schemas.py       # TypedDicts y modelos de la traza
│   ├── tools.py         # @tool buscar_pedidos y obtener_producto
│   ├── state.py         # EstadoAgente(MessagesState) + reducers + trim
│   ├── memory.py        # AsyncSqliteSaver
│   ├── graph.py         # StateGraph, nodos y tools_condition
│   └── traces.py        # traza ReAct a JSON
├── tests/               # tests con LLM falso (sin API)
└── traces/              # traza_react.json + agente.log (evidencia)
```

## Requisitos

- Python 3.12+ (probado con 3.14).
- Una API key de OpenAI.

## Instalación

```bash
cd Pre-entrega-5
python3.14 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env    # y completar OPENAI_API_KEY
```

> **Nota sobre Python 3.15:** si tu `python3` del sistema es 3.15, creá el
> entorno con `python3.14` (el que ya usamos en entregas anteriores).

## Ejecución

```bash
python main.py
```

Corre tres turnos en la misma sesión (`thread_id = "sesion-demo"`):

1. **Multi-paso**: "¿Cuántos pedidos tuvo el cliente 102, cuál fue el total y
   qué productos compró?" → el agente encadena `buscar_pedidos` (dos veces,
   pidiendo el detalle) y `obtener_producto` para cada producto.
2. **Memoria**: "¿Y cuál fue el último pedido?" → se resuelve con el contexto
   del turno anterior, sin preguntar de nuevo quién era el cliente.
3. **Ciclo de retorno**: el cliente 999 no existe → el agente pide verificar
   el ID en lugar de inventar datos.

Genera `traces/traza_react.json` (traza ReAct) y `traces/agente.log`.

### Respuesta real obtenida

```text
Turno 1: El cliente 102 tuvo 3 pedidos, con un total de 14,500.00. Los
         productos comprados fueron: 1 Teclado mecánico, 2 Mouse inalámbrico
         y 1 Monitor de 24 pulgadas.

Turno 2: El último pedido del cliente 102 fue el pedido P-1003, realizado el
         1 de junio de 2024, que consistió en 1 Monitor de 24 pulgadas por un
         monto de 3,600.00.

Turno 3: El cliente 999 no existe en nuestra base de datos. Por favor,
         verifica el ID del cliente.
```

## Tests

```bash
python -m unittest discover -s tests -v
```

Usan un **LLM falso** para ser determinísticos y gratuitos:

| Test | Qué verifica |
|---|---|
| `test_multipaso_invoca_dos_herramientas` | ≥ 2 invocaciones y respuesta final |
| `test_error_de_herramienta_lleva_a_aclaracion` | error → pide aclaración |
| `test_recursion_limit_detiene_bucles` | un agente loco choca con el límite |
| `test_no_rompe_pares_de_herramientas` | el recorte no deja ToolMessages huérfanos |
| `test_persiste_entre_ejecuciones` | cerrar y reabrir la base conserva la sesión |
| `test_aislamiento_entre_thread_ids` | hilos distintos, memorias distintas |
| `test_*` de `test_tools` | herramientas devuelven datos y errores correctos |

Resultado: **11 tests, 11 OK** (en ~0.1s, sin consumir API).

## Cumplimiento de la consigna

| Criterio | Dónde se cumple |
|---|---|
| Autonomía (sin rutas manuales) | `graph.py`: `llm.bind_tools()` + `tools_condition` |
| Ciclo de retorno | `tools.py` devuelve errores estructurados; `SYSTEM_PROMPT` reglas 2-3; test de aclaración |
| Resiliencia de estado | `memory.py` (AsyncSqliteSaver) + `thread_id` en `crear_config()` |
| Python 3.12+, type hints, asyncio | Todo el proyecto |
| StateGraph hereda de MessagesState | `state.py`: `EstadoAgente(MessagesState)` |
| Nodo modelo + nodo herramientas + arista condicional | `graph.py` |
| ≥ 1 herramienta con @tool y docstring descriptivo | `tools.py` |
| Persistencia SQLite + `recursion_limit` | `memory.py` + `config.py` |
| Traza ReAct .json incluida | `traces/traza_react.json` |

## Decisiones de diseño

- **`AsyncSqliteSaver` (variante async de `SqliteSaver`)**: el grafo se ejecuta
  con `ainvoke`/asyncio, y `SqliteSaver` solo es síncrono. Para grafos async,
  LangGraph exige la variante asíncrona (requiere `aiosqlite`, que ya viene
  como dependencia).
- **Errores de herramientas como dict, no como excepción**: el LLM puede
  leerlos y decidir si reintenta o pide datos. Es la base del ciclo de retorno.
- **`incluir_detalle` en `buscar_pedidos`**: permite que el agente vuelva a
  llamar con más parámetros cuando el resumen no alcanza (se vio en la demo:
  primero pidió el resumen y después el detalle).
- **`recursion_limit=10` en cada invocación**: evita bucles infinitos y costos
  sorpresa en la API.
- **Recorte del historial para el LLM, no para el estado**: `recortar_mensajes()`
  acota el contexto sin romper la memoria persistente ni los pares
  `tool_call`/`ToolMessage`.
- **LLM falso en los tests**: los tests verifican el GRAFO de forma
  determinística; la demo real (`main.py`) genera la evidencia contra OpenAI.

## Seguridad

- `.env` está en `.gitignore`; `.env.example` solo tiene placeholders.
- `LANGGRAPH_STRICT_MSGPACK=true` restringe la deserialización de checkpoints.
- `checkpoints.sqlite` es estado local regenerable, no se commitea.

## Posibles mejoras

- Resumir el historial (summarization) cuando supere un umbral.
- Herramientas con reintentos propios (backoff) para APIs reales.
- Human-in-the-loop: interrumpir el grafo para pedir confirmación al usuario.
- Migrar el checkpointer a Postgres para despliegue multi-instancia.
