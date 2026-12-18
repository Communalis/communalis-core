from io import BytesIO

from pypdf import PdfReader as PypdfReader
from pypdf.errors import PdfReadError

from backend.app.ingestion.readers.base import DocumentReadError, PageText


class PdfTextReader:
    def read(self, content: bytes) -> list[PageText]:
        try:
            reader = PypdfReader(BytesIO(content))
            if reader.is_encrypted:
                raise DocumentReadError("Les PDF proteges par mot de passe ne sont pas pris en charge")
            pages = [
                (page_number, page.extract_text() or "")
                for page_number, page in enumerate(reader.pages, start=1)
            ]
        except PdfReadError as exc:
            raise DocumentReadError(f"PDF invalide ou illisible: {exc}") from exc

        if not any(text.strip() for _, text in pages):
            raise DocumentReadError(
                "Aucun texte extractible du PDF; les PDF images ou numerises ne sont pas pris en charge"
            )
        return pages
