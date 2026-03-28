import json
from dataclasses import asdict, dataclass

import httpx
from redis.asyncio import Redis

from sp_crawler_common.contracts.messages import CrawlMessage, DocumentSource


@dataclass(slots=True)
class AclInfo:
    allowed_users: list[str]
    allowed_groups: list[str]
    is_public: bool


class AclResolver:
    def __init__(self, redis_url: str, graph_base_url: str, graph_access_token: str, timeout_seconds: int) -> None:
        self._redis = Redis.from_url(redis_url, decode_responses=True)
        self._graph_base_url = graph_base_url.rstrip("/")
        self._graph_access_token = graph_access_token
        self._timeout_seconds = timeout_seconds

    async def close(self) -> None:
        await self._redis.close()

    async def resolve(self, message: CrawlMessage) -> AclInfo:
        if message.source == DocumentSource.USER_UPLOAD:
            if message.uploader:
                return AclInfo(allowed_users=[message.uploader], allowed_groups=[], is_public=False)
            return AclInfo(allowed_users=[], allowed_groups=[], is_public=True)

        if message.list_id:
            return AclInfo(allowed_users=[], allowed_groups=[], is_public=False)

        cache_key = f"acl:{message.site_id}:{message.doc_id}"
        cached = await self._redis.get(cache_key)
        if cached:
            payload = json.loads(cached)
            return AclInfo(
                allowed_users=list(payload.get("allowed_users", [])),
                allowed_groups=list(payload.get("allowed_groups", [])),
                is_public=bool(payload.get("is_public", False)),
            )

        if not self._graph_access_token:
            acl = AclInfo(allowed_users=[], allowed_groups=[], is_public=False)
            await self._redis.set(cache_key, json.dumps(asdict(acl)), ex=30 * 60)
            return acl

        acl = await self._fetch_graph_acl(message.site_id, message.doc_id)
        await self._redis.set(cache_key, json.dumps(asdict(acl)), ex=30 * 60)
        return acl

    async def _fetch_graph_acl(self, site_id: str, doc_id: str) -> AclInfo:
        headers = {"Authorization": f"Bearer {self._graph_access_token}"}
        url = f"{self._graph_base_url}/sites/{site_id}/drive/items/{doc_id}/permissions"
        async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
            response = await client.get(url, headers=headers)
            if response.status_code == 403:
                return AclInfo(allowed_users=[], allowed_groups=[], is_public=False)
            if response.status_code >= 400:
                return AclInfo(allowed_users=[], allowed_groups=[], is_public=False)

            users: set[str] = set()
            groups: set[str] = set()
            is_public = False
            for permission in response.json().get("value", []):
                link = permission.get("link", {})
                if str(link.get("scope", "")).lower() == "anonymous":
                    is_public = True

                granted_to = permission.get("grantedTo", {})
                user = granted_to.get("user", {}) if isinstance(granted_to, dict) else {}
                email = str(user.get("email", "")).strip()
                if email:
                    users.add(email)
                group_id = str(granted_to.get("group", {}).get("id", "")).strip() if isinstance(granted_to, dict) else ""
                if group_id:
                    groups.add(group_id)

                identities = permission.get("grantedToIdentitiesV2", [])
                if isinstance(identities, list):
                    for identity in identities:
                        identity_user = identity.get("user", {}) if isinstance(identity, dict) else {}
                        identity_email = str(identity_user.get("email", "")).strip()
                        if identity_email:
                            users.add(identity_email)
                        identity_group_id = (
                            str(identity.get("group", {}).get("id", "")).strip() if isinstance(identity, dict) else ""
                        )
                        if identity_group_id:
                            groups.add(identity_group_id)

            return AclInfo(
                allowed_users=sorted(users),
                allowed_groups=sorted(groups),
                is_public=is_public,
            )
