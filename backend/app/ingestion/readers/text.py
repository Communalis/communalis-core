from backend.app.ingestion.readers.base import DocumentReadError, PageText


class Utf8TextReader:
    def read(self, content: bytes) -> list[PageText]:
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise DocumentReadError("Le fichier texte doit etre encode en UTF-8") from exc
        return [(None, text)]
