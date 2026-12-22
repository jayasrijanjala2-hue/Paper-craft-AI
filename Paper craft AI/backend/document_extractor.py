from __future__ import annotations

import io
import subprocess
from pathlib import Path

from docx import Document
from pptx import Presentation
from pypdf import PdfReader


ALLOWED_EXTENSIONS = {".pdf", ".pptx", ".doc", ".docx", ".txt", ".md", ".csv"}


def extract_document_text(filename: str, content: bytes) -> str:
    suffix = Path(filename.lower()).suffix
    if suffix not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise ValueError(f"Unsupported file type. Allowed: {allowed}")

    if suffix == ".pdf":
        reader = PdfReader(io.BytesIO(content))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    elif suffix == ".pptx":
        presentation = Presentation(io.BytesIO(content))
        parts = []
        for slide_number, slide in enumerate(presentation.slides, start=1):
            slide_parts = []
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text.strip():
                    slide_parts.append(shape.text.strip())
            if slide_parts:
                parts.append(f"[Slide {slide_number}]\n" + "\n".join(slide_parts))
        text = "\n\n".join(parts)
    elif suffix == ".docx":
        document = Document(io.BytesIO(content))
        text = "\n".join(
            paragraph.text
            for paragraph in document.paragraphs
            if paragraph.text.strip()
        )
    elif suffix == ".doc":
        try:
            result = subprocess.run(
                ["antiword", "-"],
                input=content,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            if result.returncode == 0:
                text = result.stdout.decode("utf-8", errors="replace")
            else:
                raise ValueError
        except (FileNotFoundError, ValueError):
            raise ValueError(
                "Legacy .doc extraction is unavailable. Convert the file to .docx."
            ) from None
    else:
        text = content.decode("utf-8", errors="replace")

    text = "\n".join(line.rstrip() for line in text.splitlines())
    text = "\n".join(part for part in text.split("\n") if part.strip())
    return text.strip()
