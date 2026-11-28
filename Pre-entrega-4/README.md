# Pre-entrega 4 — Sistema RAG escalable en la nube con Pinecone

Módulo de recuperación escalable para un sistema RAG. El proyecto implementa
un pipeline completo de ingesta sobre **Pinecone Serverless**, un
**recuperador híbrido** (BM25 + búsqueda semántica) y una **evaluación
cuantitativa** con Recall@5 y Precision@5 sobre un Golden Set.

El corpus es la documentación oficial de
[FastAPI en español](https://fastapi.tiangolo.com/es/), dividida en **173
documentos técnicos** por tema. Todo el contenido está en español. Cada
fragmento guarda su texto original en la metadata de Pinecone, así la
recuperación no necesita consultar una base de datos relacional adicional.

## Arquitectura

```text
data/**/*.md|json|pdf
        │
        ▼
[src/loaders.py]  Document(page_content, metadata)
        │
        ▼
[src/chunking.py]  RecursiveCharacterTextSplitter (600 tokens / 80 overlap)
        │          + chunk_id determinístico + text en metadata
        ▼
[src/ingest.py]  embeddings (text-embedding-3-small, 1536)
        │          upsert por lotes en namespace "docs"
        ▼
   Pinecone Serverless  ◄──────────────┐
        │                              │
        ▼                              │
[src/retriever.py]                     │
  BM25Retriever (local, léxico)        │
  PineconeRetriever (semántico)        │
        └──── EnsembleRetriever (RRF) ─┘
                     │
                     ▼
              top-5 documentos
                     │
                     ▼
[evaluate.py]  Recall@5 / Precision@5 sobre golden_set.json
```

## Estructura del proyecto

```text
Pre-entrega-4/
├── data/                       # 173 documentos de FastAPI en español
│   ├── tutorial/
│   ├── dependencias/
│   ├── seguridad/
│   ├── bases-de-datos/
│   ├── avanzado/
│   └── _sources.json           # atribución (la ingesta lo ignora)
├── src/
│   ├── config.py               # .env, constantes, embeddings
│   ├── schemas.py              # GoldenItem, RetrievedChunk, EvaluationReport
│   ├── loaders.py              # MD / JSON / PDF -> Document
│   ├── chunking.py             # splitter + metadata + chunk_id estable
│   ├── index.py                # cliente, creación y validación del índice
│   ├── ingest.py               # pipeline de upsert por lotes
│   ├── retriever.py            # RAGSystem + BM25 + Pinecone + Ensemble
│   └── evaluation.py           # Recall@k, Precision@k y reporte
├── scripts/
│   └── build_dataset.py        # regenera data/ desde la documentación de FastAPI
├── tests/
│   ├── test_chunking.py
│   └── test_evaluation.py
├── setup_index.py              # crea/valida el índice serverless
├── ingest.py                   # CLI de ingesta
├── evaluate.py                 # CLI de evaluación
├── main.py                     # demo del top-5
├── golden_set.json             # benchmark de 5 preguntas
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## Requisitos

- **Python 3.11–3.13** (probado con **3.13.18**).
- Cuenta y API key de **Pinecone** (el tier gratuito alcanza).
- API key de **OpenAI** para los embeddings.
- Conexión a internet para indexar y consultar.

> **¿Por qué no Python 3.14?** LangChain 0.3 —la versión que todavía expone
> `EnsembleRetriever`, requerido por la consigna— falla al importarse en
> Python 3.14 por una incompatibilidad entre Pydantic y las anotaciones de
> tipos de esa versión. LangChain 1.x ya no incluye `EnsembleRetriever`.
> Por eso el proyecto se ejecuta con Python 3.13, donde el stack funciona
> estable.

Si tu máquina solo tiene 3.14/3.15, podés instalar 3.13 con `uv` o Homebrew:

```bash
# Opción A: uv (rápido, sin tocar el Python del sistema)
pip install uv
uv python install 3.13
uv venv --python 3.13 .venv

# Opción B: Homebrew
brew install python@3.13
python3.13 -m venv .venv
```

## Instalación

```bash
cd Pre-entrega-4
source .venv/bin/activate

pip install -r requirements.txt
```

Para regenerar el dataset desde readthedocs (opcional):

```bash
pip install -r requirements-dev.txt
python scripts/build_dataset.py
```

## Configuración

Copiá el archivo de ejemplo y completá las claves reales:

```bash
cp .env.example .env
```

```dotenv
OPENAI_API_KEY=sk-...
PINECONE_API_KEY=pc-...
INDEX_NAME=curso-ai-rag
PINECONE_CLOUD=aws
PINECONE_REGION=us-east-1
PINECONE_NAMESPACE=docs
EMBEDDING_MODEL=text-embedding-3-small
EMBEDDING_DIMENSION=1536
CHUNK_SIZE_TOKENS=600
CHUNK_OVERLAP_TOKENS=80
TOP_K=5
BM25_WEIGHT=0.4
SEMANTIC_WEIGHT=0.6
```

`.env` está en `.gitignore`: las claves nunca se suben al repositorio. Si falta
una clave o todavía tiene el valor de ejemplo, el sistema falla al inicio con
un mensaje claro.

## Uso

### 1. Crear el índice

```bash
python setup_index.py
```

- Crea el índice Serverless si no existe (`dimension=1536`, `metric=cosine`).
- Si ya existe, valida dimensión y métrica. Si no coinciden, falla para evitar
  el clásico error de *dimension mismatch*.
- `--check` solo muestra el estado. `--recreate` borra y recrea (destructivo).

### 2. Ingestar documentos

```bash
python ingest.py             # upsert idempotente
python ingest.py --dry-run   # carga + chunking, sin tocar Pinecone
python ingest.py --reindex   # vacía el namespace y reconstruye
```

El ID de cada vector es el `chunk_id` determinístico (SHA-256), así que volver
a ejecutar la ingesta actualiza los mismos vectores en lugar de duplicarlos.
Los chunks se suben en lotes de 100 al namespace configurado.

### 3. Probar el recuperador

```bash
python main.py
python main.py "¿Cómo declaro una dependencia con Depends?"
```

Muestra el top-5 con `doc_id`, categoría, índice de chunk, score semántico y un
extracto del texto.

### 4. Evaluar

```bash
python evaluate.py
python evaluate.py --k 10
python evaluate.py --json
```

Resultados obtenidos contra el índice real (`aws/us-east-1`, 173 documentos):

```text
====================================================================================================
Evaluación del recuperador híbrido — k=5
Preguntas: 5
====================================================================================================
q1   ¿Cómo se valida que un parámetro de path …  R@5=1.00  P@5=0.20  hit=sí
     esperado: tutorial/parametros-de-path/validacion-de-datos.md
     top-5: tutorial/parametros-de-path/documentacion.md |
            tutorial/parametros-de-path/parametros-de-path-conteniendo-paths.md | ...

q2   ¿Cómo se define un modelo Pydantic para e…  R@5=1.00  P@5=0.20  hit=sí
     esperado: tutorial/cuerpo-de-la-peticion/crea-tu-modelo-de-datos.md
     top-5: tutorial/modelos-anidados/modelos-anidados.md |
            tutorial/cuerpo-de-la-peticion/crea-tu-modelo-de-datos.md | ...

q3   ¿Cómo se declara una función como depende…  R@5=1.00  P@5=0.20  hit=sí
     esperado: dependencias/dependencias/primeros-pasos.md

q4   ¿Cómo se crea y valida un token JWT para …  R@5=1.00  P@5=0.20  hit=sí
     esperado: seguridad/oauth2-jwt/manejo-de-tokens-jwt.md

q5   ¿Cómo se crea una sesión de base de datos…  R@5=1.00  P@5=0.40  hit=sí
     esperado: bases-de-datos/bases-de-datos-sql/crear-la-app-con-un-solo-modelo.md

----------------------------------------------------------------------------------------------------
Recall@5 promedio:    1.0000
Precision@5 promedio: 0.2400
Hit rate:             1.0000 (5/5)
----------------------------------------------------------------------------------------------------
```

**Lectura de los resultados:** el recuperador encuentra el documento correcto
en el top-5 en las 5 preguntas (Recall@5 = 1.0). Precision@5 se mide por chunk
y con relevancia estricta (solo cuenta el documento esperado). Como el corpus
tiene 173 documentos y varias secciones del mismo tema (por ejemplo, 11
secciones sobre parámetros de path), el top-5 suele traer fragmentos de
secciones hermanas que también son útiles. El reporte completo queda en
`evaluation_report.json` con `--json`.

### 5. Tests

```bash
python -m unittest discover -s tests -t . -v
```

Los tests no consumen APIs: validan loaders, chunking, IDs determinísticos,
límite de metadata y las fórmulas de Recall/Precision.

## Decisiones de diseño

### Chunking

- `RecursiveCharacterTextSplitter.from_tiktoken_encoder` mide en **tokens**,
  no en caracteres.
- **600 tokens** con **80 de overlap**: dentro del rango 500–800 recomendado
  por la consigna.
- Separadores Markdown primero (`##`, párrafos), luego oraciones y palabras.
- Cada documento del corpus ya viene dividido por tema, así que la mayoría
  produce un chunk y los textos largos se dividen sin perder contexto.

### Metadata

Cada vector guarda:

| Campo | Uso |
|---|---|
| `text` | Texto original del chunk. Evita otra base de datos en la consulta. |
| `source` | Ruta relativa del archivo. |
| `doc_id` | Identificador estable que referencia el Golden Set. |
| `category` | `tutorial`, `dependencias`, `seguridad`, `bases-de-datos`, `avanzado`. |
| `page` | Página del PDF (solo PDFs). |
| `chunk_index` | Posición del chunk dentro de su documento. |
| `chunk_id` | ID determinístico; también es el ID del vector en Pinecone. |

Pinecone limita la metadata a 40 KB por vector. El pipeline valida el tamaño
antes de subir y falla con un mensaje claro si un chunk lo supera.

### Namespace

Todos los vectores viven en el namespace `docs` (configurable). Esto evita
mezclar corpus de distintos tipos o inquilinos y mantiene las consultas
acotadas. `--reindex` vacía únicamente ese namespace.

### Recuperador híbrido

- **BM25** captura términos exactos, nombres propios y API como `Depends`,
  `BaseModel`, `SQLModel` o `OAuth2PasswordBearer`.
- **Pinecone** captura paráfrasis y similitud semántica.
- `EnsembleRetriever` fusiona ambos rankings con Reciprocal Rank Fusion y
  pesos **0.4 léxico / 0.6 semántico**.
- Cada motor recupera 10 candidatos y el resultado final se recorta a los 5
  primeros, sin duplicados por `chunk_id`.
- El preprocesamiento de BM25 pasa a minúsculas, quita acentos y conserva
  guiones bajos.

### Métricas

- **Recall@5**: fracción de documentos relevantes que aparecen en el top-5.
  Con un documento esperado, es 1.0 si aparece y 0.0 si no.
- **Precision@5**: proporción de los 5 chunks recuperados que provienen de
  documentos relevantes (denominador fijo `k=5`).
- **Hit rate**: porcentaje de preguntas cuyo `documento_id_esperado` está en
  el top-5.

El Golden Set está en `golden_set.json` y cada entrada declara el
`documento_id_esperado` y, opcionalmente, `documentos_relevantes`.

## Dataset

- Fuente: documentación oficial de **FastAPI en español** (MIT).
- 173 documentos en Markdown, agrupados en 5 categorías: `tutorial`,
  `dependencias`, `seguridad`, `bases-de-datos` y `avanzado`.
- `scripts/build_dataset.py` regenera el corpus desde
  <https://fastapi.tiangolo.com/es/>.
- `data/_sources.json` conserva la URL de origen de cada documento y la
  licencia. El prefijo `_` hace que la ingesta lo ignore.

## Solución de problemas

| Síntoma | Causa / solución |
|---|---|
| `Falta PINECONE_API_KEY...` | Completá `.env` a partir de `.env.example`. |
| `El índice ... tiene dimensión 512...` | El índice existente no coincide con el modelo. Usá otro `INDEX_NAME` o `python setup_index.py --recreate`. |
| `El namespace 'docs' está vacío` | Ejecutá `python ingest.py` antes de consultar. |
| El índice tarda en reflejar vectores | Pinecone Serverless tiene consistencia eventual; la ingesta espera automáticamente hasta 90 s. |
| Resultados incompletos tras cambiar documentos | Ejecutá `python ingest.py --reindex`. |

## Costos

- **Pinecone Serverless**: el tier gratuito alcanza para 309 vectores.
- **OpenAI embeddings**: 309 chunks (~105k tokens) con
  `text-embedding-3-small` cuestan menos de un centavo de dólar.
- La evaluación y la demo no usan un LLM de generación: solo embeddings de
  consulta.

## Autor

Facundo Rainaudi — Curso AI Engineering.
