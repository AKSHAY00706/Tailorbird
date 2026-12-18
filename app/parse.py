import io
from docx import Document
from pypdf import PdfReader
from .security import check_docx

def extract(data: bytes) -> str:
    if data.startswith(b"%PDF-"):
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted or len(reader.pages) > 10:
            raise ValueError("Use an unlocked PDF with 10 pages or fewer.")
        text = "\n".join(p.extract_text() or "" for p in reader.pages)
    elif data.startswith(b"PK"):
        check_docx(data)
        doc = Document(io.BytesIO(data))
        lines = [p.text for p in doc.paragraphs]
        for table in doc.tables:
            for row in table.rows:
                lines.append(" | ".join(c.text for c in row.cells))
        text = "\n".join(lines)
    else:
        raise ValueError("Upload a PDF or DOCX file.")
    if not text.strip():
        raise ValueError("No text found. Scanned images are not supported; paste the text instead.")
    return text[:8000]