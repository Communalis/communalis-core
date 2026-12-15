"""Point d'entrée futur du pipeline d'ingestion."""

from pathlib import Path


def main() -> int:
    manifest = Path("data/manifest.jsonl")
    print(f"Ingestion non initialisée. Le manifeste est lu depuis {manifest}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
