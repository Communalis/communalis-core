import hashlib
import json
from pathlib import Path

import pytest

from scripts.ingest import ingest_manifest
from backend.app.ingestion.readers import (
    DocumentReadError,
    UnsupportedDocumentFormatError,
    read_document,
)
from backend.app.retrieval.index_store import rebuild_index
from scripts.ingest import write_passages


def _make_text_pdf(*page_texts: str) -> bytes:
    page_numbers = [4 + index * 2 for index in range(len(page_texts))]
    content_numbers = [page_number + 1 for page_number in page_numbers]
    page_references = " ".join(f"{number} 0 R" for number in page_numbers)
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{page_references}] /Count {len(page_texts)} >>".encode(),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]

    for content_number, text in zip(content_numbers, page_texts):
        stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("ascii")
        page = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> "
            f"/Contents {content_number} 0 R >>"
        ).encode()
        content = (
            f"<< /Length {len(stream)} >>\nstream\n".encode()
            + stream
            + b"\nendstream"
        )
        objects.extend((page, content))

    parts = [b"%PDF-1.4\n"]
    offsets = []
    for object_number, body in enumerate(objects, start=1):
        offsets.append(sum(map(len, parts)))
        parts.append(f"{object_number} 0 obj\n".encode() + body + b"\nendobj\n")

    xref_offset = sum(map(len, parts))
    xref = f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    xref += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    parts.append(xref)
    parts.append(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n".encode()
    )
    return b"".join(parts)


@pytest.mark.parametrize(
    ("path", "content"),
    [
        (Path("document.md"), b"# Titre\n\nTexte markdown."),
        (Path("document.TXT"), b"Texte simple."),
        (Path("document.txt"), b"\xef\xbb\xbfTexte UTF-8 avec BOM."),
    ],
)
def test_reads_markdown_and_utf8_text(path, content):
    pages = read_document(path, content)

    assert pages == [(None, content.decode("utf-8-sig"))]


def test_pdf_ingestion_builds_index_and_returns_page_citations(
    tmp_path, api_client, monkeypatch
):
    pdf_content = _make_text_pdf("Premiere page.", "Deuxieme page.")
    pages = read_document(Path("document.pdf"), pdf_content)

    assert pages == [(1, "Premiere page."), (2, "Deuxieme page.")]

    pdf_path = tmp_path / "source.pdf"
    manifest_path = tmp_path / "manifest.jsonl"
    pdf_path.write_bytes(pdf_content)
    entry = {
        "doc_id": "synthetic-pdf",
        "title": "PDF synthetique",
        "solution": "solution-test",
        "source": "synthetic_fixture",
        "license": "synthetic",
        "consent": True,
        "sensitivity": "public",
        "path": pdf_path.name,
        "sha256": hashlib.sha256(pdf_content).hexdigest(),
    }
    manifest_path.write_text(json.dumps(entry) + "\n", encoding="utf-8")

    passages = ingest_manifest(manifest_path, root=tmp_path)
    assert [passage.page for passage in passages] == [1, 2]
    assert [passage.content for passage in passages] == [
        "Premiere page.",
        "Deuxieme page.",
    ]

    passages_path = tmp_path / "processed" / "passages.jsonl"
    index_path = tmp_path / "index.json"
    write_passages(passages, passages_path)
    rebuild_index(passages_path, index_path)
    monkeypatch.setenv("COMMUNALIS_INDEX_PATH", str(index_path))

    response = api_client.post(
        "/v1/ask",
        json={"question": "Que contient la premiere page?"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["answerable"] is True
    assert "Premiere page." in body["answer"]
    assert any(
        source["title"] == "PDF synthetique" and source["page"] == 1
        for source in body["sources"]
    )


def test_rejects_pdf_without_extractable_text():
    with pytest.raises(DocumentReadError, match="Aucun texte extractible"):
        read_document(Path("scanned.pdf"), _make_text_pdf(""))


def test_rejects_invalid_pdf_and_unsupported_extension():
    with pytest.raises(DocumentReadError, match="PDF invalide ou illisible"):
        read_document(Path("broken.pdf"), b"not a PDF")

    with pytest.raises(UnsupportedDocumentFormatError, match=r"\.docx"):
        read_document(Path("document.docx"), b"content")
