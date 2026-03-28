from pydantic import BaseModel, Field


class WatchedPathDto(BaseModel):
    path_id: str = Field(min_length=1)
    path_type: str
    site_id: str = Field(min_length=1)
    drive_id: str = ""
    list_id: str = ""
    folder_path: str = ""
    crawl_interval_minutes: int = Field(ge=5, le=240)
    max_concurrent_docs: int = Field(ge=0, le=100)
    include_extensions: str = ""
    exclude_folders: str = ""
    delta_token: str = ""
    enabled: bool = True
