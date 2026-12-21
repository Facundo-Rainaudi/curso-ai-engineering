# Pre-entrega 6 — Orquestador multi-agente especializado

Sistema jerárquico de **supervisor + agentes especializados** implementado con
LangGraph. Un nodo **Supervisor** decide el flujo entre un **Investigador**
(búsqueda documental con ChromaDB) y un **Analista** (cómputo sobre los datos),
y cierra con una fase de **Síntesis** que redacta la respuesta final al usuario.

## Topología del grafo

![Grafo del orquestador](docs/grafo.png)

Diagrama Mermaid (generado con `construir_grafo().get_graph().draw_mermaid()`,
también en [`docs/grafo.mmd`](docs/grafo.mmd)):

```mermaid
graph TD;
	__start__([__start__]):::first
	supervisor(supervisor)
	investigador(investigador)
	analista(analista)
	sintesis(sintesis)
	__end__([__end__]):::last
	__start__ --> supervisor;
	analista --> supervisor;
	investigador --> supervisor;
	supervisor -.-> __end__;
	supervisor -.-> analista;
	supervisor -.-> investigador;
	supervisor -.-> sintesis;
	sintesis --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```

### Por qué esta topología (supervisor jerárquico)

- **Un único punto de decisión:** solo el Supervisor elige el próximo nodo.
  Los especialistas no se llaman entre sí, lo que evita ciclos ocultos y hace
  el flujo fácil de auditar y testear.
- **Routing estructurado:** el Supervisor usa
  `with_structured_output(DecisionSupervisor)`, donde `siguiente` es un
  `Literal["investigador", "analista", "sintesis", "FIN"]`. Las aristas
  condicionales mapean ese valor a nodos concretos; no hay `if/else` sobre
  texto libre del LLM.
- **Especialización real:** cada especialista es un sub-grafo ReAct creado con
  `create_react_agent` y solo tiene acceso a sus herramientas:
  - **Investigador** → `buscar_documentacion` (ChromaDB).
  - **Analista** → `calcular_diferencia` (cómputo exacto).
- **Cierre controlado:** la Síntesis es el único nodo que redacta la respuesta
  al usuario y termina en `END`. Los especialistas aportan datos, no responden.

### Manejo de conflictos y bucles

- **Anti-"Supervisor Infinito":** el estado lleva `pasos_supervisor` y la
  configuración fija `MAX_PASOS_SUPERVISOR = 6`. Al superar el techo, el
  Supervisor es forzado a pasar a `sintesis` (y `tarea_completada = True`),
  cerrando el grafo aunque el LLM insista en investigar o analizar.
- **Cota de seguridad del grafo:** `RECURSION_LIMIT = 20` en
  `config={"recursion_limit": ...}` como segunda barrera contra ejecuciones
  descontroladas y costos sorpresa.
- **Sin contaminación de contexto:** cada especialista recibe en su prompt solo
  su rol y los campos del estado que necesita (por ejemplo, el Analista recibe
  `hallazgos_investigacion`, no todo el historial de mensajes).
- **Estado tipado y auditable:** `EstadoOrquestador(MessagesState)` separa
  `hallazgos_investigacion`, `resultado_analisis`, `pasos_supervisor`,
  `tarea_completada` y `registro_pasos` (con reducer `operator.add`), de modo
  que se rastrea quién aportó qué en cada paso. En cada corrida el Supervisor
  revisa el estado para decidir el siguiente nodo (y la rúbrica de cierre).

## Estructura

```text
Pre-entrega-6/
├── config.py              # .env, fábrica de LLM/embeddings y límites
├── state.py               # EstadoOrquestador(MessagesState)
├── graph.py               # StateGraph + nodo supervisor + aristas condicionales
├── main.py                # demo CLI que guarda traces/delegacion.json
├── agents/
│   ├── research_agent.py  # investigador (create_react_agent)
│   └── analyst_agent.py   # analista (create_react_agent)
├── tools/
│   ├── busqueda.py        # @tool buscar_documentacion + Chroma auto-ingesta
│   └── calculo.py         # @tool calcular_diferencia
├── data/                  # corpus PagoNube (4 .md)
├── tests/
│   ├── fakes.py           # LLMFalso y SupervisorFalso (sin consumir API)
│   ├── test_routing.py    # flujo completo supervisor→investigador→analista→síntesis
│   ├── test_anti_bucle.py # corte del supervisor infinito
│   └── test_herramientas.py
├── demo.ipynb             # notebook demo ejecutado con salidas
├── traces/
│   └── delegacion.json    # evidencia de la corrida real
├── docs/
│   ├── grafo.mmd          # diagrama Mermaid
│   └── grafo.png          # diagrama renderizado
├── requirements.txt
├── .env.example
└── .gitignore
```

