import codecs
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from pdfminer.high_level import extract_pages
from pdfminer.layout import LTTextContainer
from pdfminer.pdfpage import PDFPage


@dataclass(slots=True)
class PageText:
    page_number: int
    text: str


class PageTextExtractor:
    def count_pages(self, file_path: str) -> int:
        suffix = Path(file_path).suffix.lower()
        if suffix == ".pdf":
            return self._count_pdf_pages(file_path)
        return self._count_text_pages(file_path)

    def iter_pages(self, file_path: str) -> Iterator[PageText]:
        suffix = Path(file_path).suffix.lower()
        if suffix == ".pdf":
            yield from self._iter_pdf_pages(file_path)
            return
        yield from self._iter_text_pages(file_path)

    def _count_pdf_pages(self, file_path: str) -> int:
        count = 0
        with open(file_path, "rb") as handle:
            for _ in PDFPage.get_pages(handle):
                count += 1
        return max(1, count)

    def _iter_pdf_pages(self, file_path: str) -> Iterator[PageText]:
        for index, layout in enumerate(extract_pages(file_path), start=1):
            text_parts: list[str] = []
            for element in layout:
                if isinstance(element, LTTextContainer):
                    text_parts.append(element.get_text())
            yield PageText(page_number=index, text="\n".join(text_parts).strip())

    def _count_text_pages(self, file_path: str) -> int:
        count = 1
        with open(file_path, "rb") as handle:
            while True:
                chunk = handle.read(65536)
                if not chunk:
                    break
                count += chunk.count(b"\f")
        return count

    def _iter_text_pages(self, file_path: str) -> Iterator[PageText]:
        decoder = codecs.getincrementaldecoder("utf-8")(errors="ignore")
        page_number = 1
        buffer = ""
        with open(file_path, "rb") as handle:
            while True:
                chunk = handle.read(65536)
                if not chunk:
                    break
                buffer += decoder.decode(chunk)
                while "\f" in buffer:
                    text, buffer = buffer.split("\f", 1)
                    yield PageText(page_number=page_number, text=text.strip())
                    page_number += 1
            buffer += decoder.decode(b"", final=True)
        if buffer or page_number == 1:
            yield PageText(page_number=page_number, text=buffer.strip())
