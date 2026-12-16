import json
from pathlib import Path
import subprocess
import sys

import pytest

from backend.app.retrieval.index_store import (
    INDEX_SCHEMA_VERSION,
    IndexNotFoundError,
    IndexValidationError,
    load_index,
    load_passages,
    rebuild_index,
    save_index,
)
from backend.app.schemas.contracts import Passage
from scripts.rebuild_index import main as rebuild_main


def _synthetic_passages() -> list[Passage]:
    return [
        Passage(
            chunk_id="synth-doc-001-chunk-01",
            doc_id="synth-doc-001",
            title="Guide synthetique un",
            solution="solution-alpha",
            content="Premier passage synthetique de reference.",
            page=1,
        ),
        Passage(
            chunk_id="synth-doc-001-chunk-02",
            doc_id="synth-doc-001",
            title="Guide synthetique un",
            solution="solution-alpha",
            content="Deuxieme passage synthetique de reference.",
            page=2,
        ),
        Passage(
            chunk_id="synth-doc-002-chunk-01",
            doc_id="synth-doc-002",
            title="Note synthetique deux",
            solution="solution-beta",
            content="Troisieme passage synthetique sans pagination.",
            page=None,
        ),
    ]


def _write_jsonl(path: Path, items: list[dict | str]) -> None:
    lines = [
        item if isinstance(item, str) else json.dumps(item, ensure_ascii=False)
        for item in items
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_save_and_load_index_is_byte_for_byte_reproducible(tmp_path: Path) -> None:
    passages = _synthetic_passages()
    index_a = tmp_path / "a" / "index.json"
    index_b = tmp_path / "b" / "index.json"

    saved_a = save_index(passages, index_a)
    saved_b = save_index(list(reversed(passages)), index_b)

    assert saved_a.schema_version == INDEX_SCHEMA_VERSION
    assert saved_a.passage_count == 3
    assert saved_a.corpus_sha256 == saved_b.corpus_sha256
    assert index_a.read_bytes() == index_b.read_bytes()

    loaded = load_index(index_a)
    assert loaded == saved_a
    assert [p.chunk_id for p in loaded.passages] == [
        "synth-doc-001-chunk-01",
        "synth-doc-001-chunk-02",
        "synth-doc-002-chunk-01",
    ]


def test_save_index_rejects_empty_and_duplicate_chunk_ids(tmp_path: Path) -> None:
    with pytest.raises(IndexValidationError, match="Aucun passage"):
        save_index([], tmp_path / "empty.json")

    duplicate = _synthetic_passages()[0]
    with pytest.raises(IndexValidationError, match="chunk_id duplique"):
        save_index([duplicate, duplicate], tmp_path / "dup.json")

    empty_allowed = save_index([], tmp_path / "empty_ok.json", allow_empty=True)
    assert empty_allowed.passage_count == 0
    assert load_index(tmp_path / "empty_ok.json").passages == ()


def test_load_index_raises_explicit_errors(tmp_path: Path) -> None:
    with pytest.raises(IndexNotFoundError, match="Index introuvable"):
        load_index(tmp_path / "missing.json")

    as_dir = tmp_path / "dir_index"
    as_dir.mkdir()
    with pytest.raises(IndexValidationError, match="pas un fichier"):
        load_index(as_dir)

    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not-json", encoding="utf-8")
    with pytest.raises(IndexValidationError, match="JSON invalide"):
        load_index(bad_json)

    valid_path = tmp_path / "valid.json"
    save_index(_synthetic_passages(), valid_path)
    payload = json.loads(valid_path.read_text(encoding="utf-8"))

    # Mauvaise version
    bad_version = tmp_path / "bad_version.json"
    bad_version.write_text(json.dumps({**payload, "schema_version": 99}), encoding="utf-8")
    with pytest.raises(IndexValidationError, match="Version d'index"):
        load_index(bad_version)

    # Comptage altere
    bad_count = tmp_path / "bad_count.json"
    bad_count.write_text(json.dumps({**payload, "passage_count": 99}), encoding="utf-8")
    with pytest.raises(IndexValidationError, match="Incoherence de comptage"):
        load_index(bad_count)

    # Empreinte corrompue
    tampered = tmp_path / "tampered.json"
    tampered_payload = json.loads(valid_path.read_text(encoding="utf-8"))
    tampered_payload["passages"][0]["content"] = "Contenu modifie manuellement."
    tampered.write_text(json.dumps(tampered_payload), encoding="utf-8")
    with pytest.raises(IndexValidationError, match="Empreinte corpus_sha256 invalide"):
        load_index(tampered)


def test_load_passages_reads_directory_and_validates_inputs(tmp_path: Path) -> None:
    with pytest.raises(IndexNotFoundError, match="Source de passages introuvable"):
        load_passages(tmp_path / "absent.jsonl")

    empty_dir = tmp_path / "empty_dir"
    empty_dir.mkdir()
    with pytest.raises(IndexValidationError, match="Aucun fichier .jsonl"):
        load_passages(empty_dir)

    passages = _synthetic_passages()
    processed_dir = tmp_path / "processed"
    processed_dir.mkdir()
    _write_jsonl(processed_dir / "part1.jsonl", [passages[0].model_dump()])
    _write_jsonl(
        processed_dir / "part2.jsonl",
        [passages[2].model_dump(), "", passages[1].model_dump()],
    )

    loaded = load_passages(processed_dir)
    assert [p.chunk_id for p in loaded] == [
        "synth-doc-001-chunk-01",
        "synth-doc-001-chunk-02",
        "synth-doc-002-chunk-01",
    ]

    bad_line_file = tmp_path / "bad_line.jsonl"
    _write_jsonl(bad_line_file, ['{"doc_id": "x"}'])
    with pytest.raises(IndexValidationError, match="Passage #1 invalide"):
        load_passages(bad_line_file)

    malformed_file = tmp_path / "malformed.jsonl"
    _write_jsonl(malformed_file, ["{broken"])
    with pytest.raises(IndexValidationError, match="JSON invalide"):
        load_passages(malformed_file)


def test_rebuild_index_and_cli_are_idempotent_and_recover_corruption(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source_file = tmp_path / "passages.jsonl"
    index_file = tmp_path / "index" / "index.json"
    _write_jsonl(source_file, [p.model_dump() for p in _synthetic_passages()])

    first = rebuild_index(source_file, index_file)
    assert first.rebuilt is True
    assert first.index.passage_count == 3

    second = rebuild_index(source_file, index_file)
    assert second.rebuilt is False
    assert second.index.corpus_sha256 == first.index.corpus_sha256

    # Une corruption de l'index est reparee par rebuild_index.
    index_file.write_text("{corrupted", encoding="utf-8")
    recovered = rebuild_index(source_file, index_file)
    assert recovered.rebuilt is True
    assert load_index(index_file).corpus_sha256 == first.index.corpus_sha256

    # Invocation CLI directe via main()
    exit_up_to_date = rebuild_main(["--input", str(source_file), "--output", str(index_file)])
    assert exit_up_to_date == 0
    assert "deja a jour" in capsys.readouterr().out

    exit_forced = rebuild_main(
        ["--input", str(source_file), "--output", str(index_file), "--force"]
    )
    assert exit_forced == 0
    assert "reconstruit" in capsys.readouterr().out

    exit_missing = rebuild_main(
        ["--input", str(tmp_path / "missing.jsonl"), "--output", str(index_file)]
    )
    assert exit_missing == 1
    assert "Erreur de reconstruction d'index" in capsys.readouterr().err


def test_rebuild_script_runs_as_standalone_cli(tmp_path: Path) -> None:
    source_file = tmp_path / "passages.jsonl"
    index_file = tmp_path / "index.json"
    _write_jsonl(source_file, [p.model_dump() for p in _synthetic_passages()])

    completed = subprocess.run(
        [
            sys.executable,
            "scripts/rebuild_index.py",
            "--input",
            str(source_file),
            "--output",
            str(index_file),
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0
    assert "Index reconstruit" in completed.stdout
    assert load_index(index_file).passage_count == 3
