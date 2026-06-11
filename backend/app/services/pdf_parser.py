"""PDF text extraction and lightweight section chunking.

Uses ``pypdf`` (pure Python) so reviewers do not need any system binaries such
as poppler installed to run the project.
"""
from __future__ import annotations

import re

from pypdf import PdfReader


def extract_pdf_text(path: str) -> str:
    """Extract and lightly normalize text from a PDF file on disk."""
    reader = PdfReader(path)
    pages = [page.extract_text() or "" for page in reader.pages]
    return _normalize("\n".join(pages))


def _normalize(text: str) -> str:
    # Normalize common bullet glyphs to a plain dash for cleaner downstream use.
    text = text.replace("​", "")  # zero-width space artifacts
    text = re.sub(r"[•▪◦●·]", "-", text)
    # Collapse runs of spaces/tabs but preserve line breaks (structure matters).
    text = re.sub(r"[ \t]+", " ", text)
    # Collapse 3+ blank lines down to a single blank line.
    text = re.sub(r"\n\s*\n\s*\n+", "\n\n", text)
    lines = [ln.rstrip() for ln in text.splitlines()]
    return "\n".join(lines).strip()


def split_sentences(text: str) -> list[str]:
    """Naive sentence/bullet splitter used by the demo analysis engine."""
    # Treat newlines and sentence terminators as boundaries.
    parts = re.split(r"(?<=[.;:])\s+|\n+", text)
    out: list[str] = []
    for p in parts:
        p = re.sub(r"^[\-\*\d\.\)\s]+", "", p).strip()
        if len(p) >= 8:
            out.append(p)
    return out


def chunk_sections(text: str) -> list[dict]:
    """Group text into (heading, body) sections using heading-like lines.

    A "heading" is a short line (<= 9 words) with no terminal punctuation. This
    gives the LLM and the demo engine referenceable section labels for citations.
    """
    sections: list[dict] = []
    current = {"heading": "Document", "body": []}
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        words = line.split()
        is_heading = (
            len(words) <= 9
            and not line.endswith((".", ";", ":", ","))
            and not line.startswith("-")
            and line[0:1].isalpha()
        )
        if is_heading:
            if current["body"]:
                sections.append(
                    {"heading": current["heading"], "body": "\n".join(current["body"])}
                )
            current = {"heading": line, "body": []}
        else:
            current["body"].append(line)
    if current["body"]:
        sections.append(
            {"heading": current["heading"], "body": "\n".join(current["body"])}
        )
    return sections
