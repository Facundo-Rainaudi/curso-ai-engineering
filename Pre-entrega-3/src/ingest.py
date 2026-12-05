"""Ingesta de documentos: carga, chunking y persistencia en ChromaDB.

Flujo general:

    data/*.md|*.txt
          |
          v
    Document(page_content, metadata)
          |
          v
    chunks de 500 tokens (50 de overlap)
          |
          v
    ./vectorstore (Chroma persistente)

Además de la base vectorial, se guarda un manifiesto
(``vectorstore/ingest_manifest.json``) con el hash SHA-256 de cada documento
y la configuración de ingesta. Si los documentos o la configuración cambian,
la próxima ejecución lo detecta y reindexa automáticamente.

El script es idempotente: si nada cambió, no vuelve a calcular embeddings.
Si querés forzar la reconstrucción, usá --reindex.
"""

import argparse
import hashlib
import json
import logging
from pathlib import Path

import chromadb
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from src.config import (
    COLLECTION_NAME,
    DATA_DIR,
    EMBEDDING_MODEL,
    VECTORSTORE_DIR,
    get_embeddings,
)

logger = logging.getLogger(__name__)

# Extensiones que aceptamos como documentos de entrada.
SUPPORTED_EXTENSIONS = {".md", ".txt"}

# La consigna pide mínimo 500 tokens con 50 de overlap.
# Estos valores se miden en TOKENS porque usamos from_tiktoken_encoder.
CHUNK_SIZE_TOKENS = 500
CHUNK_OVERLAP_TOKENS = 50

# Versión del formato del manifiesto. Si cambia el formato, se reindexa.
MANIFEST_VERSION = 1

# El manifiesto vive junto a la base vectorial, porque describe su contenido.
MANIFEST_PATH = VECTORSTORE_DIR / "ingest_manifest.json"


def load_documents(data_dir: Path = DATA_DIR) -> list[Document]:
    """Lee los archivos .md/.txt de data/ y los convierte en Documents.

    Un Document de LangChain tiene dos partes:
    - page_content: el texto del documento.
    - metadata: un diccionario con información extra. Acá guardamos el nombre
      del archivo para poder citarlo después como fuente.
    """
    if not data_dir.is_dir():
        raise FileNotFoundError(
            f"No existe la carpeta de documentos: {data_dir}. "
            "Creala y agregá archivos .md o .txt."
        )

    documents: list[Document] = []

    # rglob("*") recorre la carpeta y sus subcarpetas.
    # sorted() garantiza un orden estable entre ejecuciones.
    for path in sorted(data_dir.rglob("*")):
        if not path.is_file():
            continue

        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue

        # encoding="utf-8" evita problemas con tildes y eñes.
        content = path.read_text(encoding="utf-8").strip()

        if not content:
            logger.warning("Se omite %s porque está vacío.", path.name)
            continue

        # Guardamos la ruta relativa (ej. "03_reembolsos.md") para que la
        # cita sea corta y legible en la respuesta final.
        source = str(path.relative_to(data_dir))

        documents.append(
            Document(
                page_content=content,
                metadata={"source": source},
            )
        )
        logger.info("Documento cargado: %s", source)

    if not documents:
        raise ValueError(
            f"No se encontraron archivos .md o .txt con contenido en {data_dir}."
        )

    return documents


def split_documents(documents: list[Document]) -> list[Document]:
    """Divide los documentos en chunks que preservan contexto semántico.

    RecursiveCharacterTextSplitter intenta cortar primero por separadores
    "grandes" (secciones Markdown, párrafos) y solo si no alcanza baja a
    oraciones, palabras o caracteres. Así evita cortar una idea al medio.

    from_tiktoken_encoder hace que chunk_size y chunk_overlap se midan en
    TOKENS, no en caracteres. Es lo que exige la consigna.
    """
    splitter = RecursiveCharacterTextSplitter.from_tiktoken_encoder(
        # cl100k_base es el tokenizador que usan los modelos de OpenAI.
        # tiktoken funciona offline: no consume API.
        encoding_name="cl100k_base",
        chunk_size=CHUNK_SIZE_TOKENS,
        chunk_overlap=CHUNK_OVERLAP_TOKENS,
        # El orden importa: de la unidad más grande a la más chica.
        separators=[
            "\n## ",   # secciones Markdown
            "\n### ",  # subsecciones
            "\n\n",    # párrafos
            "\n",      # líneas
            ". ",      # oraciones
            " ",       # palabras
            "",        # último recurso: caracteres
        ],
        # Agrega metadata["start_index"] con la posición del chunk.
        add_start_index=True,
    )

    chunks = splitter.split_documents(documents)

    # Numeramos los chunks para poder referenciarlos en la respuesta final.
    for index, chunk in enumerate(chunks):
        chunk.metadata["chunk_index"] = index

    logger.info(
        "Chunking completado: %s documentos -> %s fragmentos.",
        len(documents),
        len(chunks),
    )

    return chunks


