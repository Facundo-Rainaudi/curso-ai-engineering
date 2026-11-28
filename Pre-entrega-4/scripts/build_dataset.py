"""Genera el corpus de la Pre-entrega 4 a partir de la documentación de FastAPI.

El script descarga páginas de la documentación oficial de FastAPI en español
(https://fastapi.tiangolo.com/es/), extrae el contenido principal y lo divide
en un archivo Markdown por sección (h2).

Cada documento del corpus queda con un tema acotado y un ``doc_id`` estable,
que es lo que referencia el Golden Set de evaluación. Al usar la traducción
oficial, todo el texto técnico queda en español.

Los archivos generados se versionan en ``data/`` para que la entrega sea
reproducible y funcione sin conexión. Este script solo hace falta si se
quiere regenerar el corpus.

Uso:
    .venv/bin/python scripts/build_dataset.py

Requiere (solo para regenerar):
    beautifulsoup4
    markdownify
"""

from __future__ import annotations

import json
import re
import unicodedata
import urllib.request
from pathlib import Path

from bs4 import BeautifulSoup
from markdownify import markdownify

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

BASE_URL = "https://fastapi.tiangolo.com"
USER_AGENT = "Mozilla/5.0 (compatible; curso-ai-engineering dataset builder)"

# (categoría, slug de la página, ruta dentro del sitio)
PAGES: list[tuple[str, str, str]] = [
    ("tutorial", "primeros-pasos", "/es/tutorial/first-steps/"),
    ("tutorial", "parametros-de-path", "/es/tutorial/path-params/"),
    ("tutorial", "parametros-de-query", "/es/tutorial/query-params/"),
    ("tutorial", "cuerpo-de-la-peticion", "/es/tutorial/body/"),
    ("tutorial", "modelos-anidados", "/es/tutorial/body-nested-models/"),
    ("tutorial", "archivos", "/es/tutorial/request-files/"),
    ("tutorial", "formularios", "/es/tutorial/request-forms/"),
    ("tutorial", "manejo-de-errores", "/es/tutorial/handling-errors/"),
    ("tutorial", "tareas-en-segundo-plano", "/es/tutorial/background-tasks/"),
    ("tutorial", "aplicaciones-grandes", "/es/tutorial/bigger-applications/"),
    ("tutorial", "pruebas", "/es/tutorial/testing/"),
    ("dependencias", "dependencias", "/es/tutorial/dependencies/"),
    (
        "dependencias",
        "clases-como-dependencias",
        "/es/tutorial/dependencies/classes-as-dependencies/",
    ),
    (
        "dependencias",
        "sub-dependencias",
        "/es/tutorial/dependencies/sub-dependencies/",
    ),
    ("seguridad", "primeros-pasos", "/es/tutorial/security/first-steps/"),
    ("seguridad", "usuario-actual", "/es/tutorial/security/get-current-user/"),
    ("seguridad", "oauth2-simple", "/es/tutorial/security/simple-oauth2/"),
    ("seguridad", "oauth2-jwt", "/es/tutorial/security/oauth2-jwt/"),
    (
        "bases-de-datos",
        "bases-de-datos-sql",
        "/es/tutorial/sql-databases/",
    ),
    ("avanzado", "websockets", "/es/advanced/websockets/"),
    ("avanzado", "middleware", "/es/advanced/middleware/"),
    (
        "avanzado",
        "respuestas-personalizadas",
        "/es/advanced/custom-response/",
    ),
]


