from dataclasses import dataclass


@dataclass(slots=True)
class WatchedPath:
    path_id: str
    path_type: str
    site_id: str
    drive_id: str
    list_id: str
    folder_path: str
    crawl_interval_minutes: int
    max_concurrent_docs: int
    include_extensions: str
    exclude_folders: str
    delta_token: str
    enabled: bool
