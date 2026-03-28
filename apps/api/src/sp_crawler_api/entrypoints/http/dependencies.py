from fastapi import Request

from sp_crawler_api.bootstrap.container import ApiContainer


def get_container(request: Request) -> ApiContainer:
    return request.app.state.container
