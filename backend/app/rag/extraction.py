"""Extracts plain text from uploaded document files."""
from pathlib import Path


class UnsupportedFileType(Exception):
    pass


def extract_text(path: str, file_type: str) -> str:
    file_type = file_type.lower().lstrip(".")

    if file_type in ("txt", "md", "markdown"):
        return Path(path).read_text(encoding="utf-8", errors="ignore")

    if file_type == "pdf":
        from pypdf import PdfReader

        reader = PdfReader(path)
        return "\n\n".join(page.extract_text() or "" for page in reader.pages)

    if file_type == "docx":
        import docx

        d = docx.Document(path)
        return "\n\n".join(p.text for p in d.paragraphs if p.text.strip())

    raise UnsupportedFileType(f"Unsupported file type: {file_type}")