## Requisitos e instalación

- Python 3.14 (ChromaDB/onnxruntime todavía no publica wheels para 3.15).
- Una API key de OpenAI (LLM y embeddings).

```bash
cd Pre-entrega-6
python3.14 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env    # completar OPENAI_API_KEY
```

Variables de entorno:

| Variable | Uso |
| --- | --- |
| `OPENAI_API_KEY` | LLM de todos los agentes y embeddings de ChromaDB |
| `LLM_MODEL` | Modelo de chat (por defecto `gpt-4o-mini`) |
| `EMBEDDING_MODEL` | Modelo de embeddings (por defecto `text-embedding-3-small`) |
| `COLLECTION_NAME` | Colección ChromaDB (por defecto `pagonube_docs`) |

## Ejecución de la demo

```bash
python main.py
```

Pregunta de la demo:

> ¿Cuál es el plazo máximo para solicitar un reembolso total y cuántos días
> menos tiene el reembolso parcial?

Flujo esperado:

1. **Supervisor → investigador** (aún faltan datos).
2. **Investigador** → `buscar_documentacion` → trae 30 días (reembolso total)
   y 15 días (reembolso parcial) desde `data/03_reembolsos.md`.
3. **Supervisor → analista** (ya hay datos, falta el cálculo).
4. **Analista** → `calcular_diferencia(30, 15)` → 15 días.
5. **Supervisor → sintesis** (hay hallazgos y análisis; la rúbrica de cierre se
   cumple).
6. **Síntesis** → respuesta final → `END`.

Resultado verificado en `traces/delegacion.json`:

- Hallazgos: reembolso total 30 días corridos; reembolso parcial 15 días.
- Análisis: diferencia de 15 días.
- Respuesta final: plazo máximo de reembolso total 30 días corridos; el parcial
  tiene 15 días menos.

### Búsqueda con ChromaDB y auto-ingesta

`tools/busqueda.py` usa `Chroma` persistido en `vectorstore/`. En la primera
búsqueda, si la colección está vacía, fragmenta los `.md` de `data/` con
`RecursiveCharacterTextSplitter` (500 tokens, overlap 50, `cl100k_base`),
genera embeddings y los indexa. Las consultas usan el mismo modelo de
embeddings y recuperan `top_k = 3` fragmentos con metadata de origen. Así la
demo es auto-contenida en cualquier clon y no requiere un paso de ingesta
manual. La carpeta `vectorstore/` es regenerable y está ignorada por git.

### Notebook

`demo.ipynb` ejecuta el mismo flujo con salidas guardadas (investigador,
analista, síntesis y trazabilidad). Para re-ejecutarlo:

```bash
jupyter nbconvert --to notebook --execute demo.ipynb --output demo.ipynb
```

## Tests

```bash
python -m unittest discover -s tests -v
```

Los tests usan fakes (`LLMFalso`, `SupervisorFalso`) y no consumen la API:

- `test_routing.py::test_flujo_completo`: verifica el flujo completo
  supervisor → investigador → analista → síntesis, los campos del estado y la
  respuesta final.
- `test_anti_bucle.py::test_supervisor_infinito_se_corta`: un supervisor que
  siempre pide `investigador` es cortado por el contador y se fuerza la
  síntesis.
- `test_herramientas.py`: `calcular_diferencia` (ambos signos).

Resultado de la corrida: **4 tests, OK**.

## Decisiones de diseño

- **Supervisor con salida estructurada (`Literal`)**: routing determinista y
  validado por esquema, sin parsear texto libre.
- **Un campo por agente en el estado**: trazabilidad de quién aportó qué sin
  perder contexto (`hallazgos_investigacion`, `resultado_analisis`).
- **Sin contaminación de contexto**: cada especialista recibe solo su
  instrucción y los datos necesarios del estado.
- **ChromaDB real con auto-ingesta**: recuperación semántica persistente y
  reproducible con el mismo modelo de embeddings al indexar y consultar.
- **Límites explícitos**: `MAX_PASOS_SUPERVISOR = 6` y `RECURSION_LIMIT = 20`
  como defensas en profundidad contra bucles.

## Seguridad

- `.env` está en `.gitignore`; `.env.example` solo contiene placeholders.
- `vectorstore/` y `.venv/` están ignorados y son regenerables.
- Ninguna clave se imprime ni se guarda en trazas.

## Evidencia

- `traces/delegacion.json`: registro de la delegación y respuesta de la corrida
  real.
- `docs/grafo.png` y `docs/grafo.mmd`: diagrama del grafo compilado.
- `demo.ipynb`: notebook con las salidas de la ejecución.
