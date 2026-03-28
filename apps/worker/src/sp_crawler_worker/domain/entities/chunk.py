from dataclasses import dataclass


@dataclass(slots=True)
class ChunkRecord:
    chunk_id: str
    chunk_index: int
    doc_id: str
    site_id: str
    path_id: str
    doc_name: str
    web_url: str
    parent_path: str
    mime_type: str
    last_modified: str
    size_bytes: int
    page_number: int
    total_pages: int
    text: str
    section_title: str
    section_level: int
    is_table: bool
    is_heading: bool
    embedding_hint: str
    char_count: int
    allowed_users: list[str]
    allowed_groups: list[str]
    is_public: bool
