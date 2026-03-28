from sp_crawler_common.utils.id_generation import chunk_id
from sp_crawler_worker.domain.entities.chunk import ChunkRecord


class SemanticChunker:
    def __init__(self, max_chars: int = 1500, overlap_chars: int = 150) -> None:
        self._max_chars = max_chars
        self._overlap_chars = overlap_chars

    def split(self, site_id: str, doc_id: str, page_number: int, start_index: int, text: str) -> list[ChunkRecord]:
        chunks: list[ChunkRecord] = []
        if not text:
            return chunks

        idx = 0
        chunk_index = start_index
        while idx < len(text):
            end_idx = min(len(text), idx + self._max_chars)
            chunk_text = text[idx:end_idx].strip()
            if chunk_text:
                identifier = chunk_id(site_id, doc_id, chunk_index)
                chunks.append(
                    ChunkRecord(
                        chunk_id=identifier,
                        chunk_index=chunk_index,
                        doc_id=doc_id,
                        site_id=site_id,
                        path_id="",
                        doc_name="",
                        web_url="",
                        parent_path="",
                        mime_type="",
                        last_modified="",
                        size_bytes=0,
                        page_number=page_number,
                        total_pages=0,
                        text=chunk_text,
                        section_title="",
                        section_level=0,
                        is_table=False,
                        is_heading=False,
                        embedding_hint=f"Document: {doc_id} | Page {page_number}",
                        char_count=len(chunk_text),
                        allowed_users=[],
                        allowed_groups=[],
                        is_public=False,
                    )
                )
                chunk_index += 1
            if end_idx >= len(text):
                idx = end_idx
            else:
                idx = max(0, end_idx - self._overlap_chars)
        return chunks
