import hashlib
import json

import pytest

from scripts.ingest import IngestionError, ingest_manifest, write_passages


def _make_entry(
    root,
    *,
    text="Texte synthetique de demonstration.",
    filename="source.txt",
    **overrides,
):
    source = root / filename
    source.write_text(text, encoding="utf-8")
    entry = {
        "doc_id": "synthetic-doc",
        "title": "Document synthetique",
        "solution": "solution-test",
        "source": "synthetic_fixture",
        "license": "synthetic",
        "consent": True,
        "sensitivity": "public",
        "path": filename,
        "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
    }
    entry.update(overrides)
    manifest = root / "manifest.jsonl"
    manifest.write_text(json.dumps(entry) + "\n", encoding="utf-8")
    return manifest


def test_ingests_authorized_text_into_traced_passages(tmp_path):
    manifest = _make_entry(tmp_path, text="Premier paragraphe.\n\nDeuxieme paragraphe.")

    passages = ingest_manifest(manifest, root=tmp_path)

    assert len(passages) == 1
    assert passages[0].chunk_id == "synthetic-doc-chunk-01"
    assert passages[0].doc_id == "synthetic-doc"
    assert passages[0].title == "Document synthetique"
    assert passages[0].solution == "solution-test"
    assert passages[0].content == "Premier paragraphe.\n\nDeuxieme paragraphe."
    assert passages[0].page is None


def test_ingests_markdown_as_utf8_text(tmp_path):
    manifest = _make_entry(
        tmp_path,
        filename="source.md",
        text="# Titre synthetique\n\nContenu textuel autorise.",
    )

    passages = ingest_manifest(manifest, root=tmp_path)

    assert len(passages) == 1
    assert passages[0].content == "# Titre synthetique\n\nContenu textuel autorise."
    assert passages[0].page is None


def test_rejects_unsupported_document_extension(tmp_path):
    manifest = _make_entry(tmp_path, filename="source.docx")

    with pytest.raises(IngestionError, match="Extension de document non prise en charge"):
        ingest_manifest(manifest, root=tmp_path)


def test_chunks_long_text_with_stable_unique_ids(tmp_path):
    text = " ".join(f"mot{i}" for i in range(60))
    manifest = _make_entry(tmp_path, text=text)

    passages = ingest_manifest(manifest, root=tmp_path, chunk_size=80, chunk_overlap=10)

    assert len(passages) > 1
    assert len({passage.chunk_id for passage in passages}) == len(passages)
    assert all(passage.doc_id == "synthetic-doc" for passage in passages)


def test_rejects_invalid_json_and_invalid_manifest_fields(tmp_path):
    manifest = tmp_path / "manifest.jsonl"
    manifest.write_text("{invalid}\n", encoding="utf-8")
    with pytest.raises(IngestionError, match="Ligne 1: JSON invalide"):
        ingest_manifest(manifest, root=tmp_path)

    manifest.write_text(json.dumps({"doc_id": "incomplete"}) + "\n", encoding="utf-8")
    with pytest.raises(IngestionError, match="manifeste invalide"):
        ingest_manifest(manifest, root=tmp_path)


def test_rejects_unconsented_missing_and_hash_mismatched_inputs(tmp_path):
    manifest = _make_entry(tmp_path, consent=False)
    with pytest.raises(IngestionError, match="consentement"):
        ingest_manifest(manifest, root=tmp_path)

    manifest = _make_entry(tmp_path, consent="true")
    with pytest.raises(IngestionError, match="booleen true"):
        ingest_manifest(manifest, root=tmp_path)

    manifest = _make_entry(tmp_path, path="missing.txt")
    with pytest.raises(IngestionError, match="fichier absent"):
        ingest_manifest(manifest, root=tmp_path)

    manifest = _make_entry(tmp_path, sha256="0" * 64)
    with pytest.raises(IngestionError, match="SHA-256"):
        ingest_manifest(manifest, root=tmp_path)


def test_rejects_paths_outside_root_and_duplicate_ids(tmp_path):
    outside = tmp_path.parent / "outside.txt"
    outside.write_text("synthetic", encoding="utf-8")
    manifest = _make_entry(tmp_path, path="../outside.txt")
    with pytest.raises(IngestionError, match="hors de la racine"):
        ingest_manifest(manifest, root=tmp_path)

    manifest = _make_entry(tmp_path)
    entry = {
        "doc_id": "synthetic-doc",
        "title": "Second document",
        "solution": "solution-test",
        "source": "synthetic_fixture",
        "license": "synthetic",
        "consent": True,
        "sensitivity": "public",
        "path": "source.txt",
        "sha256": hashlib.sha256((tmp_path / "source.txt").read_bytes()).hexdigest(),
    }
    manifest.write_text(manifest.read_text(encoding="utf-8") + json.dumps(entry) + "\n", encoding="utf-8")
    with pytest.raises(IngestionError, match="doc_id duplique"):
        ingest_manifest(manifest, root=tmp_path)


def test_rejects_empty_and_non_utf8_text(tmp_path):
    manifest = _make_entry(tmp_path, text="   \n")
    with pytest.raises(IngestionError, match="texte vide"):
        ingest_manifest(manifest, root=tmp_path)

    source = tmp_path / "source.txt"
    source.write_bytes(b"\xff\xfe")
    entry = json.loads(manifest.read_text(encoding="utf-8"))
    entry["sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
    manifest.write_text(json.dumps(entry), encoding="utf-8")
    with pytest.raises(IngestionError, match="UTF-8"):
        ingest_manifest(manifest, root=tmp_path)


def test_writes_deterministic_jsonl(tmp_path):
    manifest = _make_entry(tmp_path)
    passages = ingest_manifest(manifest, root=tmp_path)
    output = tmp_path / "processed" / "passages.jsonl"

    write_passages(passages, output)
    first = output.read_bytes()
    write_passages(passages, output)

    assert output.read_bytes() == first
    assert json.loads(first.decode("utf-8")) == passages[0].model_dump(mode="json")
    assert first.endswith(b"\n")
