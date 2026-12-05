"""Pruebas de humo y pruebas unitarias del sistema RAG.

Se ejecutan con:

    python test_rag.py

No usamos pytest para mantener el proyecto simple: usamos assert de Python.
Si una condición no se cumple, el script falla con un mensaje claro.

Incluye:
- Pruebas unitarias de validación de fuentes y del manifiesto de ingesta.
- Pruebas reales contra OpenAI: pregunta respondible y pregunta trampa.
"""

import asyncio
import tempfile
import unicodedata
from pathlib import Path

from langchain_core.documents import Document

from src.config import DATA_DIR
from src.ingest import (
    MANIFEST_PATH,
    build_manifest,
    collection_count,
    diff_manifests,
    get_chroma_client,
    get_reindex_reason,
    ingest_documents,
)
from src.rag import build_sources, get_rag_response


def normalizar(texto: str) -> str:
    """Pasa a minúsculas y quita acentos para comparar frases.

    Ejemplo: "No lo sé." -> "no lo se."
    """
    texto = texto.lower()
    return "".join(
        caracter
        for caracter in unicodedata.normalize("NFKD", texto)
        if not unicodedata.combining(caracter)
    )


def test_validacion_de_fuentes() -> None:
    """El LLM puede citar números inválidos o repetidos; debemos filtrarlos."""
    docs = [
        Document(
            page_content="Contenido del documento A",
            metadata={"source": "a.md", "chunk_index": 10},
        ),
        Document(
            page_content="Contenido del documento B",
            metadata={"source": "b.md", "chunk_index": 11},
        ),
    ]

    # 1 y 2 son válidos; 99 y 0 están fuera de rango; 1 está repetido.
    fuentes, invalidos = build_sources(docs, [1, 99, 1, 2, 0])

    print("\n[PRUEBA UNITARIA] Validación de fuentes")
    print("Fuentes válidas:", [(f.archivo, f.chunk_index) for f in fuentes])
    print("Números inválidos:", invalidos)

    assert [f.chunk_index for f in fuentes] == [10, 11], (
        "Las fuentes válidas no coinciden con los documentos esperados."
    )
    assert invalidos == [0, 99], (
        "Los números fuera de rango no se detectaron correctamente."
    )


def test_manifest_detecta_cambios() -> None:
    """El manifiesto debe cambiar si se modifica o agrega un archivo."""
    with tempfile.TemporaryDirectory() as temp_dir:
        data_dir = Path(temp_dir)
        archivo = data_dir / "doc.md"
        archivo.write_text("contenido A", encoding="utf-8")

        manifest_inicial = build_manifest(data_dir)

        # Modificamos el contenido: el hash debe cambiar.
        archivo.write_text("contenido B", encoding="utf-8")
        manifest_modificado = build_manifest(data_dir)

        print("\n[PRUEBA UNITARIA] Detección de cambios en documentos")
        print(
            "Hash inicial:",
            manifest_inicial["files"]["doc.md"]["sha256"][:12],
        )
        print(
            "Hash modificado:",
            manifest_modificado["files"]["doc.md"]["sha256"][:12],
        )

        assert manifest_inicial["files"] != manifest_modificado["files"], (
            "El manifiesto no detectó el cambio de contenido."
        )
        assert (
            manifest_inicial["corpus_hash"]
            != manifest_modificado["corpus_hash"]
        ), "El hash global no cambió después de modificar un documento."

        added, modified, deleted = diff_manifests(
            manifest_inicial,
            manifest_modificado,
        )
        assert added == [], "No debería haber archivos agregados."
        assert modified == ["doc.md"], "No se detectó el archivo modificado."
        assert deleted == [], "No debería haber archivos eliminados."

        # Agregamos un archivo nuevo: debe aparecer en el manifiesto.
        (data_dir / "nuevo.md").write_text("contenido nuevo", encoding="utf-8")
        manifest_con_nuevo = build_manifest(data_dir)

        assert set(manifest_con_nuevo["files"]) == {"doc.md", "nuevo.md"}, (
            "El manifiesto no detectó el archivo agregado."
        )

        added, modified, deleted = diff_manifests(
            manifest_modificado,
            manifest_con_nuevo,
        )
        assert added == ["nuevo.md"], "No se detectó el archivo agregado."
        assert modified == [], "No debería haber archivos modificados."
        assert deleted == [], "No debería haber archivos eliminados."


def test_reindex_reason() -> None:
    """La decisión de reindexar debe explicar el motivo correcto."""
    manifest = build_manifest(DATA_DIR)

    print("\n[PRUEBA UNITARIA] Motivos de reindexación")

    assert get_reindex_reason(manifest, manifest, 12, False) is None, (
        "No debería reindexar si todo coincide."
    )
    assert (
        get_reindex_reason(manifest, manifest, 12, True)
        == "reindexación manual"
    ), "No se detectó la reindexación manual."
    assert (
        get_reindex_reason(manifest, manifest, 0, False)
        == "base vectorial vacía"
    ), "No se detectó la base vacía."
    assert (
        get_reindex_reason(manifest, None, 12, False)
        == "no hay manifiesto de ingesta"
    ), "No se detectó la ausencia de manifiesto."

    print("Motivos verificados correctamente.")


