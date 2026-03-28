from dataclasses import dataclass


@dataclass(slots=True)
class WebhookNotification:
    client_state: str
    resource: str

    @property
    def site_id(self) -> str:
        parts = self.resource.split("/")
        if len(parts) < 3:
            return ""
        return parts[2]
