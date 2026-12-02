import hashlib
import io
import os
import re
import uuid
import zipfile
from typing import Any, Dict, List, Optional, Tuple
from docx import Document as DocxDocument
from pypdf import PdfReader
from app.ai.assistant import generate_gemini_response
from app.config import DOCUMENT_STORAGE_DIR, MAX_DOCUMENT_SIZE_BYTES

ALLOWED_EXTENSIONS = {"pdf", "docx", "txt"}

ALLOWED_MIME_TYPES = {
    "pdf": {"application/pdf", "application/x-pdf", "application/octet-stream"},
    "docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/zip",
        "application/octet-stream",
    },
    "txt": {"text/plain", "text/markdown", "text/csv", "application/octet-stream"},
}


def compute_file_hash(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def sanitize_filename(filename: str) -> str:
    """Strip directory components and unsafe characters from a user-supplied filename."""
    raw = (filename or "").replace("\\", "/")
    base = raw.rsplit("/", 1)[-1].strip()
    base = base.replace("\x00", "")
    # Remove any leading dots or traversal remnants
    base = re.sub(r"[^A-Za-z0-9._ -]+", "_", base).lstrip(".")
    return base[:200] or "document.txt"


def validate_upload_file(
    filename: str,
    content: bytes,
    content_type: Optional[str] = None,
    max_size: int = MAX_DOCUMENT_SIZE_BYTES,
) -> Tuple[str, str]:
    """Validate extension, size, MIME type, and actual binary/text content."""
    if not content:
        raise ValueError("Uploaded file is empty.")
    if len(content) > max_size:
        raise ValueError(f"File exceeds the {max_size // (1024 * 1024)} MB size limit.")

    safe_name = sanitize_filename(filename)
    ext = safe_name.rsplit(".", 1)[-1].lower() if "." in safe_name else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError("Unsupported file type. Allowed types: PDF, DOCX, TXT.")

    if content_type:
        mime = content_type.split(";")[0].strip().lower()
        if mime and mime not in ALLOWED_MIME_TYPES[ext]:
            raise ValueError(f"MIME type '{mime}' does not match .{ext} file type.")

    if ext == "pdf":
        if not content.lstrip()[:5] == b"%PDF-":
            raise ValueError("Invalid or corrupted PDF file (missing %PDF signature).")
    elif ext == "docx":
        if not content.startswith(b"PK\x03\x04"):
            raise ValueError("Invalid or corrupted DOCX file (invalid archive signature).")
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as zf:
                if "word/document.xml" not in zf.namelist():
                    raise ValueError("Invalid DOCX file (missing word/document.xml).")
        except zipfile.BadZipFile:
            raise ValueError("Corrupted DOCX file.")
    elif ext == "txt":
        if b"\x00" in content:
            raise ValueError("Invalid TXT file (binary content detected).")
        try:
            content.decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError("Invalid TXT file (must be valid UTF-8 text).")

    return safe_name, ext


def _resolve_safe_storage_path(stored_filename: str, storage_dir: str = DOCUMENT_STORAGE_DIR) -> str:
    os.makedirs(storage_dir, exist_ok=True)
    real_dir = os.path.realpath(storage_dir)
    safe_leaf = os.path.basename(stored_filename.replace("\\", "/"))
    target = os.path.realpath(os.path.join(real_dir, safe_leaf))
    if not (target == real_dir or target.startswith(real_dir + os.sep)):
        raise ValueError("Invalid storage path.")
    return target


def save_secure_document_file(
    user_id: int,
    ext: str,
    content: bytes,
    storage_dir: str = DOCUMENT_STORAGE_DIR,
) -> str:
    """Persist uploaded bytes using a server-generated UUID filename inside storage_dir."""
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError("Unsupported file extension.")
    stored_filename = f"u{user_id}_{uuid.uuid4().hex}.{ext}"
    target = _resolve_safe_storage_path(stored_filename, storage_dir)
    with open(target, "wb") as f:
        f.write(content)
    return stored_filename


def delete_secure_document_file(
    stored_filename: Optional[str],
    storage_dir: str = DOCUMENT_STORAGE_DIR,
) -> None:
    if not stored_filename:
        return
    try:
        target = _resolve_safe_storage_path(stored_filename, storage_dir)
        if os.path.isfile(target):
            os.remove(target)
    except Exception:
        pass


def extract_structured_segments(filename: str, content: bytes) -> Tuple[str, List[Dict[str, Any]]]:
    """Extract text segments with optional page_number and section metadata."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError("Unsupported file type. Allowed types: PDF, DOCX, TXT.")

    if not content:
        raise ValueError("Uploaded file is empty.")

    segments: List[Dict[str, Any]] = []

    if ext == "txt":
        text = content.decode("utf-8", errors="strict").strip()
        if not text:
            raise ValueError("TXT document contains no extractable text.")
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
        for idx, para in enumerate(paragraphs, start=1):
            segments.append({"text": para, "page_number": None, "section": f"Section {idx}"})
        return ext, segments

    if ext == "pdf":
        try:
            reader = PdfReader(io.BytesIO(content))
        except Exception as e:
            raise ValueError(f"Corrupted or unreadable PDF file: {e}")

        if getattr(reader, "is_encrypted", False):
            try:
                dec_res = reader.decrypt("")
                if dec_res == 0:
                    raise ValueError("Encrypted PDF files are not supported.")
            except ValueError:
                raise
            except Exception:
                raise ValueError("Encrypted PDF files are not supported.")

        for page_idx, page in enumerate(reader.pages, start=1):
            page_text = (page.extract_text() or "").strip()
            if page_text:
                segments.append(
                    {"text": page_text, "page_number": page_idx, "section": f"Page {page_idx}"}
                )
        if not segments:
            raise ValueError("PDF document contains no extractable text.")
        return ext, segments

    # DOCX
    try:
        doc = DocxDocument(io.BytesIO(content))
    except Exception as e:
        raise ValueError(f"Corrupted or unreadable DOCX file: {e}")

    current_section = "Body"
    buffer: List[str] = []
    for p in doc.paragraphs:
        txt = (p.text or "").strip()
        if not txt:
            continue
        style_name = (getattr(p.style, "name", "") or "").lower()
        if "heading" in style_name:
            if buffer:
                segments.append(
                    {"text": "\n\n".join(buffer), "page_number": None, "section": current_section}
                )
                buffer = []
            current_section = txt[:120]
        buffer.append(txt)

    if buffer:
        segments.append({"text": "\n\n".join(buffer), "page_number": None, "section": current_section})

    # Include table text if paragraphs were empty or sparse
    for t_idx, table in enumerate(doc.tables, start=1):
        rows_txt = []
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                rows_txt.append(" | ".join(cells))
        if rows_txt:
            segments.append(
                {"text": "\n".join(rows_txt), "page_number": None, "section": f"Table {t_idx}"}
            )

    if not segments:
        raise ValueError("DOCX document contains no extractable text.")
    return ext, segments


def extract_text_from_bytes(filename: str, content: bytes) -> Tuple[str, str]:
    ext, segments = extract_structured_segments(filename, content)
    return ext, "\n\n".join(seg["text"] for seg in segments).strip()


def chunk_segments(
    segments: List[Dict[str, Any]],
    chunk_size: int = 1200,
    overlap: int = 150,
) -> List[Dict[str, Any]]:
    chunks: List[Dict[str, Any]] = []
    for seg in segments:
        text = (seg.get("text") or "").strip()
        if not text:
            continue
        page_number = seg.get("page_number")
        section = seg.get("section")
        start = 0
        while start < len(text):
            end = start + chunk_size
            chunks.append(
                {
                    "text": text[start:end],
                    "page_number": page_number,
                    "section": section,
                }
            )
            if end >= len(text):
                break
            start = max(0, end - overlap)
    return chunks


def chunk_text(text: str, chunk_size: int = 1200, overlap: int = 150) -> List[str]:
    if not text:
        return []
    return [c["text"] for c in chunk_segments([{"text": text}], chunk_size=chunk_size, overlap=overlap)]


def summarize_document_text(filename: str, chunks: List[str]) -> str:
    clean_chunks = [c for c in chunks if c and c.strip()]
    if not clean_chunks:
        return "Document contains no extractable text."

    # Long-document map-reduce summarization when > 6 chunks
    if len(clean_chunks) > 6:
        batch_summaries = []
        for i in range(0, len(clean_chunks), 5):
            batch_text = "\n\n".join(clean_chunks[i : i + 5])[:6000]
            part_prompt = (
                f"Summarize section {i // 5 + 1} of '{filename}' concisely in bullet points "
                f"without inventing facts:\n\n{batch_text}"
            )
            part_resp, _ = generate_gemini_response(part_prompt)
            if part_resp:
                batch_summaries.append(part_resp)

        if batch_summaries:
            merge_prompt = (
                f"Combine these section summaries of '{filename}' into one clear, structured summary "
                f"with bullet points:\n\n" + "\n\n".join(batch_summaries)[:7000]
            )
            final_resp, _ = generate_gemini_response(merge_prompt)
            if final_resp:
                return final_resp
            return "\n\n".join(batch_summaries)

    combined = "\n\n".join(clean_chunks[:6])
    prompt = (
        f"Summarize the following document ({filename}) clearly in structured bullet points. "
        f"Only include facts present in the text:\n\n{combined[:6000]}"
    )
    ai_resp, err = generate_gemini_response(prompt)
    if ai_resp:
        return ai_resp

    # Deterministic extractive fallback when Gemini is unavailable
    sample_text = "\n\n".join(clean_chunks[:3] + (clean_chunks[-1:] if len(clean_chunks) > 3 else []))
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", sample_text) if s.strip()]
    preview = " ".join(sentences[:5]) if sentences else sample_text[:500]
    return f"[Extractive Fallback — {err}]\n\n{preview}"


def extract_key_points(filename: str, chunks: List[str]) -> str:
    clean_chunks = [c for c in chunks if c and c.strip()]
    if not clean_chunks:
        return "Document contains no extractable text."

    combined = "\n\n".join(clean_chunks[:8])[:7000]
    prompt = (
        f"Extract key points from '{filename}' using ONLY information explicitly stated in the text.\n"
        f"Organize into these sections (omit any section with no evidence in the text):\n"
        f"- Topics\n- Decisions\n- Dates\n- Names / People\n- Action Items\n"
        f"Do NOT invent or assume missing information.\n\n{combined}"
    )
    ai_resp, err = generate_gemini_response(prompt)
    if ai_resp:
        return ai_resp

    # Deterministic fallback extraction
    dates = sorted(set(re.findall(r"\b(?:\d{4}-\d{2}-\d{2}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2}(?:,\s*\d{4})?)\b", combined)))
    action_lines = [
        line.strip("- •\t ")
        for line in combined.splitlines()
        if any(kw in line.lower() for kw in ("action", "todo", "must ", "should ", "deadline", "next step", "assign"))
    ][:5]
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", combined) if len(s.strip()) > 20][:4]

    parts = [f"[Extractive Key Points Fallback — {err}]"]
    if sentences:
        parts.append("Topics:\n" + "\n".join(f"- {s}" for s in sentences))
    if dates:
        parts.append("Dates:\n" + "\n".join(f"- {d}" for d in dates[:8]))
    if action_lines:
        parts.append("Action Items:\n" + "\n".join(f"- {a}" for a in action_lines))
    return "\n\n".join(parts)


def _format_chunk_ref(chunk_obj: Any, fallback_idx: int) -> str:
    if isinstance(chunk_obj, dict):
        page = chunk_obj.get("page_number")
        section = chunk_obj.get("section")
        idx = chunk_obj.get("chunk_index", fallback_idx)
    else:
        page = getattr(chunk_obj, "page_number", None)
        section = getattr(chunk_obj, "section", None)
        idx = getattr(chunk_obj, "chunk_index", fallback_idx)
    if page:
        return f"Page {page} (Chunk {idx + 1})"
    if section:
        return f"{section} (Chunk {idx + 1})"
    return f"Chunk {idx + 1}"


def _get_chunk_text(chunk_obj: Any) -> str:
    if isinstance(chunk_obj, str):
        return chunk_obj
    if isinstance(chunk_obj, dict):
        return chunk_obj.get("text", "")
    return getattr(chunk_obj, "text", "")


def answer_document_question_detailed(
    filename: str,
    chunks: List[Any],
    question: str,
) -> Dict[str, Any]:
    if not chunks:
        return {
            "answer": "No indexed text is available for this document.",
            "references": [],
        }

    q_words = set(re.findall(r"\b[a-zA-Z0-9]{3,}\b", question.lower()))
    scored = []
    for idx, ch_obj in enumerate(chunks):
        ch_text = _get_chunk_text(ch_obj)
        c_words = set(re.findall(r"\b[a-zA-Z0-9]{3,}\b", ch_text.lower()))
        score = len(q_words.intersection(c_words))
        ref = _format_chunk_ref(ch_obj, idx)
        scored.append((score, ref, ch_text))

    scored.sort(key=lambda x: x[0], reverse=True)
    top_scored = [item for item in scored[:3] if item[0] > 0]

    if not top_scored:
        return {
            "answer": f"The uploaded document '{filename}' does not appear to contain information answering that question.",
            "references": [],
        }

    refs = [item[1] for item in top_scored]
    top_context = "\n\n".join(f"[{ref}]\n{txt}" for _, ref, txt in top_scored)

    prompt = (
        f"Answer the question using ONLY the excerpts from '{filename}' below.\n"
        f"If the excerpts do not contain the answer, state clearly that the document does not contain the answer.\n"
        f"Cite the bracketed page/section reference(s) used.\n\n"
        f"Excerpts:\n{top_context[:6000]}\n\n"
        f"Question: {question}"
    )
    ai_resp, err = generate_gemini_response(prompt)
    if ai_resp:
        return {"answer": ai_resp, "references": refs}

    best_ref, best_excerpt = top_scored[0][1], top_scored[0][2][:500]
    return {
        "answer": f"[Excerpt Fallback — {err}]\n\nSource: {best_ref}\nRelevant excerpt:\n{best_excerpt}",
        "references": refs,
    }


def answer_document_question(filename: str, chunks: List[Any], question: str) -> str:
    return answer_document_question_detailed(filename, chunks, question)["answer"]


def answer_multi_document_question(
    documents_with_chunks: List[Tuple[str, List[Any]]],
    question: str,
) -> Dict[str, Any]:
    if not documents_with_chunks:
        return {"answer": "No documents selected.", "references": []}

    q_words = set(re.findall(r"\b[a-zA-Z0-9]{3,}\b", question.lower()))
    scored = []
    for fname, chunks in documents_with_chunks:
        for idx, ch_obj in enumerate(chunks):
            ch_text = _get_chunk_text(ch_obj)
            c_words = set(re.findall(r"\b[a-zA-Z0-9]{3,}\b", ch_text.lower()))
            score = len(q_words.intersection(c_words))
            if score > 0:
                ref = f"{fname} — {_format_chunk_ref(ch_obj, idx)}"
                scored.append((score, ref, ch_text))

    scored.sort(key=lambda x: x[0], reverse=True)
    top_scored = scored[:5]

    if not top_scored:
        return {
            "answer": "None of the selected documents contain information answering that question.",
            "references": [],
        }

    refs = [item[1] for item in top_scored]
    top_context = "\n\n".join(f"[{ref}]\n{txt}" for _, ref, txt in top_scored)
    prompt = (
        "Answer or compare across the selected document excerpts below using ONLY the provided text.\n"
        "If the documents do not contain the answer, state that clearly.\n"
        "Cite the document name and page/chunk reference(s) for each point.\n\n"
        f"Excerpts:\n{top_context[:7000]}\n\n"
        f"Question: {question}"
    )
    ai_resp, err = generate_gemini_response(prompt)
    if ai_resp:
        return {"answer": ai_resp, "references": refs}

    snippets = "\n\n".join(f"[{ref}]\n{txt[:350]}" for _, ref, txt in top_scored[:3])
    return {
        "answer": f"[Multi-Document Fallback — {err}]\n\n{snippets}",
        "references": refs,
    }