def fetch(url: str) -> str:
    """Descarga una página con un User-Agent explícito."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read().decode("utf-8", errors="replace")


def slugify(value: str, max_length: int = 70) -> str:
    """Convierte un título en un nombre de archivo seguro.

    Quita acentos, pasa a minúsculas, reemplaza separadores por guiones y
    recorta títulos largos.
    """
    value = unicodedata.normalize("NFKD", value)
    value = "".join(char for char in value if not unicodedata.combining(char))
    value = value.lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    value = value.strip("-")

    if len(value) > max_length:
        value = value[:max_length].rstrip("-")

    return value or "seccion"


def clean_heading(element) -> str:
    """Devuelve el texto del heading sin el ancla '¶'."""
    for anchor in element.select("a.headerlink"):
        anchor.decompose()
    return element.get_text(" ", strip=True).replace("¶", "").strip()


def section_html(heading) -> str:
    """Arma el HTML de una sección: el h2 y todo hasta el próximo h2."""
    parts = [str(heading)]

    for sibling in heading.next_siblings:
        if getattr(sibling, "name", None) == "h2":
            break
        parts.append(str(sibling))

    return "".join(parts)


def clean_fragment(html: str) -> str:
    """Convierte el HTML de una sección a Markdown limpio."""
    soup = BeautifulSoup(html, "html.parser")

    for element in soup.select(
        "a.headerlink, script, style, nav, button, form, footer, "
        ".md-clipboard, .md-feedback, .md-source-file"
    ):
        element.decompose()

    markdown = markdownify(str(soup), heading_style="ATX").strip()
    markdown = re.sub(r"\[\s*¶\s*\]\([^)]*\)", "", markdown)

    # El título de la sección viene como "## Titulo". Como el archivo es un
    # documento independiente, lo pasamos a "# Titulo".
    markdown = re.sub(r"^##\s+", "# ", markdown, count=1)
    markdown = re.sub(r"\n{3,}", "\n\n", markdown).strip()

    return markdown + "\n"


def build_page(
    category: str,
    page_slug: str,
    path: str,
    sources: list[dict],
) -> int:
    """Descarga una página y guarda un .md por cada sección h2."""
    url = f"{BASE_URL}{path}"
    soup = BeautifulSoup(fetch(url), "html.parser")
    article = soup.find("article")

    if article is None:
        raise RuntimeError(f"No se encontró el artículo principal de {url}")

    h1 = article.find("h1")
    page_title = clean_heading(h1) if h1 is not None else page_slug

    # FastAPI agrega dos <details> promocionales al inicio de cada página
    # (skill para agentes de IA y aviso de traducción). No son documentación.
    for details in article.find_all("details"):
        text = details.get_text(" ", strip=True)
        if "Agentes de programación" in text or "Traducción por IA" in text:
            details.decompose()

    sections: list[tuple[str, str]] = []

    # Contenido previo al primer h2: en algunas páginas (p. ej. Primeros
    # Pasos) es la parte principal del tutorial y no debe perderse.
    if h1 is not None:
        intro_parts: list[str] = []
        for sibling in h1.next_siblings:
            if getattr(sibling, "name", None) == "h2":
                break
            intro_parts.append(str(sibling))

        intro_html = "".join(intro_parts)
        intro_text = BeautifulSoup(intro_html, "html.parser").get_text(
            " ", strip=True
        )

        if len(intro_text) >= 40:
            sections.append(
                (page_title, f"<h2>{page_title}</h2>{intro_html}")
            )

    headings = article.find_all("h2")

    if headings:
        sections.extend(
            (clean_heading(heading), section_html(heading))
            for heading in headings
        )
    elif not sections:
        sections = [(page_title, str(article))]

    output_dir = DATA_DIR / category / page_slug
    output_dir.mkdir(parents=True, exist_ok=True)

    written = 0
    used_names: set[str] = set()

    for index, (title, html) in enumerate(sections):
        name = slugify(title)

        if not name or name in used_names:
            name = f"{name or 'seccion'}-{index}"
        used_names.add(name)

        content = clean_fragment(html)
        if not content.strip():
            continue

        destination = output_dir / f"{name}.md"
        destination.write_text(content, encoding="utf-8")

        sources.append(
            {
                "doc_id": destination.relative_to(DATA_DIR).as_posix(),
                "title": title,
                "category": category,
                "page": page_slug,
                "page_title": page_title,
                "source_url": url,
            }
        )
        written += 1

    return written


def main() -> None:
    if DATA_DIR.exists():
        # Borra solo los .md generados, no archivos propios del usuario.
        for path in DATA_DIR.rglob("*.md"):
            path.unlink()

        # Elimina carpetas vacías de una generación anterior.
        for directory in sorted(
            (p for p in DATA_DIR.rglob("*") if p.is_dir()),
            reverse=True,
        ):
            if not any(directory.iterdir()):
                directory.rmdir()

    sources: list[dict] = []
    total = 0

    for category, page_slug, path in PAGES:
        count = build_page(category, page_slug, path, sources)
        total += count
        print(f"{category:>14}/{page_slug:<28}: {count:>2} documentos")

    (DATA_DIR / "_sources.json").write_text(
        json.dumps(
            {
                "dataset": "Documentación oficial de FastAPI en español",
                "license": "MIT",
                "homepage": "https://fastapi.tiangolo.com/es/",
                "documents": sources,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    print(f"\nTotal: {total} documentos en {DATA_DIR}")


if __name__ == "__main__":
    main()
