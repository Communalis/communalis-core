import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data" / "manifest.jsonl"
REQUIRED_FIELDS = {
    "doc_id",
    "title",
    "solution",
    "source",
    "license",
    "consent",
    "sensitivity",
    "path",
    "sha256",
}


def validate() -> list[str]:
    errors: list[str] = []
    seen: set[str] = set()

    if not MANIFEST.exists():
        return [f"Manifest absent: {MANIFEST}"]

    for line_number, line in enumerate(MANIFEST.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            data = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"Ligne {line_number}: {exc}")
            continue

        missing = REQUIRED_FIELDS - data.keys()
        if missing:
            errors.append(
                f"Ligne {line_number}: champs manquants {', '.join(sorted(missing))}"
            )
            continue

        doc_id = data["doc_id"]
        if doc_id in seen:
            errors.append(f"Ligne {line_number}: doc_id duplique {doc_id}")
        seen.add(doc_id)

        if not isinstance(data["sha256"], str) or len(data["sha256"]) != 64:
            errors.append(f"Ligne {line_number}: sha256 doit contenir 64 caracteres")

        file_path = ROOT / data["path"]
        if not file_path.is_file():
            errors.append(f"Ligne {line_number}: fichier absent {data['path']}")
            continue

        sha256 = hashlib.sha256(file_path.read_bytes()).hexdigest()
        if sha256 != data["sha256"]:
            errors.append(f"Ligne {line_number}: empreinte SHA-256 incorrecte")

    return errors


if __name__ == "__main__":
    validation_errors = validate()
    if validation_errors:
        raise SystemExit("\n".join(validation_errors))
    print("Manifest valide.")
