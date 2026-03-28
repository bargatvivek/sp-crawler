from pydantic import BaseModel, Field


class WebhookItemDto(BaseModel):
    clientState: str = Field(default="")
    resource: str = Field(default="")


class WebhookPayloadDto(BaseModel):
    value: list[WebhookItemDto] = Field(default_factory=list)
