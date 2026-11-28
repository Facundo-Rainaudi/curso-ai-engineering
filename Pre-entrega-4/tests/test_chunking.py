"""Tests unitarios de loaders y chunking (no consumen APIs)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import tiktoken

from src.chunking import (
    MAX_METADATA_BYTES,
    metadata_size_bytes,
    split_documents,
)
from src.loaders import load_documents


LONG_TEXT = (
    "# Documento de prueba\n\n"
    + ("Esta sección explica cómo configurar un cliente HTTP seguro. " * 120)
    + "\n\n"
    + ("Los timeouts y los reintentos deben configurarse explícitamente. " * 120)
)


class TestLoaders(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data = Path(self.temp_dir.name)

        (self.data / "basics").mkdir()
        (self.data / "basics" / "guia.md").write_text(
            LONG_TEXT, encoding="utf-8"
        )

        (self.data / "extra.json").write_text(
            json.dumps(
                [
                    {"text": "Primer documento en JSON", "titulo": "uno"},
                    {"content": "Segundo documento en JSON", "titulo": "dos"},
                ]
            ),
            encoding="utf-8",
        )

        # Estos archivos deben ignorarse.
        (self.data / "_sources.json").write_text("{}", encoding="utf-8")
        (self.data / ".oculto.md").write_text("no indexar", encoding="utf-8")

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_metadata_de_markdown(self) -> None:
        documents = load_documents(self.data)
        markdown = [d for d in documents if d.metadata["source"].endswith(".md")]

        self.assertEqual(len(markdown), 1)
        metadata = markdown[0].metadata
        self.assertEqual(metadata["source"], "basics/guia.md")
        self.assertEqual(metadata["doc_id"], "basics/guia.md")
        self.assertEqual(metadata["category"], "basics")

    def test_json_genera_un_documento_por_elemento(self) -> None:
        documents = load_documents(self.data)
        json_docs = [d for d in documents if d.metadata["source"] == "extra.json"]

        self.assertEqual(len(json_docs), 2)
        self.assertEqual(
            [d.metadata["doc_id"] for d in json_docs],
            ["extra.json#0", "extra.json#1"],
        )
        self.assertEqual(json_docs[0].metadata["titulo"], "uno")

    def test_ignora_archivos_ocultos_y_metadatos(self) -> None:
        documents = load_documents(self.data)
        sources = {d.metadata["source"] for d in documents}

        self.assertNotIn("_sources.json", sources)
        self.assertNotIn(".oculto.md", sources)


class TestChunking(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data = Path(self.temp_dir.name)
        (self.data / "guia.md").write_text(LONG_TEXT, encoding="utf-8")
        self.documents = load_documents(self.data)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_metadata_completa(self) -> None:
        chunks = split_documents(self.documents, chunk_size=120, chunk_overlap=20)

        self.assertGreater(len(chunks), 1)

        for chunk in chunks:
            metadata = chunk.metadata
            self.assertIn("text", metadata)
            self.assertEqual(metadata["text"], chunk.page_content)
            self.assertIn("chunk_id", metadata)
            self.assertEqual(len(metadata["chunk_id"]), 32)
            self.assertIn("chunk_index", metadata)
            self.assertNotIn(None, metadata.values())

    def test_ids_deterministicos(self) -> None:
        first = split_documents(self.documents, chunk_size=120, chunk_overlap=20)
        second = split_documents(self.documents, chunk_size=120, chunk_overlap=20)

        self.assertEqual(
            [c.metadata["chunk_id"] for c in first],
            [c.metadata["chunk_id"] for c in second],
        )

    def test_respeta_chunk_size_en_tokens(self) -> None:
        chunks = split_documents(self.documents)
        encoding = tiktoken.get_encoding("cl100k_base")

        for chunk in chunks:
            self.assertLessEqual(
                len(encoding.encode(chunk.page_content)),
                600,
                "Un chunk superó el límite de 600 tokens.",
            )

    def test_metadata_dentro_del_limite_de_pinecone(self) -> None:
        chunks = split_documents(self.documents)

        for chunk in chunks:
            self.assertLessEqual(
                metadata_size_bytes(chunk.metadata), MAX_METADATA_BYTES
            )


if __name__ == "__main__":
    unittest.main()
