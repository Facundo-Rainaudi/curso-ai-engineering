"""Carga de documentos técnicos: Markdown, texto, JSON y PDF.

Todos los formatos se normalizan a ``langchain_core.documents.Document`` con
una metadata común:

    source    ruta relativa dentro de data/
    doc_id    identificador estable usado por el Golden Set
    category  primera carpeta de data/ (tutorial, dependencias, ...)
    page      número de página (solo PDFs)

Los archivos ocultos y los que empiezan con "_" se ignoran. Así podemos
guardar ``data/_sources.json`` con la atribución del dataset sin que se
indexe como si fuera documentación.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from langchain_core.documents import Document
from pypdf import PdfReader

from src.config import DATA_DIR

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".md", ".markdown", ".txt", ".json", ".pdf"}

# Claves que usamos para detectar el texto en un JSON de entrada.
_TEXT_KEYS = ("text", "content", "page_content", "texto", "contenido")


def _base_metadata(path: Path, data_dir: Path) -> dict[str, Any]:
    """Metadata común a todos los formatos."""
    relative = path.relative_to(data_dir).as_posix()
    parts = Path(relative).parts
    category = parts[0] if len(parts) > 1 else "general"

    return {
        "source": relative,
        "doc_id": relative,
        "category": category,
    }


def _is_supported(path: Path, data_dir: Path) -> bool:
    if not path.is_file():
        return False
    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        return False

    # Ignora archivos ocultos y metadatos propios (ej. _sources.json).
    relative = path.relative_to(data_dir)
    if any(part.startswith((".", "_")) for part in relative.parts):
        return False

    return True


def load_text_file(path: Path, data_dir: Path) -> list[Document]:
    """Carga un .md/.markdown/.txt como un único Document."""
    content = path.read_text(encoding="utf-8").strip()
    if not content:
        logger.warning("Se omite %s porque está vacío.", path.name)
        return []

    return [Document(page_content=content, metadata=_base_metadata(path, data_dir))]


def _scalar_metadata(value: Any) -> bool:
    """Pinecone acepta strings, números, booleanos y listas de strings."""
    if isinstance(value, (str, int, float, bool)):
        return True
    if isinstance(value, list):
        return all(isinstance(item, str) for item in value)
    return False


def load_json_file(path: Path, data_dir: Path) -> list[Document]:
    """Carga un JSON con uno o varios documentos.

    Formatos aceptados:

    - ``["texto 1", "texto 2"]``
    - ``[{"text": "...", "titulo": "..."}, ...]``
    - ``{"documents": [{"content": "..."}]}``

    Cada elemento se convierte en un Document independiente con
    ``doc_id = "<archivo>#<índice>"`` para poder referenciarlo en el Golden Set.
    """
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        logger.warning("Se omite %s porque está vacío.", path.name)
        return []

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        logger.warning("Se omite %s: JSON inválido (%s).", path.name, exc)
        return []

    if isinstance(data, dict) and isinstance(data.get("documents"), list):
        items = data["documents"]
    elif isinstance(data, list):
        items = data
    else:
        items = [data]

    base = _base_metadata(path, data_dir)
    documents: list[Document] = []

    for index, item in enumerate(items):
        extra: dict[str, Any] = {}

        if isinstance(item, str):
            text = item
        elif isinstance(item, dict):
            text = ""
            for key in _TEXT_KEYS:
                value = item.get(key)
                if isinstance(value, str) and value.strip():
                    text = value
                    break

            extra = {
                key: value
                for key, value in item.items()
                if key not in _TEXT_KEYS and _scalar_metadata(value)
            }
        else:
            logger.warning(
                "Se omite el elemento %s de %s: formato no soportado.",
                index,
                path.name,
            )
            continue

        text = text.strip()
        if not text:
            logger.warning(
                "Se omite el elemento %s de %s porque no tiene texto.",
                index,
                path.name,
            )
            continue

        metadata = {**base, **extra}
        metadata["doc_id"] = f"{base['doc_id']}#{index}"
        metadata["json_index"] = index

        documents.append(Document(page_content=text, metadata=metadata))

    return documents


def load_pdf_file(path: Path, data_dir: Path) -> list[Document]:
    """Carga un PDF y crea un Document por página con texto.

    Guardar la página en la metadata permite citar "archivo, página N" sin
    consultar otra base de datos.
    """
    try:
        reader = PdfReader(str(path))
    except Exception as exc:  # pypdf lanza varios tipos de error
        logger.warning("Se omite %s: no se pudo abrir el PDF (%s).", path.name, exc)
        return []

    base = _base_metadata(path, data_dir)
    documents: list[Document] = []

    for page_number, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if not text:
            continue

        documents.append(
            Document(
                page_content=text,
                metadata={**base, "page": page_number},
            )
        )

    if not documents:
        logger.warning("Se omite %s: no se pudo extraer texto.", path.name)

    return documents


def load_documents(data_dir: Path = DATA_DIR) -> list[Document]:
    """Recorre data/ y devuelve todos los documentos soportados."""
    if not data_dir.is_dir():
        raise FileNotFoundError(
            f"No existe la carpeta de documentos: {data_dir}. "
            "Ejecutá scripts/build_dataset.py o agregá archivos."
        )

    documents: list[Document] = []

    # sorted() garantiza un orden estable entre ejecuciones, requisito para
    # que los chunk_id determinísticos no cambien de una corrida a otra.
    for path in sorted(data_dir.rglob("*")):
        if not _is_supported(path, data_dir):
            continue

        suffix = path.suffix.lower()

        if suffix in {".md", ".markdown", ".txt"}:
            loaded = load_text_file(path, data_dir)
        elif suffix == ".json":
            loaded = load_json_file(path, data_dir)
        else:
            loaded = load_pdf_file(path, data_dir)

        documents.extend(loaded)
        if loaded:
            logger.info(
                "Cargado %s (%s documento/s).",
                path.relative_to(data_dir),
                len(loaded),
            )

    if not documents:
        raise ValueError(
            f"No se encontraron documentos con contenido en {data_dir}."
        )

    return documents
