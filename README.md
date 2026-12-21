# Curso AI Engineering

Repositorio personal donde documento y desarrollo las distintas entregas y proyectos realizados durante mi formación en **AI Engineering**.

El objetivo es aplicar progresivamente conceptos de Python, inteligencia artificial, integración con modelos de lenguaje (LLM), APIs y desarrollo de soluciones basadas en IA.

## Entregas

### Pre-entrega 1 — Async LLM Manager

Implementación de un administrador asíncrono de modelos de lenguaje, con integración de múltiples proveedores y generación de respuestas mediante streaming.

**Tecnologías:** Python, Asyncio, OpenAI, Anthropic, Pydantic.

[Ver proyecto y documentación](./Pre-entrega-1/README.md)

### Pre-entrega 2 — Pipeline de extracción de entidades técnicas

Extracción estructurada de entidades y relaciones a partir de documentos técnicos, con validación de esquemas y registro de reintentos.

**Tecnologías:** Python, LLMs, Pydantic, asyncio.

[Ver proyecto y documentación](./Pre-entrega-2/)

### Pre-entrega 3 — Sistema RAG local con LangChain y ChromaDB

Sistema de recuperación semántica local con chunking, embeddings, respuestas fundamentadas y validación de fuentes.

**Tecnologías:** Python, LangChain, ChromaDB, OpenAI, Pydantic.

[Ver proyecto y documentación](./Pre-entrega-3/README.md)

### Pre-entrega 4 — Sistema RAG escalable en la nube con Pinecone

Pipeline de ingesta en Pinecone Serverless sobre documentación de FastAPI en español, recuperador híbrido (BM25 + semántico) y evaluación con Recall@5 y Precision@5.

**Tecnologías:** Python, LangChain, Pinecone, BM25, OpenAI.

[Ver proyecto y documentación](./Pre-entrega-4/README.md)

### Pre-entrega 5 — Agente ReAct con memoria persistente (LangGraph)

Agente autónomo cíclico con LangGraph: herramientas propias, persistencia con SQLite (`AsyncSqliteSaver` + `thread_id`) y traza ReAct.

**Tecnologías:** Python, LangGraph, LangChain, OpenAI, SQLite, asyncio.

[Ver proyecto y documentación](./Pre-entrega-5/README.md)

### Pre-entrega 6 — Orquestador multi-agente especializado (LangGraph)

Sistema jerárquico con supervisor y agentes especializados: investigador con búsqueda documental en ChromaDB, analista con herramientas de cómputo y síntesis final. Incluye routing estructurado, estado tipado y protección anti-bucles.

**Tecnologías:** Python, LangGraph, LangChain, ChromaDB, OpenAI, asyncio.

[Ver proyecto y documentación](./Pre-entrega-6/README.md)

## Estructura del repositorio

```text
curso-ai-engineering/
│
├── Pre-entrega-1/
│   ├── src/
│   ├── test/
│   ├── main.py
│   └── README.md
├── Pre-entrega-2/
├── Pre-entrega-3/
├── Pre-entrega-4/
│   ├── src/
│   ├── data/
│   ├── tests/
│   ├── setup_index.py
│   ├── ingest.py
│   ├── evaluate.py
│   └── README.md
├── Pre-entrega-5/
│   ├── src/
│   ├── tests/
│   ├── traces/
│   ├── main.py
│   └── README.md
├── Pre-entrega-6/
│   ├── agents/
│   ├── tools/
│   ├── tests/
│   ├── data/
│   ├── traces/
│   ├── docs/
│   ├── demo.ipynb
│   ├── main.py
│   └── README.md
│
└── README.md
```

## Tecnologías y herramientas

Este repositorio irá incorporando diferentes tecnologías y herramientas a medida que avance el curso.

---

**Autor:** Facundo Rainaudi  
**GitHub:** [Facundo-Rainaudi](https://github.com/Facundo-Rainaudi)