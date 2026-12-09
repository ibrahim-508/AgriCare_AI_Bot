"""Small, transparent keyword retriever over farmer-provided verified documents.

Put official PDF/TXT/MD files in backend/data/guidelines/. Each result keeps its
filename as a source. This starter intentionally does not invent pesticide doses.
"""
from pathlib import Path
import re
from .config import DATA_DIR

GUIDE_DIR = DATA_DIR / "guidelines"
GUIDE_DIR.mkdir(exist_ok=True)

def _read_documents():
    docs = []
    for path in GUIDE_DIR.glob("*"):
        try:
            if path.suffix.lower() in {".txt", ".md"}:
                text = path.read_text(encoding="utf-8", errors="ignore")
            elif path.suffix.lower() == ".pdf":
                from pypdf import PdfReader
                text = "\n".join(page.extract_text() or "" for page in PdfReader(str(path)).pages)
            else:
                continue
            for chunk in re.split(r"\n\s*\n", text):
                chunk = chunk.strip()
                if len(chunk) > 80:
                    docs.append({"source": path.name, "text": chunk[:1800]})
        except Exception:
            continue
    return docs

def retrieve_guidelines(query: str, limit: int = 4):
    terms = {w.lower() for w in re.findall(r"[a-zA-Z]{3,}", query)}
    ranked = []
    for doc in _read_documents():
        words = set(re.findall(r"[a-zA-Z]{3,}", doc["text"].lower()))
        score = len(terms & words)
        if score:
            ranked.append((score, doc))
    ranked.sort(key=lambda x: x[0], reverse=True)
    return [doc for _, doc in ranked[:limit]]
