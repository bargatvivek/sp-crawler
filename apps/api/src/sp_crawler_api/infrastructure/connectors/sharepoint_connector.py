from datetime import datetime, timezone
import hashlib
import hmac
from typing import Any
from urllib.parse import parse_qs, urlparse
from urllib.parse import quote

import httpx
from redis.asyncio import Redis

from sp_crawler_api.application.ports.sharepoint_connector import SharePointConnector
from sp_crawler_common.contracts.messages import CrawlMessage, DocumentAction, DocumentSource
from sp_crawler_common.contracts.watched_path import WatchedPath


class SharePointDeltaConnector(SharePointConnector):
    def __init__(
        self,
        base_url: str,
        access_token: str,
        timeout_seconds: int,
        redis_url: str,
        webhook_secret: str,
        webhook_notification_url: str,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._access_token = access_token
        self._timeout_seconds = timeout_seconds
        self._redis = Redis.from_url(redis_url, decode_responses=True)
        self._webhook_secret = webhook_secret
        self._webhook_notification_url = webhook_notification_url

    async def close(self) -> None:
        await self._redis.close()

    async def crawl_path(self, watched_path: WatchedPath, priority: int) -> list[CrawlMessage]:
        # Webhook notifications are trigger-only; delta/list crawl discovers actual changes.
        if not self._access_token:
            return []
        if watched_path.path_type.startswith("list_"):
            return await self._crawl_list_path(watched_path, priority)
        return await self._crawl_drive_delta(watched_path, priority)

    async def ensure_subscription(self, site_id: str) -> None:
        if not self._access_token:
            return
        headers = {"Authorization": f"Bearer {self._access_token}"}
        now = datetime.now(timezone.utc)
        renew_before = now.timestamp() + (24 * 60 * 60)
        desired_resource = f"/sites/{site_id}/drive/root"
        desired_client_state = hmac.new(
            self._webhook_secret.encode("utf-8"),
            b"sharepoint-webhook",
            digestmod=hashlib.sha256,
        ).hexdigest()[:32]
        new_expiry = datetime.fromtimestamp(now.timestamp() + (4230 * 60), tz=timezone.utc).isoformat()

        async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
            response = await client.get(f"{self._base_url}/subscriptions", headers=headers)
            if response.status_code >= 400:
                return

            for subscription in response.json().get("value", []):
                resource = str(subscription.get("resource", ""))
                if resource != desired_resource:
                    continue
                exp_raw = str(subscription.get("expirationDateTime", ""))
                if not exp_raw:
                    return
                exp_dt = self._parse_datetime(exp_raw)
                if exp_dt.timestamp() > renew_before:
                    return
                sub_id = str(subscription.get("id", ""))
                if not sub_id:
                    return
                await client.patch(
                    f"{self._base_url}/subscriptions/{sub_id}",
                    headers=headers,
                    json={"expirationDateTime": new_expiry},
                )
                return

            await client.post(
                f"{self._base_url}/subscriptions",
                headers=headers,
                json={
                    "changeType": "updated",
                    "notificationUrl": self._webhook_notification_url,
                    "resource": desired_resource,
                    "expirationDateTime": new_expiry,
                    "clientState": desired_client_state,
                },
            )

    async def renew_subscriptions(self) -> None:
        if not self._access_token:
            return
        headers = {"Authorization": f"Bearer {self._access_token}"}
        now = datetime.now(timezone.utc)
        renew_before = now.timestamp() + (24 * 60 * 60)
        new_expiry = datetime.fromtimestamp(now.timestamp() + (4230 * 60), tz=timezone.utc).isoformat()

        async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
            response = await client.get(f"{self._base_url}/subscriptions", headers=headers)
            if response.status_code >= 400:
                return
            for subscription in response.json().get("value", []):
                exp_raw = str(subscription.get("expirationDateTime", ""))
                if not exp_raw:
                    continue
                exp_dt = self._parse_datetime(exp_raw)
                if exp_dt.timestamp() > renew_before:
                    continue
                sub_id = str(subscription.get("id", ""))
                if not sub_id:
                    continue
                await client.patch(
                    f"{self._base_url}/subscriptions/{sub_id}",
                    headers=headers,
                    json={"expirationDateTime": new_expiry},
                )

    async def _crawl_drive_delta(self, watched_path: WatchedPath, priority: int) -> list[CrawlMessage]:
        headers = {"Authorization": f"Bearer {self._access_token}"}
        token_key = f"path:delta:{watched_path.path_id}"
        saved_token = await self._redis.get(token_key)

        if saved_token:
            url = self._delta_url_from_token(watched_path, saved_token)
        else:
            url = self._base_delta_url(watched_path)

        messages: list[CrawlMessage] = []
        latest_delta_link = ""

        async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
            while url:
                response = await client.get(url, headers=headers)
                if response.status_code == 410:
                    await self._redis.delete(token_key)
                    url = self._base_delta_url(watched_path)
                    continue
                if response.status_code >= 400:
                    return []

                payload = response.json()
                for item in payload.get("value", []):
                    msg = await self._build_drive_message(watched_path, item, priority)
                    if msg is not None:
                        messages.append(msg)

                next_link = payload.get("@odata.nextLink", "")
                latest_delta_link = payload.get("@odata.deltaLink", latest_delta_link)
                url = str(next_link) if next_link else ""

        if latest_delta_link:
            token = self._extract_token(latest_delta_link)
            if token:
                await self._redis.set(token_key, token)

        return messages

    async def _crawl_list_path(self, watched_path: WatchedPath, priority: int) -> list[CrawlMessage]:
        headers = {"Authorization": f"Bearer {self._access_token}"}
        url = (
            f"{self._base_url}/sites/{watched_path.site_id}/lists/{watched_path.list_id}/items"
            "?expand=fields&$orderby=lastModifiedDateTime%20desc"
        )

        async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
            response = await client.get(url, headers=headers)
            if response.status_code >= 400:
                return []
            payload = response.json()

        messages: list[CrawlMessage] = []
        for item in payload.get("value", []):
            msg = await self._build_list_message(watched_path, item, priority)
            if msg is not None:
                messages.append(msg)
        return messages

    async def _build_drive_message(
        self,
        watched_path: WatchedPath,
        item: dict[str, Any],
        priority: int,
    ) -> CrawlMessage | None:
        item_id = str(item.get("id", ""))
        if not item_id:
            return None

        if item.get("deleted") is not None:
            return self._to_message(
                watched_path=watched_path,
                item=item,
                priority=priority,
                action=DocumentAction.DELETE,
                list_id="",
            )
        if self._should_skip_item(watched_path, item):
            return None

        etag = str(item.get("eTag", ""))
        ctag = str(item.get("cTag", ""))
        cp = await self._redis.hgetall(f"doc:cp:{item_id}")
        if (
            cp.get("status", "") == "completed"
            and cp.get("etag", "") == etag
            and cp.get("version", "") == ctag
        ):
            return None

        return self._to_message(
            watched_path=watched_path,
            item=item,
            priority=priority,
            action=DocumentAction.INDEX,
            list_id="",
        )

    async def _build_list_message(
        self,
        watched_path: WatchedPath,
        item: dict[str, Any],
        priority: int,
    ) -> CrawlMessage | None:
        item_id = str(item.get("id", ""))
        if not item_id:
            return None
        doc_id = f"list:{watched_path.list_id}:{item_id}"
        fields = item.get("fields", {})
        ctag = str(fields.get("Modified", ""))

        cp = await self._redis.hgetall(f"doc:cp:{doc_id}")
        if cp.get("version", "") == ctag and cp.get("status", "") == "completed":
            return None

        record = dict(item)
        record["id"] = doc_id
        record["name"] = str(fields.get("Title", doc_id))
        record["webUrl"] = str(item.get("webUrl", ""))
        record["size"] = 0
        record["eTag"] = ""
        record["cTag"] = ctag
        record["parentReference"] = {"path": "sharepoint-list"}
        record["file"] = {"mimeType": "application/json"}

        return self._to_message(
            watched_path=watched_path,
            item=record,
            priority=priority,
            action=DocumentAction.INDEX,
            list_id=watched_path.list_id,
        )

    def _to_message(
        self,
        watched_path: WatchedPath,
        item: dict[str, Any],
        priority: int,
        action: DocumentAction,
        list_id: str,
    ) -> CrawlMessage:
        now = datetime.now(timezone.utc)
        last_modified_raw = str(item.get("lastModifiedDateTime", ""))
        if last_modified_raw:
            try:
                if last_modified_raw.endswith("Z"):
                    last_modified = datetime.fromisoformat(last_modified_raw.replace("Z", "+00:00"))
                else:
                    last_modified = datetime.fromisoformat(last_modified_raw)
            except ValueError:
                last_modified = now
        else:
            last_modified = now
        return CrawlMessage(
            doc_id=str(item.get("id", "")),
            site_id=watched_path.site_id,
            path_id=watched_path.path_id,
            action=action,
            priority=priority,
            source=DocumentSource.SHAREPOINT,
            etag=str(item.get("eTag", "")),
            ctag=str(item.get("cTag", "")),
            last_modified=last_modified,
            size_bytes=int(item.get("size", 0)),
            mime_type=str(item.get("file", {}).get("mimeType", "application/octet-stream")),
            name=str(item.get("name", "")),
            web_url=str(item.get("webUrl", "")),
            parent_path=str(item.get("parentReference", {}).get("path", "")),
            list_id=list_id,
            staging_path="",
            uploader="",
            enqueued_at=now,
            retry_count=0,
        )

    def _extract_token(self, delta_link: str) -> str:
        parsed = urlparse(delta_link)
        query = parse_qs(parsed.query)
        token = query.get("token", [""])[0]
        return token

    def _parse_datetime(self, raw: str) -> datetime:
        if raw.endswith("Z"):
            return datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return datetime.fromisoformat(raw)

    def _delta_url_from_token(self, watched_path: WatchedPath, token: str) -> str:
        return f"{self._base_delta_url(watched_path)}?token={token}"

    def _base_delta_url(self, watched_path: WatchedPath) -> str:
        if watched_path.path_type == "folder" and watched_path.folder_path:
            folder = quote(watched_path.folder_path.strip("/"), safe="/")
            if watched_path.drive_id:
                return (
                    f"{self._base_url}/sites/{watched_path.site_id}/drives/{watched_path.drive_id}"
                    f"/root:/{folder}:/delta"
                )
            return f"{self._base_url}/sites/{watched_path.site_id}/drive/root:/{folder}:/delta"
        if watched_path.drive_id:
            return f"{self._base_url}/sites/{watched_path.site_id}/drives/{watched_path.drive_id}/root/delta"
        return f"{self._base_url}/sites/{watched_path.site_id}/drive/root/delta"

    def _should_skip_item(self, watched_path: WatchedPath, item: dict[str, Any]) -> bool:
        if item.get("folder") is not None:
            return True

        parent_path = str(item.get("parentReference", {}).get("path", "")).lower()
        excluded = [folder.strip().lower() for folder in watched_path.exclude_folders.split(",") if folder.strip()]
        if any(f"/{folder.lower()}" in parent_path for folder in excluded):
            return True

        include_extensions = [ext.strip().lower().lstrip(".") for ext in watched_path.include_extensions.split(",") if ext.strip()]
        if not include_extensions:
            return False
        name = str(item.get("name", "")).lower()
        extension = name.split(".")[-1] if "." in name else ""
        return extension not in include_extensions