async def test_pregunta_respondible() -> None:
    """La respuesta debe estar en 03_reembolsos.md y citar solo lo usado."""
    pregunta = "¿Hasta cuándo puedo solicitar un reembolso total?"
    respuesta = await get_rag_response(pregunta)

    print("\n[PRUEBA 1] Pregunta respondible")
    print("Pregunta:", pregunta)
    print("Respuesta:", respuesta.respuesta)
    print("Encontrado:", respuesta.encontrado)
    print("Fuentes:", [fuente.archivo for fuente in respuesta.fuentes])
    print(
        "Chunks citados:",
        [fuente.chunk_index for fuente in respuesta.fuentes],
    )

    assert respuesta.encontrado is True, (
        "El modelo no encontró una respuesta que sí existe en los documentos."
    )

    respuesta_normalizada = normalizar(respuesta.respuesta)

    assert "30" in respuesta.respuesta or "treinta" in respuesta_normalizada, (
        "La respuesta no menciona el plazo de 30 días."
    )

    assert respuesta.fuentes, (
        "La respuesta debe incluir al menos una fuente."
    )

    assert any(
        "03_reembolsos" in fuente.archivo for fuente in respuesta.fuentes
    ), "La fuente esperada (03_reembolsos.md) no aparece."

    chunks_citados = [fuente.chunk_index for fuente in respuesta.fuentes]

    assert len(chunks_citados) == len(set(chunks_citados)), (
        "Las fuentes tienen chunks duplicados; deberían estar deduplicadas."
    )


async def test_pregunta_trampa() -> None:
    """La base no habla de motores de base de datos: debe responder 'No lo sé.'"""
    pregunta = "¿Qué motor de base de datos usa PagoNube internamente?"
    respuesta = await get_rag_response(pregunta)

    print("\n[PRUEBA 2] Pregunta trampa")
    print("Pregunta:", pregunta)
    print("Respuesta:", respuesta.respuesta)
    print("Encontrado:", respuesta.encontrado)
    print("Fuentes:", [fuente.archivo for fuente in respuesta.fuentes])

    assert respuesta.encontrado is False, (
        "El modelo afirmó haber encontrado algo que no está en los documentos."
    )

    respuesta_normalizada = normalizar(respuesta.respuesta)

    # Aceptamos algunas variantes naturales de la negativa.
    frases_negativas = (
        "no lo se",
        "no tengo acceso",
        "no esta en el contexto",
        "no se menciona",
    )

    assert any(
        frase in respuesta_normalizada for frase in frases_negativas
    ), "El modelo no indicó que no tiene la información."

    # Verificamos que no haya alucinado un motor de base de datos.
    motores = ("postgres", "mysql", "mongo", "sqlite", "oracle", "sql server")

    for motor in motores:
        assert motor not in respuesta_normalizada, (
            f"El modelo alucinó el motor de base de datos: {motor}"
        )

    assert respuesta.fuentes == [], (
        "Una respuesta 'No lo sé.' no debe citar fuentes."
    )


def test_persistencia() -> None:
    """La segunda ingesta debe reutilizar la base y no duplicar fragmentos."""
    client = get_chroma_client()
    count_antes = collection_count(client)

    # Si ya hay datos y no cambiaron los documentos, debe omitir la indexación.
    ingest_documents()

    count_despues = collection_count(client)

    print("\n[PRUEBA 3] Persistencia")
    print("Fragmentos antes:", count_antes)
    print("Fragmentos después:", count_despues)
    print("Manifiesto existe:", MANIFEST_PATH.is_file())

    assert count_antes == count_despues, (
        "La ingesta duplicó documentos en la base."
    )
    assert MANIFEST_PATH.is_file(), (
        "No se creó el manifiesto de ingesta."
    )


async def main() -> None:
    """Ejecuta las pruebas unitarias y las pruebas reales en orden."""
    # Nos aseguramos de que la base exista antes de consultar.
    # Si ya existe y no hubo cambios, ingest_documents() no reindexa.
    ingest_documents()

    # Pruebas que no consumen API.
    test_validacion_de_fuentes()
    test_manifest_detecta_cambios()
    test_reindex_reason()

    # Pruebas reales contra el LLM.
    await test_pregunta_respondible()
    await test_pregunta_trampa()
    test_persistencia()

    print("\n✅ Todas las pruebas pasaron.")


if __name__ == "__main__":
    asyncio.run(main())