def build_manifest(data_dir: Path = DATA_DIR) -> dict:
    """Construye un manifiesto con la huella de cada documento.

    El manifiesto permite responder una pregunta clave:
    "¿los documentos que están en disco son los mismos que se indexaron?".

    Para cada archivo guardamos:
    - sha256: hash del contenido. Cambia si cambia una sola letra.
    - size: tamaño en bytes (dato informativo).

    También guardamos la configuración de ingesta. Si cambia el modelo de
    embeddings o el tamaño de chunk, hay que reindexar porque los vectores
    viejos ya no serían compatibles.
    """
    if not data_dir.is_dir():
        raise FileNotFoundError(
            f"No existe la carpeta de documentos: {data_dir}. "
            "Creala y agregá archivos .md o .txt."
        )

    files: dict[str, dict] = {}

    for path in sorted(data_dir.rglob("*")):
        if not path.is_file():
            continue

        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue

        content = path.read_bytes()

        # Ignoramos archivos vacíos o con solo espacios, igual que
        # load_documents(). Así el manifiesto refleja lo que realmente
        # se indexa.
        if not content.strip():
            continue

        source = str(path.relative_to(data_dir))
        files[source] = {
            "sha256": hashlib.sha256(content).hexdigest(),
            "size": len(content),
        }

    # Hash global del conjunto de archivos. Sirve para comparar el corpus
    # completo de un vistazo y para mostrar un identificador estable.
    corpus_hash = hashlib.sha256(
        "\n".join(
            f"{name}:{info['sha256']}"
            for name, info in sorted(files.items())
        ).encode("utf-8")
    ).hexdigest()

    return {
        "version": MANIFEST_VERSION,
        "config": {
            "embedding_model": EMBEDDING_MODEL,
            "chunk_size": CHUNK_SIZE_TOKENS,
            "chunk_overlap": CHUNK_OVERLAP_TOKENS,
            "collection_name": COLLECTION_NAME,
        },
        "files": files,
        "corpus_hash": corpus_hash,
    }


def load_manifest(path: Path = MANIFEST_PATH) -> dict | None:
    """Carga el manifiesto guardado, o None si no existe o está corrupto."""
    if not path.is_file():
        return None

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("No se pudo leer el manifiesto %s: %s", path, exc)
        return None

    # Un manifiesto válido siempre es un objeto JSON. Si alguien lo editó a
    # mano y dejó una lista o un string, lo tratamos como inválido para
    # forzar una reindexación segura.
    if not isinstance(data, dict):
        logger.warning("El manifiesto %s no tiene el formato esperado.", path)
        return None

    return data


