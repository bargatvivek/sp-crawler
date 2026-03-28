from fastapi import APIRouter, BackgroundTasks, Depends, Response

from sp_crawler_api.application.dtos.webhook_dto import WebhookPayloadDto
from sp_crawler_api.bootstrap.container import ApiContainer
from sp_crawler_api.domain.value_objects.webhook_notification import WebhookNotification
from sp_crawler_api.entrypoints.http.dependencies import get_container

router = APIRouter(prefix="/api/webhooks", tags=["webhooks"])


@router.get("/sharepoint")
async def webhook_validation(validationToken: str = "") -> Response:
    # SharePoint endpoint validation contract: echo validation token as text/plain.
    return Response(content=validationToken, media_type="text/plain")


@router.post("/sharepoint", status_code=202)
async def sharepoint_webhook(
    payload: WebhookPayloadDto,
    background_tasks: BackgroundTasks,
    container: ApiContainer = Depends(get_container),
) -> dict[str, str]:
    notifications = [
        WebhookNotification(client_state=item.clientState, resource=item.resource)
        for item in payload.value
    ]
    background_tasks.add_task(container.webhook_service.process, notifications)
    return {"status": "accepted"}
