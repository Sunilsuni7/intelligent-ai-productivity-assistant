import io
import os
import subprocess
import sys
import uuid
from unittest.mock import patch

import docx
import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter

from app.agent.executor import execute_tool
from app.agent.tool_registry import get_tool
from app.config import DOCUMENT_STORAGE_DIR
from app.main import app


def _register(client: TestClient, email: str, name: str = "Phase 7 User"):
    res = client.post(
        "/api/auth/register",
        json={
            "full_name": name,
            "email": email,
            "password": "StrongPassword!123",
            "confirm_password": "StrongPassword!123",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()["access_token"], res.json()["user"]["id"]


def _make_docx_bytes(paragraphs):
    doc = docx.Document()
    doc.add_heading("Project Overview", level=1)
    for p in paragraphs:
        doc.add_paragraph(p)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _make_pdf_bytes(num_pages: int = 1, text: str = "Sample PDF") -> bytes:
    # Minimal valid PDF with reportlab if installed, or pypdf blank pages + test mocking for extract_text
    writer = PdfWriter()
    for _ in range(num_pages):
        writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _make_encrypted_pdf_bytes() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.encrypt("secret123")
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_phase7_document_upload_validation_security_and_deletion(tmp_path):
    client = TestClient(app)
    uid = uuid.uuid4().hex[:8]
    token, _ = _register(client, f"p7_sec_{uid}@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    # Unauthenticated access rejected
    assert client.get("/api/documents").status_code == 401
    assert client.post("/api/documents/upload").status_code == 401

    # Empty file rejected
    res_empty = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("empty.txt", b"", "text/plain")},
    )
    assert res_empty.status_code == 400

    # Unsupported extension rejected
    res_exe = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
    )
    assert res_exe.status_code == 400

    # Oversized file rejected (413)
    oversized = b"A" * (10 * 1024 * 1024 + 5)
    res_big = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("huge.txt", oversized, "text/plain")},
    )
    assert res_big.status_code == 413

    # Corrupted PDF rejected
    res_bad_pdf = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("broken.pdf", b"not-a-pdf", "application/pdf")},
    )
    assert res_bad_pdf.status_code == 400

    # Encrypted PDF rejected
    res_enc_pdf = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("locked.pdf", _make_encrypted_pdf_bytes(), "application/pdf")},
    )
    assert res_enc_pdf.status_code == 400

    # Corrupted DOCX rejected
    res_bad_docx = client.post(
        "/api/documents/upload",
        headers=headers,
        files={
            "file": (
                "broken.docx",
                b"PK\x03\x04corrupted",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert res_bad_docx.status_code == 400

    # Path traversal filename is sanitized & TXT upload succeeds
    res_txt = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": (f"../../etc/passwd_notes_{uid}.txt", b"Release date is 2026-12-15. Owner: Alice.", "text/plain")},
    )
    assert res_txt.status_code == 201, res_txt.text
    doc_txt = res_txt.json()
    assert doc_txt["filename"] == f"passwd_notes_{uid}.txt"
    assert doc_txt["status"] == "INDEXED"

    # DOCX upload succeeds
    docx_bytes = _make_docx_bytes(["Architecture review on 2026-12-20.", "Action item: finalize API docs."])
    res_docx = client.post(
        "/api/documents/upload",
        headers=headers,
        files={
            "file": (
                f"spec_{uid}.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert res_docx.status_code == 201, res_docx.text
    doc_docx = res_docx.json()
    assert doc_docx["file_type"] == "docx"

    # PDF upload with mocked page text extraction succeeds
    pdf_bytes = _make_pdf_bytes(2)
    with patch("app.documents.service.PdfReader") as mock_reader_cls:
        p1 = type("Page", (), {"extract_text": lambda self: "Page one budget is 50000 USD."})()
        p2 = type("Page", (), {"extract_text": lambda self: "Page two deadline is 2026-12-30."})()
        mock_reader_cls.return_value = type("Reader", (), {"is_encrypted": False, "pages": [p1, p2]})()
        res_pdf = client.post(
            "/api/documents/upload",
            headers=headers,
            files={"file": (f"budget_{uid}.pdf", pdf_bytes, "application/pdf")},
        )
    assert res_pdf.status_code == 201, res_pdf.text
    doc_pdf = res_pdf.json()
    assert doc_pdf["file_type"] == "pdf"

    # Delete removes document
    del_res = client.delete(f"/api/documents/{doc_txt['id']}", headers=headers)
    assert del_res.status_code == 200
    assert client.post(f"/api/documents/{doc_txt['id']}/summarize", headers=headers).status_code == 404


def test_phase7_intelligence_chunking_multi_doc_and_isolation():
    client = TestClient(app)
    uid = uuid.uuid4().hex[:8]
    token_a, user_a_id = _register(client, f"p7_a_{uid}@example.com", "User A")
    token_b, _ = _register(client, f"p7_b_{uid}@example.com", "User B")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Long document (> 6 chunks) to exercise map-reduce chunking & fallback
    long_paragraphs = [f"Section {i}: Milestone alpha-{i} scheduled for 2026-12-{(i % 28) + 1:02d}." for i in range(1, 20)]
    long_text = "\n\n".join(long_paragraphs * 4).encode("utf-8")

    doc_a1 = client.post(
        "/api/documents/upload",
        headers=headers_a,
        files={"file": (f"roadmap_{uid}.txt", long_text, "text/plain")},
    ).json()

    doc_a2 = client.post(
        "/api/documents/upload",
        headers=headers_a,
        files={
            "file": (
                f"decisions_{uid}.docx",
                _make_docx_bytes(["Decision: Use FastAPI backend.", "Owner: Bob Smith. Action item: deploy by 2026-12-22."]),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    ).json()

    # Gemini mocked success for summary, key points, single-doc Q&A, multi-doc Q&A
    with patch("app.documents.service.generate_gemini_response", return_value=("• Structured Gemini output", None)):
        sum_res = client.post(f"/api/documents/{doc_a1['id']}/summarize", headers=headers_a)
        assert sum_res.status_code == 200
        assert "Structured Gemini output" in sum_res.json()["summary"]

        kp_res = client.post(f"/api/documents/{doc_a2['id']}/key-points", headers=headers_a)
        assert kp_res.status_code == 200
        assert "Structured Gemini output" in kp_res.json()["key_points"]

        ask_res = client.post(
            f"/api/documents/{doc_a1['id']}/ask",
            headers=headers_a,
            json={"question": "When is milestone alpha-5 scheduled?"},
        )
        assert ask_res.status_code == 200
        assert len(ask_res.json()["references"]) >= 1

        multi_res = client.post(
            "/api/documents/ask-multi",
            headers=headers_a,
            json={"document_ids": [doc_a1["id"], doc_a2["id"]], "question": "What FastAPI decision and milestones exist?"},
        )
        assert multi_res.status_code == 200
        assert len(multi_res.json()["references"]) >= 1

    # Question not supported by document returns honest response
    missing_res = client.post(
        f"/api/documents/{doc_a2['id']}/ask",
        headers=headers_a,
        json={"question": "What is the recipe for chocolate soufflé?"},
    )
    assert missing_res.status_code == 200
    assert "does not appear to contain" in missing_res.json()["answer"].lower()

    # Gemini unavailable fallback works deterministically without exposing secrets
    with patch("app.documents.service.generate_gemini_response", return_value=(None, "GEMINI_API_KEY not configured")):
        fb_sum = client.post(f"/api/documents/{doc_a1['id']}/summarize", headers=headers_a)
        assert fb_sum.status_code == 200
        assert "Extractive Fallback" in fb_sum.json()["summary"]

        fb_kp = client.post(f"/api/documents/{doc_a2['id']}/key-points", headers=headers_a)
        assert fb_kp.status_code == 200
        assert "Extractive Key Points Fallback" in fb_kp.json()["key_points"]

    # Cross-user isolation
    assert len(client.get("/api/documents", headers=headers_b).json()) == 0
    assert client.post(f"/api/documents/{doc_a1['id']}/summarize", headers=headers_b).status_code == 404
    assert client.post(f"/api/documents/{doc_a1['id']}/key-points", headers=headers_b).status_code == 404
    assert client.post(f"/api/documents/{doc_a1['id']}/ask", headers=headers_b, json={"question": "test"}).status_code == 404
    assert client.post("/api/documents/ask-multi", headers=headers_b, json={"document_ids": [doc_a1["id"]], "question": "test"}).status_code == 404
    assert client.delete(f"/api/documents/{doc_a1['id']}", headers=headers_b).status_code == 404

    # AI Agent document tools registered & enforce user ownership
    for tname in ("list_documents", "summarize_document", "extract_document_key_points", "ask_document"):
        assert get_tool(tname) is not None

    list_tool_res = execute_tool("list_documents", {}, session_id="s1", user_id=user_a_id)
    assert list_tool_res.success is True
    assert list_tool_res.data["count"] >= 2

    with patch("app.documents.service.generate_gemini_response", return_value=("Tool summary", None)):
        sum_tool_res = execute_tool("summarize_document", {"document_id": doc_a1["id"]}, session_id="s1", user_id=user_a_id)
        assert sum_tool_res.success is True
        assert sum_tool_res.data["summary"] == "Tool summary"

    # Cross-user tool execution blocked
    cross_tool = execute_tool("ask_document", {"document_id": doc_a1["id"], "question": "milestone"}, session_id="s1", user_id=user_a_id + 999)
    assert cross_tool.success is False


def test_alembic_0005_upgrade_and_downgrade(tmp_path):
    db_file = tmp_path / "alembic_p7.db"
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{db_file}"

    up = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        env=env,
        capture_output=True,
        text=True,
    )
    assert up.returncode == 0, up.stderr

    down = subprocess.run(
        [sys.executable, "-m", "alembic", "downgrade", "0004_phase6_productivity"],
        env=env,
        capture_output=True,
        text=True,
    )
    assert down.returncode == 0, down.stderr

    reup = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        env=env,
        capture_output=True,
        text=True,
    )
    assert reup.returncode == 0, reup.stderr