def save_manifest(manifest: dict, path: Path = MANIFEST_PATH) -> None:
    """Guarda el manifiesto de forma atómica.

    Escribimos primero en un archivo temporal y después lo renombramos.
    Así evitamos dejar un JSON incompleto si el proceso se corta a la mitad.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(".tmp")

    temp_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False),
        encoding="utf-8",
    )
    temp_path.replace(path)


def diff_manifests(
    stored: dict | None,
    current: dict,
) -> tuple[list[str], list[str], list[str]]:
    """Devuelve los archivos agregados, modificados y eliminados.

    Se usa solo para logging: la decisión de reindexar se toma comparando
    los manifiestos completos.
    """
    old_files = stored.get("files", {}) if stored else {}
    new_files = current.get("files", {})

    # Protegemos el logging contra un manifiesto editado a mano.
    if not isinstance(old_files, dict):
        old_files = {}
    if not isinstance(new_files, dict):
        new_files = {}

    added = sorted(set(new_files) - set(old_files))
    deleted = sorted(set(old_files) - set(new_files))
    modified = sorted(
        name
        for name in set(old_files) & set(new_files)
        if old_files[name].get("sha256") != new_files[name].get("sha256")
    )

    return added, modified, deleted


def get_reindex_reason(
    current: dict,
    stored: dict | None,
    count: int,
    reindex: bool,
) -> str | None:
    """Explica por qué hay que reindexar, o None si la base está al día.

    El orden importa: primero los casos más básicos (forzar, base vacía,
    sin manifiesto) y después las comparaciones de configuración y archivos.
    """
    if reindex:
        return "reindexación manual"

    if count == 0:
        return "base vectorial vacía"

    if stored is None:
        return "no hay manifiesto de ingesta"

    if current.get("version") != stored.get("version"):
        return "cambió la versión del manifiesto"

    if current.get("config") != stored.get("config"):
        return "cambió la configuración de ingesta"

    if current.get("files") != stored.get("files"):
        return "cambiaron los documentos"

    return None


def get_chroma_client() -> chromadb.PersistentClient:
    """Crea el cliente persistente de Chroma apuntando a ./vectorstore.

    PersistentClient guarda la base en disco, no en memoria. Si la carpeta
    no existe, la crea.
    """
    VECTORSTORE_DIR.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(VECTORSTORE_DIR))


def get_vectorstore(client: chromadb.PersistentClient | None = None) -> Chroma:
    """Devuelve el vector store de LangChain conectado a la colección.

    Le pasamos la MISMA función de embeddings que se usa en la ingesta.
    Así indexación y consulta trabajan en el mismo espacio vectorial.
    """
    client = client or get_chroma_client()

    return Chroma(
        client=client,
        collection_name=COLLECTION_NAME,
        embedding_function=get_embeddings(),
    )


def collection_count(client: chromadb.PersistentClient) -> int:
    """Cuenta cuántos fragmentos hay en la colección (0 si no existe)."""
    collection = client.get_or_create_collection(COLLECTION_NAME)
    return collection.count()


def ingest_documents(reindex: bool = False) -> Chroma:
    """Carga los documentos y los persiste en Chroma si hace falta.

    La decisión se toma comparando el manifiesto actual contra el guardado:
    - Si no hay cambios, no hace nada.
    - Si cambiaron los documentos, la configuración o se pidió --reindex,
      reconstruye la colección y actualiza el manifiesto.
    """
    # Calculamos el manifiesto ANTES de tocar la base. Si data/ no existe
    # o no tiene documentos, fallamos sin borrar la colección existente.
    current_manifest = build_manifest()

    client = get_chroma_client()
    current_count = collection_count(client)
    stored_manifest = load_manifest()

    reason = get_reindex_reason(
        current=current_manifest,
        stored=stored_manifest,
        count=current_count,
        reindex=reindex,
    )

    # Caso feliz: la base existe, el manifiesto coincide y no se pidió reindexar.
    if reason is None:
        logger.info(
            "La colección '%s' ya contiene %s fragmentos y los documentos "
            "no cambiaron. Se omite la ingesta.",
            COLLECTION_NAME,
            current_count,
        )
        return get_vectorstore(client)

    logger.info("Se requiere reindexar: %s", reason)

    added, modified, deleted = diff_manifests(stored_manifest, current_manifest)
    if added or modified or deleted:
        logger.info(
            "Cambios detectados: %s agregados, %s modificados, %s eliminados.",
            len(added),
            len(modified),
            len(deleted),
        )

    # Cargamos y dividimos antes de borrar la colección. Si la lectura o el
    # chunking fallan, la base anterior queda intacta.
    documents = load_documents()
    chunks = split_documents(documents)

    if current_count > 0:
        logger.info("Se elimina la colección anterior para reconstruirla.")
        client.delete_collection(COLLECTION_NAME)

    # from_documents calcula el embedding de cada chunk y los guarda.
    # Al usar el cliente persistente, los datos quedan en disco.
    vectorstore = Chroma.from_documents(
        documents=chunks,
        embedding=get_embeddings(),
        client=client,
        collection_name=COLLECTION_NAME,
    )

    # Guardamos el manifiesto SOLO después de que la indexación terminó bien.
    # Si algo falla antes, el próximo intento vuelve a detectar el cambio.
    save_manifest(current_manifest)

    logger.info(
        "Ingesta finalizada. Fragmentos persistidos: %s",
        collection_count(client),
    )

    return vectorstore


def main() -> None:
    """Punto de entrada para ejecutar la ingesta desde la terminal.

    Uso:
        python -m src.ingest
        python -m src.ingest --check
        python -m src.ingest --reindex
    """
    parser = argparse.ArgumentParser(
        description="Carga los documentos de data/ en ChromaDB."
    )
    parser.add_argument(
        "--reindex",
        action="store_true",
        help="Borra la colección existente y vuelve a indexar todo.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Solo informa si hace falta reindexar, sin calcular embeddings.",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

    if args.check:
        current_manifest = build_manifest()
        stored_manifest = load_manifest()
        client = get_chroma_client()
        current_count = collection_count(client)

        reason = get_reindex_reason(
            current=current_manifest,
            stored=stored_manifest,
            count=current_count,
            reindex=False,
        )

        if reason is None:
            logger.info(
                "La base está actualizada. Fragmentos: %s",
                current_count,
            )
        else:
            logger.info("Hace falta reindexar: %s", reason)
            added, modified, deleted = diff_manifests(
                stored_manifest,
                current_manifest,
            )
            if added or modified or deleted:
                logger.info(
                    "Cambios detectados: %s agregados, %s modificados, "
                    "%s eliminados.",
                    len(added),
                    len(modified),
                    len(deleted),
                )
        return

    ingest_documents(reindex=args.reindex)


if __name__ == "__main__":
    main()
